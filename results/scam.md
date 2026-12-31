# Results: scam

**36 rows are invented placeholders. These numbers only show that the command works. Do not use them in the report.**

Tested on 12 attacks and 24 safe texts (cross-validation, families kept apart). Seed 42, threshold 0.45, 3 votes needed.

| System | Precision | Recall | F1 | Safe texts flagged |
|---|---|---|---|---|
| single model | 0.60 | 0.75 | 0.67 | 25.0% |
| one organisation | 0.55 | 0.79 | 0.64 | 37.5% |
| network honest | 0.60 | 0.75 | 0.67 | 25.0% |
| network with a yes-liar | 0.58 | 0.75 | 0.65 | 27.1% |
| network with a no-liar | 0.71 | 0.75 | 0.73 | 15.6% |

Single model: one text classifier trained on all the training data. Each organisation trains on its own quarter. One organisation and the liar rows are averages over the four organisations.
