"""Ed25519 signatures and hashes over JSON messages."""
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def to_bytes(message):
    """The same message always gives the same bytes. The signature itself is left out."""
    body = {k: v for k, v in message.items() if k != "signature"}
    return json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogatepass")


def digest(message):
    return hashlib.sha256(to_bytes(message)).hexdigest()


def sign(message, private_key):
    return {**message, "signature": private_key.sign(to_bytes(message)).hex()}


def is_signed_by(message, public_key):
    try:
        public_key.verify(bytes.fromhex(message["signature"]), to_bytes(message))
        return True
    except (InvalidSignature, ValueError, KeyError, TypeError):
        return False


def new_keys(orgs):
    """Returns (private keys, public keys), both by organisation."""
    private = {org: Ed25519PrivateKey.generate() for org in orgs}
    return private, {org: key.public_key() for org, key in private.items()}


def save_keys(folder, orgs):
    """Create the key files once. Each organisation should read only its own .key file."""
    folder.mkdir(parents=True, exist_ok=True)
    for org in orgs:
        if not (folder / f"{org}.key").exists():
            key = Ed25519PrivateKey.generate()
            (folder / f"{org}.key").write_text(key.private_bytes_raw().hex())
            (folder / f"{org}.pub").write_text(key.public_key().public_bytes_raw().hex())


def load_private(folder, org):
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex((folder / f"{org}.key").read_text()))


def load_public(folder, orgs):
    return {org: Ed25519PublicKey.from_public_bytes(bytes.fromhex((folder / f"{org}.pub").read_text()))
            for org in orgs}
