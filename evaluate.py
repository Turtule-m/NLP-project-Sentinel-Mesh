"""Rebuild the results: python evaluate.py [case ...]     (default: every case)

Writes tables, charts and the list of errors in results/<case>/.
"""
import sys

from core.case import Case
from core.config import CASES
from evaluation.report import write_report

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for name in sys.argv[1:] or sorted(path.parent.name for path in CASES.glob("*/case.yaml")):
        print(write_report(Case(name)), "\n")
