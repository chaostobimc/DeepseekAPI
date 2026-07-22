"""Local API key verification. Plain keys are never stored on disk."""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, Request, status

from .settings import settings


def _digest(key: str, salt: str) -> str:
    return hashlib.sha256((salt + key).encode()).hexdigest()


def _load(path: Path) -> dict:
    if not path.exists():
        return {"keys": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data.get("keys"), list) else {"keys": []}
    except (OSError, json.JSONDecodeError):
        return {"keys": []}


def create_key(path: Path = settings.keys_file, name: str = "default") -> str:
    """Create a sk-dsapi key and append a salted hash to *path*."""
    key = "sk-dsapi-" + secrets.token_urlsafe(32)
    salt = secrets.token_hex(16)
    data = _load(path)
    data["keys"].append({
        "name": name,
        "salt": salt,
        "hash": _digest(key, salt),
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return key


async def require_api_key(request: Request) -> None:
    if settings.allow_no_auth:
        return
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else ""
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing Bearer API key")
    for record in _load(settings.keys_file)["keys"]:
        salt, known = record.get("salt", ""), record.get("hash", "")
        if salt and hmac.compare_digest(_digest(token, salt), known):
            return
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
