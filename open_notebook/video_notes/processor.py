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

from open_notebook.command_progress import append_command_log
from open_notebook.config import DATA_FOLDER
from open_notebook.domain.notebook import Asset, Note, Source
from open_notebook.graphs import prompt as prompt_graph

from .bcut_asr import BcutASR
from .downloader import BiliDownloader
from .markdown_sanitizer import repair_markdown
from .prompts import DEFAULT_VIDEO_NOTE_PROMPT_KEY, build_video_note_prompt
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
    command_id: Optional[str] = None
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
    prompt_preset_key: Optional[str] = DEFAULT_VIDEO_NOTE_PROMPT_KEY
    custom_prompt: Optional[str] = None
    use_custom_only: bool = False


class VideoNoteItemOutput(BaseModel):
    title: str
    source_id: Optional[str] = None
    note_id: Optional[str] = None
    embedding_job_id: Optional[str] = None
    screenshots: list[dict] = Field(default_factory=list)
    logs: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class VideoNoteTaskOutput(BaseModel):
    success: bool
    request_id: str
    source_ids: list[str] = Field(default_factory=list)
    note_ids: list[str] = Field(default_factory=list)
    items: list[VideoNoteItemOutput] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    logs: list[dict] = Field(default_factory=list)
    processing_time: float


class _WorkItem(BaseModel):
    title: str
    audio_path: Optional[str] = None
    video_path: Optional[str] = None
    subtitle_path: Optional[str] = None
    source_url: Optional[str] = None
    duration: int = 0
    warnings: list[str] = Field(default_factory=list)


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
        self.logs: list[dict] = []

    async def _log(
        self,
        message: str,
        percent: float | int | None = None,
        level: str = "info",
    ) -> None:
        entry = {"message": message, "level": level}
        if percent is not None:
            entry["progress"] = int(percent)
        self.logs.append(entry)
        await append_command_log(self.task.command_id, message, percent, level)

    async def process(self) -> VideoNoteTaskOutput:
        started = time.time()
        items: list[VideoNoteItemOutput] = []
        await self._log("开始处理视频笔记任务", 3)

        try:
            work_items = await self._build_work_items()
        except Exception as exc:
            await self._log(f"准备视频素材失败：{exc}", 100, level="error")
            return VideoNoteTaskOutput(
                success=False,
                request_id=self.task.request_id,
                errors=[str(exc)],
                logs=self.logs,
                processing_time=time.time() - started,
            )
        await self._log(f"已准备 {len(work_items)} 个待处理项目", 20)

        for work_item in work_items:
            try:
                await self._log(f"开始处理：{work_item.title}", 25)
                output = await self._process_item(work_item)
                items.append(output)
            except Exception as exc:
                logger.exception(exc)
                await self._log(
                    f"处理失败：{work_item.title}，{exc}",
                    100,
                    level="error",
                )
                items.append(
                    VideoNoteItemOutput(
                        title=work_item.title,
                        error=str(exc),
                        logs=self.logs,
                        warnings=work_item.warnings,
                    )
                )

        source_ids = [item.source_id for item in items if item.source_id]
        note_ids = [item.note_id for item in items if item.note_id]
        errors = [item.error for item in items if item.error]
        warnings = [warning for item in items for warning in item.warnings]
        await self._log(
            "视频笔记任务完成" if not errors else "视频笔记任务结束，存在失败项目",
            100,
            "error" if errors and not (source_ids or note_ids) else "info",
        )
        return VideoNoteTaskOutput(
            success=bool(source_ids or note_ids) and len(errors) < len(items),
            request_id=self.task.request_id,
            source_ids=[str(value) for value in source_ids],
            note_ids=[str(value) for value in note_ids],
            items=items,
            errors=[str(value) for value in errors],
            warnings=[str(value) for value in warnings],
            logs=self.logs,
            processing_time=time.time() - started,
        )

    async def _build_work_items(self) -> list[_WorkItem]:
        if self.task.source_type == "subtitle":
            if not self.task.subtitle_file_path:
                raise ValueError("subtitle_file_path is required for subtitle tasks")
            await self._log("读取本地字幕文件", 8)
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
            await self._log("从本地视频提取音频", 8)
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
            await self._log("探测 B 站视频信息", 8)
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
        await self._log("B 站视频信息探测完成", 12)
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
            await self._log(f"下载音频：{entry.get('title') or entry_url}", 14)
            audio_results = await asyncio.to_thread(
                downloader.download_audio, entry_url, None
            )
            if not audio_results:
                raise RuntimeError(f"B站音频下载失败: {entry.get('title') or entry_url}")
            audio = audio_results[0]

            video_path = None
            warnings: list[str] = []
            if self.task.with_images:
                try:
                    await self._log("图文笔记已开启，下载视频用于截图", 16)
                    video_results = await asyncio.to_thread(
                        downloader.download_video, entry_url, None
                    )
                    if video_results:
                        video_path = str(video_results[0].get("file_path"))
                        await self._log("视频下载完成，稍后开始截图", 18)
                    else:
                        warnings.append("视频下载失败，图文笔记已回退为文字笔记。")
                except Exception as exc:
                    logger.warning(f"B站视频下载失败，将回退到音频模式: {exc}")
                    warnings.append(
                        f"视频下载/截图素材准备失败，文字笔记已生成：{exc}"
                    )
                    await self._log(
                        f"视频素材准备失败，图文笔记将回退为文字笔记：{exc}",
                        18,
                        level="warning",
                    )

            work_items.append(
                _WorkItem(
                    title=(
                        self.task.title
                        or audio.get("title")
                        or entry.get("title")
                        or "B站视频笔记"
                    ),
                    audio_path=str(audio.get("file_path")),
                    video_path=video_path,
                    source_url=entry_url,
                    duration=int(
                        entry.get("duration", 0) or audio.get("duration", 0) or 0
                    ),
                    warnings=warnings,
                )
            )
        return work_items

    async def _process_item(self, item: _WorkItem) -> VideoNoteItemOutput:
        warnings = list(item.warnings)
        if item.subtitle_path:
            await self._log("解析字幕文件", 35)
            segments = await asyncio.to_thread(load_transcript_file, item.subtitle_path)
        elif item.audio_path:
            await self._log("调用 BcutASR 生成字幕", 35)
            segments = await asyncio.to_thread(BcutASR().transcribe, item.audio_path)
        else:
            raise ValueError("No subtitle or audio file is available for transcription")

        if not segments:
            raise RuntimeError("Transcript is empty")
        await self._log(f"字幕解析完成，共 {len(segments)} 段", 45)

        transcript_text = render_timestamped_transcript(segments)
        source = Source(
            title=item.title,
            topics=["视频笔记"],
            asset=Asset(file_path=item.video_path or item.audio_path, url=item.source_url),
            full_text=transcript_text,
        )
        await source.save()
        await self._log("已保存带时间戳的 Source", 55)
        if self.task.notebook_id:
            await source.add_to_notebook(self.task.notebook_id)

        embedding_job_id = None
        if self.task.embed:
            try:
                await self._log("提交 Source embedding 任务", 60)
                embedding_job_id = await source.vectorize()
            except Exception as exc:
                logger.warning(f"Failed to queue source embedding for {source.id}: {exc}")
                await self._log(f"embedding 任务提交失败：{exc}", 60, level="warning")

        screenshots = []
        if self.task.with_images and item.video_path:
            await self._log("开始截取关键画面", 65)
            screenshots = await asyncio.to_thread(
                self._capture_representative_screenshots,
                item.video_path,
                segments,
                item.source_url,
            )
            if not screenshots:
                warnings.append("图文笔记未生成截图：ffmpeg 未截到可用画面。")
                await self._log("未截到可用画面，图文笔记回退为文字笔记", 70, level="warning")
            else:
                await self._log(f"已生成 {len(screenshots)} 张截图", 72)
        elif self.task.with_images:
            warnings.append("图文笔记未生成截图：视频文件不可用，已回退为文字笔记。")
            await self._log("视频文件不可用，图文笔记回退为文字笔记", 70, level="warning")

        await self._log("调用模型生成结构化笔记", 78)
        note_content = await self._generate_note(item.title, segments, screenshots)
        note = Note(title=f"{item.title} 笔记", content=note_content, note_type="ai")
        await note.save()
        await self._log("已保存视频笔记", 92)
        if self.task.notebook_id:
            await note.add_to_notebook(self.task.notebook_id)

        return VideoNoteItemOutput(
            title=item.title,
            source_id=str(source.id) if source.id else None,
            note_id=str(note.id) if note.id else None,
            embedding_job_id=embedding_job_id,
            screenshots=screenshots,
            logs=self.logs,
            warnings=warnings,
        )

    async def _generate_note(
        self,
        title: str,
        segments: list[TranscriptSegment],
        screenshots: list[dict],
    ) -> str:
        transcript_text = render_timestamped_transcript(segments)
        prompt = build_video_note_prompt(
            title=title,
            prompt_preset_key=self.task.prompt_preset_key,
            custom_prompt=self.task.custom_prompt,
            use_custom_only=self.task.use_custom_only,
            with_images=self.task.with_images,
            screenshots=screenshots,
        )
        try:
            result = await prompt_graph.graph.ainvoke(
                {"input_text": transcript_text, "prompt": prompt}
            )
            note = repair_markdown(result.get("output", ""))
        except Exception as exc:
            logger.warning(f"Video note generation failed, falling back to transcript: {exc}")
            await self._log(
                f"模型笔记生成失败，已回退为字幕笔记：{exc}",
                82,
                level="warning",
            )
            note = (
                f"# {title} 笔记\n\n"
                "> 笔记模型暂不可用，已保存带时间戳字幕，稍后可重新生成结构化笔记。\n\n"
                "## 字幕\n\n"
                f"{transcript_text}"
            )

        if screenshots:
            missing_shots = [
                shot for shot in screenshots if str(shot.get("url") or "") not in note
            ]
            if missing_shots:
                await self._log(
                    f"模型未插入全部截图，已自动补齐 {len(missing_shots)} 张",
                    86,
                    level="warning",
                )
            image_section = ["## 关键截图"]
            for shot in missing_shots:
                timestamp = shot.get("timestamp", "")
                description = shot.get("description", "")
                url = shot.get("url", "")
                jump_url = shot.get("jump_url")
                caption = f"关键画面信息：{description} - 时间: {timestamp}".strip()
                image_section.append(f"![{description}]({url})")
                if jump_url:
                    image_section.append(f"[跳转到视频 {timestamp}]({jump_url})")
                image_section.append(caption)
            if len(image_section) > 1:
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
