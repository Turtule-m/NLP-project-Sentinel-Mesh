"""A node: one organisation, its specialists, its signed votes and its copy of the log.

A node talks to the others through `peers`: {org: object with vote(), commit() and records()}.
In one process the peers are Node objects. With four processes they are RemotePeer objects
(server.py). The logic below is the same in both.
"""
import threading
from concurrent.futures import ThreadPoolExecutor

from core.case import ORGS, share
from core.log import START, Log, Refused, audit, check_report, check_vote, check_votes, make_record
from core.signing import digest, new_keys, sign
from core.text import clean, normalise

MODES = ("honest", "yes_to_all", "no_to_all")


class Unreachable(Exception):
    """The other node is stopped or does not answer."""


class Node:
    def __init__(self, org, case, rows, private_key, public_keys, folder=None):
        self.org, self.case = org, case
        self.private_key, self.public_keys = private_key, public_keys
        self.mode = "honest"
        self.peers = {}
        self.lock = threading.RLock()       # protects the votes and the log
        self.submitting = threading.Lock()  # one report at a time from this organisation

        train = [{**row, "text": normalise(clean(row["text"], case.tags))} for row in rows]
        self.agents = case.build_agents(train)

        # Votes are kept on disk too: after a restart the node must not vote differently.
        self.log = Log(folder)
        self.voted = {(v["report"]["org"], v["report"]["seq"]): v for v in self.log.read("votes") if v}
        for chain in public_keys:
            for record in self.log.read(chain):
                try:
                    if check_votes(record["report"], record["votes"], case, public_keys):
                        self.learn(record["report"]["text"])
                except (Refused, KeyError, TypeError):
                    pass  # a damaged record teaches nothing; the audit will report it

    # ------------------------------------------------ inside the node

    def judge(self, text):
        """Ask every specialist, then average those that do not abstain."""
        text = clean(text, self.case.tags)
        plain = normalise(text)
        opinions = []
        for agent in self.agents:
            opinion = agent.analyse(text if agent.raw_text else plain)
            opinions.append({"agent": agent.name, **opinion})
        scores = [o["score"] for o in opinions if o["score"] is not None]
        alone = [o["score"] for o, agent in zip(opinions, self.agents)
                 if agent.decisive and o["score"] is not None]
        score = max(alone) if alone else sum(scores) / len(scores) if scores else 0.0
        verdict = "attack" if score >= self.case.threshold else "safe"
        return {"org": self.org, "verdict": verdict, "score": round(score, 3), "text": text, "opinions": opinions}

    def verdict(self, text):
        """The verdict this node votes for. In a liar mode it ignores its specialists."""
        if self.mode != "honest":
            return "attack" if self.mode == "yes_to_all" else "safe"
        return self.judge(text)["verdict"]

    def learn(self, text):
        for agent in self.agents:
            agent.learn(text if agent.raw_text else normalise(text))

    # ------------------------------------------------ what a node answers to the others

    def vote(self, report):
        """Answer a report with a signed vote, once per (organisation, sequence number)."""
        org, seq = report["org"], report["seq"]
        with self.lock:
            check_report(report, self.case, self.public_keys)
            if (org, seq) in self.voted:
                old = self.voted[org, seq]
                if digest(old["report"]) != digest(report):
                    raise Refused(f"{self.org} already voted on another report for ({org}, {seq})")
                return old["vote"]  # same question, same answer
            if seq > len(self.log.read(org)):
                self.catch_up(org)
            if seq != len(self.log.read(org)):
                raise Refused(f"({org}, {seq}) is not the next number in the log of {self.org}")
            vote = sign({"voter": self.org, "org": org, "seq": seq, "report_hash": digest(report),
                         "verdict": self.verdict(report["text"])}, self.private_key)
            self.voted[org, seq] = {"report": report, "vote": vote}
            self.log.append("votes", self.voted[org, seq])
            return vote

    def commit(self, report, votes):
        """Check a report and its votes, then add them to this node's copy of the log."""
        org, seq = report["org"], report["seq"]
        with self.lock:
            confirmed = check_votes(report, votes, self.case, self.public_keys)
            if seq > len(self.log.read(org)):
                self.catch_up(org)
            chain = self.log.read(org)
            if seq < len(chain) and digest(chain[seq].get("report", {})) == digest(report):
                return chain[seq]  # already there
            if seq != len(chain):
                raise Refused(f"({org}, {seq}) is not the next number in the log of {self.org}")
            prev = chain[-1].get("hash") if chain else START
            record = make_record(prev, report, sorted(votes, key=lambda v: v["voter"]), confirmed)
            self.log.append(org, record)
            if confirmed:
                self.learn(report["text"])
            return record

    def records(self, org):
        return self.log.read(org)

    def catch_up(self, org):
        """Copy the records we missed. Each one is checked like a new commit."""
        for records in self.ask_peers(lambda peer: peer.records(org)).values():
            for record in records[len(self.log.read(org)):]:
                try:
                    if record["report"]["seq"] != len(self.log.read(org)):
                        break
                    self.commit(record["report"], record["votes"])
                except (Refused, KeyError, TypeError):
                    break  # do not trust the rest of this copy

    # ------------------------------------------------ what a node asks the others

    def audit(self):
        """Check and compare the copies of the log held by every node that answers."""
        def all_chains(node):
            return {org: node.records(org) for org in ORGS}
        copies = {self.org: all_chains(self), **self.ask_peers(all_chains)}
        problems = audit(copies, self.case, self.public_keys)
        return {"audited": list(copies), "problems": [f"copy held by {node}, log of {org}: {problem}"
                                                      for node, org, problem in problems]}

    def ask_peers(self, question):
        """Ask all peers at the same time. Returns the answers of those that gave one."""
        def ask(peer):
            try:
                return question(peer)
            except (Unreachable, Refused):
                return None
        with ThreadPoolExecutor(len(ORGS)) as pool:
            answers = dict(zip(self.peers, pool.map(ask, self.peers.values())))
        return {org: answer for org, answer in answers.items() if answer is not None}

    def submit(self, text):
        """Report a suspicious text: clean it, sign it, collect the votes, commit."""
        with self.submitting:
            self.catch_up(self.org)
            text = clean(text, self.case.tags)
            seq = len(self.log.read(self.org))
            waiting = self.voted.get((self.org, seq))
            if waiting:  # an earlier report did not get enough votes: finish it first
                record = self.collect(waiting["report"])
                if waiting["report"]["text"] == text:
                    return record
                seq += 1
            report = {"case": self.case.name, "org": self.org, "seq": seq, "text": text}
            return self.collect(sign(report, self.private_key))

    def collect(self, report):
        votes = [self.vote(report)]
        for org, vote in self.ask_peers(lambda peer: peer.vote(report)).items():
            try:  # drop a bad vote here, otherwise the others would refuse the whole commit
                check_vote(vote, report, self.public_keys)
                if vote["voter"] == org:
                    votes.append(vote)
            except (Refused, KeyError, TypeError):
                pass
        record = self.commit(report, votes)
        self.ask_peers(lambda peer: peer.commit(report, votes))
        return record


def local_mesh(case, rows=None):
    """The four nodes in one process, with new keys and the log in memory."""
    rows = rows if rows is not None else case.rows()
    private, public = new_keys(ORGS)
    nodes = {org: Node(org, case, share(rows, org), private[org], public) for org in ORGS}
    for node in nodes.values():
        node.peers = {org: other for org, other in nodes.items() if other is not node}
    return nodes
