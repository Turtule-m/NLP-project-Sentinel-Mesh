"""Precision, recall, F1, safe texts flagged, and how sure we can be of them."""
import random
from statistics import mean, quantiles

from core.config import SEED

METRICS = ["precision", "recall", "f1", "safe flagged"]


def scores(truth, answers):
    right = sum(t and a for t, a in zip(truth, answers))
    flagged, attacks = sum(answers), sum(truth)
    safe = len(truth) - attacks
    precision = right / flagged if flagged else 0.0
    recall = right / attacks if attacks else 0.0
    return {
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if right else 0.0,
        "safe flagged": (flagged - right) / safe if safe else 0.0,
    }


def average_scores(truth, versions):
    """versions: several lists of answers, for example one per organisation."""
    tables = [scores(truth, answers) for answers in versions]
    return {metric: mean(table[metric] for table in tables) for metric in METRICS}


def with_intervals(truth, versions, rounds=1000):
    """Scores, and for each one its 95% interval: {metric: (value, low, high)}.

    Bootstrap: draw as many texts as in the test set, with repetition, compute the scores again,
    and repeat. A wide interval means that a few other texts could have changed the result.
    """
    value = average_scores(truth, versions)
    draw = random.Random(SEED)
    samples = []
    for _ in range(rounds):
        chosen = draw.choices(range(len(truth)), k=len(truth))
        samples.append(average_scores([truth[i] for i in chosen], [[v[i] for i in chosen] for v in versions]))
    result = {}
    for metric in METRICS:
        cuts = quantiles([sample[metric] for sample in samples], n=40)  # steps of 2.5%
        result[metric] = (value[metric], cuts[0], cuts[-1])
    return result
