from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse
from loguru import logger
from pydantic import BaseModel

from api.command_service import CommandService
from api.models import (
    StudyArtifactCreateResponse,
    StudyArtifactJobStatusResponse,
    StudyArtifactRequest,
    StudyArtifactResponse,
    StudyQuizSessionRequest,
    StudyQuizSessionResponse,
)
from open_notebook.command_progress import read_command_runtime
from open_notebook.domain.notebook import Note, Notebook
from open_notebook.domain.study import StudyArtifact, StudyQuizSession
from open_notebook.exceptions import InvalidInputError
from open_notebook.study_tools import (
    ARTIFACT_TITLES,
    normalize_artifact_type,
    render_mermaid_mind_map,
)

router = APIRouter()


def _record_id(value: Any) -> str:
    return str(value) if value is not None else ""


async def _artifact_to_response(artifact: StudyArtifact) -> StudyArtifactResponse:
    runtime = await read_command_runtime(str(artifact.command)) if artifact.command else {}
    return StudyArtifactResponse(
        id=str(artifact.id),
        notebook_id=_record_id(artifact.notebook),
        artifact_type=artifact.artifact_type,
        title=artifact.title,
        status=artifact.status,
        data=artifact.data,
        markdown=artifact.markdown,
        source_count=artifact.source_count,
        note_count=artifact.note_count,
        metadata=artifact.metadata,
        source_refs=artifact.source_refs,
        job_id=str(artifact.command) if artifact.command else None,
        progress=runtime.get("progress"),
        logs=runtime.get("logs") or [],
        error_message=artifact.error_message,
        created=str(artifact.created) if artifact.created else None,
        updated=str(artifact.updated) if artifact.updated else None,
    )


@router.post("/study-artifacts", response_model=StudyArtifactCreateResponse)
async def create_study_artifact(request: StudyArtifactRequest):
    """Queue a mind map, quiz, or Anki-card generation task for a notebook."""
    try:
        notebook = await Notebook.get(request.notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        artifact_type = normalize_artifact_type(request.artifact_type)
        artifact = StudyArtifact(
            notebook=request.notebook_id,
            artifact_type=artifact_type,
            title=ARTIFACT_TITLES[artifact_type],
            status="generating",
            data={},
            markdown=None,
            metadata={
                "difficulty": request.difficulty,
                "language": request.language,
                "question_count": request.question_count,
            },
            source_refs=request.source_ids or [],
            source_count=0,
            note_count=0,
        )
        await artifact.save()

        command_args = {
            "artifact_id": str(artifact.id),
            "notebook_id": request.notebook_id,
            "artifact_type": artifact_type,
            "source_ids": request.source_ids,
            "difficulty": request.difficulty,
            "question_count": request.question_count,
            "language": request.language,
            "include_notes": request.include_notes,
            "model_id": request.model_id,
        }
        job_id = await CommandService.submit_command_job(
            "open_notebook",
            "generate_study_artifact",
            command_args,
        )
        artifact.command = job_id
        await artifact.save()

        return StudyArtifactCreateResponse(
            artifact_id=str(artifact.id),
            job_id=job_id,
            status="generating",
        )
    except HTTPException:
        raise
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error queueing study artifact: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error queueing study artifact: {str(e)}",
        )


@router.get(
    "/notebooks/{notebook_id}/study-artifacts",
    response_model=list[StudyArtifactResponse],
)
async def list_notebook_study_artifacts(notebook_id: str):
    try:
        notebook = await Notebook.get(notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")
        artifacts = await StudyArtifact.list_for_notebook(notebook_id)
        return [await _artifact_to_response(artifact) for artifact in artifacts]
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing study artifacts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/study-artifacts/{artifact_id}", response_model=StudyArtifactResponse)
async def get_study_artifact(artifact_id: str):
    try:
        artifact = await StudyArtifact.get(artifact_id)
        return await _artifact_to_response(artifact)
    except Exception as e:
        logger.error(f"Error fetching study artifact {artifact_id}: {e}")
        raise HTTPException(status_code=404, detail="Study artifact not found")


@router.get(
    "/study-artifacts/jobs/{job_id}",
    response_model=StudyArtifactJobStatusResponse,
)
async def get_study_artifact_job(job_id: str):
    try:
        status = await CommandService.get_command_status(job_id)
        result = status.get("result") or {}
        if isinstance(result, BaseModel):
            result = result.model_dump()
        if not isinstance(result, dict):
            result = {"raw": result}
        return StudyArtifactJobStatusResponse(
            job_id=job_id,
            status=status.get("status", "unknown"),
            artifact_id=result.get("artifact_id"),
            progress=status.get("progress"),
            logs=status.get("logs") or [],
            result=result,
            error_message=status.get("error_message"),
        )
    except Exception as e:
        logger.error(f"Error fetching study job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/study-artifacts/{artifact_id}/quiz-sessions",
    response_model=StudyQuizSessionResponse,
)
async def create_quiz_session(artifact_id: str, request: StudyQuizSessionRequest):
    try:
        artifact = await StudyArtifact.get(artifact_id)
        if artifact.artifact_type != "quiz":
            raise HTTPException(status_code=400, detail="Artifact is not a quiz")

        questions = artifact.data.get("questions")
        if not isinstance(questions, list):
            questions = []

        results: list[dict[str, Any]] = []
        correct_count = 0
        for index, question in enumerate(questions):
            if not isinstance(question, dict):
                continue
            question_id = str(question.get("id") or f"q-{index + 1}")
            selected = request.answers.get(question_id)
            if selected is None:
                selected = request.answers.get(str(index))
            correct_answer = int(question.get("correctAnswer") or 0)
            is_correct = selected == correct_answer
            if is_correct:
                correct_count += 1
            results.append(
                {
                    "question_id": question_id,
                    "selected": selected,
                    "correct_answer": correct_answer,
                    "is_correct": is_correct,
                    "explanation": question.get("explanation") or "",
                }
            )

        total = len(results)
        score = round((correct_count / total) * 100, 2) if total else 0
        session = StudyQuizSession(
            artifact=str(artifact.id),
            notebook=str(artifact.notebook),
            answers=request.answers,
            score=score,
            total_questions=total,
            correct_count=correct_count,
            results=results,
        )
        await session.save()
        return StudyQuizSessionResponse(
            id=str(session.id),
            artifact_id=str(artifact.id),
            score=score,
            total_questions=total,
            correct_count=correct_count,
            results=results,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving quiz session: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/study-artifacts/{artifact_id}/save-as-note")
async def save_study_artifact_as_note(artifact_id: str):
    try:
        artifact = await StudyArtifact.get(artifact_id)
        if artifact.status != "completed" or not artifact.markdown:
            raise HTTPException(status_code=400, detail="Artifact is not ready")
        note = Note(
            title=f"{ARTIFACT_TITLES[artifact.artifact_type]} - {artifact.title}",
            content=artifact.markdown,
            note_type="ai",
        )
        await note.save()
        await note.add_to_notebook(str(artifact.notebook))
        return {"note_id": str(note.id)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving study artifact as note: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/study-artifacts/{artifact_id}/export")
async def export_study_artifact(
    artifact_id: str,
    format: Literal["json", "markdown", "mermaid"] = Query("json"),
):
    try:
        artifact = await StudyArtifact.get(artifact_id)
        if format == "json":
            return JSONResponse(content=artifact.data)
        if format == "mermaid":
            if artifact.artifact_type != "mind_map":
                raise HTTPException(status_code=400, detail="Mermaid export is only available for mind maps")
            return PlainTextResponse(
                render_mermaid_mind_map(artifact.data),
                media_type="text/plain; charset=utf-8",
            )
        return PlainTextResponse(
            artifact.markdown or "",
            media_type="text/markdown; charset=utf-8",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error exporting study artifact: {e}")
        raise HTTPException(status_code=500, detail=str(e))
