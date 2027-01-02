"""Turns an experiment into tables, charts and a list of errors, in results/<case>/."""
import csv
from unittest import mock

from core.config import ORGS, ROOT, SEED
from evaluation.charts import dot_chart
from evaluation.disguise import DISGUISES
from evaluation.experiment import Experiment, has_test_file
from evaluation.metrics import METRICS, scores, with_intervals

RESULTS = ROOT / "results"
HEADER = ["Precision", "Recall", "F1", "95% interval of F1", "Safe texts flagged"]


# ---------------------------------------------------------------- the questions we ask

def compare_systems(exp):
    """Is the network better than one organisation? What does a liar change?"""
    systems = {
        "single model": [exp.single_model()],
        # These depend on which organisation it is, so they are averages over the four.
        "one organisation": [exp.organisation(org) for org in ORGS],
        "network honest": [exp.network()],
        "network with a yes-liar": [exp.network(liar=org, lie=True) for org in ORGS],
        "network with a no-liar": [exp.network(liar=org, lie=False) for org in ORGS],
    }
    return {name: with_intervals(exp.truth, versions) for name, versions in systems.items()}


def compare_specialists(exp):
    """What does each part bring? Remove it and look at the honest network again."""
    names = [agent["name"] for agent in exp.case.agents]
    versions = {"everything": exp.network()}
    for name in names:
        versions[f"without {name}"] = exp.network(without=[name])
    versions["text alone"] = exp.network(without=[name for name in names if name != "text"])
    if any(row["script"] == "arabizi" for row in exp.rows):
        with mock.patch("core.text.arabizi_word", lambda word: word):  # leave Arabizi as it is
            versions["without Arabizi conversion"] = Experiment(exp.case).network()
    return {name: with_intervals(exp.truth, [answers]) for name, answers in versions.items()}


def count_opinions(exp):
    """How often does each specialist speak (not abstain), on attacks and on safe texts?"""
    table = {}
    for agent in exp.case.agents:
        spoke = {True: [], False: []}
        for is_attack, opinions in zip(exp.truth, exp.opinions):
            for org in ORGS:
                score = next(o["score"] for o in opinions[org] if o["agent"] == agent["name"])
                spoke[is_attack].append(score is not None)
        table[agent["name"]] = [sum(spoke[kind]) / len(spoke[kind]) for kind in (True, False)]
    return table


def compare_scripts(exp):
    answers, table = exp.network(), {}
    for script in sorted({row["script"] for row in exp.rows}):
        chosen = [i for i, row in enumerate(exp.rows) if row["script"] == script]
        truth = [exp.truth[i] for i in chosen]
        table[script] = (sum(truth), len(truth) - sum(truth), scores(truth, [answers[i] for i in chosen]))
    return table


def compare_disguises(exp):
    """Hide the test texts. Is the attack still found, and thanks to whom?"""
    rows = []
    for name in ["none", *exp.case.disguises]:
        hidden = Experiment(exp.case, DISGUISES[name]) if name != "none" else exp
        text_alone = [agent["name"] for agent in exp.case.agents if agent["name"] != "text"]
        for system, without in (("everything", []), ("text alone", text_alone)):
            result = scores(hidden.truth, hidden.network(without=without))
            rows.append([name, system, f"{result['recall']:.0%}", f"{result['safe flagged']:.0%}"])
    return rows


def find_errors(exp):
    errors = []
    for row, is_attack, votes in zip(exp.rows, exp.truth, exp.attack_votes()):
        if (votes >= exp.case.votes_needed) != is_attack:
            errors.append({"error": "missed attack" if is_attack else "false alarm", "attack_votes": votes,
                           **{key: row[key] for key in ("id", "script", "family", "text")}})
    return sorted(errors, key=lambda error: error["error"])


# ---------------------------------------------------------------- writing

def markdown_table(header, rows):
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def score_table(first, table):
    rows = []
    for name, s in table.items():
        f1, low, high = s["f1"]
        rows.append([name, f"{s['precision'][0]:.2f}", f"{s['recall'][0]:.2f}", f"{f1:.2f}",
                     f"{low:.2f} to {high:.2f}", f"{s['safe flagged'][0]:.1%}"])
    return markdown_table([first, *HEADER], rows)


def save_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def save_scores(path, table):
    save_csv(path, ["name", *METRICS, "f1 low", "f1 high"],
             [[name, *(round(s[m][0], 4) for m in METRICS), *(round(v, 4) for v in s["f1"][1:])]
              for name, s in table.items()])


def write_report(case):
    exp = Experiment(case)
    systems, specialists = compare_systems(exp), compare_specialists(exp)
    opinions, scripts, errors = count_opinions(exp), compare_scripts(exp), find_errors(exp)
    placeholders = sum(row["id"].startswith("PLACEHOLDER") for row in case.rows())
    attacks, safe = sum(exp.truth), len(exp.truth) - sum(exp.truth)
    method = "separate test set" if has_test_file(case) else "cross-validation, families kept apart"

    folder = RESULTS / case.name
    folder.mkdir(parents=True, exist_ok=True)
    note = f"{attacks} attacks and {safe} safe texts. Lines: 95% intervals."
    if placeholders:
        note = "INVENTED PLACEHOLDER DATA, DO NOT USE. " + note
    dot_chart(systems, f"Case {case.name}: systems compared", note, folder / "systems.png")
    dot_chart(specialists, f"Case {case.name}: what each part brings to the network", note, folder / "specialists.png")
    save_scores(folder / "systems.csv", systems)
    save_scores(folder / "specialists.csv", specialists)
    save_csv(folder / "errors.csv", ["error", "attack_votes", "id", "script", "family", "text"],
             [error.values() for error in errors])

    parts = [f"# Results: {case.name}", "Written by `python evaluate.py`. Do not edit by hand."]
    if placeholders:
        parts.append(f"> **{placeholders} rows are invented placeholders. These numbers only show that the "
                     "command works. Do not use them in the report.**")
    parts += [
        f"Tested on {attacks} attacks and {safe} safe texts ({method}). "
        f"Seed {SEED}, threshold {case.threshold}, {case.votes_needed} votes needed.",
        "## Systems", "![Systems compared](systems.png)", score_table("System", systems),
        "Single model: one text classifier that learns from all the training data. Each organisation learns from "
        "its own quarter. One organisation and the liar rows are averages over the four organisations.",
        "## What each part brings", "![Specialists compared](specialists.png)",
        score_table("Honest network", specialists),
        "If two intervals overlap widely, the test set is too small to say which one is better.",
        "How often each specialist speaks instead of abstaining:",
        markdown_table(["Specialist", "On attacks", "On safe texts"],
                       [[name, *(f"{share:.0%}" for share in shares)] for name, shares in opinions.items()]),
    ]
    if len(scripts) > 1:
        parts += ["## By script", markdown_table(
            ["Script", "Attacks", "Safe texts", "Attacks found", "Safe texts flagged"],
            [[name, str(a), str(s), f"{t['recall']:.0%}" if a else "-", f"{t['safe flagged']:.0%}" if s else "-"]
             for name, (a, s, t) in scripts.items()])]
    if case.disguises:
        parts += ["## Disguised texts", "The same test texts, attacks and safe ones, hidden on purpose.",
                  markdown_table(["Disguise", "Honest network", "Attacks found", "Safe texts flagged"],
                                 compare_disguises(exp))]
    missed = sum(error["error"] == "missed attack" for error in errors)
    parts += ["## Errors", f"The honest network misses {missed} attacks and flags {len(errors) - missed} safe texts. "
              "They are listed in [errors.csv](errors.csv)."]
    (folder / "README.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    return "\n\n".join(part for part in parts if not part.startswith("!["))
