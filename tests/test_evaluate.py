from core.case import Case, share
from core.config import ORGS
from evaluate import evaluate, scores, splits


def test_scores_by_hand():
    s = scores([True, True, False, False, False], [True, False, True, False, False])
    assert (s["precision"], s["recall"], s["f1"]) == (0.5, 0.5, 0.5)
    assert s["safe flagged"] == 1 / 3


def test_a_family_is_never_in_train_and_test():
    for train, test in splits(Case("scam")):
        assert not {r["family"] for r in train} & {r["family"] for r in test}


def test_organisations_know_different_texts():
    rows = Case("scam").rows()
    ids = [row["id"] for org in ORGS for row in share(rows, org)]
    assert sorted(ids) == sorted(row["id"] for row in rows)


def test_same_seed_same_table():
    assert evaluate(Case("scam")) == evaluate(Case("scam"))
