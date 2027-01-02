"""Settings shared by every part of the project."""
import os
from pathlib import Path

ROOT = Path(__file__).parent.parent
CASES = ROOT / "cases"

ORGS = ["post", "bank", "telecom", "payment"]  # n = 4 = 3f + 1, so f = 1 liar is tolerated
SEED = 42

# Two environment variables let the tests and the guided demo run apart from the normal nodes.
STATE = Path(os.environ.get("MESH_STATE", ROOT / "state"))  # keys, logs and votes
PORT = int(os.environ.get("MESH_PORT", 8001))               # post, the others use the next ones
URLS = {org: f"http://127.0.0.1:{PORT + i}" for i, org in enumerate(ORGS)}
