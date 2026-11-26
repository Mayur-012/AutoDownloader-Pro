from __future__ import annotations

import asyncio
import json
import logging
import shutil
from pathlib import Path


class VideoDownloader:
    def __init__(self, on_progress=None):
        self.on_progress = on_progress

    def formats(self, url: str) -> list[dict]:
        try:
            import yt_dlp
        except ImportError as exc:
            raise RuntimeError("yt-dlp is not installed") from exc
        options = {"quiet": True, "no_warnings": True, "skip_download": True}
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
            entries = info.get("formats") or []
            return [
                {
                    "id": item.get("format_id", ""),
                    "resolution": item.get("format_note") or item.get("height") or "audio",
                    "ext": item.get("ext", ""),
                    "note": item.get("format", ""),
                    "filesize": item.get("filesize") or item.get("filesize_approx"),
                }
                for item in entries
            ]

    async def download(self, task, format_id: str | None = None, audio_only: bool = False,
                       subtitles: bool = False) -> bool:
        if shutil.which("ffmpeg") is None:
            if not audio_only:
                logging.info("FFmpeg not found; yt-dlp may download separate streams without merging")

        try:
            import yt_dlp
        except ImportError:
            task.status = "failed"
            task.error = "yt-dlp is not installed"
            return False

        destination = Path(task.destination)
        destination.mkdir(parents=True, exist_ok=True)

        def progress_hook(status):
            if status.get("status") == "downloading":
                task.progress = float(status.get("downloaded_bytes", 0)) / max(float(status.get("total_bytes") or status.get("total_bytes_estimate") or 1), 1) * 100
                task.speed = float(status.get("speed") or 0)
                task.eta = status.get("eta")
                if self.on_progress:
                    self.on_progress(task)

        output_template = str(destination / (task.filename or "%(title)s.%(ext)s"))
        options = {
            "outtmpl": output_template,
            "progress_hooks": [progress_hook],
            "quiet": True,
            "noplaylist": True,
        }
        if audio_only:
            options.update({"format": "bestaudio/best", "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}]})
        elif format_id:
            options["format"] = format_id
        else:
            options["format"] = "bv*+ba/b"
        if subtitles:
            options.update({"writesubtitles": True, "writeautomaticsub": True, "subtitleslangs": ["all"]})

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._execute, options, task.url)
            task.status = "completed"
            task.progress = 100.0
            return True
        except Exception as exc:
            task.status = "failed"
            task.error = str(exc)[:2000]
            return False
        finally:
            if self.on_progress:
                self.on_progress(task)

    @staticmethod
    def _execute(options, url):
        import yt_dlp
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.download([url])
