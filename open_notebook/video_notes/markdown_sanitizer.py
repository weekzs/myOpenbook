"""Markdown repair helpers adapted from myAuto."""

from __future__ import annotations

import re

SECTION_LABELS = (
    "目标",
    "操作步骤",
    "关键设置",
    "结果检查",
    "常见问题",
    "注意事项",
    "前提条件",
    "适用场景",
    "判断依据",
    "测试维度",
    "核心结论",
    "优势",
    "短板",
    "优缺点",
    "能力边界",
    "选型建议",
    "排错方式",
    "失败原因",
    "解决思路",
    "背景",
    "关键过程",
    "因果关系",
    "论证结构",
    "概念辨析",
    "案例说明",
    "落地建议",
    "核心技巧",
    "核心知识点",
    "知识点关系",
    "关键见解",
    "原因分析",
    "解决方法",
    "结果",
    "总结",
)

_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
_SECTION_LABEL_RE = re.compile(
    rf"^(\s*)({'|'.join(re.escape(label) for label in SECTION_LABELS)})[：:]\s*(.*)$"
)
_MID_SECTION_LABEL_RE = re.compile(
    rf"(?<![\n#.、\d])\s+({'|'.join(re.escape(label) for label in SECTION_LABELS)})[：:]\s*"
)
_LIST_LINE_RE = re.compile(r"^\s*(?:[-*+]\s+|\d+[.、]\s+)")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
_HEADING_LINE_RE = re.compile(r"^(\s*)(#{1,6})(?:\s+(.*?))?\s*$")


def repair_markdown(markdown_text: str) -> str:
    text = (markdown_text or "").replace("\r\n", "\n").replace("\r", "\n")
    text = _strip_outer_markdown_fence(text)
    text = _normalize_inline_fence_positions(text)
    text = _repair_unclosed_fenced_code_blocks(text)
    text = _normalize_markdown_spacing(text)
    text = _repair_markdown_headings(text)
    text = _repair_unclosed_fenced_code_blocks(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _strip_outer_markdown_fence(text: str) -> str:
    lines = text.split("\n")
    first_index = next((index for index, line in enumerate(lines) if line.strip()), None)
    if first_index is None:
        return text

    match = _FENCE_RE.match(lines[first_index])
    if not match:
        return text

    language = (match.group(3) or "").strip().lower()
    if language not in {"markdown", "md"}:
        return text

    marker = match.group(2)
    fence_char = marker[0]
    fence_len = len(marker)
    without_opening = lines[:first_index] + lines[first_index + 1 :]
    last_index = next(
        (index for index in range(len(without_opening) - 1, -1, -1) if without_opening[index].strip()),
        None,
    )
    if last_index is not None and _is_closing_fence(
        without_opening[last_index], fence_char, fence_len
    ):
        without_opening.pop(last_index)
    return "\n".join(without_opening)


def _normalize_inline_fence_positions(text: str) -> str:
    normalized: list[str] = []
    fence_with_prefix = re.compile(r"(`{3,}|~{3,})([A-Za-z0-9_.+-]*)[ \t]*(.*)$")
    fence_at_start = re.compile(
        r"^(\s*)(`{3,}|~{3,})([A-Za-z0-9_.+-]*)[ \t]+(.+)$"
    )
    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            start_match = fence_at_start.match(line)
            if start_match:
                indent, marker, language, rest = start_match.groups()
                normalized.append(f"{indent}{marker}{language}")
                normalized.append(rest.rstrip())
            else:
                normalized.append(line)
            continue
        inline_match = fence_with_prefix.search(line)
        if not inline_match:
            normalized.append(line)
            continue
        prefix = line[: inline_match.start()].rstrip()
        marker, language, rest = inline_match.groups()
        if prefix:
            normalized.append(prefix)
        normalized.append(f"{marker}{language}")
        if rest.strip():
            normalized.append(rest.strip())
    return "\n".join(normalized)


def _repair_unclosed_fenced_code_blocks(text: str) -> str:
    lines = text.split("\n")
    output = []
    in_fence = False
    fence_char = "`"
    fence_len = 3
    language = ""
    block_nonblank = 0
    prev_nonblank = ""
    for index, line in enumerate(lines):
        if not in_fence:
            match = _FENCE_RE.match(line)
            if match:
                marker = match.group(2)
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                language = (match.group(3) or "").strip().lower()
                block_nonblank = 0
                prev_nonblank = ""
            output.append(line)
            continue
        if _is_closing_fence(line, fence_char, fence_len):
            output.append(line)
            in_fence = False
            continue
        if _should_close_fence_before_line(
            line=line,
            prev_nonblank=prev_nonblank,
            language=language,
            block_nonblank=block_nonblank,
            all_lines=lines,
            index=index,
        ):
            output.append(fence_char * fence_len)
            output.append("")
            in_fence = False
            output.append(line)
            continue
        output.append(line)
        if line.strip():
            block_nonblank += 1
            prev_nonblank = line.strip()
    if in_fence:
        if output and output[-1].strip():
            output.append("")
        output.append(fence_char * fence_len)
    return "\n".join(output)


def _is_closing_fence(line: str, fence_char: str, fence_len: int) -> bool:
    stripped = line.strip()
    if not stripped.startswith(fence_char * fence_len):
        return False
    return all(ch == fence_char for ch in stripped)


def _should_close_fence_before_line(
    line: str,
    prev_nonblank: str,
    language: str,
    block_nonblank: int,
    all_lines: list[str],
    index: int,
) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if not _looks_like_markdown_boundary(stripped):
        return False
    if _block_looks_complete(prev_nonblank, language):
        return True
    return block_nonblank >= 3 and _next_lines_look_like_prose(all_lines, index)


def _looks_like_markdown_boundary(stripped: str) -> bool:
    if _HEADING_RE.match(stripped):
        return True
    if _SECTION_LABEL_RE.match(stripped):
        return True
    if re.match(r"^\*\*[^*：:]{1,24}[：:]\*\*", stripped):
        return True
    if re.match(r"^(?:\d+[.、]\s+|[-*+]\s+)(?:[\u4e00-\u9fffQA])", stripped):
        return True
    return bool(re.match(r"^[QA][：:]\s+", stripped, flags=re.IGNORECASE))


def _block_looks_complete(prev_nonblank: str, language: str) -> bool:
    if not prev_nonblank:
        return False
    lowered = prev_nonblank.lower()
    if lowered.endswith(("</script>", "</style>", "</html>")):
        return True
    if prev_nonblank.endswith((";", "}", ")", "});", "})();")):
        return True
    if language in {"javascript", "js", "typescript", "ts", "html"}:
        return not prev_nonblank.endswith((",", "\\", "(", "{", "[", "="))
    return False


def _next_lines_look_like_prose(all_lines: list[str], index: int) -> bool:
    window = [line.strip() for line in all_lines[index : index + 4] if line.strip()]
    if not window:
        return False
    prose_hits = sum(
        1
        for line in window
        if _looks_like_markdown_boundary(line)
        or re.search(r"[\u4e00-\u9fff].*[。；：:]", line)
    )
    return prose_hits >= 1


def _normalize_markdown_spacing(text: str) -> str:
    lines = text.split("\n")
    output: list[str] = []
    chunk: list[str] = []
    in_fence = False
    fence_char = "`"
    fence_len = 3

    def flush_chunk() -> None:
        if not chunk:
            return
        normalized = _normalize_markdown_text_chunk("\n".join(chunk))
        output.extend(normalized.split("\n"))
        chunk.clear()

    for line in lines:
        if not in_fence:
            match = _FENCE_RE.match(line)
            if match:
                flush_chunk()
                marker = match.group(2)
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                output.append(line)
            else:
                chunk.append(line)
            continue
        output.append(line)
        if _is_closing_fence(line, fence_char, fence_len):
            in_fence = False
    flush_chunk()
    return "\n".join(output)


def _normalize_markdown_text_chunk(chunk: str) -> str:
    chunk = re.sub(r"[ \t]+$", "", chunk, flags=re.MULTILINE)
    chunk = _MID_SECTION_LABEL_RE.sub(lambda m: f"\n\n{m.group(1)}： ", chunk)
    chunk = re.sub(
        r"(?<!\n)\s+(\d+[.、]\s+(?=[\u4e00-\u9fffA-Za-z]))",
        r"\n\1",
        chunk,
    )
    chunk = re.sub(
        r"(?<!\n)\s+([-*+]\s+(?=(?:Q[：:]|A[：:]|[\u4e00-\u9fff])))",
        r"\n\1",
        chunk,
    )
    expanded_lines: list[str] = []
    for line in chunk.split("\n"):
        line = _bold_section_label(line)
        expanded_lines.append(line.rstrip())
    spaced_lines: list[str] = []
    for line in expanded_lines:
        stripped = line.strip()
        previous = _previous_nonblank(spaced_lines)
        if stripped and previous and _needs_blank_before(stripped, previous):
            if spaced_lines and spaced_lines[-1].strip():
                spaced_lines.append("")
        spaced_lines.append(line)
    return "\n".join(spaced_lines)


def _repair_markdown_headings(text: str) -> str:
    output: list[str] = []
    for line in text.split("\n"):
        match = _HEADING_LINE_RE.match(line)
        if not match:
            output.append(line.rstrip())
            continue
        indent, hashes, raw_title = match.groups()
        title = re.sub(r"\s+", " ", (raw_title or "").strip())
        if not title:
            continue
        output.append(f"{indent}{hashes} {title}".rstrip())
    return "\n".join(output)


def _bold_section_label(line: str) -> str:
    match = _SECTION_LABEL_RE.match(line)
    if not match:
        return line
    indent, label, rest = match.groups()
    return f"{indent}**{label}：** {rest.strip()}".rstrip()


def _previous_nonblank(lines: list[str]) -> str:
    for line in reversed(lines):
        if line.strip():
            return line.strip()
    return ""


def _needs_blank_before(stripped: str, previous: str) -> bool:
    if _HEADING_RE.match(stripped):
        return not _HEADING_RE.match(previous)
    if re.match(r"^\*\*[^*]+[：:]\*\*", stripped):
        return not _HEADING_RE.match(previous)
    if _LIST_LINE_RE.match(stripped):
        return not _LIST_LINE_RE.match(previous)
    if stripped.startswith("|") and "|" in stripped[1:]:
        return not previous.startswith("|")
    return False
