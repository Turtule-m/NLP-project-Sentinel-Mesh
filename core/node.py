"""A node: one organisation, its judge, its signed votes and its copy of the log.

A report goes through three steps:
    1. submit   the reporting node cleans and signs the text
    2. vote     every node judges it and answers with a signed vote
    3. commit   every node checks the votes and adds the record to its log

A node talks to the others through `peers`: {org: object with vote(), commit() and records()}.
In one process the peers are Node objects. With four processes they are RemotePeer objects
(client.py). The logic below is the same in both.
"""
import threading
from concurrent.futures import ThreadPoolExecutor

from core.audit import audit
from core.case import share
from core.config import ORGS
from core.errors import Refused, Unreachable
from core.judge import Judge
from core.log import START, Log, check_report, check_vote, check_votes, make_record
from core.signing import digest, new_keys, sign
from core.text import clean

LIES = {"yes_to_all": "attack", "no_to_all": "safe"}
MODES = ("honest", *LIES)

BROKEN = (Refused, KeyError, TypeError)  # what checking a bad message can raise


class Node:
    def __init__(self, org, case, rows, private_key, public_keys, folder=None):
        self.org, self.case = org, case
        self.private_key, self.public_keys = private_key, public_keys
        self.judge = Judge(case, rows)
        self.log = Log(folder)
        self.peers = {}
        self.mode = "honest"
        self.lock = threading.RLock()       # protects the votes and the log
        self.submitting = threading.Lock()  # one report at a time from this organisation
        self.voted = {}                     # (org, number) -> {"report": ..., "vote": ...}
        self.reload()

    def reload(self):
        """After a restart: remember the votes already given and the confirmed warnings."""
        for given in self.log.read("votes"):
            if given:
                self.voted[given["report"]["org"], given["report"]["seq"]] = given
        for org in ORGS:
            for record in self.log.read(org):
                try:
                    if check_votes(record["report"], record["votes"], self.case, self.public_keys):
                        self.judge.learn(record["report"]["text"])
                except BROKEN:
                    pass  # a damaged record teaches nothing; the audit will report it

    def check(self, text):
        """Judge a text here, without asking the network."""
        return {"org": self.org, **self.judge.judge(text)}

    # ------------------------------------------------ step 1: submit

    def submit(self, text):
        """Report a suspicious text to the network. Returns its record in the log."""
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
        """Ask everyone for a vote, then ask everyone to commit."""
        votes = [self.vote(report)]
        for org, vote in self.ask_peers(lambda peer: peer.vote(report)).items():
            if self.is_valid(vote, org, report):  # one bad vote would make the others refuse them all
                votes.append(vote)
        record = self.commit(report, votes)
        self.ask_peers(lambda peer: peer.commit(report, votes))
        return record

    def is_valid(self, vote, org, report):
        try:
            check_vote(vote, report, self.public_keys)
            return vote["voter"] == org
        except BROKEN:
            return False

    # ------------------------------------------------ step 2: vote

    def vote(self, report):
        """Answer a report with a signed vote, once per (organisation, number)."""
        org, seq = report["org"], report["seq"]
        with self.lock:
            check_report(report, self.case, self.public_keys)
            given = self.voted.get((org, seq))
            if given:
                if digest(given["report"]) != digest(report):
                    raise Refused(f"{self.org} already voted on another report for ({org}, {seq})")
                return given["vote"]  # same question, same answer
            self.require_next(org, seq)

            vote = sign({"voter": self.org, "org": org, "seq": seq, "report_hash": digest(report),
                         "verdict": self.verdict(report["text"])}, self.private_key)
            self.voted[org, seq] = {"report": report, "vote": vote}
            self.log.append("votes", self.voted[org, seq])  # on disk before anyone sees the vote
            return vote

    def verdict(self, text):
        """An honest node follows its judge. A liar always gives the same answer."""
        return LIES.get(self.mode) or self.judge.judge(text)["verdict"]

    # ------------------------------------------------ step 3: commit

    def commit(self, report, votes):
        """Check a report and its votes, then add them to this node's copy of the log."""
        org, seq = report["org"], report["seq"]
        with self.lock:
            confirmed = check_votes(report, votes, self.case, self.public_keys)
            chain = self.log.read(org)
            if seq < len(chain) and digest(chain[seq].get("report", {})) == digest(report):
                return chain[seq]  # already there
            self.require_next(org, seq)

            chain = self.log.read(org)
            previous_hash = chain[-1].get("hash") if chain else START
            votes = sorted(votes, key=lambda vote: vote["voter"])  # same order, so same hash everywhere
            record = make_record(previous_hash, report, votes, confirmed)
            self.log.append(org, record)
            if confirmed:
                self.judge.learn(report["text"])
            return record

    def require_next(self, org, seq):
        """Refuse a report that is not the next one of its chain, after copying what we missed."""
        if seq > len(self.log.read(org)):
            self.catch_up(org)
        if seq != len(self.log.read(org)):
            raise Refused(f"({org}, {seq}) is not the next number in the log of {self.org}")

    # ------------------------------------------------ the other nodes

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
                except BROKEN:
                    break  # do not trust the rest of this copy

    def audit(self):
        """Check and compare the copies of the log held by every node that answers."""
        def all_chains(node):
            return {org: node.records(org) for org in ORGS}

        copies = {self.org: all_chains(self), **self.ask_peers(all_chains)}
        problems = audit(copies, self.case, self.public_keys)
        return {"audited": list(copies),
                "problems": [{"node": node, "log": org, "problem": problem} for node, org, problem in problems]}


def local_mesh(case, rows=None):
    """The four nodes in one process, with new keys and the log in memory."""
    rows = case.rows() if rows is None else rows
    private, public = new_keys(ORGS)
    nodes = {org: Node(org, case, share(rows, org), private[org], public) for org in ORGS}
    for node in nodes.values():
        node.peers = {org: other for org, other in nodes.items() if other is not node}
    return nodes
