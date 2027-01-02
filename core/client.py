"""Talks to the nodes through HTTP."""
from concurrent.futures import ThreadPoolExecutor

import requests

from core.config import ORGS, URLS
from core.errors import Refused, Unreachable


class RemotePeer:
    """A node in another process. Same methods as Node: vote(), commit() and records()."""

    def __init__(self, org, patience=5):
        self.url = URLS[org]
        # Seconds to connect, seconds to wait for the answer. Without the first limit,
        # Windows takes 2 seconds to notice that a node is stopped.
        self.timeout = (0.5, patience)

    def call(self, method, path, **kwargs):
        try:
            with requests.Session() as session:
                session.trust_env = False  # ignore the proxy of the university: the nodes are local
                answer = session.request(method, self.url + path, timeout=self.timeout, **kwargs)
                content = answer.json()
        except (requests.RequestException, ValueError):
            raise Unreachable(self.url) from None
        if answer.status_code != 200:
            raise Refused(content.get("refused") or content.get("detail"))
        return content

    def vote(self, report):
        return self.call("POST", "/report", json=report)

    def commit(self, report, votes):
        return self.call("POST", "/commit", json={"report": report, "votes": votes})

    def records(self, org):
        records = self.call("GET", f"/log/{org}")
        if not isinstance(records, list):
            raise Unreachable(self.url)
        return records


def status(org):
    """What the node says about itself, or None if it is stopped."""
    try:
        return RemotePeer(org).call("GET", "/status")
    except (Unreachable, Refused):
        return None


def all_statuses():
    with ThreadPoolExecutor(len(ORGS)) as pool:
        return dict(zip(ORGS, pool.map(status, ORGS)))
