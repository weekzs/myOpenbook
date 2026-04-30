from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Dict, List


class VideoScreenshotter:
    def __init__(self, ffmpeg_path: str = ""):
        self.ffmpeg_path = ffmpeg_path or "ffmpeg"
        self.last_errors: list[str] = []

    def capture_screenshots(
        self,
        video_path: str | Path,
        timestamps: List[Dict[str, str]],
        output_dir: str | Path,
        image_format: str = "png",
    ) -> List[Dict[str, str]]:
        self.last_errors = []
        video_file = Path(video_path)
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        if not video_file.exists() or video_file.stat().st_size <= 0:
            self.last_errors.append(f"视频文件不可用，无法截图: {video_file}")
            return []

        results = []
        for index, item in enumerate(timestamps, 1):
            timestamp = self.normalize_timestamp(item.get("timestamp", "00:00:00"))
            ts_safe = timestamp.replace(":", "-").replace(".", "-")
            filename = f"{index:03d}_{ts_safe}.{image_format}"
            image_path = output_path / filename
            try:
                self._run_ffmpeg_capture(video_file, timestamp, image_path, fast_seek=True)
                if not self._is_valid_image_file(image_path):
                    self._run_ffmpeg_capture(video_file, timestamp, image_path, fast_seek=False)
                if self._is_valid_image_file(image_path):
                    results.append(
                        {
                            "timestamp": timestamp,
                            "description": item.get("description", ""),
                            "image_path": str(image_path),
                            "filename": filename,
                        }
                    )
                else:
                    self.last_errors.append(f"截图失败: {timestamp}")
            except Exception as exc:
                self.last_errors.append(f"截图异常 @ {timestamp}: {exc}")
        return results

    def _run_ffmpeg_capture(
        self,
        video_file: Path,
        timestamp: str,
        image_path: Path,
        fast_seek: bool,
    ) -> None:
        if fast_seek:
            command = [
                self.ffmpeg_path,
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                timestamp,
                "-i",
                str(video_file),
                "-frames:v",
                "1",
                "-q:v",
                "2",
                "-y",
                str(image_path),
            ]
        else:
            command = [
                self.ffmpeg_path,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(video_file),
                "-ss",
                timestamp,
                "-frames:v",
                "1",
                "-q:v",
                "2",
                "-y",
                str(image_path),
            ]
        kwargs = {"capture_output": True, "timeout": 30}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run(command, **kwargs)
        if result.returncode != 0:
            stderr = (result.stderr or b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(stderr[:360] or "ffmpeg screenshot failed")

    @staticmethod
    def normalize_timestamp(value: object) -> str:
        raw = str(value or "00:00:00").strip().replace(",", ".")
        if raw.isdigit():
            seconds = int(raw)
            hours, rem = divmod(seconds, 3600)
            minutes, sec = divmod(rem, 60)
            return f"{hours:02d}:{minutes:02d}:{sec:02d}"
        parts = raw.split(":")
        try:
            if len(parts) == 2:
                minutes = int(parts[0])
                seconds = float(parts[1])
                hours, minute = divmod(minutes, 60)
                return f"{hours:02d}:{minute:02d}:{seconds:06.3f}".rstrip("0").rstrip(".")
            if len(parts) == 3:
                hours = int(parts[0])
                minutes = int(parts[1])
                seconds = float(parts[2])
                return f"{hours:02d}:{minutes:02d}:{seconds:06.3f}".rstrip("0").rstrip(".")
        except Exception:
            pass
        return raw or "00:00:00"

    @staticmethod
    def _is_valid_image_file(path: Path) -> bool:
        return path.exists() and path.stat().st_size > 0
