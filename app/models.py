from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class DownloadTask:
    id: Optional[int] = None
    url: str = ""
    filename: str = ""
    destination: str = ""
    file_size: Optional[int] = None
    status: str = "queued"
    download_type: str = "file"
    start_time: Optional[str] = None
    completion_time: Optional[str] = None
    error: Optional[str] = None
    progress: float = 0.0
    speed: float = 0.0
    eta: Optional[int] = None
    checksum: Optional[str] = None
    checksum_algorithm: str = "sha256"
    format_id: Optional[str] = None
    metadata: dict = field(default_factory=dict)
