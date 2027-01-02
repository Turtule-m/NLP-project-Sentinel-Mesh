"""The four nodes in one process: votes, log, liars, audit."""
import copy
import json

import pytest

from core.audit import audit
from core.case import Case, share
from core.config import ORGS
from core.errors import Refused, Unreachable
from core.log import make_record
from core.node import Node, local_mesh
from core.signing import new_keys, sign

SCAM = "Votre colis est bloqué. Payez 950 DA de frais sur ce lien : https://colis.top/z"
SAFE = "On se voit demain au stade ?"


class Stopped:
    """Stands for a node that is switched off."""
    def vote(self, *args): raise Unreachable
    commit = records = vote


@pytest.fixture
def mesh():
    return local_mesh(Case("scam"))


def stop(mesh, org):
    for node in mesh.values():
        if org in node.peers:
            node.peers[org] = Stopped()


def restart(mesh, org):
    for node in mesh.values():
        if org in node.peers:
            node.peers[org] = mesh[org]


def run_audit(mesh, nodes=ORGS):
    copies = {n: {org: mesh[n].records(org) for org in ORGS} for n in nodes}
    return audit(copies, mesh["post"].case, mesh["post"].public_keys)


# ---------------------------------------------------------------- normal use

def test_scam_is_confirmed_and_copied_everywhere(mesh):
    record = mesh["post"].submit(SCAM)
    assert record["confirmed"] and len(record["votes"]) == 4
    assert all(node.records("post") == [record] for node in mesh.values())
    assert run_audit(mesh) == []


def test_safe_text_is_logged_but_not_confirmed(mesh):
    record = mesh["bank"].submit(SAFE)
    assert not record["confirmed"]
    assert mesh["telecom"].records("bank") == [record]


def test_private_details_never_reach_the_log(mesh):
    mesh["post"].submit("Payez 5000 DA au 0550123456 https://x.top Mme Benali")
    stored = json.dumps(mesh["bank"].records("post"))
    assert not any(secret in stored for secret in ("5000", "0550123456", "x.top", "Benali"))


def test_a_confirmed_warning_teaches_every_node(mesh):
    text = "Votre colis est bloqué, payez 950 DA de frais sur le site"
    mesh["post"].submit(SCAM)
    for node in mesh.values():
        memory = next(o for o in node.check(text)["opinions"] if o["agent"] == "memory")
        assert memory["score"] == 1.0


# ---------------------------------------------------------------- one bad node out of four

def test_yes_liar_cannot_confirm_a_safe_text(mesh):
    mesh["payment"].mode = "yes_to_all"
    assert not mesh["post"].submit(SAFE)["confirmed"]


def test_no_liar_cannot_block_a_scam(mesh):
    mesh["payment"].mode = "no_to_all"
    assert mesh["post"].submit(SCAM)["confirmed"]


def test_one_stopped_node_then_it_catches_up(mesh):
    stop(mesh, "payment")
    records = [mesh["post"].submit(SCAM), mesh["post"].submit(SAFE)]
    assert records[0]["confirmed"] and mesh["payment"].records("post") == []
    restart(mesh, "payment")
    mesh["payment"].catch_up("post")
    assert mesh["payment"].records("post") == records


def test_two_stopped_nodes_block_the_log_and_the_report_waits(mesh):
    stop(mesh, "payment")
    stop(mesh, "telecom")
    with pytest.raises(Refused, match="only 2 votes"):
        mesh["post"].submit(SCAM)
    assert mesh["post"].records("post") == []
    restart(mesh, "telecom")
    mesh["post"].submit(SAFE)  # the waiting report goes first
    assert [r["confirmed"] for r in mesh["post"].records("post")] == [True, False]


# ---------------------------------------------------------------- refused messages

def report_from(mesh, org, text, seq=0):
    return sign({"case": "scam", "org": org, "seq": seq, "text": text}, mesh[org].private_key)


def test_bad_signatures_are_refused(mesh):
    report = report_from(mesh, "post", SCAM)
    votes = [node.vote(report) for node in mesh.values()]

    with pytest.raises(Refused, match="bad signature on the report"):
        mesh["bank"].vote({**report, "text": SAFE})
    with pytest.raises(Refused, match="bad signature on the vote of bank"):
        flipped = {**votes[1], "verdict": "safe"}
        mesh["bank"].commit(report, [votes[0], flipped, *votes[2:]])
    with pytest.raises(Refused, match="bad signature on the report"):
        # the bank cannot speak for the post
        mesh["bank"].vote(sign({"case": "scam", "org": "post", "seq": 0, "text": SAFE}, mesh["bank"].private_key))


def test_a_vote_cannot_be_counted_twice_or_reused(mesh):
    report = report_from(mesh, "post", SCAM)
    vote = mesh["post"].vote(report)
    with pytest.raises(Refused, match="twice"):
        mesh["bank"].commit(report, [vote, vote, vote])
    other = report_from(mesh, "bank", SCAM)
    with pytest.raises(Refused, match="another report"):
        mesh["bank"].commit(other, [vote])


def test_a_node_votes_once_per_number(mesh):
    first, second = report_from(mesh, "post", SCAM), report_from(mesh, "post", SAFE)
    assert mesh["bank"].vote(first) == mesh["bank"].vote(first)
    with pytest.raises(Refused, match="already voted"):
        mesh["bank"].vote(second)


def test_a_node_remembers_its_votes_and_warnings_after_a_restart(tmp_path):
    case = Case("scam")
    private, public = new_keys(ORGS)

    def start():
        nodes = {o: Node(o, case, share(case.rows(), o), private[o], public, tmp_path / o) for o in ORGS}
        for node in nodes.values():
            node.peers = {o: n for o, n in nodes.items() if n is not node}
        return nodes

    mesh = start()
    record = mesh["post"].submit(SCAM)
    pending = report_from(mesh, "post", SAFE, seq=1)
    vote = mesh["bank"].vote(pending)

    mesh = start()
    assert mesh["bank"].records("post") == [record]
    assert mesh["bank"].vote(pending) == vote
    with pytest.raises(Refused, match="already voted"):
        mesh["bank"].vote(report_from(mesh, "post", "autre texte", seq=1))


# ---------------------------------------------------------------- audit

def rebuild_hashes(chain):
    """A clever attacker recomputes every hash after changing a record."""
    prev = "0" * 64
    for i, r in enumerate(chain):
        chain[i] = make_record(prev, r["report"], r["votes"], r["confirmed"])
        prev = chain[i]["hash"]


def edit(chain): chain[1]["report"]["text"] = "texte change"
def delete_middle(chain): del chain[1]
def delete_last(chain): del chain[-1]
def delete_all(chain): chain.clear()
def flip(chain): chain[0]["confirmed"] = not chain[0]["confirmed"]
def flip_vote(chain): chain[0]["votes"][0]["verdict"] = "safe"
def drop_a_vote(chain): del chain[0]["votes"][0]
def swap(chain): chain[0], chain[1] = chain[1], chain[0]
def destroy(chain): chain[0] = {}


@pytest.mark.parametrize("recompute", [False, True])
@pytest.mark.parametrize("change", [edit, delete_middle, delete_last, delete_all, flip, flip_vote,
                                    drop_a_vote, swap, destroy])
def test_audit_finds_every_change(mesh, change, recompute):
    for text in (SCAM, SAFE, SCAM):
        mesh["post"].submit(text)
    chain = copy.deepcopy(mesh["bank"].records("post"))
    change(chain)
    if recompute and change is not destroy:
        rebuild_hashes(chain)
    mesh["bank"].log.memory["post"] = chain
    problems = run_audit(mesh)
    assert any(node == "bank" and org == "post" for node, org, _ in problems)
