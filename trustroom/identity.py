"""Identity: an agent IS its public key, so copying a name gains nothing."""
import json
import re
import uuid
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def canonical(data) -> bytes:
    """Same data always gives the same bytes, so signatures are stable."""
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()


class KeyPair:
    def __init__(self):
        self._private = Ed25519PrivateKey.generate()
        self.public_id = self._private.public_key().public_bytes_raw().hex()

    def sign(self, data) -> str:
        return self._private.sign(canonical(data)).hex()


def is_signed_by(public_id: str, data, signature: str) -> bool:
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_id))
        key.verify(bytes.fromhex(signature), canonical(data))
        return True
    except (InvalidSignature, ValueError):
        return False


@dataclass(frozen=True)
class Envelope:
    """A signed message. The nonce makes each one usable only once."""

    sender: str
    action: str
    body: dict
    nonce: str
    signature: str

    @staticmethod
    def seal(keys: KeyPair, sender: str, action: str, body: dict) -> "Envelope":
        nonce = uuid.uuid4().hex
        content = {"sender": sender, "action": action, "body": body, "nonce": nonce}
        return Envelope(signature=keys.sign(content), **content)

    def is_authentic(self) -> bool:
        content = {
            "sender": self.sender,
            "action": self.action,
            "body": self.body,
            "nonce": self.nonce,
        }
        return is_signed_by(self.sender, content, self.signature)


_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*( [A-Za-z0-9_-]+)*")
_LOOKALIKES = str.maketrans("013457i", "oieasti".replace("i", "l"))


def is_plain_name(name: str) -> bool:
    """Latin letters and digits only: no invisible or foreign look-alike letters."""
    return len(name) <= 24 and bool(_NAME.fullmatch(name))


def name_shape(name: str) -> str:
    """What a name looks like at a glance, so N0teReader and NoteReader count as the same."""
    return re.sub(r"[ _-]", "", name.casefold()).translate(_LOOKALIKES)
