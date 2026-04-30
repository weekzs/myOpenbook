from __future__ import annotations

import asyncio
import subprocess
import sys
import time
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from loguru import logger
from pydantic import BaseModel, Field

from open_notebook.config import DATA_FOLDER
from open_notebook.domain.notebook import Asset, Note, Source
from open_notebook.graphs import prompt as prompt_graph

from .bcut_asr import BcutASR
from .downloader import BiliDownloader
from .markdown_sanitizer import repair_markdown
from .screenshots import VideoScreenshotter
from .transcript import (
    TranscriptSegment,
    format_timestamp,
    load_transcript_file,
    render_srt,
    render_timestamped_transcript,
)


class VideoNoteTask(BaseModel):
    request_id: str
    source_type: Literal["bilibili", "video", "subtitle"]
    notebook_id: Optional[str] = None
    title: Optional[str] = None
    url: Optional[str] = None
    video_file_path: Optional[str] = None
    subtitle_file_path: Optional[str] = None
    with_images: bool = False
    embed: bool = True
    episode_scope: Literal["current", "all", "custom"] = "current"
    episode_indices: list[int] = Field(default_factory=list)
    ffmpeg_path: Optional[str] = None


class VideoNoteItemOutput(BaseModel):
    title: str
    source_id: Optional[str] = None
    note_id: Optional[str] = None
    embedding_job_id: Optional[str] = None
    screenshots: list[dict] = Field(default_factory=list)
    error: Optional[str] = None


class VideoNoteTaskOutput(BaseModel):
    success: bool
    request_id: str
    source_ids: list[str] = Field(default_factory=list)
    note_ids: list[str] = Field(default_factory=list)
    items: list[VideoNoteItemOutput] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    processing_time: float


class _WorkItem(BaseModel):
    title: str
    audio_path: Optional[str] = None
    video_path: Optional[str] = None
    subtitle_path: Optional[str] = None
    source_url: Optional[str] = None
    duration: int = 0


class VideoNoteProcessor:
    def __init__(self, task: VideoNoteTask):
        self.task = task
        self.root = Path(DATA_FOLDER) / "video_notes" / task.request_id
        self.audio_dir = self.root / "audio"
        self.video_dir = self.root / "video"
        self.subtitle_dir = self.root / "subtitles"
        self.screenshot_dir = self.root / "screenshots"
        for folder in [
            self.root,
            self.audio_dir,
            self.video_dir,
            self.subtitle_dir,
            self.screenshot_dir,
        ]:
            folder.mkdir(parents=True, exist_ok=True)

    async def process(self) -> VideoNoteTaskOutput:
        started = time.time()
        items: list[VideoNoteItemOutput] = []

        try:
            work_items = await self._build_work_items()
        except Exception as exc:
            return VideoNoteTaskOutput(
                success=False,
                request_id=self.task.request_id,
                errors=[str(exc)],
                processing_time=time.time() - started,
            )

        for work_item in work_items:
            try:
                output = await self._process_item(work_item)
                items.append(output)
            except Exception as exc:
                logger.exception(exc)
                items.append(VideoNoteItemOutput(title=work_item.title, error=str(exc)))

        source_ids = [item.source_id for item in items if item.source_id]
        note_ids = [item.note_id for item in items if item.note_id]
        errors = [item.error for item in items if item.error]
        return VideoNoteTaskOutput(
            success=bool(source_ids or note_ids) and len(errors) < len(items),
            request_id=self.task.request_id,
            source_ids=[str(value) for value in source_ids],
            note_ids=[str(value) for value in note_ids],
            items=items,
            errors=[str(value) for value in errors],
            processing_time=time.time() - started,
        )

    async def _build_work_items(self) -> list[_WorkItem]:
        if self.task.source_type == "subtitle":
            if not self.task.subtitle_file_path:
                raise ValueError("subtitle_file_path is required for subtitle tasks")
            subtitle_path = Path(self.task.subtitle_file_path)
            title = self.task.title or subtitle_path.stem
            return [
                _WorkItem(
                    title=title,
                    subtitle_path=str(subtitle_path),
                    video_path=self.task.video_file_path,
                )
            ]

        if self.task.source_type == "video":
            if not self.task.video_file_path:
                raise ValueError("video_file_path is required for video tasks")
            video_path = Path(self.task.video_file_path)
            audio_path = self.audio_dir / f"{video_path.stem}.mp3"
            await asyncio.to_thread(
                extract_audio_with_ffmpeg,
                video_path,
                audio_path,
                self.task.ffmpeg_path or "ffmpeg",
            )
            return [
                _WorkItem(
                    title=self.task.title or video_path.stem,
                    audio_path=str(audio_path),
                    video_path=str(video_path),
                )
            ]

        if self.task.source_type == "bilibili":
            if not self.task.url:
                raise ValueError("url is required for bilibili tasks")
            return await self._build_bilibili_work_items()

        raise ValueError(f"Unsupported video note source_type: {self.task.source_type}")

    async def _build_bilibili_work_items(self) -> list[_WorkItem]:
        downloader = BiliDownloader(
            audio_dir=self.audio_dir,
            video_dir=self.video_dir,
            ffmpeg_path=self.task.ffmpeg_path or "",
        )
        expand_playlist = self.task.episode_scope in {"all", "custom"}
        info = await asyncio.to_thread(
            downloader.extract_info,
            self.task.url,
            False if expand_playlist else True,
        )
        entries = info.get("entries") or []
        if self.task.episode_scope == "custom" and self.task.episode_indices:
            selected = [
                entry for entry in entries if int(entry.get("index", 0)) in self.task.episode_indices
            ]
        elif self.task.episode_scope == "all":
            selected = entries
        else:
            selected = entries[:1]

        if not selected:
            raise ValueError("No Bilibili episodes matched the selected scope")

        work_items = []
        for entry in selected:
            entry_url = entry.get("url") or self.task.url
            audio_results = await asyncio.to_thread(downloader.download_audio, entry_url, None)
            if not audio_results:
                raise RuntimeError(f"B站音频下载失败: {entry.get('title') or entry_url}")
            audio = audio_results[0]

            video_path = None
            if self.task.with_images:
                video_results = await asyncio.to_thread(downloader.download_video, entry_url, None)
                if video_results:
                    video_path = str(video_results[0].get("file_path"))

            work_items.append(
                _WorkItem(
                    title=self.task.title or audio.get("title") or entry.get("title") or "B站视频笔记",
                    audio_path=str(audio.get("file_path")),
                    video_path=video_path,
                    source_url=entry_url,
                    duration=int(entry.get("duration", 0) or audio.get("duration", 0) or 0),
                )
            )
        return work_items

    async def _process_item(self, item: _WorkItem) -> VideoNoteItemOutput:
        if item.subtitle_path:
            segments = await asyncio.to_thread(load_transcript_file, item.subtitle_path)
        elif item.audio_path:
            segments = await asyncio.to_thread(BcutASR().transcribe, item.audio_path)
        else:
            raise ValueError("No subtitle or audio file is available for transcription")

        if not segments:
            raise RuntimeError("Transcript is empty")

        transcript_text = render_timestamped_transcript(segments)
        source = Source(
            title=item.title,
            topics=["视频笔记"],
            asset=Asset(file_path=item.video_path or item.audio_path, url=item.source_url),
            full_text=transcript_text,
        )
        await source.save()
        if self.task.notebook_id:
            await source.add_to_notebook(self.task.notebook_id)

        embedding_job_id = None
        if self.task.embed:
            try:
                embedding_job_id = await source.vectorize()
            except Exception as exc:
                logger.warning(f"Failed to queue source embedding for {source.id}: {exc}")

        screenshots = []
        if self.task.with_images and item.video_path:
            screenshots = await asyncio.to_thread(
                self._capture_representative_screenshots,
                item.video_path,
                segments,
                item.source_url,
            )

        note_content = await self._generate_note(item.title, segments, screenshots)
        note = Note(title=f"{item.title} 笔记", content=note_content, note_type="ai")
        await note.save()
        if self.task.notebook_id:
            await note.add_to_notebook(self.task.notebook_id)

        return VideoNoteItemOutput(
            title=item.title,
            source_id=str(source.id) if source.id else None,
            note_id=str(note.id) if note.id else None,
            embedding_job_id=embedding_job_id,
            screenshots=screenshots,
        )

    async def _generate_note(
        self,
        title: str,
        segments: list[TranscriptSegment],
        screenshots: list[dict],
    ) -> str:
        transcript_text = render_timestamped_transcript(segments)
        prompt = (
            "你是一个中文学习笔记助手。请基于带时间戳的视频字幕生成结构化 Markdown 笔记。\n"
            "要求：\n"
            "1. 保留关键结论、核心概念、操作步骤、例子和易错点。\n"
            "2. 重要观点后附上原始时间范围，例如 [00:01:23-00:01:45]。\n"
            "3. 不要编造字幕中没有的信息。\n"
            "4. 使用清晰的二级/三级标题、列表和短段落。\n"
            f"视频标题：{title}"
        )
        try:
            result = await prompt_graph.graph.ainvoke(
                {"input_text": transcript_text, "prompt": prompt}
            )
            note = repair_markdown(result.get("output", ""))
        except Exception as exc:
            logger.warning(f"Video note generation failed, falling back to transcript: {exc}")
            note = (
                f"# {title} 笔记\n\n"
                "> 笔记模型暂不可用，已保存带时间戳字幕，稍后可重新生成结构化笔记。\n\n"
                "## 字幕\n\n"
                f"{transcript_text}"
            )

        if screenshots:
            image_section = ["## 关键截图"]
            for shot in screenshots:
                timestamp = shot.get("timestamp", "")
                description = shot.get("description", "")
                url = shot.get("url", "")
                jump_url = shot.get("jump_url")
                caption = f"{description} — 时间: {timestamp}".strip()
                image_section.append(f"![{description}]({url})")
                if jump_url:
                    image_section.append(f"[跳转到视频 {timestamp}]({jump_url})")
                image_section.append(caption)
            note = f"{note}\n\n" + "\n\n".join(image_section)
        return repair_markdown(note)

    def _capture_representative_screenshots(
        self,
        video_path: str,
        segments: list[TranscriptSegment],
        source_url: Optional[str],
    ) -> list[dict]:
        points = select_screenshot_points(segments)
        screenshotter = VideoScreenshotter(self.task.ffmpeg_path or "ffmpeg")
        captures = screenshotter.capture_screenshots(
            video_path=video_path,
            timestamps=points,
            output_dir=self.screenshot_dir,
        )
        for capture in captures:
            capture["url"] = (
                f"/api/video-notes/assets/{self.task.request_id}/{capture['filename']}"
            )
            seconds = timestamp_to_seconds(capture.get("timestamp", "00:00:00"))
            capture["jump_url"] = build_video_jump_url(source_url, seconds) if source_url else None
        return captures


def select_screenshot_points(
    segments: list[TranscriptSegment],
    max_points: int = 8,
) -> list[dict[str, str]]:
    meaningful = [segment for segment in segments if len(segment.text) >= 12]
    if not meaningful:
        meaningful = segments
    if not meaningful:
        return []
    step = max(1, len(meaningful) // max_points)
    selected = meaningful[::step][:max_points]
    return [
        {
            "timestamp": format_timestamp(segment.start_ms),
            "description": segment.text[:80],
        }
        for segment in selected
    ]


def extract_audio_with_ffmpeg(
    video_path: str | Path,
    output_path: str | Path,
    ffmpeg_path: str = "ffmpeg",
) -> None:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "libmp3lame",
        "-ab",
        "64k",
        str(output),
    ]
    kwargs = {"capture_output": True, "timeout": 3600}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    result = subprocess.run(command, **kwargs)
    if result.returncode != 0:
        stderr = (result.stderr or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(stderr[:500] or "ffmpeg failed to extract audio")
    if not output.exists() or output.stat().st_size <= 0:
        raise RuntimeError("ffmpeg produced an empty audio file")


def timestamp_to_seconds(value: str) -> int:
    parts = value.split(":")
    try:
        if len(parts) == 3:
            return int(float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2]))
        if len(parts) == 2:
            return int(float(parts[0]) * 60 + float(parts[1]))
        return int(float(value))
    except Exception:
        return 0


def build_video_jump_url(url: Optional[str], seconds: int) -> Optional[str]:
    if not url:
        return None
    parsed = urlparse(url)
    query = [(key, value) for key, value in parse_qsl(parsed.query) if key != "t"]
    query.append(("t", str(max(0, seconds))))
    return urlunparse(parsed._replace(query=urlencode(query)))


def transcript_to_srt_file(
    segments: list[TranscriptSegment],
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_srt(segments), encoding="utf-8")
    return output
