"""Rebuild the results tables: python evaluate.py [case ...]     (default: every case)

Which texts are used for testing?
- If the case has a test.csv: train on data.csv, test on test.csv.
- Otherwise: cross-validation on data.csv. A family (one kind of scam) is never in both the
  training part and the test part, so the score is about attacks nobody has seen before.

The threshold comes from case.yaml. It is never adjusted on the test texts.
"""
import csv
import sys
from pathlib import Path
from statistics import mean

from sklearn.model_selection import StratifiedGroupKFold

from core.agents import TextModel
from core.case import Case
from core.config import ORGS, SEED
from core.node import local_mesh
from core.text import clean, normalise

RESULTS = Path(__file__).parent / "results"
SYSTEMS = ["single model", "one organisation", "network honest", "network with a yes-liar", "network with a no-liar"]


def splits(case):
    """List of (train rows, test rows)."""
    rows = case.rows()
    if (case.folder / "test.csv").exists():
        return [(rows, case.rows("test.csv"))]
    labels = [row["label"] for row in rows]
    families = [row["family"] for row in rows]
    folds = min(4, len({row["family"] for row in rows if row["label"] == "attack"}))
    cut = StratifiedGroupKFold(folds, shuffle=True, random_state=SEED).split(rows, labels, families)
    return [([rows[i] for i in train], [rows[i] for i in test]) for train, test in cut]


def predict(case, train, test):
    """For each test text: is it an attack, according to the single model and to each node?"""
    prepared = [{**row, "text": normalise(clean(row["text"], case.tags))} for row in train]
    model = TextModel({"name": "single"}, prepared)  # one classifier that sees all the training data
    nodes = local_mesh(case, train)                  # each node sees its own quarter
    predictions = []
    for row in test:
        text = clean(row["text"], case.tags)
        predictions.append({
            "attack": row["label"] == "attack",
            "single": model.analyse(normalise(text))["score"] >= case.threshold,
            "nodes": {org: node.verdict(text) == "attack" for org, node in nodes.items()},
        })
    return predictions


def scores(truth, answers):
    right = sum(t and a for t, a in zip(truth, answers))
    precision = right / sum(answers) if any(answers) else 0.0
    recall = right / sum(truth)
    return {
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if right else 0.0,
        "safe flagged": sum(a and not t for t, a in zip(truth, answers)) / truth.count(False),
    }


def average(tables):
    return {name: mean(table[name] for table in tables) for name in tables[0]}


def evaluate(case):
    predictions = [p for train, test in splits(case) for p in predict(case, train, test)]
    truth = [p["attack"] for p in predictions]

    def network(liar=None, lie=None):
        """The network's answers when `liar` always votes `lie`."""
        return [sum({**p["nodes"], **({liar: lie} if liar else {})}.values()) >= case.votes_needed
                for p in predictions]

    # "One organisation" and "liar" depend on which organisation it is: average over the four.
    rows = [
        scores(truth, [p["single"] for p in predictions]),
        average([scores(truth, [p["nodes"][org] for p in predictions]) for org in ORGS]),
        scores(truth, network()),
        average([scores(truth, network(org, True)) for org in ORGS]),
        average([scores(truth, network(org, False)) for org in ORGS]),
    ]
    return dict(zip(SYSTEMS, rows)), truth


def report(case):
    table, truth = evaluate(case)
    placeholders = sum(row["id"].startswith("PLACEHOLDER") for row in case.rows())
    lines = [f"# Results: {case.name}", ""]
    if placeholders:
        lines += [f"**{placeholders} rows are invented placeholders. These numbers only show that the "
                  "command works. Do not use them in the report.**", ""]
    method = "test.csv" if (case.folder / "test.csv").exists() else "cross-validation, families kept apart"
    lines += [f"Tested on {truth.count(True)} attacks and {truth.count(False)} safe texts ({method}). "
              f"Seed {SEED}, threshold {case.threshold}, {case.votes_needed} votes needed.", "",
              "| System | Precision | Recall | F1 | Safe texts flagged |", "|---|---|---|---|---|"]
    lines += [f"| {name} | {s['precision']:.2f} | {s['recall']:.2f} | {s['f1']:.2f} | {s['safe flagged']:.1%} |"
              for name, s in table.items()]
    lines += ["", "Single model: one text classifier trained on all the training data. "
              "Each organisation trains on its own quarter. "
              "One organisation and the liar rows are averages over the four organisations."]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{case.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with open(RESULTS / f"{case.name}.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["system", *next(iter(table.values()))])
        writer.writerows([name, *(round(v, 4) for v in s.values())] for name, s in table.items())
    print("\n".join(lines) + "\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:] or sorted(p.parent.name for p in Path(__file__).parent.glob("cases/*/case.yaml"))
    for name in names:
        report(Case(name))
