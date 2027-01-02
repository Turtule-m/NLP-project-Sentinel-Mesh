"""One organisation as a web service: python -m core.server <case> <org> [--demo]

mesh.py starts four of them. The rules are in node.py; this file only carries messages.
"""
import argparse
import asyncio
import os
import threading
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from core.case import Case, share
from core.client import RemotePeer
from core.config import ORGS, STATE, URLS
from core.errors import Refused
from core.node import Node
from core.signing import load_private, load_public


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


class Report(BaseModel):
    case: str
    org: str
    seq: int = Field(ge=0)
    text: str = Field(max_length=20_000)
    signature: str


class Vote(BaseModel):
    voter: str
    org: str
    seq: int
    report_hash: str
    verdict: Literal["attack", "safe"]
    signature: str


class Commit(BaseModel):
    report: Report
    votes: list[Vote] = Field(max_length=len(ORGS))


class Mode(BaseModel):
    mode: Literal["honest", "yes_to_all", "no_to_all"]


def create_app(node, demo=False):
    app = FastAPI(title=f"Sentinel Mesh - {node.org}")

    @app.exception_handler(Refused)
    def refused(request: Request, error: Refused):
        return JSONResponse({"refused": str(error)}, status_code=409)

    @app.get("/status")
    def status():
        return {"org": node.org, "case": node.case.name, "title": node.case.title, "mode": node.mode, "pid": os.getpid(),
                "page": "/" if demo else "/docs",
                "nodes": URLS, "votes_needed": node.case.votes_needed, "examples": node.case.demo}

    @app.post("/check")
    def check(body: Text):
        """Judge one text here, without asking the network."""
        return node.check(body.text)

    @app.post("/submit")
    def submit(body: Text):
        """Report a suspicious text to the network: collects the votes, then commits."""
        return node.submit(body.text)

    @app.post("/report")
    def report(body: Report):
        """Receive a report, return a signed vote."""
        return node.vote(body.model_dump())

    @app.post("/commit")
    def commit(body: Commit):
        """Receive a report with its votes, add it to the log."""
        message = body.model_dump()
        return node.commit(message["report"], message["votes"])

    @app.get("/log/{org}")
    def log(org: str):
        """Copy a chain, for catch-up and audit."""
        if org not in ORGS:
            raise HTTPException(404, "unknown organisation")
        return node.records(org)

    if demo:
        # The page of one node talks to the four nodes, so the browser needs their permission.
        app.add_middleware(CORSMiddleware, allow_origins=list(URLS.values()), allow_methods=["*"],
                           allow_headers=["*"])

        @app.get("/", include_in_schema=False)
        def page():
            return FileResponse(Path(__file__).parent / "page.html")

        @app.get("/demo/audit")
        def check_all_copies():
            return node.audit()

        @app.post("/demo/mode")
        def mode(body: Mode):
            """Make this node lie. Exists only when started with --demo."""
            node.mode = body.mode
            return {"org": node.org, "mode": node.mode}

    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case")
    parser.add_argument("org", choices=ORGS)
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    case, keys = Case(args.case), STATE / "keys"
    node = Node(args.org, case, share(case.rows(), args.org), load_private(keys, args.org),
                load_public(keys, ORGS), STATE / case.name / args.org)
    node.peers = {org: RemotePeer(org) for org in ORGS if org != args.org}

    def catch_up():
        for org in ORGS:
            node.catch_up(org)
    threading.Thread(target=catch_up, daemon=True).start()  # without delaying the start

    port = int(URLS[args.org].rsplit(":", 1)[1])
    server = uvicorn.Server(uvicorn.Config(create_app(node, args.demo), host="127.0.0.1", port=port,
                                           log_level="warning"))
    # The default loop of Python on Windows stops listening for ever when a client drops its
    # connection too early. SelectorEventLoop does not, and it exists on every system.
    try:
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(server.serve())
    except KeyboardInterrupt:
        pass  # Ctrl+C: uvicorn has already stopped properly


if __name__ == "__main__":
    main()
