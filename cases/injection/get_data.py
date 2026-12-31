"""Download deepset/prompt-injections from Hugging Face: python -m cases.injection.get_data

Official train split -> data.csv, official test split -> test.csv.
Rows we wrote ourselves (any id that does not start with "deepset-") are kept.
"""
import csv
from pathlib import Path

import requests

URL = "https://datasets-server.huggingface.co/rows"
COLUMNS = ["id", "text", "label", "script", "family"]


def download(split):
    rows, total = [], 1
    while len(rows) < total:
        answer = requests.get(URL, timeout=30, params={
            "dataset": "deepset/prompt-injections", "config": "default", "split": split,
            "offset": len(rows), "length": 100})
        answer.raise_for_status()
        page = answer.json()
        total = page["num_rows_total"]
        rows += [item["row"] for item in page["rows"]]
    return [{"id": f"deepset-{split}-{i:03}", "text": row["text"], "script": "latin", "family": "deepset",
             "label": "attack" if row["label"] == 1 else "safe"} for i, row in enumerate(rows)]


def save(file, new):
    path = Path(__file__).parent / file
    ours = []
    if path.exists():
        with open(path, encoding="utf-8-sig", newline="") as f:
            ours = [row for row in csv.DictReader(f) if not row["id"].startswith("deepset-")]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(new + ours)
    print(f"{file}: {len(new)} rows from the dataset, {len(ours)} of ours")


if __name__ == "__main__":
    save("data.csv", download("train"))
    save("test.csv", download("test"))
