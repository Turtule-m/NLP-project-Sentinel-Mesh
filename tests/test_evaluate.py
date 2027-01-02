import pytest

from core.case import Case, share
from core.config import ORGS
from evaluation.experiment import Experiment, splits
from evaluation.metrics import scores, with_intervals


@pytest.fixture(scope="module")
def experiment():
    return Experiment(Case("scam"))


def test_scores_by_hand():
    s = scores([True, True, False, False, False], [True, False, True, False, False])
    assert (s["precision"], s["recall"], s["f1"]) == (0.5, 0.5, 0.5)
    assert s["safe flagged"] == 1 / 3


def test_intervals_surround_the_value():
    truth = [True, False] * 20
    answers = [True, False] * 15 + [False, True] * 5
    for value, low, high in with_intervals(truth, [answers]).values():
        assert 0 <= low <= value <= high <= 1


def test_a_family_is_never_in_train_and_test():
    for train, test in splits(Case("scam")):
        assert not {r["family"] for r in train} & {r["family"] for r in test}


def test_organisations_know_different_texts():
    rows = Case("scam").rows()
    ids = [row["id"] for org in ORGS for row in share(rows, org)]
    assert sorted(ids) == sorted(row["id"] for row in rows)


def test_same_seed_same_answers(experiment):
    assert Experiment(Case("scam")).attack_votes() == experiment.attack_votes()


def test_recombined_opinions_match_the_real_nodes(experiment):
    """The analysis combines stored opinions again. It must agree with what a node really votes."""
    from core.node import local_mesh
    case = Case("scam")
    train, test = splits(case)[0]
    nodes = local_mesh(case, train)
    for org, node in nodes.items():
        real = [node.verdict(row["text"]) == "attack" for row in test]
        assert experiment.organisation(org)[:len(test)] == real


def test_a_liar_changes_one_vote_at_most(experiment):
    honest = experiment.attack_votes()
    for org in ORGS:
        assert all(0 <= b - a <= 1 for a, b in zip(honest, experiment.attack_votes(liar=org, lie=True)))
