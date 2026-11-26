from __future__ import annotations

import asyncio
import hashlib
import logging
import mimetypes
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

from app.models import DownloadTask, utcnow_iso
from app.utils import resolve_destination, unique_destination, validate_url


class DownloadError(Exception):
    pass


class Downloader:
    def __init__(self, timeout: float = 30.0, max_retries: int = 3, on_progress=None):
        self.timeout = timeout
        self.max_retries = max_retries
        self.on_progress = on_progress

    async def download(self, task: DownloadTask, overwrite: bool = False) -> DownloadTask:
        url = validate_url(task.url)
        target = unique_destination(
            resolve_destination(task.destination, task.filename or "download"), overwrite
        )
        task.destination = str(target.parent)
        task.filename = target.name
        task.start_time = utcnow_iso()
        task.status = "downloading"

        resume_position = target.with_suffix(target.suffix + ".part")
        existing = resume_position.stat().st_size if resume_position.exists() else 0
        headers = {"Accept": "*/*", "User-Agent": "AutoDownloader-Pro/1.0"}
        if existing:
            headers["Range"] = f"bytes={existing}-"

        last_error = None
        for attempt in range(self.max_retries):
            try:
                await self._stream(url, target, resume_position, existing, headers)
                task.status = "completed"
                task.completion_time = utcnow_iso()
                task.progress = 100.0
                if self.on_progress:
                    self.on_progress(task)
                return task
            except (httpx.HTTPError, OSError) as exc:
                last_error = exc
                logging.warning("Download attempt %d failed for %s", attempt + 1, url)
                await asyncio.sleep(min(2 ** attempt, 10))

        task.status = "failed"
        task.error = str(last_error)[:2000]
        if self.on_progress:
            self.on_progress(task)
        return task

    async def _stream(self, url, target, resume_position, existing, headers):
        async with httpx.AsyncClient(follow_redirects=True, timeout=self.timeout) as client:
            async with client.stream("GET", url, headers=headers) as response:
                response.raise_for_status()
                if response.status_code == 416:
                    return
                if existing and response.status_code == 206:
                    mode = "ab"
                else:
                    existing = 0
                    mode = "wb"

                content_length = response.headers.get("content-length")
                total = existing + int(content_length) if content_length else existing

                if not Path(target).name:
                    raise DownloadError("Missing filename")

                started = time.monotonic()
                downloaded = existing
                with open(resume_position, mode) if existing else open(resume_position, mode) as output:
                    async for chunk in response.aiter_bytes(65536):
                        output.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.monotonic() - started, 0.001)
                        if total:
                            task_progress = downloaded / total * 100
                        else:
                            task_progress = 0.0
                        # Progress is emitted by the queue through task metadata.
                        if hasattr(self, "current_task"):
                            self.current_task.progress = task_progress
                            self.current_task.file_size = total
                            self.current_task.speed = (downloaded - existing) / elapsed
                            self.current_task.eta = int((total - downloaded) / max(task_progress and self.current_task.speed or 1, 1)) if total else None
                            if self.on_progress:
                                self.on_progress(self.current_task)

        final_path = Path(str(resume_position)[:-5])
        resume_position.replace(final_path)
