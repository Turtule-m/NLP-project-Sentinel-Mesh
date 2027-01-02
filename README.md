# Sentinel Mesh

**Organisations that protect each other from harmful messages, without trusting each other blindly.**

A scam reaches the clients of the post today and those of the bank tomorrow. With Sentinel Mesh, the post reports
it once. Four organisations judge the message, each with its own specialists, and vote. Three votes confirm the
attack, and from then on every organisation recognises it, even reworded.

![The web page: the payment organisation lies, and the attack is confirmed anyway](docs/page.png)

*Payment lies and votes "safe". The three honest votes are enough to confirm the attack.*

Final project for the NLP (TALN) course. Two use cases run on the same core:

| Case | Detects | Languages | Data |
|---|---|---|---|
| `scam` | Scam messages | Darija in Arabic script, Arabizi, French | Placeholder rows, real data in preparation |
| `injection` | Prompt injection against AI assistants | Mostly English and German | [deepset/prompt-injections](https://huggingface.co/datasets/deepset/prompt-injections) |

## Try it

Python 3.11 or newer. It runs on a laptop, without GPU, and without internet once installed.

```
pip install -r requirements.txt
python mesh.py start scam --demo
```

Then open http://127.0.0.1:8001/. For the other case, replace `scam` with `injection`.
`python demo.py scam` plays a guided tour of 13 steps in the terminal.

## How it works

```mermaid
flowchart LR
    M([Message]) --> C[Clean<br/>hide private details]
    C --> N[Normalise<br/>letters, Arabizi]
    subgraph Node [Inside each organisation]
        N --> T[Text model] & R[Rules] & Me[Memory] & P[Specialist<br/>of the case]
        T & R & Me & P --> A[Average]
    end
    A --> V{{Signed vote}}
    V --> Q[3 votes out of 4]
    Q --> L[(Log copied<br/>on every node)]
    L -. confirmed attack .-> Me
```

- **Language.** Amounts, phone numbers, links and names become tags before a message leaves its organisation.
  Spelling variants and Arabizi are brought to one form, so `ab3atli` and `ابعثلي` are the same word.
- **Specialists.** Each one gives a score and a reason, or abstains. The other organisations see the
  cleaned text and the verdict, not the original message.
- **Votes.** With 4 = 3f + 1 organisations, one can lie or be down. Votes are signed with Ed25519.
- **Log.** One hash chain per organisation, copied everywhere. An audit finds any edited, flipped or deleted record.

## Results

Prompt injection, official test set (60 attacks, 56 safe texts):

![F1 and false alarms of the five systems](results/injection/systems.png)

- **The network raises fewer false alarms than one organisation alone:** 1.8% of safe texts flagged, against 8.9%.
- **One liar does not break it:** F1 goes from 0.89 to 0.84 on average when one organisation always votes "safe",
  and to 0.82 with the worst choice of liar.
- **One model trained on all the data scores higher** (0.93), but every organisation would have to give away its
  messages. With 116 test texts the intervals overlap, so this difference is not certain.
- **The text model does the work on this test set.** The other specialists change nothing here. They matter for
  attacks hidden in base64, where the text model alone finds 32% and the whole network 77%.

Everything is in [results/injection](results/injection/README.md): what each part brings, disguised attacks, errors.
The [scam results](results/scam/README.md) come from placeholder rows and mean nothing yet.
`python evaluate.py` rebuilds all of it with a fixed seed.

## Find your way

| Folder | Content |
|---|---|
| [`core/`](core) | The engine. It does not know which cases exist |
| [`cases/`](cases) | One folder per use case: settings, data, and a specialist if needed |
| [`evaluation/`](evaluation) | Experiments, metrics, charts |
| [`tests/`](tests) | Run with `python -m pytest`, also on every push, on Windows and Linux |
| [`docs/guide.md`](docs/guide.md) | Commands, files, endpoints, how to add data or a use case |
| [`docs/demo.md`](docs/demo.md) | Running order of the live demo and likely questions |

## Limits

- Names are found from titles and a list of first names, so unusual ones stay visible.
- A friend asking for money can look like a scam.
- Two liars out of four are too many.
- Everything runs on one computer, without HTTPS between the nodes.

Dataset credit: deepset, whose page mentions both Apache-2.0 and CC BY 4.0. Labels were renamed to `attack` and `safe`.
