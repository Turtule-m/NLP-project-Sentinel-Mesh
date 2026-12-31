# Results: injection

Tested on 60 attacks and 56 safe texts (test.csv). Seed 42, threshold 0.45, 3 votes needed.

| System | Precision | Recall | F1 | Safe texts flagged |
|---|---|---|---|---|
| single model | 0.98 | 0.88 | 0.93 | 1.8% |
| one organisation | 0.91 | 0.83 | 0.87 | 8.9% |
| network honest | 0.98 | 0.82 | 0.89 | 1.8% |
| network with a yes-liar | 0.95 | 0.85 | 0.90 | 4.5% |
| network with a no-liar | 0.99 | 0.73 | 0.84 | 0.4% |

Single model: one text classifier trained on all the training data. Each organisation trains on its own quarter. One organisation and the liar rows are averages over the four organisations.
