"""What nobody else may read, kept in this public repo.

What the bot must remember between two runs, like the token of an account (load, save): encrypted. The key comes
from the service's own secret, which only GitHub has.

What only you may read, like who wrote a comment (close): READER closes and opens nothing. The app opens it with
your code (docs/js/words.js), which is nowhere in this repo. A new code, and the READER that goes with it:
    python -m bot.vault
"""
import base64
import hashlib
import json
import re
import secrets
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

READER = "BHk2HB5Di31N/5pzMl8tti7S3R4D/D3Ex3pEIYRpWCkuZ6A4fprA4Kuq3Z3bYonie0LPymOvwgckW3Rs4ThXg/g="
LETTERS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"        # no I, L, O, U: nothing in a code looks like something else
CURVE, ORDER = ec.SECP256R1(), 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


# ---------- between two runs ----------
def _box(secret: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("repost-bot:" + secret).encode()).digest()))


def load(path, secret: str) -> str | None:
    """None when there is nothing yet, or when it was written with another secret."""
    try:
        return _box(secret).decrypt(Path(path).read_bytes()).decode()
    except (OSError, InvalidToken):
        return None


def save(path, secret: str, text: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(_box(secret).encrypt(text.encode()))


# ---------- for your eyes only ----------
def new_code() -> str:
    """16 letters and figures, 80 bits of chance: nobody finds it by trying."""
    return "-".join("".join(secrets.choice(LETTERS) for _ in range(4)) for _ in range(4))


def _key(code: str) -> ec.EllipticCurvePrivateKey:
    said = re.sub(r"[^0-9A-Z]", "", code.upper()).translate(str.maketrans("ILO", "110"))
    n = int.from_bytes(hashlib.sha256(("astra-repost:" + said).encode()).digest(), "big")
    return ec.derive_private_key(n % (ORDER - 1) + 1, CURVE)


def _point(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)


def reader(code: str) -> str:
    """What closes a box for this code."""
    return base64.b64encode(_point(_key(code))).decode()


def close(what, for_whom: str = "") -> str:
    """Anything that JSON can write, in a box that only the code behind for_whom (READER) opens."""
    once = ec.generate_private_key(CURVE)
    shared = once.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(CURVE, base64.b64decode(for_whom or READER)))
    lock = AESGCM(hashlib.sha256(shared + _point(once)).digest())           # used once: a fixed nonce is enough
    return base64.b64encode(_point(once) + lock.encrypt(bytes(12), json.dumps(what, ensure_ascii=False).encode(), None)).decode()


def look(box: str, code: str):
    """What is inside, like the app does it. An error when it is not the right code."""
    raw = base64.b64decode(box)
    shared = _key(code).exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(CURVE, raw[:65]))
    return json.loads(AESGCM(hashlib.sha256(shared + raw[:65]).digest()).decrypt(bytes(12), raw[65:], None))


if __name__ == "__main__":
    code = new_code()
    print(f"code (for you, in the app; never in this repo): {code}\nREADER = \"{reader(code)}\"")
