"""Checks that hold for every use-case folder, including the ones you will add."""
from pathlib import Path

import pytest

from core.case import Case
from core.config import CASES
from core.node import local_mesh

NAMES = sorted(p.parent.name for p in CASES.glob("*/case.yaml"))


@pytest.mark.parametrize("name", NAMES)
def test_case_loads_and_votes(name):
    case = Case(name)
    for file in ("data.csv", "test.csv"):
        if (case.folder / file).exists():
            rows = case.rows(file)
            assert set(rows[0]) == {"id", "text", "label", "script", "family"}
            assert len({row["id"] for row in rows}) == len(rows), "two rows have the same id"
            assert all(row["text"].strip() for row in rows)
    assert set(case.demo) in (set(), {"attack", "variant", "safe"})
    assert len(local_mesh(case)["post"].submit("test")["votes"]) == 4


def test_core_does_not_know_the_cases():
    for file in (Path(__file__).parent.parent / "core").glob("*.*"):
        if file.suffix not in (".py", ".html"):
            continue
        text = file.read_text(encoding="utf-8").lower()
        assert not any(name in text for name in NAMES), f"{file.name} mentions a case"
