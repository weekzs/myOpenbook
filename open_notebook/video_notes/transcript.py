from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List

from pydantic import BaseModel, Field, field_validator


class TranscriptSegment(BaseModel):
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)
    text: str

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        return re.sub(r"\s+", " ", (value or "").strip())


_SRT_TIME_RE = re.compile(
    r"(?P<start>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3}|\d{1,2}:\d{2}(?:[,.]\d{1,3})?|\d+(?:[,.]\d+)?)\s*-->\s*"
    r"(?P<end>\d{1,2}:\d{2}:\d{2}[,.]\d{1,3}|\d{1,2}:\d{2}(?:[,.]\d{1,3})?|\d+(?:[,.]\d+)?)"
)
_BRACKETED_TIME_RE = re.compile(
    r"^\s*\[(?P<start>[^\]-]+?)(?:\s*-\s*(?P<end>[^\]]+?))?\]\s*(?P<text>.+?)\s*$"
)
_LEADING_TIME_RE = re.compile(
    r"^\s*(?P<start>\d{1,2}:\d{2}(?::\d{2})?(?:[,.]\d{1,3})?)\s+(?P<text>.+?)\s*$"
)


def timestamp_to_ms(value: str | int | float | None) -> int:
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(float(value) * 1000))

    raw = str(value).strip().replace(",", ".")
    if not raw:
        return 0
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return max(0, int(float(raw) * 1000))

    parts = raw.split(":")
    try:
        if len(parts) == 2:
            minutes = int(parts[0])
            seconds = float(parts[1])
            return max(0, int((minutes * 60 + seconds) * 1000))
        if len(parts) == 3:
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = float(parts[2])
            return max(0, int((hours * 3600 + minutes * 60 + seconds) * 1000))
    except ValueError:
        return 0
    return 0


def format_timestamp(ms: int, include_ms: bool = False) -> str:
    total_ms = max(0, int(ms))
    seconds, milli = divmod(total_ms, 1000)
    minutes, second = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    if include_ms and milli:
        return f"{hours:02d}:{minute:02d}:{second:02d}.{milli:03d}"
    return f"{hours:02d}:{minute:02d}:{second:02d}"


def render_timestamp_range(segment: TranscriptSegment) -> str:
    return f"{format_timestamp(segment.start_ms)}-{format_timestamp(segment.end_ms)}"


def render_timestamped_transcript(segments: Iterable[TranscriptSegment]) -> str:
    lines = []
    for segment in segments:
        text = segment.text.strip()
        if text:
            lines.append(f"[{render_timestamp_range(segment)}] {text}")
    return "\n".join(lines)


def render_srt(segments: Iterable[TranscriptSegment]) -> str:
    blocks = []
    for index, segment in enumerate(segments, 1):
        start = format_timestamp(segment.start_ms, include_ms=True).replace(".", ",")
        end = format_timestamp(segment.end_ms, include_ms=True).replace(".", ",")
        blocks.append(f"{index}\n{start} --> {end}\n{segment.text}")
    return "\n\n".join(blocks)


def parse_transcript_text(text: str) -> List[TranscriptSegment]:
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    if "-->" in normalized:
        return _parse_srt_or_vtt(normalized)
    return _parse_loose_lines(normalized)


def load_transcript_file(path: str | Path, encoding: str = "utf-8") -> List[TranscriptSegment]:
    file_path = Path(path)
    raw = file_path.read_text(encoding=encoding, errors="replace")
    return parse_transcript_text(raw)


def _parse_srt_or_vtt(text: str) -> List[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    current_start: int | None = None
    current_end: int | None = None
    current_text: list[str] = []

    def flush() -> None:
        nonlocal current_start, current_end, current_text
        if current_start is not None and current_end is not None and current_text:
            joined = " ".join(line.strip() for line in current_text if line.strip())
            if joined:
                segments.append(
                    TranscriptSegment(
                        start_ms=current_start,
                        end_ms=max(current_end, current_start),
                        text=joined,
                    )
                )
        current_start = None
        current_end = None
        current_text = []

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line or line.upper().startswith("WEBVTT") or line.startswith("NOTE"):
            flush()
            continue
        if line.isdigit() and current_start is None:
            continue

        match = _SRT_TIME_RE.search(line)
        if match:
            flush()
            current_start = timestamp_to_ms(match.group("start"))
            current_end = timestamp_to_ms(match.group("end"))
            continue

        if current_start is not None:
            current_text.append(_strip_subtitle_tags(line))

    flush()
    return segments


def _parse_loose_lines(text: str) -> List[TranscriptSegment]:
    segments: list[TranscriptSegment] = []
    untimed_index = 0

    for raw_line in text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue

        bracketed = _BRACKETED_TIME_RE.match(line)
        if bracketed:
            start_ms = timestamp_to_ms(bracketed.group("start"))
            end_raw = bracketed.group("end")
            end_ms = timestamp_to_ms(end_raw) if end_raw else start_ms
            segments.append(
                TranscriptSegment(
                    start_ms=start_ms,
                    end_ms=max(end_ms, start_ms),
                    text=bracketed.group("text"),
                )
            )
            continue

        leading = _LEADING_TIME_RE.match(line)
        if leading:
            start_ms = timestamp_to_ms(leading.group("start"))
            segments.append(
                TranscriptSegment(
                    start_ms=start_ms,
                    end_ms=start_ms,
                    text=leading.group("text"),
                )
            )
            continue

        start_ms = untimed_index * 1000
        segments.append(
            TranscriptSegment(start_ms=start_ms, end_ms=start_ms, text=line)
        )
        untimed_index += 1

    return _fill_missing_end_times(segments)


def _fill_missing_end_times(segments: List[TranscriptSegment]) -> List[TranscriptSegment]:
    if not segments:
        return []
    repaired: list[TranscriptSegment] = []
    for index, segment in enumerate(segments):
        end_ms = segment.end_ms
        if end_ms <= segment.start_ms:
            if index + 1 < len(segments) and segments[index + 1].start_ms > segment.start_ms:
                end_ms = segments[index + 1].start_ms
            else:
                end_ms = segment.start_ms + 3000
        repaired.append(
            TranscriptSegment(
                start_ms=segment.start_ms,
                end_ms=end_ms,
                text=segment.text,
            )
        )
    return repaired


def _strip_subtitle_tags(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\{\\.*?\}", "", text)
    return text.strip()
