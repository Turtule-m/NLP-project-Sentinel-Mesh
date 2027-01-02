# Guide

## Commands

| Goal | Command |
|---|---|
| Start the four nodes (add `--demo` for the web page and the liars) | `python mesh.py start scam --demo` |
| Start one node again | `python mesh.py start scam telecom --demo` |
| Stop one node, or all | `python mesh.py stop telecom`, `python mesh.py stop` |
| One organisation judges a text | `python mesh.py check post "text"` |
| Report a text to the network | `python mesh.py send post "text"` |
| Make a node lie, then honest again | `python mesh.py mode payment no_to_all` (or `yes_to_all`), `python mesh.py mode payment honest` |
| Try to commit a falsified vote | `python mesh.py forge bank` |
| Check all copies of the log | `python mesh.py audit` |
| Everything in one process, nothing saved | `python mesh.py try scam "text"` |
| Delete the log of a case | `python mesh.py reset scam` |

To repair a damaged copy: stop the node, delete its file in `state/<case>/<node>/`, start it again. It copies the
log from the others and checks every signature.

## Files of the core

Read them in this order.

| File | What it does |
|---|---|
| `text.py` | `clean` hides private details, `normalise` unifies spelling and converts Arabizi |
| `agents.py` | The specialists every case can use: TextModel, Memory, Rules |
| `judge.py` | Asks every specialist and combines their opinions |
| `case.py` | Reads a use-case folder, gives each organisation its quarter of the data |
| `signing.py` | Ed25519 signatures and SHA-256 hashes |
| `log.py` | The hash chains, and the checks on votes |
| `audit.py` | Finds changes made to the log |
| `node.py` | One organisation: submit, vote, commit, catch up |
| `server.py`, `client.py` | The same node behind FastAPI, and the way to call it |
| `page.html` | The web page |
| `config.py`, `errors.py` | Shared settings, the two error types |

## Endpoints

| Endpoint | Use |
|---|---|
| `POST /check` | Judge one text locally: verdict and reasons |
| `POST /submit` | Report a text: the node signs it, collects the votes, commits. It needs the private key, so it is inside the node |
| `POST /report` | Receive a report, return a signed vote |
| `POST /commit` | Receive a report with its votes, add it to the log |
| `GET /log/{org}` | Copy a chain |
| `GET /status` | Case, mode, addresses |
| `/`, `POST /demo/mode`, `GET /demo/audit` | Only with `--demo`: web page, liars, audit button |

## Add data

`data.csv` has the columns `id, text, label, script, family`.

- `label`: `attack` or `safe`.
- `script`: `arabic`, `arabizi`, `french`, `latin`...
- `family`: the kind of message (`parcel`, `prize`...). Put variants and translations of one message in the same
  family: the evaluation keeps a family entirely in training or entirely in test. Use at least 4 attack families.
- Include difficult safe texts: a friend asking for money, a real delivery notice, a real bank message.
- Delete the `PLACEHOLDER` rows when the real ones arrive. The warnings then disappear from the results.
- Optional `test.csv`, same columns: used as the test set instead of cross-validation.

Then run `python -m pytest`, `python evaluate.py` and `python demo.py scam --auto`.

Darija prompts for the injection case go in its `data.csv` or `test.csv`, with ids such as `darija-01`.
`python -m cases.injection.get_data` downloads the public rows again and keeps yours.

Missing Arabizi words go in `core/arabizi.csv`, missing first names in `core/names.txt`.

## Add a use case

1. Create `cases/<name>/case.yaml` and `data.csv` (copy `cases/scam`).
2. If you need a new specialist, add `plugin.py` with a class that extends `Specialist`, and list it in `case.yaml`.
3. For the demo, add the three `demo:` texts (attack, variant, safe).
4. Run `python -m pytest`, then `python mesh.py start <name>`. Do not change `core/`.

## A limit of the log

A lying organisation could send different sets of votes to different nodes for its own report. The audit shows it,
because the copies differ, but nothing prevents it.
