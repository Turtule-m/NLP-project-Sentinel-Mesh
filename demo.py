"""Guided demo: python demo.py scam          press Enter between the steps
Rehearsal:   python demo.py scam --auto   no pause, checks that every step gives the expected result

It runs the real commands of mesh.py, with its own empty log (state/demo).
"""
import argparse
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("MESH_STATE", Path(__file__).parent / "state" / "demo"))
os.environ["MESH_STATE"] = str(STATE)  # before importing mesh, which reads it

import mesh  # noqa: E402
from core.case import Case  # noqa: E402
from core.client import all_statuses  # noqa: E402
from core.config import URLS  # noqa: E402

AUTO = False
surprises = []


def step(title, explanation):
    print(f"\n{'=' * 78}\n{title}\n{explanation}\n{'=' * 78}")
    if not AUTO:
        input("[Enter] ")


def expect(pattern, output):
    if not re.search(pattern, output):
        surprises.append(pattern)
        print(f"  [!] Not the expected result ({pattern})")


def run(*command, expected=None):
    """Show a mesh.py command, run it, check what it prints."""
    print("\n$ python mesh.py " + " ".join(f'"{c}"' if " " in c else c for c in command))
    screen = io.StringIO()
    with contextlib.redirect_stdout(screen):
        try:
            mesh.main(list(command))
        except SystemExit as stop:
            if isinstance(stop.code, str):
                print(stop.code)
    print(screen.getvalue().rstrip(), flush=True)
    if expected:
        expect(expected, screen.getvalue())


def start(case, *orgs):
    print("\n$ python mesh.py " + " ".join(["start", case, *orgs, "--demo"]), flush=True)
    launcher = subprocess.Popen([sys.executable, "mesh.py", "start", case, *orgs, "--demo"], cwd=Path(__file__).parent,
                                stdout=subprocess.PIPE, text=True, encoding="utf-8",
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    for line in launcher.stdout:
        print(line.rstrip())
        if "is ready" in line:
            return
    raise SystemExit("The nodes did not start, see the message above.")


def wait_for_catch_up():
    for _ in range(50):
        copies = [mesh.ask(org, "GET", "/log/post") for org in URLS]
        if all(len(copy) == len(copies[0]) for copy in copies):
            return
        time.sleep(0.2)


def play(case):
    texts = Case(case).demo
    if not texts:
        raise SystemExit(f"cases/{case}/case.yaml has no 'demo:' texts.")
    attack, variant, safe = texts["attack"], texts["variant"], texts["safe"]
    bank_copy = STATE / case / "bank" / "post.jsonl"

    step("1. Four organisations, four processes", "Each one has its own key, its own data, its own copy of the log.")
    start(case)
    print(f"Web page: {URLS['post']}/")

    step("2. One node explains its verdict", "Private details become tags. Each specialist gives a score and a reason.")
    run("check", "post", attack, expected="=> attack")

    step("3. Before the network speaks", "The bank gets the same attack in other words. Its Memory does not know it.")
    run("check", "bank", variant, expected="memory +abstains")

    step("4. The post reports the attack", "Four signed votes. Three for 'attack' confirm it.")
    run("send", "post", attack, expected=r"ATTACK CONFIRMED")

    step("5. After the network has spoken", "Same text as step 3: the bank now recognises it, thanks to the post.")
    run("check", "bank", variant, expected=r"memory +1\.00[\s\S]*=> attack")

    step("6. A liar that says no to everything", "Payment hides the attack. Three honest votes are still enough.")
    run("mode", "payment", "no_to_all")
    run("send", "post", attack, expected=r"payment +safe[\s\S]*ATTACK CONFIRMED")

    step("7. A liar that says yes to everything", "Payment accuses a safe text. Alone, it cannot confirm anything.")
    run("mode", "payment", "yes_to_all")
    run("send", "post", safe, expected=r"payment +attack[\s\S]*not confirmed")
    run("mode", "payment", "honest")

    step("8. One organisation is down", "We kill the telecom process. The other three continue.")
    run("stop", "telecom")
    run("send", "post", attack, expected=r"telecom +no answer[\s\S]*ATTACK CONFIRMED")

    step("9. It comes back", "It copies what it missed, and checks every signature while doing so.")
    start(case, "telecom")
    wait_for_catch_up()
    run("audit", expected="OK: 4 records, 4 identical copies")

    step("10. A falsified vote", "We change one vote without having the private key of the voter.")
    run("forge", "telecom", expected="bad signature on the vote")

    step("11. Someone edits the log of the bank", "We change the first record directly in the bank's file, then run the audit.")
    original = bank_copy.read_text(encoding="utf-8")
    bank_copy.write_text(original.replace('"confirmed": true', '"confirmed": false', 1), encoding="utf-8")
    run("audit", expected="copy held by bank, log of post: record 0: content was edited")

    step("12. Someone deletes the last record", "The rest is still a valid chain. Only the other copies show the hole.")
    bank_copy.write_text("".join(original.splitlines(keepends=True)[:-1]), encoding="utf-8")
    run("audit", expected="missing at the end")

    step("13. Repair", "We throw away the bank's damaged copy. It copies the log again from the others.")
    run("stop", "bank")
    bank_copy.unlink()
    start(case, "bank")
    wait_for_catch_up()
    run("audit", expected="OK: 4 records, 4 identical copies")

    step("End", "The nodes stop now. Leave this step waiting if you want to use the web page.")


def main():
    global AUTO
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case")
    parser.add_argument("--auto", action="store_true")
    args = parser.parse_args()
    AUTO = args.auto
    Case(args.case)
    if any(all_statuses().values()):
        raise SystemExit("Nodes are already running. Stop them first: python mesh.py stop")
    shutil.rmtree(STATE / args.case, ignore_errors=True)
    began = time.time()
    try:
        play(args.case)
    except KeyboardInterrupt:
        pass
    finally:
        with contextlib.redirect_stdout(io.StringIO()):
            mesh.main(["stop"])
    if surprises:
        raise SystemExit(f"\n{len(surprises)} step(s) did not give the expected result: {surprises}")
    print(f"\nEvery step gave the expected result ({time.time() - began:.0f} seconds without pauses)." if AUTO else "")


if __name__ == "__main__":
    main()
