"""Detects any change made to the log after the votes."""
from core.errors import Refused
from core.log import START, check_votes
from core.signing import digest


def audit(copies, case, public_keys):
    """Check every copy of every chain.

    copies  {node: {org: records}}
    Returns the problems found, as a list of (node, org, problem).
    """
    problems = []
    for org in public_keys:
        valid = {}  # node -> hashes of its copy, for the copies without any problem
        for node, chains in copies.items():
            found = check_chain(org, chains[org], case, public_keys)
            problems += [(node, org, problem) for problem in found]
            if not found:
                valid[node] = [record["hash"] for record in chains[org]]
        problems += [(node, org, problem) for node, problem in compare(valid)]
    return problems


def check_chain(org, records, case, public_keys):
    """Problems visible in one copy of one chain, without looking at the other copies."""
    problems = []
    previous_hash = START
    for i, record in enumerate(records):
        try:
            found = check_record(i, org, record, previous_hash, case, public_keys)
        except (KeyError, TypeError, AttributeError):
            found = ["unreadable"]
        problems += [f"record {i}: {problem}" for problem in found]
        previous_hash = record.get("hash")
    return problems


def check_record(i, org, record, previous_hash, case, public_keys):
    report = record["report"]
    content = {key: value for key, value in record.items() if key != "hash"}
    problems = []
    if digest(content) != record["hash"]:
        problems.append("content was edited")
    if record["prev"] != previous_hash:
        problems.append("link to the previous record is broken")
    if (report["org"], report["seq"]) != (org, i):
        problems.append("wrong place in the chain, a record was removed or moved")
    try:
        if check_votes(report, record["votes"], case, public_keys) != record["confirmed"]:
            problems.append("result was flipped, it does not match the votes")
    except Refused as error:  # a signature or a vote is wrong
        problems.append(str(error))
    return problems


def compare(valid):
    """A chain cut at its end is still a valid chain: only the other copies show the hole."""
    problems = []
    longest = max(valid.values(), key=len, default=[])
    for node, hashes in valid.items():
        missing = len(longest) - len(hashes)
        if missing:
            problems.append((node, f"{missing} record(s) missing at the end, compared with other nodes"))
        if hashes != longest[:len(hashes)]:
            problems.append((node, "copy differs from another node's valid copy"))
    return problems
