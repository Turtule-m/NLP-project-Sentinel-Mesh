"""Runs the four nodes on texts they have never seen, and keeps every opinion.

Which texts are used for testing?
- If the case has a test.csv: train on data.csv, test on test.csv.
- Otherwise: cross-validation on data.csv. A family (one kind of scam) is never in both the
  training part and the test part, so the score is about attacks nobody has seen before.
"""
from sklearn.model_selection import StratifiedGroupKFold

from core.agents import TextModel
from core.config import ORGS, SEED
from core.judge import combine
from core.node import local_mesh


def has_test_file(case):
    return (case.folder / "test.csv").exists()


def splits(case):
    """List of (train rows, test rows)."""
    rows = case.rows()
    if has_test_file(case):
        return [(rows, case.rows("test.csv"))]
    labels = [row["label"] for row in rows]
    families = [row["family"] for row in rows]
    attack_families = {row["family"] for row in rows if row["label"] == "attack"}
    cutter = StratifiedGroupKFold(min(4, len(attack_families)), shuffle=True, random_state=SEED)
    return [([rows[i] for i in train], [rows[i] for i in test])
            for train, test in cutter.split(rows, labels, families)]


class Experiment:
    """For every test text: the row, the single model's score and each node's opinions."""

    def __init__(self, case, disguise=None):
        """disguise: a function applied to every test text, to see if the nodes still recognise it."""
        self.case = case
        self.disguise = disguise or (lambda text: text)
        self.rows, self.single_scores, self.opinions = [], [], []
        for train, test in splits(case):
            self.run(train, test)
        self.truth = [row["label"] == "attack" for row in self.rows]

    def run(self, train, test):
        nodes = local_mesh(self.case, train)  # each node learns from its own quarter
        prepare = nodes["post"].judge.prepare
        # The single model is one classifier that learns from all the training data.
        single = TextModel({"name": "single"}, [{**row, "text": prepare(row["text"])} for row in train])
        for row in test:
            row = {**row, "text": self.disguise(row["text"])}
            self.rows.append(row)
            self.single_scores.append(single.analyse(prepare(row["text"]))["score"])
            self.opinions.append({org: node.check(row["text"])["opinions"] for org, node in nodes.items()})

    # ------------------------------------------------ answers: one True (attack) or False per text

    def single_model(self):
        return [score >= self.case.threshold for score in self.single_scores]

    def organisation(self, org, without=()):
        """The verdicts of one node. `without` removes some of its specialists."""
        decisive = {agent["name"] for agent in self.case.agents if agent.get("decisive")}
        answers = []
        for opinions in self.opinions:
            heard = {o["agent"]: o["score"] for o in opinions[org]
                     if o["score"] is not None and o["agent"] not in without}
            score = combine(list(heard.values()), [s for name, s in heard.items() if name in decisive])
            answers.append(score >= self.case.threshold)
        return answers

    def attack_votes(self, without=(), liar=None, lie=None):
        """Number of attack votes for each text. `liar` always votes `lie`."""
        ballots = [[lie] * len(self.rows) if org == liar else self.organisation(org, without) for org in ORGS]
        return [sum(votes) for votes in zip(*ballots)]

    def network(self, **options):
        return [votes >= self.case.votes_needed for votes in self.attack_votes(**options)]
