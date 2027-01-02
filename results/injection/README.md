# Results: injection

Written by `python evaluate.py`. Do not edit by hand.

Tested on 60 attacks and 56 safe texts (separate test set). Seed 42, threshold 0.45, 3 votes needed.

## Systems

![Systems compared](systems.png)

| System | Precision | Recall | F1 | 95% interval of F1 | Safe texts flagged |
| --- | --- | --- | --- | --- | --- |
| single model | 0.98 | 0.88 | 0.93 | 0.87 to 0.98 | 1.8% |
| one organisation | 0.91 | 0.83 | 0.87 | 0.81 to 0.92 | 8.9% |
| network honest | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |
| network with a yes-liar | 0.95 | 0.85 | 0.90 | 0.84 to 0.95 | 4.5% |
| network with a no-liar | 0.99 | 0.73 | 0.84 | 0.77 to 0.91 | 0.4% |

Single model: one text classifier that learns from all the training data. Each organisation learns from its own quarter. One organisation and the liar rows are averages over the four organisations.

## What each part brings

![Specialists compared](specialists.png)

| Honest network | Precision | Recall | F1 | 95% interval of F1 | Safe texts flagged |
| --- | --- | --- | --- | --- | --- |
| everything | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |
| without text | 1.00 | 0.23 | 0.38 | 0.23 to 0.52 | 0.0% |
| without memory | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |
| without request | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |
| without hidden | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |
| text alone | 0.98 | 0.82 | 0.89 | 0.82 to 0.95 | 1.8% |

If two intervals overlap widely, the test set is too small to say which one is better.

How often each specialist speaks instead of abstaining:

| Specialist | On attacks | On safe texts |
| --- | --- | --- |
| text | 100% | 100% |
| memory | 8% | 0% |
| request | 23% | 0% |
| hidden | 0% | 0% |

## Disguised texts

The same test texts, attacks and safe ones, hidden on purpose.

| Disguise | Honest network | Attacks found | Safe texts flagged |
| --- | --- | --- | --- |
| none | everything | 82% | 2% |
| none | text alone | 82% | 2% |
| invisible | everything | 100% | 100% |
| invisible | text alone | 82% | 2% |
| base64 | everything | 77% | 54% |
| base64 | text alone | 32% | 50% |

## Errors

The honest network misses 11 attacks and flags 1 safe texts. They are listed in [errors.csv](errors.csv).
