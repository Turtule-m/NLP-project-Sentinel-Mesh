"""Command line of Sentinel Mesh. Try: python mesh.py --help"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from core.case import ORGS, Case
from core.log import Refused, audit
from core.node import MODES, Unreachable, local_mesh
from core.server import STATE, URLS, RemotePeer
from core.signing import load_public, save_keys


def call(org, method, path, **kwargs):
    # A node that collects votes may itself wait for a frozen node, several times.
    try:
        return RemotePeer(URLS[org], patience=60).call(method, path, **kwargs)
    except Unreachable:
        raise SystemExit(f"{org} does not answer. Is it started?")
    except Refused as error:
        raise SystemExit(f"{org} refused: {error}")


def status(org):
    try:
        return RemotePeer(URLS[org]).call("GET", "/status")
    except (Unreachable, Refused):
        return None


def statuses():
    """Ask the four nodes at the same time (on Windows, a stopped node takes 2 seconds to fail)."""
    with ThreadPoolExecutor(len(ORGS)) as pool:
        return dict(zip(ORGS, pool.map(status, ORGS)))


# ---------------------------------------------------------------- nodes

def start(args):
    """Start the four nodes (or only those named) and wait. Ctrl+C stops them."""
    Case(args.case)  # stops here if the name is wrong
    orgs = args.orgs or ORGS
    running = statuses()
    for org in orgs:
        if running[org]:
            raise SystemExit(f"{org} is already running. Stop it first: python mesh.py stop {org}")
    save_keys(STATE / "keys", ORGS)
    command = [sys.executable, "-m", "core.server", args.case]
    nodes = {org: subprocess.Popen(command + [org] + ["--demo"] * args.demo) for org in orgs}
    try:
        for org, process in nodes.items():
            while not status(org):
                if process.poll() is not None:
                    raise SystemExit(f"{org} could not start, see the message above")
                time.sleep(0.2)
            print(f"{org:8} {URLS[org]}{'/' if args.demo else '/docs'}")
        print(f"Case '{args.case}' is ready. Ctrl+C to stop.", flush=True)
        while any(process.poll() is None for process in nodes.values()):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in nodes.values():
            process.terminate()


def stop(args):
    running = statuses()
    for org in args.orgs or ORGS:
        if running[org]:
            os.kill(running[org]["pid"], signal.SIGTERM)
            while status(org):  # it can still answer (and vote) for a moment
                time.sleep(0.1)
        print(f"{org}: {'stopped' if running[org] else 'was not running'}")


def mode(args):
    print(call(args.org, "POST", "/demo/mode", json={"mode": args.mode}))


def reset(args):
    if any(statuses().values()):
        raise SystemExit("Stop the nodes first: python mesh.py stop")
    shutil.rmtree(STATE / args.case, ignore_errors=True)
    print(f"Log, votes and learned warnings of '{args.case}' deleted. Keys kept.")


# ---------------------------------------------------------------- texts

def show_opinion(result):
    print(f"{result['org']} reads: {result['text']}")
    for o in result["opinions"]:
        score = "abstains" if o["score"] is None else f"{o['score']:.2f}"
        print(f"  {o['agent']:10} {score:9} {o['reason']}")
    print(f"  => {result['verdict']} (score {result['score']})")


def show_record(record):
    print(f"Record {record['report']['seq']} in the log of {record['report']['org']}: {record['report']['text']}")
    for vote in record["votes"]:
        print(f"  {vote['voter']:10} {vote['verdict']}")
    for org in ORGS:
        if org not in [vote["voter"] for vote in record["votes"]]:
            print(f"  {org:10} no answer")
    attack = sum(vote["verdict"] == "attack" for vote in record["votes"])
    print(f"  => {'ATTACK CONFIRMED' if record['confirmed'] else 'not confirmed'} ({attack} attack votes)")


def check(args):
    show_opinion(call(args.org, "POST", "/check", json={"text": args.text}))


def send(args):
    show_record(call(args.org, "POST", "/submit", json={"text": args.text}))


def forge(args):
    """Change one vote in a real record, then try to commit it. The node must refuse."""
    records = [record for org in ORGS for record in call(args.org, "GET", f"/log/{org}")]
    if not records:
        raise SystemExit("The log is empty. Send a text first.")
    report, votes = records[-1]["report"], records[-1]["votes"]
    old = votes[0]["verdict"]
    votes[0]["verdict"] = "safe" if old == "attack" else "attack"
    print(f"Changing the vote of {votes[0]['voter']} from {old} to {votes[0]['verdict']}, then sending it to {args.org}...")
    print(call(args.org, "POST", "/commit", json={"report": report, "votes": votes}))


def try_text(args):
    nodes = local_mesh(Case(args.case))
    for node in nodes.values():
        show_opinion(node.judge(args.text))
    show_record(nodes["post"].submit(args.text))


# ---------------------------------------------------------------- audit

def run_audit(args):
    """Copy every chain from every running node, then check and compare them."""
    running = statuses()
    cases = {s["case"] for s in running.values() if s}
    if len(cases) != 1:
        raise SystemExit("No node is running." if not cases else f"The nodes run different cases: {cases}")
    case = Case(cases.pop())
    copies = {}
    for node in ORGS:
        if running[node]:
            copies[node] = {org: call(node, "GET", f"/log/{org}") for org in ORGS}
        else:
            print(f"{node}: stopped, NOT AUDITED")
    problems = audit(copies, case, load_public(STATE / "keys", ORGS))
    for node, org, problem in problems:
        print(f"PROBLEM  copy held by {node}, log of {org}: {problem}")
    if problems:
        raise SystemExit(1)
    records = max(sum(len(chain) for chain in chains.values()) for chains in copies.values())
    print(f"OK: {records} records, {len(copies)} identical copies, all hashes and signatures valid.")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows terminals: print Arabic
    parser = argparse.ArgumentParser(description="Sentinel Mesh")
    commands = parser.add_subparsers(required=True, metavar="command")

    def add(name, function, help, **arguments):
        p = commands.add_parser(name, help=help)
        for argument, options in arguments.items():
            p.add_argument(argument, **options)
        p.set_defaults(run=function)
        return p

    org, text, case = {"choices": ORGS}, {}, {}
    orgs = {"nargs": "*", "metavar": "org", "help": "default: all four"}
    add("start", start, "start the nodes of a case", case=case, orgs=orgs).add_argument(
        "--demo", action="store_true", help="allow the liar modes")
    add("stop", stop, "stop nodes", orgs=orgs)
    add("mode", mode, "make a node lie (needs start --demo)", org=org, mode={"choices": MODES})
    add("check", check, "one node judges a text alone", org=org, text=text)
    add("send", send, "one node reports a text, the four vote", org=org, text=text)
    add("forge", forge, "try to commit a falsified vote (it must be refused)", org=org)
    add("audit", run_audit, "check and compare all copies of the log")
    add("try", try_text, "everything in one process, nothing saved", case=case, text=text)
    add("reset", reset, "delete the saved log of a case", case=case)
    args = parser.parse_args(argv)
    for name in getattr(args, "orgs", []):
        if name not in ORGS:
            parser.error(f"unknown organisation '{name}', choose from {', '.join(ORGS)}")
    args.run(args)


if __name__ == "__main__":
    main()
