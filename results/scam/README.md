# Results: scam

Written by `python evaluate.py`. Do not edit by hand.

> **36 rows are invented placeholders. These numbers only show that the command works. Do not use them in the report.**

Tested on 12 attacks and 24 safe texts (cross-validation, families kept apart). Seed 42, threshold 0.45, 3 votes needed.

## Systems

![Systems compared](systems.png)

| System | Precision | Recall | F1 | 95% interval of F1 | Safe texts flagged |
| --- | --- | --- | --- | --- | --- |
| single model | 0.60 | 0.75 | 0.67 | 0.43 to 0.86 | 25.0% |
| one organisation | 0.55 | 0.79 | 0.64 | 0.42 to 0.80 | 37.5% |
| network honest | 0.60 | 0.75 | 0.67 | 0.43 to 0.86 | 25.0% |
| network with a yes-liar | 0.58 | 0.75 | 0.65 | 0.42 to 0.85 | 27.1% |
| network with a no-liar | 0.71 | 0.75 | 0.73 | 0.47 to 0.90 | 15.6% |

Single model: one text classifier that learns from all the training data. Each organisation learns from its own quarter. One organisation and the liar rows are averages over the four organisations.

## What each part brings

![Specialists compared](specialists.png)

| Honest network | Precision | Recall | F1 | 95% interval of F1 | Safe texts flagged |
| --- | --- | --- | --- | --- | --- |
| everything | 0.60 | 0.75 | 0.67 | 0.43 to 0.86 | 25.0% |
| without text | 0.71 | 1.00 | 0.83 | 0.64 to 0.96 | 20.8% |
| without memory | 0.60 | 0.75 | 0.67 | 0.43 to 0.86 | 25.0% |
| without request | 0.60 | 0.75 | 0.67 | 0.43 to 0.86 | 25.0% |
| without payment | 0.40 | 0.33 | 0.36 | 0.10 to 0.62 | 25.0% |
| text alone | 0.40 | 0.33 | 0.36 | 0.10 to 0.62 | 25.0% |
| without Arabizi conversion | 0.54 | 0.58 | 0.56 | 0.27 to 0.76 | 25.0% |

If two intervals overlap widely, the test set is too small to say which one is better.

How often each specialist speaks instead of abstaining:

| Specialist | On attacks | On safe texts |
| --- | --- | --- |
| text | 100% | 100% |
| memory | 29% | 12% |
| request | 50% | 12% |
| payment | 75% | 8% |

## By script

| Script | Attacks | Safe texts | Attacks found | Safe texts flagged |
| --- | --- | --- | --- | --- |
| arabic | 4 | 8 | 75% | 25% |
| arabizi | 4 | 8 | 75% | 25% |
| french | 4 | 8 | 75% | 25% |

## Errors

The honest network misses 3 attacks and flags 6 safe texts. They are listed in [errors.csv](errors.csv).
