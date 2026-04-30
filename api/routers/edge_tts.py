from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from open_notebook.edge_tts_service import (
    find_voice,
    generate_edge_tts_preview,
    list_zh_edge_voices,
)

router = APIRouter(prefix="/edge-tts", tags=["edge-tts"])


class EdgeVoiceResponse(BaseModel):
    id: str
    display_name_zh: str
    locale: str
    gender: str
    region: str
    keywords: list[str] = Field(default_factory=list)


class EdgePreviewRequest(BaseModel):
    voice_id: str
    text: str | None = None


@router.get("/voices", response_model=list[EdgeVoiceResponse])
async def get_edge_voices(locale: str = Query("zh")):
    return await list_zh_edge_voices(locale=locale)


@router.post("/preview")
async def preview_edge_voice(request: EdgePreviewRequest):
    voices = await list_zh_edge_voices(locale="zh")
    if not find_voice(voices, request.voice_id):
        raise HTTPException(status_code=400, detail="Unknown Edge voice id")
    try:
        audio = await generate_edge_tts_preview(request.voice_id, request.text)
        return Response(content=audio, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Edge TTS preview failed: {exc}")
