from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from loguru import logger
from pydantic import BaseModel, Field

from api.command_service import CommandService
from open_notebook.config import DATA_FOLDER
from open_notebook.video_notes.downloader import BiliDownloader

router = APIRouter(prefix="/video-notes", tags=["video-notes"])
_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


class VideoNoteJobResponse(BaseModel):
    job_id: str
    request_id: str
    status: str = "queued"


class VideoNoteJobStatus(BaseModel):
    job_id: str
    status: str
    request_id: Optional[str] = None
    source_ids: list[str] = Field(default_factory=list)
    note_ids: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    progress: Optional[dict] = None
    logs: list[dict] = Field(default_factory=list)
    result: Optional[dict] = None
    error_message: Optional[str] = None


class VideoProbeRequest(BaseModel):
    url: str
    expand_playlist: bool = True


class VideoProbeResponse(BaseModel):
    is_playlist: bool
    playlist_title: str = ""
    entries: list[dict] = Field(default_factory=list)
    total: int = 0


def _video_note_root() -> Path:
    root = Path(DATA_FOLDER) / "video_notes"
    root.mkdir(parents=True, exist_ok=True)
    return root


@router.post("/probe", response_model=VideoProbeResponse)
async def probe_video_link(request: VideoProbeRequest):
    try:
        downloader = BiliDownloader(
            audio_dir=_video_note_root() / "_probe_audio",
            video_dir=_video_note_root() / "_probe_video",
        )
        result = downloader.extract_info(
            request.url,
            noplaylist=False if request.expand_playlist else True,
        )
        return VideoProbeResponse(**result)
    except Exception as exc:
        logger.error(f"Video probe failed: {exc}")
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("", response_model=VideoNoteJobResponse)
async def create_video_note_job(
    source_type: Annotated[Literal["bilibili", "video", "subtitle"], Form()],
    notebook_id: Annotated[Optional[str], Form()] = None,
    title: Annotated[Optional[str], Form()] = None,
    url: Annotated[Optional[str], Form()] = None,
    with_images: Annotated[bool, Form()] = False,
    embed: Annotated[bool, Form()] = True,
    episode_scope: Annotated[Literal["current", "all", "custom"], Form()] = "current",
    episode_indices: Annotated[Optional[str], Form()] = None,
    prompt_preset_key: Annotated[Optional[str], Form()] = None,
    custom_prompt: Annotated[Optional[str], Form()] = None,
    use_custom_only: Annotated[bool, Form()] = False,
    video_file: Annotated[Optional[UploadFile], File()] = None,
    subtitle_file: Annotated[Optional[UploadFile], File()] = None,
):
    request_id = str(uuid.uuid4())
    upload_dir = _video_note_root() / request_id / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    video_file_path = None
    subtitle_file_path = None
    try:
        if video_file and video_file.filename:
            video_file_path = await _save_upload(video_file, upload_dir)
        if subtitle_file and subtitle_file.filename:
            subtitle_file_path = await _save_upload(subtitle_file, upload_dir)

        _validate_inputs(source_type, url, video_file_path, subtitle_file_path)

        import commands.video_note_commands  # noqa: F401

        command_args = {
            "request_id": request_id,
            "source_type": source_type,
            "notebook_id": notebook_id,
            "title": title,
            "url": url,
            "video_file_path": video_file_path,
            "subtitle_file_path": subtitle_file_path,
            "with_images": with_images,
            "embed": embed,
            "episode_scope": episode_scope,
            "episode_indices": _parse_episode_indices(episode_indices),
            "prompt_preset_key": prompt_preset_key,
            "custom_prompt": custom_prompt,
            "use_custom_only": use_custom_only,
        }
        job_id = await CommandService.submit_command_job(
            "open_notebook",
            "process_video_note",
            command_args,
        )
        return VideoNoteJobResponse(job_id=job_id, request_id=request_id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Failed to create video note job: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/jobs/{job_id}", response_model=VideoNoteJobStatus)
async def get_video_note_job(job_id: str):
    try:
        status = await CommandService.get_command_status(job_id)
        result = status.get("result") or {}
        if isinstance(result, BaseModel):
            result = result.model_dump()
        if not isinstance(result, dict):
            result = {"raw": result}
        return VideoNoteJobStatus(
            job_id=job_id,
            status=status.get("status", "unknown"),
            request_id=result.get("request_id"),
            source_ids=result.get("source_ids") or [],
            note_ids=result.get("note_ids") or [],
            errors=result.get("errors") or [],
            warnings=result.get("warnings") or [],
            progress=status.get("progress"),
            logs=status.get("logs") or result.get("logs") or [],
            result=result,
            error_message=status.get("error_message"),
        )
    except Exception as exc:
        logger.error(f"Failed to fetch video note job {job_id}: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/assets/{request_id}/{filename}")
async def get_video_note_asset(request_id: str, filename: str):
    if not _SAFE_REQUEST_ID_RE.fullmatch(request_id):
        raise HTTPException(status_code=400, detail="Invalid request id")
    safe_name = Path(filename).name
    if safe_name != filename:
        raise HTTPException(status_code=400, detail="Invalid asset filename")
    root = (_video_note_root() / request_id / "screenshots").resolve()
    path = (root / safe_name).resolve()
    if root not in path.parents and path != root:
        raise HTTPException(status_code=400, detail="Invalid asset path")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(path)


async def _save_upload(upload: UploadFile, upload_dir: Path) -> str:
    safe_name = Path(upload.filename or f"upload-{uuid.uuid4()}").name
    target = upload_dir / safe_name
    index = 1
    while target.exists():
        target = upload_dir / f"{target.stem}-{index}{target.suffix}"
        index += 1
    with target.open("wb") as handle:
        while chunk := await upload.read(1024 * 1024):
            handle.write(chunk)
    return str(target)


def _validate_inputs(
    source_type: str,
    url: Optional[str],
    video_file_path: Optional[str],
    subtitle_file_path: Optional[str],
) -> None:
    if source_type == "bilibili" and not url:
        raise HTTPException(status_code=400, detail="url is required for Bilibili tasks")
    if source_type == "video" and not video_file_path:
        raise HTTPException(status_code=400, detail="video_file is required")
    if source_type == "subtitle" and not subtitle_file_path:
        raise HTTPException(status_code=400, detail="subtitle_file is required")


def _parse_episode_indices(value: Optional[str]) -> list[int]:
    if not value:
        return []
    raw = value.strip()
    try:
        decoded = json.loads(raw)
        if isinstance(decoded, list):
            return [int(item) for item in decoded if int(item) > 0]
    except Exception:
        pass
    indices: list[int] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_raw, end_raw = part.split("-", 1)
            start, end = int(start_raw), int(end_raw)
            indices.extend(range(min(start, end), max(start, end) + 1))
        else:
            indices.append(int(part))
    return sorted({index for index in indices if index > 0})
