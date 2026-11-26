from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

BLOCKED_SCHEMES = {"file", "ftp", "javascript", "data", "smb", "ssh"}


def validate_url(url: str) -> str:
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Only HTTP and HTTPS URLs are allowed")
    if not parsed.netloc:
        raise ValueError("URL is missing a hostname")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed")
    return url


def safe_filename(name: str, fallback: str = "download") -> str:
    name = Path(name).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(" .")
    return name or fallback


def resolve_destination(destination: str | os.PathLike, filename: str) -> Path:
    base = Path(destination).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    result = (base / safe_filename(filename)).resolve()
    if not result.is_relative_to(base):
        raise ValueError("Destination path escapes the download directory")
    return result


def unique_destination(destination: Path, overwrite: bool = False) -> Path:
    if overwrite or not destination.exists():
        return destination
    stem, suffix = destination.stem, destination.suffix
    index = 1
    while True:
        candidate = destination.with_name(f"{stem} ({index}){suffix}")
        if not candidate.exists():
            return candidate
