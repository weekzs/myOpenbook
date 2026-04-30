import pytest

from open_notebook.exceptions import InvalidInputError
from open_notebook.study_tools import (
    extract_json_object,
    normalize_artifact_data,
    render_study_markdown,
    trim_text,
)


def test_extract_json_object_from_fenced_output():
    output = """
    Here is the result:
    ```json
    {"title": "测试", "questions": []}
    ```
    """

    assert extract_json_object(output) == {"title": "测试", "questions": []}


def test_extract_json_object_rejects_invalid_json():
    with pytest.raises(InvalidInputError):
        extract_json_object("not json")


def test_render_quiz_markdown_includes_answers_and_sources():
    data = normalize_artifact_data(
        "quiz",
        {
            "title": "章节测试",
            "questions": [
                {
                    "type": "single_choice",
                    "question": "核心概念是什么？",
                    "options": ["A", "B"],
                    "answer": "A",
                    "explanation": "来自原文。",
                    "difficulty": "easy",
                    "source_refs": ["source:abc"],
                    "time_range": "00:01:00-00:02:00",
                }
            ],
        },
    )

    markdown = render_study_markdown("quiz", data)

    assert "# 章节测试" in markdown
    assert "**答案：** A" in markdown
    assert "source:abc" in markdown
    assert "00:01:00-00:02:00" in markdown


def test_trim_text_keeps_head_middle_and_tail():
    text = "0123456789" * 100
    trimmed = trim_text(text, max_chars=100)

    assert len(trimmed) > 100
    assert "[中间内容已压缩]" in trimmed
    assert "[末尾内容]" in trimmed
    assert trimmed.startswith("012345")
    assert trimmed.endswith("456789")

