from __future__ import annotations

from dataclasses import asdict
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.config import get_settings

ADAPTER_CONTRACT_VERSION = "tool_adapter.contract.v1"


def _iso_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _artifact_slug(value: str) -> str:
    return value.replace("/", "-").replace("_", "-")


@dataclass(frozen=True)
class ExecutionContext:
    execution_id: str
    executed_at: str
    artifact_path: Path
    idempotency_key: str


@dataclass(frozen=True)
class ToolExecutionRequest:
    contract_version: str
    run_id: str
    tool_name: str
    proposal_id: str
    proposal_revision: int
    approved_at: str
    actor_type: str
    payload: dict[str, Any]


@dataclass(frozen=True)
class ToolExecutionResponse:
    contract_version: str
    adapter_name: str
    adapter_kind: str
    target_system: str
    execution_id: str
    idempotency_key: str
    executed_at: str
    status: str
    summary: str
    output: dict[str, Any]
    artifact_path: str


class ToolExecutionAdapter(Protocol):
    tool_name: str
    adapter_name: str
    adapter_kind: str
    target_system: str

    def execute(self, request: ToolExecutionRequest) -> dict[str, Any]:
        ...


class FileBackedMockAdapter:
    adapter_name = "mock.file_backed.v1"
    adapter_kind = "mock.file_backed"
    tool_name = "unknown"
    target_system = "internal.mock.system"

    def execute(self, request: ToolExecutionRequest) -> dict[str, Any]:
        context = self._build_context(request)
        response = self._build_response(request, context)
        self._write_artifact(context, request, response)
        return {
            "status": response.status,
            "summary": response.summary,
            "output": {
                "contract_version": response.contract_version,
                "adapter_name": response.adapter_name,
                "adapter_kind": response.adapter_kind,
                "target_system": response.target_system,
                "execution_id": response.execution_id,
                "idempotency_key": response.idempotency_key,
                "artifact_path": response.artifact_path,
                **response.output,
            },
        }

    def _build_context(self, request: ToolExecutionRequest) -> ExecutionContext:
        settings = get_settings()
        executed_at = _iso_timestamp()
        execution_id = f"{_artifact_slug(self.tool_name)}_{uuid4().hex[:10]}"
        idempotency_key = (
            f"{request.run_id}:{request.proposal_id}:{request.proposal_revision}"
        )
        artifact_path = (
            settings.execution_output_dir
            / _artifact_slug(self.tool_name)
            / f"{execution_id}.json"
        )
        return ExecutionContext(
            execution_id=execution_id,
            executed_at=executed_at,
            artifact_path=artifact_path,
            idempotency_key=idempotency_key,
        )

    def _build_response(
        self, request: ToolExecutionRequest, context: ExecutionContext
    ) -> ToolExecutionResponse:
        raise NotImplementedError

    def _write_artifact(
        self,
        context: ExecutionContext,
        request: ToolExecutionRequest,
        response: ToolExecutionResponse,
    ) -> None:
        context.artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_payload = {
            "contract_version": ADAPTER_CONTRACT_VERSION,
            "tool_name": self.tool_name,
            "adapter_name": self.adapter_name,
            "adapter_kind": self.adapter_kind,
            "target_system": self.target_system,
            "executed_at": context.executed_at,
            "execution_id": context.execution_id,
            "idempotency_key": context.idempotency_key,
            "request": asdict(request),
            "response": {
                "contract_version": response.contract_version,
                "adapter_name": response.adapter_name,
                "adapter_kind": response.adapter_kind,
                "target_system": response.target_system,
                "execution_id": response.execution_id,
                "idempotency_key": response.idempotency_key,
                "executed_at": response.executed_at,
                "status": response.status,
                "summary": response.summary,
                "output": response.output,
                "artifact_path": response.artifact_path,
            },
            "request_payload": request.payload,
            "result": {
                "status": response.status,
                "summary": response.summary,
                "output": response.output,
            },
        }
        context.artifact_path.write_text(
            json.dumps(artifact_payload, ensure_ascii=True, indent=2),
            encoding="utf-8",
        )


class HelpdeskTicketAdapter(FileBackedMockAdapter):
    tool_name = "create_helpdesk_ticket"
    target_system = "internal.helpdesk"

    def _build_response(
        self, request: ToolExecutionRequest, context: ExecutionContext
    ) -> ToolExecutionResponse:
        ticket_id = f"HD-{uuid4().hex[:8].upper()}"
        return ToolExecutionResponse(
            contract_version=ADAPTER_CONTRACT_VERSION,
            adapter_name=self.adapter_name,
            adapter_kind=self.adapter_kind,
            target_system=self.target_system,
            execution_id=context.execution_id,
            idempotency_key=context.idempotency_key,
            executed_at=context.executed_at,
            status="succeeded",
            summary=(
                f"Mock helpdesk ticket {ticket_id} entered the security incident queue with a 1 hour SLA."
            ),
            output={
                "ticket_id": ticket_id,
                "title": request.payload["title"],
                "category": request.payload["category"],
                "priority": request.payload["priority"],
                "queue": "security-incident-response",
                "assigned_team": "IT Security",
                "sla": "1 hour",
                "submitted_at": context.executed_at,
            },
            artifact_path=str(context.artifact_path),
        )


class DraftEmailAdapter(FileBackedMockAdapter):
    tool_name = "draft_email"
    target_system = "internal.mail"

    def _build_response(
        self, request: ToolExecutionRequest, context: ExecutionContext
    ) -> ToolExecutionResponse:
        draft_id = f"EMAIL-{uuid4().hex[:8].upper()}"
        return ToolExecutionResponse(
            contract_version=ADAPTER_CONTRACT_VERSION,
            adapter_name=self.adapter_name,
            adapter_kind=self.adapter_kind,
            target_system=self.target_system,
            execution_id=context.execution_id,
            idempotency_key=context.idempotency_key,
            executed_at=context.executed_at,
            status="succeeded",
            summary=f"Mock email draft {draft_id} was saved in the Finance Operations outbox.",
            output={
                "draft_id": draft_id,
                "mailbox": "Finance Operations",
                "recipient": request.payload["recipient"],
                "subject": request.payload["subject"],
                "preview": " ".join(str(request.payload["body"]).split())[:96],
                "state": "draft_saved",
                "saved_at": context.executed_at,
            },
            artifact_path=str(context.artifact_path),
        )


class CalendarEventAdapter(FileBackedMockAdapter):
    tool_name = "create_calendar_event"
    target_system = "internal.calendar"

    def _build_response(
        self, request: ToolExecutionRequest, context: ExecutionContext
    ) -> ToolExecutionResponse:
        event_id = f"EVENT-{uuid4().hex[:8].upper()}"
        start_time, end_time = request.payload["time_range"].split("-")
        return ToolExecutionResponse(
            contract_version=ADAPTER_CONTRACT_VERSION,
            adapter_name=self.adapter_name,
            adapter_kind=self.adapter_kind,
            target_system=self.target_system,
            execution_id=context.execution_id,
            idempotency_key=context.idempotency_key,
            executed_at=context.executed_at,
            status="succeeded",
            summary=(
                f"Mock calendar event {event_id} was added to the team operations calendar."
            ),
            output={
                "event_id": event_id,
                "title": request.payload["title"],
                "date": request.payload["date"],
                "time_range": request.payload["time_range"],
                "starts_at": f"{request.payload['date']}T{start_time}:00",
                "ends_at": f"{request.payload['date']}T{end_time}:00",
                "attendee_count": len(request.payload["attendees"]),
                "calendar_name": "Team Operations",
                "visibility": "team_visible",
            },
            artifact_path=str(context.artifact_path),
        )


class ChecklistAdapter(FileBackedMockAdapter):
    tool_name = "create_checklist"
    target_system = "internal.checklists"

    def _build_response(
        self, request: ToolExecutionRequest, context: ExecutionContext
    ) -> ToolExecutionResponse:
        checklist_id = f"LIST-{uuid4().hex[:8].upper()}"
        return ToolExecutionResponse(
            contract_version=ADAPTER_CONTRACT_VERSION,
            adapter_name=self.adapter_name,
            adapter_kind=self.adapter_kind,
            target_system=self.target_system,
            execution_id=context.execution_id,
            idempotency_key=context.idempotency_key,
            executed_at=context.executed_at,
            status="succeeded",
            summary=(
                f"Mock checklist {checklist_id} was created in the manager operations board."
            ),
            output={
                "checklist_id": checklist_id,
                "title": request.payload["title"],
                "item_count": len(request.payload["items"]),
                "first_item": request.payload["items"][0],
                "owner": "Manager Operations",
                "status": "open",
                "created_at": context.executed_at,
            },
            artifact_path=str(context.artifact_path),
        )


_ADAPTERS: dict[str, ToolExecutionAdapter] = {
    adapter.tool_name: adapter
    for adapter in (
        HelpdeskTicketAdapter(),
        DraftEmailAdapter(),
        CalendarEventAdapter(),
        ChecklistAdapter(),
    )
}


def execute_tool_action(request: ToolExecutionRequest) -> dict[str, Any]:
    adapter = _ADAPTERS.get(request.tool_name)
    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported tool '{request.tool_name}' could not be executed.",
        )
    return adapter.execute(request)
