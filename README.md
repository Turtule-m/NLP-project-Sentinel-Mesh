# Sentinel Mesh

Four organisations (post, bank, telecom, payment) vote on a suspicious text. Each one runs its own
specialists, signs its vote, and keeps a copy of a log that shows any later change.
One core, one folder per use case: **scam** (Darija scam messages in Arabic script, Arabizi and French)
and **injection** (prompt injection against AI assistants).

> The scam data is made of invented rows (`PLACEHOLDER-..`). Its results mean nothing until the real data is in.

## Install

Python 3.11 or newer, no GPU.

```
python -m venv .venv
.venv\Scripts\activate          (Windows)      source .venv/bin/activate   (Linux, macOS)
pip install -r requirements.txt
python -m pytest
```

## Demo

**Guided demo.** It runs every step below with the real commands and waits for Enter between them:

```
python demo.py scam            (or injection)
python demo.py scam --auto     rehearsal: no pause, checks that every step gives the expected result
```

**Web page.** While nodes run with `--demo`, open http://127.0.0.1:8001/ : votes, reasons, liars, log and audit.

Running order, checklist and likely questions: [docs/demo.md](docs/demo.md).

**By hand.** Terminal 1 (use `injection` instead of `scam` for the other case, nothing else changes):

```
python mesh.py start scam --demo
```

Terminal 2:

| Show | Command |
|---|---|
| One node explains its verdict | `python mesh.py check post "Votre colis est bloqué. Payez 950 DA sur https://colis.top/z"` |
| Four votes, attack confirmed | `python mesh.py send post "Votre colis est bloqué. Payez 950 DA sur https://colis.top/z"` |
| A liar cannot block it | `python mesh.py mode payment no_to_all`, then `send` again |
| A liar cannot invent an attack | `python mesh.py mode payment yes_to_all`, then `python mesh.py send post "On se voit demain au stade ?"` |
| Back to normal | `python mesh.py mode payment honest` |
| One stopped node | `python mesh.py stop telecom`, then `send` again |
| It comes back and catches up | in terminal 3: `python mesh.py start scam telecom --demo` |
| A falsified vote is refused | `python mesh.py forge bank` |
| All copies are identical | `python mesh.py audit` |
| Tampering is detected | edit or delete a line in `state/scam/bank/post.jsonl`, then `python mesh.py audit` |
| Repair that copy | stop `bank`, delete `state/scam/bank/post.jsonl`, start `bank`: it copies the log from the others |
| Start again from an empty log | `python mesh.py stop`, then `python mesh.py reset scam` |

Without any server: `python mesh.py try scam "your text"`.

## Results

`python evaluate.py` rebuilds every table in `results/` (fixed seed). `python evaluate.py scam` does one case.

## How it works

```
text -> clean -> normalise -> specialists -> signed vote -> log -> memory
```

| File | What it does |
|---|---|
| `core/text.py` | `clean` hides private details (`<AMOUNT>`, `<LINK>`, ...) before a text leaves its node. `normalise` unifies letters and converts Arabizi |
| `core/agents.py` | The specialists every case can use: TextModel, Memory, Rules |
| `core/case.py` | Reads a use-case folder. Gives each organisation a different quarter of the data |
| `core/signing.py` | Ed25519 signatures and SHA-256 hashes |
| `core/log.py` | Hash chains, vote checking, audit |
| `core/node.py` | One organisation: judge, vote, commit, catch up, submit |
| `core/server.py` | The same node behind FastAPI |
| `core/page.html` | The web page, only with `--demo` |
| `mesh.py`, `demo.py`, `evaluate.py` | Command line, guided demo, results tables |

**Inside a node.** The score is the average of the specialists that do not abstain. A `decisive` specialist
(Memory) is enough alone.

**Between nodes.** With n = 3f + 1 = 4 nodes, f = 1 can lie or stop. Three signed votes put a report in the
log, three votes for "attack" confirm it. A node votes once per (organisation, number), so an organisation
cannot get two different texts accepted under the same number.

**Why the audit compares copies.** Hashes and signatures reveal an edited record. But a chain cut at its end is
still a valid chain: only the other copies show that something is missing.

## Endpoints

`POST /check`, `POST /report`, `POST /commit`, `GET /log/{org}`, `POST /demo/mode` (only with `--demo`), plus two
that are not in the brief: `POST /submit` (the node signs a report, collects the votes and commits: it needs the
private key, so it has to be inside the node) and `GET /status`.
With `--demo` there is also the web page (`/`) and `GET /demo/audit`, which its audit button uses.

## Add data

`data.csv` has the columns `id, text, label, script, family`.
- `label`: `attack` or `safe`.
- `script`: `arabic`, `arabizi`, `french`, `latin`...
- `family`: the kind of message (`parcel`, `prize`...). Put variants and translations of one message in the
  same family: the evaluation keeps a family entirely in training or entirely in test. Use at least 4 attack families.
- Delete the `PLACEHOLDER` rows when the real ones arrive. The warning in the results then disappears.
- Optional `test.csv`, same columns: used as the test set instead of cross-validation.

Darija prompts for the injection case: add them to its `data.csv` or `test.csv` with your own ids (`darija-01`).
`python -m cases.injection.get_data` downloads the public rows again and keeps yours.

Missing Arabizi words go in `core/arabizi.csv`, missing first names in `core/names.txt`.

## Add a use case

1. Create `cases/<name>/case.yaml` and `data.csv` (copy `cases/scam`).
2. If you need a new specialist, add `plugin.py` with a class that extends `Specialist`, and list it in `case.yaml`.
   For the guided demo, add the three `demo:` texts (attack, variant, safe).
3. `python -m pytest`, then `python mesh.py start <name>`. Do not change `core/`.

## Known limits

- Names are found from titles (Mme, السيد) and a short list. Others stay visible in the log.
- Arabizi conversion only touches words that are clearly Arabizi. Short ones like `men` or `fi` stay as they are.
- Everything runs on one computer: keys are in `state/keys`, and there is no HTTPS between nodes.
- A lying organisation could send different sets of votes to different nodes for its own report. The audit shows
  it (copies differ), but nothing prevents it.

## Data credit

`cases/injection`: [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) by deepset
(its page mentions both Apache-2.0 and CC BY 4.0), labels renamed to `attack` and `safe`.
