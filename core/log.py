"""The tamper-evident log: one hash chain per organisation, copied on every node.

report = {case, org, seq, text, signature}                    signed by the organisation that reports
vote   = {voter, org, seq, report_hash, verdict, signature}   signed by the voter
record = {prev, report, votes, confirmed, hash}               hash covers everything before it
"""
import json

from core.signing import digest, is_signed_by

START = "0" * 64  # "prev" of the first record


class Refused(Exception):
    """A message breaks a rule. The text says which one."""


class Log:
    """Chains stored as one JSON line per record, or in memory when folder is None."""

    def __init__(self, folder=None):
        self.folder = folder
        self.memory = {}
        if folder:
            folder.mkdir(parents=True, exist_ok=True)

    def read(self, name):
        # Always read the file again: if someone edits it, the audit must see the edit.
        if not self.folder:
            return self.memory.get(name, [])
        path = self.folder / f"{name}.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
        return [parse(line) for line in lines]

    def append(self, name, item):
        if self.folder:
            with open(self.folder / f"{name}.jsonl", "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(item) + "\n")
        else:
            self.memory.setdefault(name, []).append(item)


def parse(line):
    try:
        item = json.loads(line)
        return item if isinstance(item, dict) else {}
    except ValueError:
        return {}  # the audit reports it as unreadable


def make_record(prev, report, votes, confirmed):
    record = {"prev": prev, "report": report, "votes": votes, "confirmed": confirmed}
    return {**record, "hash": digest(record)}


def check_report(report, case, public_keys):
    if report["case"] != case.name:
        raise Refused(f"report is for case '{report['case']}'")
    if report["org"] not in public_keys or not is_signed_by(report, public_keys[report["org"]]):
        raise Refused("bad signature on the report")


def check_vote(vote, report, public_keys):
    voter = vote["voter"]
    if voter not in public_keys or not is_signed_by(vote, public_keys[voter]):
        raise Refused(f"bad signature on the vote of {voter}")
    if (vote["report_hash"], vote["org"], vote["seq"]) != (digest(report), report["org"], report["seq"]):
        raise Refused(f"the vote of {voter} is for another report")


def check_votes(report, votes, case, public_keys):
    """Check every signature and count the votes. Returns True if the attack is confirmed."""
    check_report(report, case, public_keys)
    for vote in votes:
        check_vote(vote, report, public_keys)
    voters = {vote["voter"] for vote in votes}
    if len(voters) < len(votes):
        raise Refused("the same organisation appears twice in the votes")
    if len(voters) < case.votes_needed:
        raise Refused(f"only {len(voters)} votes, {case.votes_needed} needed")
    return sum(vote["verdict"] == "attack" for vote in votes) >= case.votes_needed


# ---------------------------------------------------------------- audit

def audit_chain(org, records, case, public_keys):
    """Problems found in one copy of one chain, without looking at the other copies."""
    problems = []
    prev = START
    for i, record in enumerate(records):
        try:
            if digest({k: v for k, v in record.items() if k != "hash"}) != record["hash"]:
                problems.append(f"record {i}: content was edited")
            if record["prev"] != prev:
                problems.append(f"record {i}: link to the previous record is broken")
            if (record["report"]["org"], record["report"]["seq"]) != (org, i):
                problems.append(f"record {i}: wrong place in the chain, a record was removed or moved")
            if check_votes(record["report"], record["votes"], case, public_keys) != record["confirmed"]:
                problems.append(f"record {i}: result was flipped, it does not match the votes")
            prev = record["hash"]
        except Refused as error:
            problems.append(f"record {i}: {error}")
            prev = record["hash"]
        except (KeyError, TypeError, AttributeError):
            problems.append(f"record {i}: unreadable")
            prev = record.get("hash")
    return problems


def audit(copies, case, public_keys):
    """copies = {node: {org: records}}. Returns [(node, org, problem)].

    A chain cut at its end is still a valid chain, so copies are also compared.
    """
    problems = []
    for org in public_keys:
        good = {}
        for node, chains in copies.items():
            found = audit_chain(org, chains[org], case, public_keys)
            problems += [(node, org, problem) for problem in found]
            if not found:
                good[node] = [record["hash"] for record in chains[org]]
        longest = max(good.values(), key=len, default=[])
        for node, hashes in good.items():
            if len(hashes) < len(longest):
                missing = len(longest) - len(hashes)
                problems.append((node, org, f"{missing} record(s) missing at the end, compared with other nodes"))
            if hashes != longest[:len(hashes)]:
                problems.append((node, org, "copy differs from another node's valid copy"))
    return problems
