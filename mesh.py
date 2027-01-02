"""Command line of Sentinel Mesh. Try: python mesh.py --help"""
import argparse
import os
import shutil
import signal
import subprocess
import sys
import time

from core.audit import audit
from core.case import Case
from core.client import RemotePeer, all_statuses, status
from core.config import ORGS, STATE, URLS
from core.errors import Refused, Unreachable
from core.node import MODES, local_mesh
from core.signing import load_public, save_keys


def ask(org, method, path, **kwargs):
    """Call a node, or stop with a readable message."""
    try:
        # A node that collects votes may itself wait for a frozen node, so be patient.
        return RemotePeer(org, patience=60).call(method, path, **kwargs)
    except Unreachable:
        raise SystemExit(f"{org} does not answer. Is it started?")
    except Refused as error:
        raise SystemExit(f"{org} refused: {error}")


# ---------------------------------------------------------------- start and stop

def start(args):
    Case(args.case)  # stops here if the name is wrong
    orgs = args.orgs or ORGS
    running = all_statuses()
    for org in orgs:
        if running[org]:
            raise SystemExit(f"{org} is already running. Stop it first: python mesh.py stop {org}")

    save_keys(STATE / "keys", ORGS)
    options = ["--demo"] if args.demo else []
    nodes = {org: subprocess.Popen([sys.executable, "-m", "core.server", args.case, org, *options]) for org in orgs}
    try:
        for org, process in nodes.items():
            wait_until_ready(org, process)
        print(f"Case '{args.case}' is ready. Ctrl+C to stop.", flush=True)
        while any(process.poll() is None for process in nodes.values()):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in nodes.values():
            process.terminate()


def wait_until_ready(org, process):
    while True:
        running = status(org)
        if running:
            print(f"{org:8} {URLS[org]}{running['page']}")
            return
        if process.poll() is not None:
            raise SystemExit(f"{org} could not start, see the message above")
        time.sleep(0.2)


def stop(args):
    running = all_statuses()
    for org in args.orgs or ORGS:
        if not running[org]:
            print(f"{org}: was not running")
            continue
        os.kill(running[org]["pid"], signal.SIGTERM)
        while status(org):  # it can still answer (and vote) for a moment
            time.sleep(0.1)
        print(f"{org}: stopped")


def reset(args):
    if any(all_statuses().values()):
        raise SystemExit("Stop the nodes first: python mesh.py stop")
    shutil.rmtree(STATE / args.case, ignore_errors=True)
    print(f"Log, votes and learned warnings of '{args.case}' deleted. Keys kept.")


# ---------------------------------------------------------------- judge texts

def check(args):
    show_opinion(ask(args.org, "POST", "/check", json={"text": args.text}))


def send(args):
    show_record(ask(args.org, "POST", "/submit", json={"text": args.text}))


def try_text(args):
    nodes = local_mesh(Case(args.case))
    for node in nodes.values():
        show_opinion(node.check(args.text))
    show_record(nodes["post"].submit(args.text))


def show_opinion(result):
    print(f"{result['org']} reads: {result['text']}")
    for opinion in result["opinions"]:
        score = "abstains" if opinion["score"] is None else f"{opinion['score']:.2f}"
        print(f"  {opinion['agent']:10} {score:9} {opinion['reason']}")
    print(f"  => {result['verdict']} (score {result['score']})")


def show_record(record):
    report = record["report"]
    verdicts = {vote["voter"]: vote["verdict"] for vote in record["votes"]}
    print(f"Record {report['seq']} in the log of {report['org']}: {report['text']}")
    for org in ORGS:
        print(f"  {org:10} {verdicts.get(org, 'no answer')}")
    result = "ATTACK CONFIRMED" if record["confirmed"] else "not confirmed"
    print(f"  => {result} ({list(verdicts.values()).count('attack')} attack votes)")


# ---------------------------------------------------------------- attacks and audit

def mode(args):
    ask(args.org, "POST", "/demo/mode", json={"mode": args.mode})
    print(f"{args.org} is now in mode: {args.mode}")


def forge(args):
    """Change one vote of a real record, then try to commit it. The node must refuse."""
    records = [record for org in ORGS for record in ask(args.org, "GET", f"/log/{org}")]
    if not records:
        raise SystemExit("The log is empty. Send a text first.")
    report, votes = records[-1]["report"], records[-1]["votes"]
    vote = votes[0]
    before = vote["verdict"]
    vote["verdict"] = "safe" if before == "attack" else "attack"
    print(f"Changing the vote of {vote['voter']} from {before} to {vote['verdict']}, then sending it to {args.org}...")
    ask(args.org, "POST", "/commit", json={"report": report, "votes": votes})
    print("ACCEPTED: this should never happen")


def audit_log(args):
    """Copy every chain from every running node, then check and compare them."""
    running = {org: state for org, state in all_statuses().items() if state}
    cases = {state["case"] for state in running.values()}
    if not running:
        raise SystemExit("No node is running.")
    if len(cases) > 1:
        raise SystemExit(f"The nodes run different cases: {', '.join(cases)}")
    for org in ORGS:
        if org not in running:
            print(f"{org}: stopped, NOT AUDITED")

    copies = {node: {org: ask(node, "GET", f"/log/{org}") for org in ORGS} for node in running}
    problems = audit(copies, Case(cases.pop()), load_public(STATE / "keys", ORGS))
    for node, org, problem in problems:
        print(f"PROBLEM  copy held by {node}, log of {org}: {problem}")
    if problems:
        raise SystemExit(1)
    records = sum(len(chain) for chain in next(iter(copies.values())).values())
    print(f"OK: {records} records, {len(copies)} identical copies, all hashes and signatures valid.")


# ---------------------------------------------------------------- command line

def build_parser():
    parser = argparse.ArgumentParser(description="Sentinel Mesh")
    commands = parser.add_subparsers(required=True, metavar="command")

    def command(name, function, help):
        sub = commands.add_parser(name, help=help)
        sub.set_defaults(run=function)
        return sub

    def organisation(name):  # argparse cannot combine "zero or more" with "choices"
        if name not in ORGS:
            raise argparse.ArgumentTypeError(f"unknown organisation '{name}', choose from {', '.join(ORGS)}")
        return name

    p = command("start", start, "start the nodes of a case")
    p.add_argument("case")
    p.add_argument("orgs", nargs="*", type=organisation, metavar="org", help="default: all four")
    p.add_argument("--demo", action="store_true", help="web page and liar modes")

    p = command("stop", stop, "stop nodes")
    p.add_argument("orgs", nargs="*", type=organisation, metavar="org", help="default: all four")

    p = command("check", check, "one node judges a text alone")
    p.add_argument("org", choices=ORGS)
    p.add_argument("text")

    p = command("send", send, "one node reports a text, the four vote")
    p.add_argument("org", choices=ORGS)
    p.add_argument("text")

    p = command("mode", mode, "make a node lie (needs start --demo)")
    p.add_argument("org", choices=ORGS)
    p.add_argument("mode", choices=MODES)

    p = command("forge", forge, "try to commit a falsified vote (it must be refused)")
    p.add_argument("org", choices=ORGS)

    command("audit", audit_log, "check and compare all copies of the log")

    p = command("try", try_text, "everything in one process, nothing saved")
    p.add_argument("case")
    p.add_argument("text")

    p = command("reset", reset, "delete the saved log of a case")
    p.add_argument("case")
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows terminals: print Arabic
    args = build_parser().parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
