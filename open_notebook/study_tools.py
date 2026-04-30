import json
import re
from typing import Any, Literal, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from open_notebook.ai.provision import provision_langchain_model
from open_notebook.domain.notebook import Note, Notebook, Source
from open_notebook.exceptions import InvalidInputError
from open_notebook.utils.text_utils import clean_thinking_content, extract_text_content

StudyArtifactType = Literal["mind_map", "quiz", "flashcards"]

ARTIFACT_TITLES: dict[StudyArtifactType, str] = {
    "mind_map": "思维导图",
    "quiz": "测试题",
    "flashcards": "闪卡",
}

MAX_CONTEXT_CHARS = 70_000
MAX_ITEM_CHARS = 18_000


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


def normalize_artifact_data(
    artifact_type: StudyArtifactType, data: dict[str, Any]
) -> dict[str, Any]:
    if artifact_type == "mind_map":
        root = data.get("mind_map") if isinstance(data.get("mind_map"), dict) else data
        return {
            "title": str(root.get("title") or "思维导图"),
            "summary": str(root.get("summary") or ""),
            "source_refs": root.get("source_refs") if isinstance(root.get("source_refs"), list) else [],
            "time_range": str(root.get("time_range") or ""),
            "children": root.get("children") if isinstance(root.get("children"), list) else [],
        }

    if artifact_type == "quiz":
        questions = data.get("questions")
        if not isinstance(questions, list):
            questions = data.get("quiz")
        return {
            "title": str(data.get("title") or "测试题"),
            "questions": questions if isinstance(questions, list) else [],
        }

    cards = data.get("cards")
    if not isinstance(cards, list):
        cards = data.get("flashcards")
    return {
        "title": str(data.get("title") or "闪卡"),
        "cards": cards if isinstance(cards, list) else [],
    }


def source_line(item: dict[str, Any]) -> str:
    refs = item.get("source_refs")
    time_range = item.get("time_range")
    pieces = []
    if isinstance(refs, list) and refs:
        pieces.append("来源：" + ", ".join(str(ref) for ref in refs[:3]))
    if time_range:
        pieces.append(f"时间：{time_range}")
    return "；".join(pieces)


def render_mind_map_node(node: dict[str, Any], depth: int = 0) -> list[str]:
    indent = "  " * depth
    title = str(node.get("title") or "未命名节点")
    summary = str(node.get("summary") or "").strip()
    meta = source_line(node)
    line = f"{indent}- **{title}**"
    if summary:
        line += f"：{summary}"
    if meta:
        line += f"（{meta}）"

    lines = [line]
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            if isinstance(child, dict):
                lines.extend(render_mind_map_node(child, depth + 1))
    return lines


def render_study_markdown(
    artifact_type: StudyArtifactType, data: dict[str, Any]
) -> str:
    if artifact_type == "mind_map":
        lines = [f"# {data.get('title') or '思维导图'}", ""]
        summary = data.get("summary")
        if summary:
            lines.extend([str(summary), ""])
        lines.extend(render_mind_map_node(data))
        return "\n".join(lines).strip()

    if artifact_type == "quiz":
        lines = [f"# {data.get('title') or '测试题'}"]
        for index, question in enumerate(data.get("questions") or [], start=1):
            if not isinstance(question, dict):
                continue
            lines.extend(["", f"## {index}. {question.get('question') or '题目'}"])
            question_type = question.get("type")
            difficulty = question.get("difficulty")
            if question_type or difficulty:
                lines.append(f"- 类型：{question_type or '-'}")
                lines.append(f"- 难度：{difficulty or '-'}")
            options = question.get("options")
            if isinstance(options, list) and options:
                for option_index, option in enumerate(options):
                    letter = chr(ord("A") + option_index)
                    lines.append(f"{letter}. {option}")
            lines.extend(
                [
                    "",
                    f"**答案：** {question.get('answer') or ''}",
                    f"**解析：** {question.get('explanation') or ''}",
                ]
            )
            meta = source_line(question)
            if meta:
                lines.append(f"**依据：** {meta}")
        return "\n".join(lines).strip()

    lines = [f"# {data.get('title') or '闪卡'}"]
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
        tags = card.get("tags")
        if isinstance(tags, list) and tags:
            lines.append("")
            lines.append("标签：" + ", ".join(str(tag) for tag in tags))
        meta = source_line(card)
        if meta:
            lines.append(f"依据：{meta}")
    return "\n".join(lines).strip()


def build_generation_prompt(
    artifact_type: StudyArtifactType,
    difficulty: str,
    question_count: int,
    language: str,
) -> str:
    common = f"""
You generate study materials from the supplied notebook context.
Use {language}. Base every item on the supplied context only.
Preserve source IDs and timestamp ranges when present.
Return valid JSON only. Do not wrap it in Markdown.
Difficulty: {difficulty}.
"""

    if artifact_type == "mind_map":
        return (
            common
            + """
Create a concept mind map with at most 5 top-level branches and at most 4 levels.
Schema:
{
  "title": "string",
  "summary": "string",
  "source_refs": ["source:id"],
  "time_range": "HH:MM:SS-HH:MM:SS or empty",
  "children": [
    {
      "title": "string",
      "summary": "string",
      "source_refs": ["source:id"],
      "time_range": "HH:MM:SS-HH:MM:SS or empty",
      "children": []
    }
  ]
}
"""
        )

    if artifact_type == "quiz":
        return (
            common
            + f"""
Create {question_count} questions. Mix single_choice, multiple_choice, true_false, fill_blank, and short_answer when the context supports it.
Schema:
{{
  "title": "string",
  "questions": [
    {{
      "type": "single_choice | multiple_choice | true_false | fill_blank | short_answer",
      "question": "string",
      "options": ["string"],
      "answer": "string",
      "explanation": "string",
      "difficulty": "easy | medium | hard",
      "source_refs": ["source:id"],
      "time_range": "HH:MM:SS-HH:MM:SS or empty"
    }}
  ]
}}
"""
        )

    return (
        common
        + f"""
Create {question_count} flashcards for key concepts, definitions, procedures, and comparisons.
Schema:
{{
  "title": "string",
  "cards": [
    {{
      "front": "string",
      "back": "string",
      "tags": ["string"],
      "source_refs": ["source:id"],
      "time_range": "HH:MM:SS-HH:MM:SS or empty"
    }}
  ]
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
    system_prompt = build_generation_prompt(
        artifact_type=artifact_type,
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
    parsed = normalize_artifact_data(artifact_type, extract_json_object(raw_output))
    markdown = render_study_markdown(artifact_type, parsed)
    return parsed, markdown

