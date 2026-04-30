from fastapi import APIRouter, HTTPException
from loguru import logger

from api.models import StudyArtifactRequest, StudyArtifactResponse
from open_notebook.domain.notebook import Note, Notebook
from open_notebook.exceptions import InvalidInputError
from open_notebook.study_tools import (
    ARTIFACT_TITLES,
    build_study_context,
    generate_study_artifact,
)

router = APIRouter()


@router.post("/study-artifacts", response_model=StudyArtifactResponse)
async def create_study_artifact(request: StudyArtifactRequest):
    """Generate a mind map, quiz, or flashcards from a notebook."""
    try:
        notebook = await Notebook.get(request.notebook_id)
        if not notebook:
            raise HTTPException(status_code=404, detail="Notebook not found")

        context, source_count, note_count = await build_study_context(
            notebook_id=request.notebook_id,
            source_ids=request.source_ids,
            include_notes=request.include_notes,
        )

        data, markdown = await generate_study_artifact(
            artifact_type=request.artifact_type,
            context=context,
            difficulty=request.difficulty,
            question_count=request.question_count,
            language=request.language,
            model_id=request.model_id,
        )

        note_id = None
        title = str(data.get("title") or ARTIFACT_TITLES[request.artifact_type])
        if request.save_as_note:
            note = Note(
                title=f"{ARTIFACT_TITLES[request.artifact_type]} - {title}",
                content=markdown,
                note_type="ai",
            )
            await note.save()
            await note.add_to_notebook(request.notebook_id)
            note_id = note.id

        return StudyArtifactResponse(
            artifact_type=request.artifact_type,
            title=title,
            data=data,
            markdown=markdown,
            note_id=note_id,
            source_count=source_count,
            note_count=note_count,
        )
    except HTTPException:
        raise
    except InvalidInputError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating study artifact: {e}")
        raise HTTPException(
            status_code=500, detail=f"Error generating study artifact: {str(e)}"
        )

