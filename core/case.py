"""Loads a use-case folder. Nothing here knows which case it is."""
import csv
import importlib
import random

import yaml

from core.config import CASES, ORGS, SEED

LABELS = {"attack", "safe"}


class Case:
    def __init__(self, name):
        self.folder = CASES / name
        if not (self.folder / "case.yaml").exists():
            known = sorted(p.parent.name for p in CASES.glob("*/case.yaml"))
            raise SystemExit(f"Unknown case '{name}'. Known cases: {', '.join(known)}")
        spec = yaml.safe_load((self.folder / "case.yaml").read_text(encoding="utf-8"))
        self.name = spec["case"]
        self.title = spec.get("title", self.name)  # shown on the web page
        self.threshold = spec["threshold"]
        self.votes_needed = spec["votes_needed"]
        self.tags = spec.get("clean") or {}
        self.agents = spec["agents"]
        self.disguises = spec.get("disguises") or []  # used by the evaluation only
        self.demo = spec.get("demo") or {}  # example texts: {"attack": ..., "variant": ..., "safe": ...}
        if self.name != name:
            raise ValueError(f"case.yaml says '{self.name}' but its folder is '{name}'")
        if not 1 <= self.votes_needed <= len(ORGS):
            raise ValueError(f"votes_needed must be between 1 and {len(ORGS)}")

    def rows(self, file="data.csv"):
        """The labelled texts of the case, as a list of dicts."""
        with open(self.folder / file, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            if row["label"] not in LABELS:
                raise ValueError(f"{file}, row {row['id']}: label must be 'attack' or 'safe'")
        return rows

    def build_agents(self, train):
        """Create each specialist from its "module:Class" line."""
        agents = []
        for spec in self.agents:
            module, cls = spec["use"].split(":")
            agents.append(getattr(importlib.import_module(module), cls)(spec, train))
        return agents


def share(rows, org):
    """The part of the data one organisation knows: a quarter, different for each,
    with the same mix of labels and scripts."""
    rows = random.Random(SEED).sample(rows, len(rows))
    rows.sort(key=lambda row: (row["label"], row["script"]))
    return rows[ORGS.index(org)::len(ORGS)]
