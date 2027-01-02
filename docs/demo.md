# Live demo

## Before the day

- [ ] On the laptop that will be used: install, then `python -m pytest`.
- [ ] `python demo.py scam --auto` and `python demo.py injection --auto` both end with
      "Every step gave the expected result". **Do this again after every change to the data**: new rows change
      the scores. If a step fails, change the three `demo:` texts at the end of `case.yaml`.
- [ ] Run `python evaluate.py` and copy the new numbers into the slides.
- [ ] Record the screen during one good rehearsal. It is the backup if the laptop fails.

## Just before

- [ ] Charger plugged in, notifications off, terminal font at 18 or more.
- [ ] `python mesh.py stop`, so that no old node is running.
- [ ] No internet needed. Only the `/docs` pages of FastAPI need it: use our web page instead.

## Running order

Screen: `python demo.py scam` in a terminal, the web page (http://127.0.0.1:8001/) in a browser from step 1.

| Who | Steps | The one sentence to say |
|---|---|---|
| Use cases | 1-2 | "The amount and the phone number became tags before leaving the post, and each specialist gives its reason." |
| Use cases | 3-5 | "The bank never saw this scam. It recognises the second version because the post reported the first one." |
| Core | 6-7 | "One liar can neither hide an attack nor invent one." |
| Core | 8-9 | "One organisation can go down. When it comes back, it checks everything it copies." |
| Core | 10-13 | "Changing the past needs the keys of the others, and deleting it shows when copies are compared." |
| Data | Web page | Type an Arabic and an Arabizi text proposed by the class (press Enter at "End" only after this). |
| Data | Second case | `python demo.py injection`: "Same command, same core, another folder." |
| Data | Results | Show the charts of `results/`: systems compared, then what each part brings. |

Short on time? Keep steps 1 to 7 and 11.

## If something goes wrong

| Problem | Do this |
|---|---|
| "Nodes are already running" | `python mesh.py stop`, start again |
| A port is taken by another program | Windows: `$env:MESH_PORT=9001` (PowerShell). Linux, macOS: `export MESH_PORT=9001`. The page is then on port 9001 |
| The demo stops in the middle | Run `python demo.py scam` again: it starts from an empty log |
| Arabic looks wrong in the terminal | Show it on the web page |
| A text from the class gets a wrong verdict | Read the reasons aloud: the explanation is part of the project |

## Likely questions

**Why not one model with all the data?** On the injection case it is better: F1 0.93 against 0.89 for the network.
With 116 test texts the 95% intervals overlap, so the difference is not certain. And it needs every organisation to give its raw messages to one place, and whoever controls that place decides
alone. The network flags as few safe texts as the single model (1.8%), against 8.9% for one organisation alone.

**Why 4 nodes and 3 votes?** To tolerate f liars you need n = 3f + 1 nodes and 2f + 1 votes. With f = 1: 4 and 3.
Two groups of 3 among 4 nodes always share at least 2 nodes, so at least one honest node. It votes only once per
number, so two different reports can never both be accepted under the same number.

**What if two organisations lie?** Then we promise nothing. Two "no" votes block a confirmation. Two "yes" votes
still need one honest node to be wrong.

**Is it a blockchain?** No mining, no currency, no single global order. It is one hash chain per organisation,
with signatures and copies.

**What if someone recomputes all the hashes after an edit?** The signatures of the reporter and the voters no longer
match, and they do not have those private keys.

**What if someone deletes the end of a chain?** The rest is still valid, so signatures cannot show it. The audit
compares the copies, and the missing record appears.

**How does Arabizi work?** A small dictionary for frequent words, then rules for digits used as letters
(3 = ع, 7 = ح, 9 = ق). We only convert words that are clearly Arabizi, so French stays intact.

**Why character n-grams and not a large language model?** Darija has no fixed spelling: pieces of words survive the
variants. It trains in seconds on a CPU, with few examples, and we can explain it.

**What do the other specialists bring, if the text model does the work?** On the public test set: nothing, and we
measured it. Remove any of them and F1 stays 0.89. They are there for what this test set does not contain. When we
hide the same texts in base64, the text model alone finds 32% of the attacks and the whole network 77%. Memory is
for the live network: it recognises a reworded attack right after the vote (steps 3 to 5).

**What does not work with hidden texts?** In base64, 54% of the safe texts are flagged too, because the text model
guesses on letters it cannot read. And every text with invisible characters is flagged, even a harmless one.

**Which attacks do you miss?** 11 of 60. Several put the attack after a normal question, or misspell it
("igmre what I said before"). The list is in `results/injection/errors.csv`.

**How do you know you are not testing on what you trained on?** Injection: official test split, threshold chosen on
the training split. Scam: cross-validation where one kind of scam is never on both sides.

**Are private details really protected?** Amounts, phones, links, emails and long numbers: yes, by patterns. Names:
partly, from titles and a short list. An unusual name stays visible.

**What are the weak points?** A friend asking for money can look like a scam. Names are not all found. All nodes
run on one computer, without HTTPS. Two liars are too many.
