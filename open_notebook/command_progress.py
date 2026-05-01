from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from loguru import logger

from open_notebook.database.repository import ensure_record_id, repo_query

MAX_COMMAND_LOGS = 200


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp_percent(value: float | int | None) -> int | None:
    if value is None:
        return None
    try:
        return max(0, min(100, int(round(float(value)))))
    except Exception:
        return None


async def read_command_runtime(command_id: Optional[str]) -> dict[str, Any]:
    if not command_id:
        return {"progress": None, "logs": []}

    try:
        rows = await repo_query(
            "SELECT progress, logs FROM ONLY $command_id",
            {"command_id": ensure_record_id(command_id)},
        )
        if not rows:
            return {"progress": None, "logs": []}
        row = rows[0]
        logs = row.get("logs") if isinstance(row.get("logs"), list) else []
        return {"progress": row.get("progress"), "logs": logs}
    except Exception as exc:
        logger.debug(f"Failed to read command runtime for {command_id}: {exc}")
        return {"progress": None, "logs": []}


async def append_command_log(
    command_id: Optional[str],
    message: str,
    percent: float | int | None = None,
    level: str = "info",
) -> None:
    if not command_id:
        return

    percent_value = _clamp_percent(percent)
    created = _now_iso()
    entry: dict[str, Any] = {
        "time": created,
        "message": message,
        "level": level,
    }
    if percent_value is not None:
        entry["progress"] = percent_value

    try:
        current = await read_command_runtime(command_id)
        logs = current.get("logs") or []
        logs = [*logs, entry][-MAX_COMMAND_LOGS:]

        patch: dict[str, Any] = {"logs": logs}
        if percent_value is not None:
            patch["progress"] = {
                "percent": percent_value,
                "message": message,
                "updated": created,
            }

        await repo_query(
            "UPDATE $command_id MERGE $patch",
            {
                "command_id": ensure_record_id(command_id),
                "patch": patch,
            },
        )
    except Exception as exc:
        logger.debug(f"Failed to append command log for {command_id}: {exc}")
