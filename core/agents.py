"""The specialists every case can use. A case adds its own in cases/<name>/plugin.py."""
import re
import warnings

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from core.text import fold

# scikit-learn 1.10 renames C to alpha = 1/C, but older versions only know C.
warnings.filterwarnings("ignore", message="'C' was deprecated", category=FutureWarning)


class Specialist:
    """The shape of every specialist.

    spec   the agent's lines in case.yaml (a dict)
    train  the labelled texts this organisation knows: [{"text": ..., "label": "attack" or "safe"}]
    """
    raw_text = False  # True: analyse() gets the text before normalisation (hidden characters kept)

    def __init__(self, spec, train):
        self.name = spec["name"]
        self.decisive = spec.get("decisive", False)  # True: its score alone decides

    def analyse(self, text):
        """Return a score between 0 (safe) and 1 (attack). None means "I abstain"."""
        return {"score": None, "reason": "nothing to say"}

    def learn(self, text):
        """Called when the network confirms an attack. Most specialists ignore it."""


def ngrams():
    # Pieces of 2 to 4 letters: they survive typos and the many spellings of Darija.
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)


class TextModel(Specialist):
    """Character TF-IDF + logistic regression."""

    def __init__(self, spec, train):
        super().__init__(spec, train)
        labels = [row["label"] == "attack" for row in train]
        self.ready = len(set(labels)) == 2  # it needs examples of both classes
        if self.ready:
            self.vectors = ngrams()
            # C=10: trust the examples more than the default, a node only has a few of them.
            self.model = LogisticRegression(C=10, class_weight="balanced", max_iter=1000)
            self.model.fit(self.vectors.fit_transform(row["text"] for row in train), labels)

    def analyse(self, text):
        if not self.ready:
            return {"score": None, "reason": "not enough examples to learn from"}
        score = float(self.model.predict_proba(self.vectors.transform([text]))[0, 1])
        return {"score": score, "reason": f"wording is {score:.0%} attack-like"}


class Memory(Specialist):
    """Compares a text with known attacks: those of the training data, then the confirmed warnings."""

    def __init__(self, spec, train):
        super().__init__(spec, train)
        self.match_at = spec["match_at"]
        self.vectors = ngrams().fit([row["text"] for row in train])
        self.known = []
        for row in train:
            if row["label"] == "attack":
                self.learn(row["text"])

    def learn(self, text):
        self.known.append((text, self.vectors.transform([text])))

    def analyse(self, text):
        vector = self.vectors.transform([text])
        # Vectors have length 1, so the dot product is the cosine similarity.
        best, warning = max(((vector @ v.T).sum(), t) for t, v in self.known) if self.known else (0, "")
        if best < self.match_at:
            return {"score": None, "reason": "no similar warning"}
        return {"score": 1.0, "reason": f"{best:.0%} similar to a known warning: {warning[:60]}"}


class Rules(Specialist):
    """Patterns from the case file. One match scores 0.5, two or more score 1."""

    def __init__(self, spec, train):
        super().__init__(spec, train)
        # Patterns get the same letter folding as the texts, so أ or é in a pattern still match.
        self.patterns = {name: re.compile(fold(p), re.IGNORECASE) for name, p in spec["patterns"].items()}

    def analyse(self, text):
        found = [name for name, pattern in self.patterns.items() if pattern.search(text)]
        if not found:
            return {"score": None, "reason": "no pattern found"}
        return {"score": min(1.0, 0.5 * len(found)), "reason": "found: " + ", ".join(found)}
