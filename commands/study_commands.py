from __future__ import annotations

from typing import Any, Optional

from loguru import logger
from surreal_commands import CommandInput, CommandOutput, command

from open_notebook.command_progress import append_command_log
from open_notebook.domain.study import StudyArtifact
from open_notebook.study_tools import (
    ARTIFACT_TITLES,
    build_study_context,
    generate_study_artifact,
    normalize_artifact_type,
)


class StudyArtifactGenerationInput(CommandInput):
    artifact_id: str
    notebook_id: str
    artifact_type: str
    source_ids: Optional[list[str]] = None
    difficulty: str = "medium"
    question_count: int = 10
    language: str = "zh-CN"
    include_notes: bool = True
    model_id: Optional[str] = None


class StudyArtifactGenerationOutput(CommandOutput):
    success: bool
    artifact_id: str
    artifact_type: str
    title: str
    source_count: int = 0
    note_count: int = 0
    error_message: Optional[str] = None


@command("generate_study_artifact", app="open_notebook", retry={"max_attempts": 1})
async def generate_study_artifact_command(
    input_data: StudyArtifactGenerationInput,
) -> StudyArtifactGenerationOutput:
    command_id = (
        str(input_data.execution_context.command_id)
        if input_data.execution_context
        else None
    )
    normalized_type = normalize_artifact_type(input_data.artifact_type)

    try:
        artifact = await StudyArtifact.get(input_data.artifact_id)
        if command_id and not artifact.command:
            artifact.command = command_id
            await artifact.save()

        await append_command_log(
            command_id,
            f"开始生成{ARTIFACT_TITLES[normalized_type]}",
            5,
        )

        await append_command_log(command_id, "正在汇总笔记本内容", 15)
        context, source_count, note_count = await build_study_context(
            notebook_id=input_data.notebook_id,
            source_ids=input_data.source_ids,
            include_notes=input_data.include_notes,
        )

        await append_command_log(command_id, "正在调用模型生成结构化学习材料", 35)
        data, markdown = await generate_study_artifact(
            artifact_type=normalized_type,
            context=context,
            difficulty=input_data.difficulty,
            question_count=input_data.question_count,
            language=input_data.language,
            model_id=input_data.model_id,
        )

        await append_command_log(command_id, "正在保存学习条目", 85)
        artifact.title = str(data.get("title") or ARTIFACT_TITLES[normalized_type])
        artifact.status = "completed"
        artifact.data = data
        artifact.markdown = markdown
        artifact.metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        artifact.source_count = source_count
        artifact.note_count = note_count
        artifact.error_message = None
        await artifact.save()

        await append_command_log(command_id, "学习材料生成完成", 100)
        return StudyArtifactGenerationOutput(
            success=True,
            artifact_id=str(artifact.id),
            artifact_type=normalized_type,
            title=artifact.title,
            source_count=source_count,
            note_count=note_count,
        )

    except Exception as exc:
        logger.error(f"Study artifact generation failed: {exc}")
        logger.exception(exc)
        error_message = str(exc)
        try:
            artifact = await StudyArtifact.get(input_data.artifact_id)
            artifact.status = "failed"
            artifact.error_message = error_message
            await artifact.save()
        except Exception as save_exc:
            logger.warning(f"Failed to mark study artifact as failed: {save_exc}")
        await append_command_log(
            command_id,
            f"学习材料生成失败：{error_message}",
            100,
            level="error",
        )
        raise
