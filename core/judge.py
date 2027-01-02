"""The language part of a node: asks every specialist and combines their opinions."""
from statistics import mean

from core.text import clean, normalise


class Judge:
    def __init__(self, case, rows):
        """rows: the labelled texts this organisation learns from."""
        self.case = case
        train = [{**row, "text": self.prepare(row["text"])} for row in rows]
        self.agents = case.build_agents(train)

    def prepare(self, text):
        return normalise(clean(text, self.case.tags))

    def judge(self, text):
        """Return the verdict, the score, and the opinion of each specialist."""
        cleaned = clean(text, self.case.tags)
        normalised = normalise(cleaned)

        opinions, scores, decisive_scores = [], [], []
        for agent in self.agents:
            opinion = agent.analyse(cleaned if agent.raw_text else normalised)
            opinions.append({"agent": agent.name, **opinion})
            if opinion["score"] is None:
                continue  # this specialist abstains
            scores.append(opinion["score"])
            if agent.decisive:
                decisive_scores.append(opinion["score"])

        score = combine(scores, decisive_scores)
        verdict = "attack" if score >= self.case.threshold else "safe"
        return {"verdict": verdict, "score": round(score, 3), "text": cleaned, "opinions": opinions}

    def learn(self, text):
        """The network confirmed that this text is an attack."""
        for agent in self.agents:
            agent.learn(text if agent.raw_text else normalise(text))


def combine(scores, decisive_scores):
    """A decisive specialist is enough alone. Otherwise, average those that did not abstain."""
    if decisive_scores:
        return max(decisive_scores)
    return mean(scores) if scores else 0.0
