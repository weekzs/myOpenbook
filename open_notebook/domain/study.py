from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Literal, Optional, Union

from pydantic import ConfigDict, Field, field_validator
from surrealdb import RecordID

from open_notebook.database.repository import ensure_record_id, repo_query
from open_notebook.domain.base import ObjectModel

StudyArtifactStatus = Literal["generating", "completed", "failed"]
StudyArtifactKind = Literal["mind_map", "quiz", "anki"]


class StudyArtifact(ObjectModel):
    table_name: ClassVar[str] = "study_artifact"
    nullable_fields: ClassVar[set[str]] = {"command", "error_message", "markdown"}

    model_config = ConfigDict(arbitrary_types_allowed=True)

    notebook: Union[str, RecordID]
    artifact_type: StudyArtifactKind
    title: str
    status: StudyArtifactStatus = "generating"
    data: Dict[str, Any] = Field(default_factory=dict)
    markdown: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    source_refs: List[str] = Field(default_factory=list)
    source_count: int = 0
    note_count: int = 0
    command: Optional[Union[str, RecordID]] = None
    error_message: Optional[str] = None

    @field_validator("notebook", "command", mode="before")
    @classmethod
    def parse_record_id(cls, value):
        if isinstance(value, str) and value:
            return ensure_record_id(value)
        return value

    def _prepare_save_data(self) -> dict:
        data = super()._prepare_save_data()
        if data.get("notebook") is not None:
            data["notebook"] = ensure_record_id(data["notebook"])
        if data.get("command") is not None:
            data["command"] = ensure_record_id(data["command"])
        return data

    @classmethod
    async def list_for_notebook(cls, notebook_id: str) -> list["StudyArtifact"]:
        rows = await repo_query(
            "SELECT * FROM study_artifact WHERE notebook = $notebook ORDER BY updated DESC",
            {"notebook": ensure_record_id(notebook_id)},
        )
        return [cls(**row) for row in rows]

    async def get_job_detail(self) -> dict[str, Any]:
        if not self.command:
            return {"status": None, "error_message": None}
        try:
            from surreal_commands import get_command_status

            status = await get_command_status(str(self.command))
            if not status:
                return {"status": "unknown", "error_message": None}
            return {
                "status": status.status,
                "result": status.result,
                "error_message": getattr(status, "error_message", None),
            }
        except Exception:
            return {"status": "unknown", "error_message": None}


class StudyQuizSession(ObjectModel):
    table_name: ClassVar[str] = "study_quiz_session"

    model_config = ConfigDict(arbitrary_types_allowed=True)

    artifact: Union[str, RecordID]
    notebook: Union[str, RecordID]
    answers: Dict[str, int] = Field(default_factory=dict)
    score: float = 0
    total_questions: int = 0
    correct_count: int = 0
    results: List[Dict[str, Any]] = Field(default_factory=list)

    @field_validator("artifact", "notebook", mode="before")
    @classmethod
    def parse_record_id(cls, value):
        if isinstance(value, str) and value:
            return ensure_record_id(value)
        return value

    def _prepare_save_data(self) -> dict:
        data = super()._prepare_save_data()
        data["artifact"] = ensure_record_id(data["artifact"])
        data["notebook"] = ensure_record_id(data["notebook"])
        return data
