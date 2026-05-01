from __future__ import annotations

import json
import re
import uuid
from typing import Any, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from open_notebook.ai.provision import provision_langchain_model
from open_notebook.domain.notebook import Note, Notebook, Source
from open_notebook.exceptions import InvalidInputError
from open_notebook.utils.text_utils import clean_thinking_content, extract_text_content

StudyArtifactType = Literal["mind_map", "quiz", "anki", "flashcards"]
StoredStudyArtifactType = Literal["mind_map", "quiz", "anki"]

ARTIFACT_TITLES: dict[StoredStudyArtifactType, str] = {
    "mind_map": "思维导图",
    "quiz": "测试题",
    "anki": "Anki 闪卡",
}

MAX_CONTEXT_CHARS = 70_000
MAX_ITEM_CHARS = 18_000


def normalize_artifact_type(artifact_type: str) -> StoredStudyArtifactType:
    if artifact_type == "flashcards":
        return "anki"
    if artifact_type in {"mind_map", "quiz", "anki"}:
        return artifact_type  # type: ignore[return-value]
    raise InvalidInputError(f"Unsupported study artifact type: {artifact_type}")


def normalize_source_id(source_id: str) -> str:
    return source_id if source_id.startswith("source:") else f"source:{source_id}"


def trim_text(text: str, max_chars: int = MAX_ITEM_CHARS) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    if len(text) <= max_chars:
        return text

    head_len = int(max_chars * 0.45)
    middle_len = int(max_chars * 0.25)
    tail_len = max_chars - head_len - middle_len
    middle_start = max(0, (len(text) // 2) - (middle_len // 2))

    return "\n\n".join(
        [
            text[:head_len].rstrip(),
            "[中间内容已压缩]",
            text[middle_start : middle_start + middle_len].strip(),
            "[末尾内容]",
            text[-tail_len:].lstrip(),
        ]
    )


async def build_study_context(
    notebook_id: str,
    source_ids: Optional[list[str]] = None,
    include_notes: bool = True,
    max_chars: int = MAX_CONTEXT_CHARS,
) -> tuple[str, int, int]:
    notebook = await Notebook.get(notebook_id)
    if not notebook:
        raise InvalidInputError("Notebook not found")

    blocks: list[str] = [
        f"# Notebook\nName: {notebook.name}\nDescription: {notebook.description or ''}"
    ]
    source_count = 0
    note_count = 0

    if source_ids:
        sources: list[Source] = []
        for source_id in source_ids:
            sources.append(await Source.get(normalize_source_id(source_id)))
    else:
        listed_sources = await notebook.get_sources()
        sources = []
        for listed_source in listed_sources:
            if listed_source.id:
                try:
                    sources.append(await Source.get(str(listed_source.id)))
                except Exception:
                    continue

    for source in sources:
        content = source.full_text or ""
        if not content.strip():
            insights = await source.get_insights()
            content = "\n\n".join(insight.content for insight in insights)
        if not content.strip():
            continue

        source_count += 1
        blocks.append(
            "\n".join(
                [
                    f"## Source: {source.title or source.id}",
                    f"ID: {source.id}",
                    f"Topics: {', '.join(source.topics or [])}",
                    trim_text(content),
                ]
            )
        )

    if include_notes:
        listed_notes = await notebook.get_notes()
        for listed_note in listed_notes:
            if not listed_note.id:
                continue
            try:
                note = await Note.get(str(listed_note.id))
            except Exception:
                continue
            if not note.content or not note.content.strip():
                continue
            note_count += 1
            blocks.append(
                "\n".join(
                    [
                        f"## Note: {note.title or note.id}",
                        f"ID: {note.id}",
                        trim_text(note.content, max_chars=8_000),
                    ]
                )
            )

    context = "\n\n---\n\n".join(blocks)
    if len(context) > max_chars:
        context = trim_text(context, max_chars=max_chars)

    if source_count == 0 and note_count == 0:
        raise InvalidInputError("Notebook has no usable source or note content")

    return context, source_count, note_count


def extract_json_object(raw_text: str) -> dict[str, Any]:
    text = clean_thinking_content(raw_text).strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidInputError(f"Model did not return valid JSON: {exc}") from exc

    if not isinstance(parsed, dict):
        raise InvalidInputError("Model returned JSON, but the root value is not an object")
    return parsed


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]


def _node_id(prefix: str = "node") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _normalize_mind_node(raw: dict[str, Any], level: int = 0) -> dict[str, Any]:
    label = raw.get("label") or raw.get("title") or raw.get("name") or "未命名节点"
    summary = raw.get("summary") or raw.get("description") or ""
    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    metadata = {
        **metadata,
        "level": metadata.get("level", level),
        "chunkIds": _string_list(metadata.get("chunkIds") or raw.get("source_refs")),
        "keywords": _string_list(metadata.get("keywords")),
    }
    time_range = raw.get("time_range") or raw.get("timeRange")
    if time_range:
        metadata["timeRange"] = str(time_range)

    children = raw.get("children")
    return {
        "id": str(raw.get("id") or _node_id()),
        "label": str(label),
        "summary": str(summary),
        "metadata": metadata,
        "children": [
            _normalize_mind_node(child, level + 1)
            for child in children
            if isinstance(child, dict)
        ]
        if isinstance(children, list)
        else [],
    }


def _count_nodes(node: dict[str, Any]) -> int:
    return 1 + sum(_count_nodes(child) for child in node.get("children", []))


def _max_depth(node: dict[str, Any], depth: int = 0) -> int:
    children = node.get("children") or []
    if not children:
        return depth
    return max(_max_depth(child, depth + 1) for child in children)


def _answer_to_index(answer: Any, options: list[str]) -> int:
    if isinstance(answer, int) and 0 <= answer < len(options):
        return answer
    if isinstance(answer, str):
        value = answer.strip()
        if len(value) == 1 and value.upper() in {"A", "B", "C", "D"}:
            index = ord(value.upper()) - ord("A")
            if 0 <= index < len(options):
                return index
        for index, option in enumerate(options):
            if value == option or value in option:
                return index
    return 0


def _normalize_question(raw: dict[str, Any], index: int) -> dict[str, Any]:
    options = [str(option) for option in raw.get("options", []) if str(option).strip()]
    if len(options) < 4:
        options = (options + ["选项 A", "选项 B", "选项 C", "选项 D"])[:4]
    elif len(options) > 4:
        options = options[:4]

    correct = raw.get("correctAnswer")
    if correct is None:
        correct = raw.get("correct_option")
    if correct is None:
        correct = raw.get("answer")

    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    metadata = {
        **metadata,
        "chunkIds": _string_list(metadata.get("chunkIds") or raw.get("source_refs")),
    }
    time_range = raw.get("time_range") or raw.get("timeRange")
    if time_range:
        metadata["timeRange"] = str(time_range)

    return {
        "id": str(raw.get("id") or f"q-{index}"),
        "questionText": str(raw.get("questionText") or raw.get("question") or "未命名题目"),
        "options": options,
        "correctAnswer": _answer_to_index(correct, options),
        "explanation": str(raw.get("explanation") or ""),
        "hints": _string_list(raw.get("hints")),
        "metadata": metadata,
    }


def _normalize_card(raw: dict[str, Any], index: int) -> dict[str, Any]:
    metadata = raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {}
    metadata = {
        **metadata,
        "chunkIds": _string_list(metadata.get("chunkIds") or raw.get("source_refs")),
        "difficulty": metadata.get("difficulty") or raw.get("difficulty") or "medium",
    }
    time_range = raw.get("time_range") or raw.get("timeRange")
    if time_range:
        metadata["timeRange"] = str(time_range)
    return {
        "id": str(raw.get("id") or f"card-{index}"),
        "type": str(raw.get("type") or "basic"),
        "front": str(raw.get("front") or raw.get("question") or ""),
        "back": str(raw.get("back") or raw.get("answer") or ""),
        "tags": _string_list(raw.get("tags")),
        "metadata": metadata,
    }


def normalize_artifact_data(
    artifact_type: StudyArtifactType, data: dict[str, Any]
) -> dict[str, Any]:
    normalized_type = normalize_artifact_type(artifact_type)

    if normalized_type == "mind_map":
        raw_root = data.get("rootNode")
        if not isinstance(raw_root, dict):
            raw_root = data.get("mind_map") if isinstance(data.get("mind_map"), dict) else data
        root = _normalize_mind_node(raw_root)
        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        return {
            "title": str(data.get("title") or root.get("label") or "思维导图"),
            "rootNode": root,
            "metadata": {
                **metadata,
                "totalNodes": metadata.get("totalNodes") or _count_nodes(root),
                "maxDepth": metadata.get("maxDepth") or _max_depth(root),
            },
        }

    if normalized_type == "quiz":
        raw_questions = data.get("questions")
        if not isinstance(raw_questions, list):
            raw_questions = data.get("quiz") if isinstance(data.get("quiz"), list) else []
        questions = [
            _normalize_question(question, index)
            for index, question in enumerate(raw_questions, start=1)
            if isinstance(question, dict)
        ]
        return {
            "title": str(data.get("title") or "测试题"),
            "questions": questions,
            "metadata": {
                **(data.get("metadata") if isinstance(data.get("metadata"), dict) else {}),
                "totalQuestions": len(questions),
            },
        }

    raw_cards = data.get("cards")
    if not isinstance(raw_cards, list):
        raw_cards = data.get("flashcards") if isinstance(data.get("flashcards"), list) else []
    cards = [
        _normalize_card(card, index)
        for index, card in enumerate(raw_cards, start=1)
        if isinstance(card, dict)
    ]
    return {
        "title": str(data.get("title") or "Anki 闪卡"),
        "cards": cards,
        "metadata": {
            **(data.get("metadata") if isinstance(data.get("metadata"), dict) else {}),
            "totalCards": len(cards),
        },
    }


def _source_line(metadata: dict[str, Any]) -> str:
    refs = _string_list(metadata.get("chunkIds"))
    pieces = []
    if refs:
        pieces.append("来源：" + ", ".join(refs[:3]))
    if metadata.get("timeRange"):
        pieces.append(f"时间：{metadata['timeRange']}")
    return "；".join(pieces)


def render_mind_map_node(node: dict[str, Any], depth: int = 0) -> list[str]:
    indent = "  " * depth
    label = str(node.get("label") or "未命名节点")
    summary = str(node.get("summary") or "").strip()
    meta = _source_line(node.get("metadata") or {})
    line = f"{indent}- **{label}**"
    if summary:
        line += f"：{summary}"
    if meta:
        line += f"（{meta}）"

    lines = [line]
    for child in node.get("children") or []:
        if isinstance(child, dict):
            lines.extend(render_mind_map_node(child, depth + 1))
    return lines


def render_mermaid_mind_map(data: dict[str, Any]) -> str:
    root = data.get("rootNode") if isinstance(data.get("rootNode"), dict) else data
    lines = ["mindmap"]

    def walk(node: dict[str, Any], depth: int = 1) -> None:
        label = str(node.get("label") or "未命名节点").replace('"', "'")
        lines.append(f"{'  ' * depth}{label}")
        for child in node.get("children") or []:
            if isinstance(child, dict):
                walk(child, depth + 1)

    walk(root)
    return "\n".join(lines)


def render_study_markdown(
    artifact_type: StudyArtifactType, data: dict[str, Any]
) -> str:
    normalized_type = normalize_artifact_type(artifact_type)

    if normalized_type == "mind_map":
        title = data.get("title") or "思维导图"
        root = data.get("rootNode") if isinstance(data.get("rootNode"), dict) else data
        lines = [f"# {title}", ""]
        lines.extend(render_mind_map_node(root))
        lines.extend(["", "## Mermaid", "", "```mermaid", render_mermaid_mind_map(data), "```"])
        return "\n".join(lines).strip()

    if normalized_type == "quiz":
        lines = [f"# {data.get('title') or '测试题'}"]
        for index, question in enumerate(data.get("questions") or [], start=1):
            if not isinstance(question, dict):
                continue
            options = question.get("options") if isinstance(question.get("options"), list) else []
            correct_index = int(question.get("correctAnswer") or 0)
            answer = options[correct_index] if 0 <= correct_index < len(options) else ""
            lines.extend(["", f"## {index}. {question.get('questionText') or '题目'}"])
            for option_index, option in enumerate(options):
                letter = chr(ord("A") + option_index)
                lines.append(f"{letter}. {option}")
            lines.extend(
                [
                    "",
                    f"**答案：** {chr(ord('A') + correct_index)}. {answer}",
                    f"**解析：** {question.get('explanation') or ''}",
                ]
            )
            meta = _source_line(question.get("metadata") or {})
            if meta:
                lines.append(f"**依据：** {meta}")
        return "\n".join(lines).strip()

    lines = [f"# {data.get('title') or 'Anki 闪卡'}"]
    for index, card in enumerate(data.get("cards") or [], start=1):
        if not isinstance(card, dict):
            continue
        lines.extend(
            [
                "",
                f"## 卡片 {index}",
                "",
                "**正面**",
                "",
                str(card.get("front") or ""),
                "",
                "**背面**",
                "",
                str(card.get("back") or ""),
            ]
        )
        tags = _string_list(card.get("tags"))
        if tags:
            lines.append("")
            lines.append("标签：" + ", ".join(tags))
        meta = _source_line(card.get("metadata") or {})
        if meta:
            lines.append(f"依据：{meta}")
    return "\n".join(lines).strip()


def build_generation_prompt(
    artifact_type: StudyArtifactType,
    difficulty: str,
    question_count: int,
    language: str,
) -> str:
    normalized_type = normalize_artifact_type(artifact_type)
    common = f"""
You generate interactive study materials from the supplied notebook context.
Use {language}. Base every item on the supplied context only.
Preserve source IDs and timestamp ranges when present.
Return valid JSON only. Do not wrap it in Markdown.
Difficulty: {difficulty}.
"""

    if normalized_type == "mind_map":
        return (
            common
            + """
Create a KnowNote-style concept mind map with concise labels.
Use at most 5 top-level branches and at most 4 levels.
Schema:
{
  "title": "string",
  "rootNode": {
    "id": "root",
    "label": "string, <= 12 Chinese chars when Chinese",
    "summary": "string",
    "metadata": { "level": 0, "chunkIds": ["source:id"], "keywords": ["string"], "timeRange": "HH:MM:SS-HH:MM:SS or empty" },
    "children": []
  },
  "metadata": { "totalNodes": 0, "maxDepth": 0 }
}
"""
        )

    if normalized_type == "quiz":
        return (
            common
            + f"""
Create {question_count} single-choice questions. Every question must have exactly 4 plausible options.
Schema:
{{
  "title": "string",
  "questions": [
    {{
      "id": "q-1",
      "questionText": "string",
      "options": ["A", "B", "C", "D"],
      "correctAnswer": 0,
      "explanation": "string",
      "hints": ["string"],
      "metadata": {{ "chunkIds": ["source:id"], "timeRange": "HH:MM:SS-HH:MM:SS or empty" }}
    }}
  ],
  "metadata": {{ "totalQuestions": {question_count} }}
}}
"""
        )

    return (
        common
        + f"""
Create {question_count} Anki-style basic flashcards for key concepts, definitions, procedures, and comparisons.
Schema:
{{
  "title": "string",
  "cards": [
    {{
      "id": "card-1",
      "type": "basic",
      "front": "string",
      "back": "string",
      "tags": ["string"],
      "metadata": {{ "chunkIds": ["source:id"], "difficulty": "medium", "timeRange": "HH:MM:SS-HH:MM:SS or empty" }}
    }}
  ],
  "metadata": {{ "totalCards": {question_count} }}
}}
"""
    )


async def generate_study_artifact(
    artifact_type: StudyArtifactType,
    context: str,
    difficulty: str = "medium",
    question_count: int = 10,
    language: str = "zh-CN",
    model_id: Optional[str] = None,
) -> tuple[dict[str, Any], str]:
    normalized_type = normalize_artifact_type(artifact_type)
    system_prompt = build_generation_prompt(
        artifact_type=normalized_type,
        difficulty=difficulty,
        question_count=question_count,
        language=language,
    )
    payload = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=context),
    ]
    model = await provision_langchain_model(
        str(payload),
        model_id,
        "transformation",
        max_tokens=6000,
    )
    response = await model.ainvoke(payload)
    raw_output = clean_thinking_content(extract_text_content(response.content))
    parsed = normalize_artifact_data(normalized_type, extract_json_object(raw_output))
    markdown = render_study_markdown(normalized_type, parsed)
    return parsed, markdown
