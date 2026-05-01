DEFAULT_VIDEO_NOTE_PROMPT_KEY = "详细笔记（推荐）"


VIDEO_NOTE_PROMPTS: dict[str, str] = {
    DEFAULT_VIDEO_NOTE_PROMPT_KEY: (
        "生成适合长期复习的详细结构化笔记。覆盖核心结论、背景脉络、关键概念、"
        "步骤流程、例子、注意事项和可执行清单。"
    ),
    "简洁要点": (
        "生成高密度要点笔记。只保留最重要的观点、结论和操作步骤，避免冗长解释。"
    ),
    "考试复习": (
        "生成考试复习资料。突出定义、易混点、因果关系、常见考点，并在末尾整理"
        "可背诵的复习提纲。"
    ),
    "代码教程": (
        "生成代码学习笔记。按环境准备、核心代码、运行步骤、错误排查、最佳实践组织内容。"
    ),
    "思维导图式": (
        "生成适合转成思维导图的层级笔记。使用清晰的主题、分支和子要点，层级不要过深。"
    ),
    "实战应用": (
        "生成面向落地执行的实战笔记。提炼适用场景、操作流程、工具选择、风险点和下一步行动。"
    ),
    "自定义": "按用户补充要求生成笔记。",
}


def _render_screenshot_refs(screenshots: list[dict]) -> str:
    lines: list[str] = []
    for index, shot in enumerate(screenshots, start=1):
        timestamp = str(shot.get("timestamp") or "")
        description = str(shot.get("description") or f"关键截图 {index}").replace(
            "\n", " "
        )
        url = str(shot.get("url") or "")
        jump_url = shot.get("jump_url")
        ref = f"![{description}]({url})"
        if jump_url:
            ref += f"  跳转：{jump_url}"
        lines.append(f"{index}. {ref}  时间：{timestamp}")
    return "\n".join(lines)


def build_video_note_prompt(
    title: str,
    prompt_preset_key: str | None,
    custom_prompt: str | None,
    use_custom_only: bool,
    with_images: bool,
    screenshots: list[dict],
) -> str:
    preset_key = prompt_preset_key or DEFAULT_VIDEO_NOTE_PROMPT_KEY
    preset_instruction = VIDEO_NOTE_PROMPTS.get(
        preset_key, VIDEO_NOTE_PROMPTS[DEFAULT_VIDEO_NOTE_PROMPT_KEY]
    )
    custom_instruction = (custom_prompt or "").strip()

    if use_custom_only and custom_instruction:
        style_instruction = custom_instruction
    else:
        style_parts = [preset_instruction]
        if custom_instruction:
            style_parts.append(f"额外要求：{custom_instruction}")
        style_instruction = "\n".join(style_parts)

    image_instruction = ""
    if with_images:
        if screenshots:
            screenshot_refs = _render_screenshot_refs(screenshots)
            image_instruction = (
                "\n6. 这是图文笔记，下面的“可用截图列表”每一行都已经是可直接使用的 Markdown 图片引用。"
                "请把所有图片自然插入到最相关的小节正文中，不能遗漏任何一张；图片下方补一句"
                "“关键画面信息”，说明它对应的知识点，并尽量保留时间戳或跳转链接。\n"
                "可用截图列表：\n"
                f"{screenshot_refs}"
            )
        else:
            image_instruction = (
                "\n6. 当前没有可用截图，不要声称已经看到视频画面。"
            )

    return (
        "你是一个中文学习笔记助手。请基于带时间戳的视频字幕生成结构化 Markdown 笔记。\n"
        f"视频标题：{title}\n"
        f"笔记风格：{style_instruction}\n"
        "硬性要求：\n"
        "1. 保留关键结论、核心概念、操作步骤、例子和易错点。\n"
        "2. 重要观点后附上原始时间范围，例如 [00:01:23-00:01:45]。\n"
        "3. 不要编造字幕中没有的信息。\n"
        "4. 使用清晰的二级/三级标题、列表和短段落。\n"
        "5. 输出必须是 Markdown。"
        f"{image_instruction}"
    )


def list_video_note_prompt_presets() -> list[str]:
    return list(VIDEO_NOTE_PROMPTS.keys())
