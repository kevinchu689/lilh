from __future__ import annotations

from hashlib import sha256
from pathlib import Path


class EncryptedBlobStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def reserve_path(self, *, digest: str, suffix: str) -> Path:
        shard = digest[:2]
        directory = self.root / shard
        directory.mkdir(parents=True, exist_ok=True)
        return directory / f"{digest}{suffix}"

    @staticmethod
    def digest_bytes(data: bytes) -> str:
        return sha256(data).hexdigest()
