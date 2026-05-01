from open_notebook.video_notes.markdown_sanitizer import repair_markdown
from open_notebook.video_notes.transcript import (
    format_timestamp,
    parse_transcript_text,
    render_timestamped_transcript,
    timestamp_to_ms,
)


def test_parse_srt_preserves_timestamps():
    segments = parse_transcript_text(
        """1
00:00:01,000 --> 00:00:03,500
第一句字幕

2
00:00:04,000 --> 00:00:05,000
第二句字幕
"""
    )

    assert len(segments) == 2
    assert segments[0].start_ms == 1000
    assert segments[0].end_ms == 3500
    assert render_timestamped_transcript(segments).splitlines()[0] == (
        "[00:00:01-00:00:03] 第一句字幕"
    )


def test_parse_bracketed_transcript_lines():
    segments = parse_transcript_text("[00:01:02-00:01:05] 关键观点")

    assert len(segments) == 1
    assert segments[0].start_ms == 62_000
    assert segments[0].end_ms == 65_000
    assert segments[0].text == "关键观点"


def test_timestamp_helpers():
    assert timestamp_to_ms("01:02") == 62_000
    assert timestamp_to_ms("01:02:03.250") == 3_723_250
    assert format_timestamp(3_723_250) == "01:02:03"


def test_repair_markdown_strips_outer_markdown_fence():
    repaired = repair_markdown("```markdown\n# 标题\n\n## 小节\n内容\n```")

    assert repaired.startswith("# 标题")
    assert "```markdown" not in repaired
