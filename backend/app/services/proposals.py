from __future__ import annotations

from datetime import UTC, datetime
import re
from typing import Any

from fastapi import HTTPException, status

from app.repositories.run_repository import get_run_record, update_run_record
from app.schemas.questions import RunDetailResponse
from app.services.tool_adapters import (
    ADAPTER_CONTRACT_VERSION,
    ToolExecutionRequest,
    execute_tool_action,
)


DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RANGE_PATTERN = re.compile(r"^\d{2}:\d{2}-\d{2}:\d{2}$")
ALIAS_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")
PRIORITIES = {"Low", "Medium", "High"}


def _iso_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _normalize_list(values: Any) -> list[str]:
    if isinstance(values, list):
        items = values
    elif values in (None, ""):
        items = []
    else:
        items = str(values).splitlines()
    return [item.strip() for item in items if item and item.strip()]


def _validate_alias_or_email(value: str) -> bool:
    return "@" in value or bool(ALIAS_PATTERN.match(value))


def _infer_list_item_sources(
    key: str,
    previous_payload: dict[str, Any],
    previous_field_sources: dict[str, str],
    previous_list_item_sources: dict[str, list[str]],
    current_values: list[str],
) -> list[str]:
    previous_values = previous_payload.get(key)
    if not isinstance(previous_values, list):
        previous_values = []

    fallback_source = str(previous_field_sources.get(key, "default"))
    previous_sources = list(previous_list_item_sources.get(key, []))
    if len(previous_sources) < len(previous_values):
        previous_sources.extend(
            [fallback_source] * (len(previous_values) - len(previous_sources))
        )

    available_sources: dict[str, list[str]] = {}
    for index, value in enumerate(previous_values):
        normalized_value = str(value)
        available_sources.setdefault(normalized_value, []).append(previous_sources[index])

    resolved_sources: list[str] = []
    for value in current_values:
        normalized_value = str(value)
        matched_sources = available_sources.get(normalized_value)
        if matched_sources:
            resolved_sources.append(matched_sources.pop(0))
        else:
            resolved_sources.append("user_edited")

    return resolved_sources


def _validate_action_payload(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    if tool_name == "create_helpdesk_ticket":
        category = _normalize_text(payload.get("category"))
        title = _normalize_text(payload.get("title"))
        description = _normalize_text(payload.get("description"))
        priority = _normalize_text(payload.get("priority")) or "Medium"
        if not category:
            raise HTTPException(status_code=422, detail="Ticket category is required.")
        if not 10 <= len(title) <= 120:
            raise HTTPException(
                status_code=422,
                detail="Ticket title must be between 10 and 120 characters.",
            )
        if not 20 <= len(description) <= 1000:
            raise HTTPException(
                status_code=422,
                detail="Ticket description must be between 20 and 1000 characters.",
            )
        if priority not in PRIORITIES:
            raise HTTPException(
                status_code=422,
                detail="Ticket priority must be Low, Medium, or High.",
            )
        return {
            "category": category,
            "title": title,
            "description": description,
            "priority": priority,
        }

    if tool_name == "draft_email":
        recipient = _normalize_text(payload.get("recipient"))
        subject = _normalize_text(payload.get("subject"))
        body = _normalize_text(payload.get("body"))
        if not recipient or not _validate_alias_or_email(recipient):
            raise HTTPException(status_code=422, detail="Email recipient must be a valid alias or email.")
        if not 5 <= len(subject) <= 120:
            raise HTTPException(status_code=422, detail="Email subject must be between 5 and 120 characters.")
        if not 20 <= len(body) <= 2000:
            raise HTTPException(status_code=422, detail="Email body must be between 20 and 2000 characters.")
        return {"recipient": recipient, "subject": subject, "body": body}

    if tool_name == "create_calendar_event":
        title = _normalize_text(payload.get("title"))
        date = _normalize_text(payload.get("date"))
        time_range = _normalize_text(payload.get("time_range"))
        attendees = _normalize_list(payload.get("attendees"))
        notes = _normalize_text(payload.get("notes"))
        if not 5 <= len(title) <= 120:
            raise HTTPException(status_code=422, detail="Event title must be between 5 and 120 characters.")
        if not DATE_PATTERN.match(date):
            raise HTTPException(status_code=422, detail="Event date must use YYYY-MM-DD.")
        if not TIME_RANGE_PATTERN.match(time_range):
            raise HTTPException(status_code=422, detail="Event time_range must use HH:MM-HH:MM.")
        if len(notes) > 1000:
            raise HTTPException(status_code=422, detail="Event notes must be 1000 characters or fewer.")
        invalid_attendees = [attendee for attendee in attendees if not _validate_alias_or_email(attendee)]
        if invalid_attendees:
            raise HTTPException(status_code=422, detail="Every attendee must be a valid alias or email.")
        return {
            "title": title,
            "date": date,
            "time_range": time_range,
            "attendees": attendees,
            "notes": notes,
        }

    if tool_name == "create_checklist":
        title = _normalize_text(payload.get("title"))
        items = _normalize_list(payload.get("items"))
        if not 5 <= len(title) <= 120:
            raise HTTPException(status_code=422, detail="Checklist title must be between 5 and 120 characters.")
        if not 1 <= len(items) <= 8:
            raise HTTPException(status_code=422, detail="Checklist must contain between 1 and 8 items.")
        if any(not 3 <= len(item) <= 120 for item in items):
            raise HTTPException(status_code=422, detail="Each checklist item must be between 3 and 120 characters.")
        return {"title": title, "items": items}

    raise HTTPException(
        status_code=422,
        detail=f"Unsupported tool '{tool_name}' for action editing.",
    )


def normalize_action_payload_for_tool(
    tool_name: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    return _validate_action_payload(tool_name, payload)


def _load_editable_run(run_id: str) -> dict[str, Any]:
    record = get_run_record(run_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if record["action_proposal"] is None:
        raise HTTPException(status_code=409, detail="This run does not have an editable action proposal.")
    if record["proposal_status"] == "rejected":
        raise HTTPException(status_code=409, detail="Rejected proposals cannot be reopened in this MVP.")
    if record["proposal_status"] == "executed":
        raise HTTPException(status_code=409, detail="Executed proposals are read-only.")
    return record


def update_action_draft(run_id: str, draft_payload: dict[str, Any]) -> RunDetailResponse:
    record = _load_editable_run(run_id)
    action_proposal = dict(record["action_proposal"])
    previous_payload = dict(action_proposal.get("draft_payload", {}))
    previous_sources = dict(action_proposal.get("draft_field_sources", {}))
    previous_list_item_sources = dict(
        action_proposal.get("draft_list_item_sources", {})
    )
    normalized_payload = _validate_action_payload(
        action_proposal["tool_name"], draft_payload
    )
    updated_at = _iso_timestamp()
    next_revision = int(action_proposal["proposal_revision"]) + 1
    updated_sources = {
        key: (
            "user_edited"
            if previous_payload.get(key) != value
            else previous_sources.get(key, "default")
        )
        for key, value in normalized_payload.items()
    }
    updated_list_item_sources = {
        key: _infer_list_item_sources(
            key,
            previous_payload,
            previous_sources,
            previous_list_item_sources,
            value,
        )
        for key, value in normalized_payload.items()
        if isinstance(value, list)
    }

    action_proposal["draft_payload"] = normalized_payload
    action_proposal["draft_field_sources"] = updated_sources
    action_proposal["draft_list_item_sources"] = updated_list_item_sources
    action_proposal["proposal_revision"] = next_revision
    action_proposal["status"] = "action_editing"

    record["action_proposal"] = action_proposal
    record["proposal_status"] = "action_editing"
    if record["proposal_created_at"] is None:
        record["proposal_created_at"] = record["answered_at"]
    record["proposal_updated_at"] = updated_at
    record["rejected_at"] = None
    record["proposal_revision_history"].append(
        {
            "proposal_revision": next_revision,
            "draft_payload": normalized_payload,
            "draft_field_sources": updated_sources,
            "draft_list_item_sources": updated_list_item_sources,
            "saved_at": updated_at,
            "status": "action_editing",
        }
    )

    update_run_record(record)
    return RunDetailResponse.model_validate(record)


def approve_action_proposal(run_id: str, proposal_revision: int) -> RunDetailResponse:
    record = _load_editable_run(run_id)
    action_proposal = dict(record["action_proposal"])
    current_revision = int(action_proposal["proposal_revision"])
    if proposal_revision != current_revision:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval revision is stale. Refresh the draft and review the latest version.",
        )

    approved_at = _iso_timestamp()
    executed_at = approved_at
    action_proposal["status"] = "executed"
    execution_result = execute_tool_action(
        ToolExecutionRequest(
            contract_version=ADAPTER_CONTRACT_VERSION,
            run_id=run_id,
            tool_name=action_proposal["tool_name"],
            proposal_id=action_proposal["proposal_id"],
            proposal_revision=action_proposal["proposal_revision"],
            approved_at=approved_at,
            actor_type="user_approved",
            payload=action_proposal["draft_payload"],
        )
    )
    proposal_status = "executed" if execution_result["status"] == "succeeded" else "execution_failed"
    execution_status = "succeeded" if execution_result["status"] == "succeeded" else "failed"
    action_proposal["status"] = proposal_status

    record["action_proposal"] = action_proposal
    record["proposal_status"] = proposal_status
    record["execution_status"] = execution_status
    record["approved_payload_snapshot"] = {
        "proposal_id": action_proposal["proposal_id"],
        "proposal_revision": action_proposal["proposal_revision"],
        "tool_name": action_proposal["tool_name"],
        "reason": action_proposal["reason"],
        "draft_payload": action_proposal["draft_payload"],
        "draft_field_sources": action_proposal.get("draft_field_sources", {}),
        "draft_list_item_sources": action_proposal.get("draft_list_item_sources", {}),
        "approved_at": approved_at,
    }
    record["execution_result"] = execution_result
    record["approved_at"] = approved_at
    record["executed_at"] = executed_at
    record["proposal_updated_at"] = approved_at

    update_run_record(record)
    return RunDetailResponse.model_validate(record)


def reject_action_proposal(run_id: str) -> RunDetailResponse:
    record = _load_editable_run(run_id)
    rejected_at = _iso_timestamp()
    action_proposal = dict(record["action_proposal"])
    action_proposal["status"] = "rejected"

    record["action_proposal"] = action_proposal
    record["proposal_status"] = "rejected"
    record["rejected_at"] = rejected_at
    record["proposal_updated_at"] = rejected_at

    update_run_record(record)
    return RunDetailResponse.model_validate(record)
