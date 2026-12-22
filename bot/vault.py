"""What the bot must remember between two runs but nobody may read, like the token of an account:
kept encrypted in this public repo. The key comes from the service's own secret, which only GitHub has."""
import base64
import hashlib
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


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
