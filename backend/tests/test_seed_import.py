from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

import app.services.questions as questions_service
import app.services.session_chat as session_chat_service
from app.core.config import clear_settings_cache
from app.main import app
from app.services.llm_answers import (
    LLMDecisionAttempt,
    LLMDecisionBundle,
    _extract_ollama_response_text,
)


def _write_seed(seed_dir: Path) -> None:
    seed_dir.mkdir(parents=True, exist_ok=True)
    seed_dir.joinpath("remote-work.md").write_text(
        """---
document_id: remote-work-test
title: Remote Work Test Policy
category: remote_work
version: "1.0"
---

# Remote Work

## Eligibility

Employees may work remotely up to two days per week.
""",
        encoding="utf-8",
    )
    seed_dir.joinpath("lost-device.md").write_text(
        """---
document_id: lost-device-incident-policy
title: Lost Device Incident Policy
category: security
version: "1.0"
---

# Lost Device

## Immediate Reporting

Employees must report a lost or stolen company device to IT within one hour by creating a helpdesk ticket.
""",
        encoding="utf-8",
    )


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _configure_repo_corpus(tmp_path: Path, monkeypatch) -> None:
    project_root = _project_root()
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    monkeypatch.setenv(
        "POLICYPILOT_SEED_DIR", str(project_root / "data" / "policy_corpus")
    )
    monkeypatch.setenv("POLICYPILOT_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("POLICYPILOT_DB_PATH", str(db_path))
    monkeypatch.setenv(
        "POLICYPILOT_EVALUATION_SUITE_PATH",
        str(project_root / "data" / "evaluation" / "policypilot_eval_v1.json"),
    )
    monkeypatch.setenv("POLICYPILOT_DECISION_MODE", "deterministic")
    monkeypatch.setenv("POLICYPILOT_EVALUATION_DECISION_MODE", "deterministic")
    clear_settings_cache()


def _configure_scratch_corpus(
    seed_dir: Path,
    storage_dir: Path,
    db_path: Path,
    monkeypatch,
    *,
    decision_mode: str = "deterministic",
    evaluation_decision_mode: str = "deterministic",
    llm_provider: str = "ollama_local",
    external_llm_enabled: str = "false",
) -> None:
    monkeypatch.setenv("POLICYPILOT_SEED_DIR", str(seed_dir))
    monkeypatch.setenv("POLICYPILOT_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("POLICYPILOT_DB_PATH", str(db_path))
    monkeypatch.setenv("POLICYPILOT_DECISION_MODE", decision_mode)
    monkeypatch.setenv(
        "POLICYPILOT_EVALUATION_DECISION_MODE",
        evaluation_decision_mode,
    )
    monkeypatch.setenv("POLICYPILOT_LLM_PROVIDER", llm_provider)
    monkeypatch.setenv("POLICYPILOT_EXTERNAL_LLM_ENABLED", external_llm_enabled)
    clear_settings_cache()


def test_status_transitions_after_seed_import(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        before = client.get("/system/status")
        assert before.status_code == 200
        assert before.json()["status"] == "system_not_ready"
        assert before.json()["deployment_policy"] == "internal_only_local_first"
        assert before.json()["llm_provider"] == "ollama_local"

        imported = client.post("/seed/import")
        assert imported.status_code == 201
        assert imported.json()["imported_documents"] == 2

        after = client.get("/system/status")
        assert after.status_code == 200
        assert after.json()["status"] == "ready"
        assert after.json()["document_count"] == 2


def test_documents_listing_after_import(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        response = client.get("/documents")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert {document["document_id"] for document in payload["documents"]} == {
        "remote-work-test",
        "lost-device-incident-policy",
    }


def test_session_backed_runs_cannot_be_deleted(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        run_id = answer_response.json()["run_id"]

        delete_response = client.delete(f"/runs/{run_id}")
        assert delete_response.status_code == 409
        assert (
            delete_response.json()["detail"]
            == "Run deletion is not supported for session-backed conversations. Delete the session instead."
        )

        runs_response = client.get("/runs")

    assert runs_response.status_code == 200
    assert runs_response.json()["total"] == 1


def test_questions_ask_creates_run_with_citations(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )

        assert answer_response.status_code == 200
        payload = answer_response.json()
        assert payload["run_id"].startswith("run_")
        assert payload["status"] == "answered"
        assert payload["answer_mode"] == "deterministic"
        assert payload["requested_answer_mode"] == "deterministic"
        assert payload["citations"][0]["document_id"] == "remote-work-test"

        runs_response = client.get("/runs")
        assert runs_response.status_code == 200
        runs_payload = runs_response.json()
        assert runs_payload["total"] == 1
        assert runs_payload["runs"][0]["answer_status"] == "answered"
        assert runs_payload["runs"][0]["answer_mode"] == "deterministic"
        assert runs_payload["runs"][0]["session_id"] is not None


def test_sessions_capture_multi_turn_messages_and_runs(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")

        first_turn = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        assert first_turn.status_code == 200
        first_payload = first_turn.json()

        first_run = client.get(f"/runs/{first_payload['run_id']}")
        assert first_run.status_code == 200
        first_run_payload = first_run.json()
        session_id = first_run_payload["session_id"]
        assert session_id is not None
        assert first_run_payload["turn_index"] == 1

        session_detail = client.get(f"/sessions/{session_id}")
        assert session_detail.status_code == 200
        session_payload = session_detail.json()
        assert session_payload["title"] == "How many remote days per week can I work?"
        assert len(session_payload["messages"]) == 2
        assert session_payload["messages"][0]["role"] == "user"
        assert session_payload["messages"][1]["role"] == "assistant"
        assert session_payload["messages"][1]["run_id"] == first_payload["run_id"]

        second_turn = client.post(
            f"/sessions/{session_id}/messages",
            json={"question": "Does that need manager approval too?"},
        )
        assert second_turn.status_code == 200
        second_payload = second_turn.json()
        assert second_payload["session_id"] == session_id
        assert second_payload["run"]["session_id"] == session_id
        assert second_payload["run"]["turn_index"] == 2
        assert second_payload["user_message"]["role"] == "user"
        assert second_payload["assistant_message"]["role"] == "assistant"

        updated_session = client.get(f"/sessions/{session_id}")
        assert updated_session.status_code == 200
        updated_payload = updated_session.json()
        assert len(updated_payload["messages"]) == 4
        assert updated_payload["messages"][-1]["message_id"] == second_payload["assistant_message"]["message_id"]
        assert updated_payload["selected_message_id"] == second_payload["assistant_message"]["message_id"]

        sessions_response = client.get("/sessions")
        assert sessions_response.status_code == 200
        sessions_payload = sessions_response.json()
        assert sessions_payload["total"] == 1
        assert sessions_payload["sessions"][0]["session_id"] == session_id
        assert sessions_payload["sessions"][0]["turn_count"] == 2
        assert sessions_payload["sessions"][0]["last_run_id"] == second_payload["run"]["run_id"]


def test_delete_session_cascades_runs_and_messages(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")

        first_turn = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        assert first_turn.status_code == 200
        first_run_id = first_turn.json()["run_id"]

        first_run = client.get(f"/runs/{first_run_id}")
        session_id = first_run.json()["session_id"]
        assert session_id is not None

        second_turn = client.post(
            f"/sessions/{session_id}/messages",
            json={"question": "Does that need manager approval too?"},
        )
        assert second_turn.status_code == 200
        second_run_id = second_turn.json()["run"]["run_id"]

        delete_response = client.delete(f"/sessions/{session_id}")
        assert delete_response.status_code == 204

        missing_session = client.get(f"/sessions/{session_id}")
        assert missing_session.status_code == 404

        missing_first_run = client.get(f"/runs/{first_run_id}")
        assert missing_first_run.status_code == 404

        missing_second_run = client.get(f"/runs/{second_run_id}")
        assert missing_second_run.status_code == 404

        runs_response = client.get("/runs")
        assert runs_response.status_code == 200
        assert runs_response.json()["total"] == 0

        sessions_response = client.get("/sessions")
        assert sessions_response.status_code == 200
        assert sessions_response.json()["total"] == 0


def test_delete_session_removes_execution_artifacts(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "I lost my company laptop. What should I do?"},
        )
        run_id = answer_response.json()["run_id"]

        run_response = client.get(f"/runs/{run_id}")
        assert run_response.status_code == 200
        session_id = run_response.json()["session_id"]
        assert session_id is not None

        approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 1},
        )
        assert approval_response.status_code == 200
        artifact_path = Path(
            approval_response.json()["execution_result"]["output"]["artifact_path"]
        )
        assert artifact_path.exists()

        delete_response = client.delete(f"/sessions/{session_id}")
        assert delete_response.status_code == 204

    assert not artifact_path.exists()


def test_post_session_message_persists_error_bubble_without_run(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)
    monkeypatch.setattr(
        session_chat_service,
        "generate_answer",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("llm unavailable")),
    )

    with TestClient(app) as client:
        client.post("/seed/import")
        created_session = client.post("/sessions")
        assert created_session.status_code == 201
        session_id = created_session.json()["session"]["session_id"]

        response = client.post(
            f"/sessions/{session_id}/messages",
            json={"question": "How many remote days per week can I work?"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["run"] is None
        assert payload["user_message"]["role"] == "user"
        assert payload["assistant_message"]["role"] == "assistant"
        assert payload["assistant_message"]["run_id"] is None
        assert "답변 생성 중 문제가 발생했습니다." in payload["assistant_message"]["content"]

        session_detail = client.get(f"/sessions/{session_id}")

    assert session_detail.status_code == 200
    detail_payload = session_detail.json()
    assert len(detail_payload["messages"]) == 2
    assert detail_payload["messages"][0]["role"] == "user"
    assert detail_payload["messages"][1]["role"] == "assistant"
    assert detail_payload["selected_message_id"] == detail_payload["messages"][1]["message_id"]


def test_questions_ask_failure_persists_non_empty_session(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)
    original_generate_answer = session_chat_service.generate_answer
    attempts = {"count": 0}

    def flaky_generate_answer(*args, **kwargs):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("provider down")
        conversation_messages = kwargs.get("conversation_messages", [])
        assert any(
            message["content"] == "How many remote days per week can I work?"
            for message in conversation_messages
        )
        assert not any(
            "답변 생성 중 문제가 발생했습니다." in message["content"]
            for message in conversation_messages
        )
        return original_generate_answer(*args, **kwargs)

    monkeypatch.setattr(session_chat_service, "generate_answer", flaky_generate_answer)

    with TestClient(app) as client:
        client.post("/seed/import")
        failed_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        assert failed_response.status_code == 502

        sessions_response = client.get("/sessions")
        assert sessions_response.status_code == 200
        sessions_payload = sessions_response.json()
        assert sessions_payload["total"] == 1
        session_id = sessions_payload["sessions"][0]["session_id"]
        assert sessions_payload["sessions"][0]["turn_count"] == 1

        session_detail = client.get(f"/sessions/{session_id}")
        assert session_detail.status_code == 200
        session_payload = session_detail.json()
        assert len(session_payload["messages"]) == 2
        assert session_payload["messages"][0]["role"] == "user"
        assert session_payload["messages"][1]["role"] == "assistant"
        assert session_payload["messages"][1]["run_id"] is None

        success_response = client.post(
            f"/sessions/{session_id}/messages",
            json={"question": "Does that need manager approval too?"},
        )

    assert success_response.status_code == 200
    success_payload = success_response.json()
    assert success_payload["run"] is not None
    assert success_payload["run"]["turn_index"] == 2


def test_questions_ask_supports_korean_remote_work_query(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "주 몇 일 재택근무 가능해?"},
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    assert payload["status"] == "answered"
    assert payload["citations"][0]["document_id"] == "remote-work-test"
    assert payload["support_card"] is None


def test_questions_ask_ignores_user_answer_mode_override(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "How many remote days per week can I work?",
                "answer_mode": "llm",
            },
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    assert payload["requested_answer_mode"] == "deterministic"
    assert payload["answer_mode"] == "deterministic"
    assert payload["llm_provider"] == "none"
    assert payload["degraded_from_llm"] is False


def test_questions_ask_records_deterministic_fallback_when_local_llm_is_unavailable(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(
        seed_dir,
        storage_dir,
        db_path,
        monkeypatch,
        decision_mode="local_llm_assisted",
    )

    monkeypatch.setattr(
        questions_service,
        "generate_llm_decision_bundle",
        lambda **_: LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_unreachable",
        ),
    )

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        assert answer_response.status_code == 200
        payload = answer_response.json()
        assert payload["requested_answer_mode"] == "llm"
        assert payload["answer_mode"] == "deterministic"
        assert payload["llm_provider"] == "ollama_local"
        assert payload["degraded_from_llm"] is True
        assert payload["fallback_reason"] == "provider_unreachable"
        assert payload["decision_sources"] == {
            "answer": "deterministic",
            "extraction": "deterministic",
            "routing": "deterministic",
            "proposal": "deterministic",
        }


def test_questions_ask_uses_local_llm_bundle_when_available(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(
        seed_dir,
        storage_dir,
        db_path,
        monkeypatch,
        decision_mode="local_llm_assisted",
    )

    monkeypatch.setattr(
        questions_service,
        "generate_llm_decision_bundle",
        lambda **_: LLMDecisionAttempt(
            bundle=LLMDecisionBundle(
                provider="ollama_local",
                model="qwen3.5:9b",
                answer_text="Employees can work remotely up to two days per week under the current policy.",
                extracted_fields={
                    "date": None,
                    "time_range": None,
                    "attendees": [],
                    "device_label": None,
                    "location_hint": None,
                    "time_hint": None,
                    "sensitivity_hint": None,
                    "reimbursement_amount": None,
                    "expense_item": None,
                    "checklist_items": [],
                },
                tool_name="none",
                draft_payload=None,
            ),
            failure_reason=None,
        ),
    )

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )
        assert answer_response.status_code == 200
        payload = answer_response.json()
        assert payload["requested_answer_mode"] == "llm"
        assert payload["answer_mode"] == "llm"
        assert payload["llm_provider"] == "ollama_local"
        assert payload["llm_model"] == "qwen3.5:9b"
        assert payload["decision_sources"]["answer"] == "local_llm"
        assert payload["answer"].startswith("Employees can work remotely")

        run_detail = client.get(f"/runs/{payload['run_id']}")

    assert run_detail.status_code == 200
    detail_payload = run_detail.json()
    assert detail_payload["requested_answer_mode"] == "llm"
    assert detail_payload["answer_mode"] == "llm"
    assert detail_payload["llm_provider"] == "ollama_local"


def test_ollama_response_text_falls_back_to_thinking_json() -> None:
    response_text = _extract_ollama_response_text(
        {
            "response": "",
            "thinking": "{\"answer_text\":\"HELLO\"}",
        }
    )

    assert response_text == "{\"answer_text\":\"HELLO\"}"


def test_questions_ask_ignores_external_provider_when_not_enabled(
    tmp_path: Path, monkeypatch
) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(
        seed_dir,
        storage_dir,
        db_path,
        monkeypatch,
        decision_mode="local_llm_assisted",
        llm_provider="external_openai_optional",
        external_llm_enabled="false",
    )

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "How many remote days per week can I work?"},
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    assert payload["requested_answer_mode"] == "llm"
    assert payload["answer_mode"] == "deterministic"
    assert payload["llm_provider"] == "none"
    assert payload["degraded_from_llm"] is True
    assert payload["fallback_reason"] == "provider_not_enabled"


def test_questions_ask_returns_unsupported_for_irrelevant_query(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "What is the office pet policy for cats?"},
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    assert payload["status"] == "unsupported"
    assert payload["citations"] == []


def test_questions_ask_returns_specific_unsupported_for_korean_leave_balance_query(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "나 휴가 며칠 남았어?"},
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    assert payload["status"] == "unsupported"
    assert "남은 휴가 일수" in payload["answer"]
    assert payload["support_card"]["kind"] == "system_integration_required"
    assert payload["support_card"]["system_name"] == "HR 시스템"
    assert payload["support_card"]["title"] == "HR 시스템 연동이 필요한 질문입니다"
    assert "개인 근태 데이터" in payload["support_card"]["body"]
    assert payload["support_card"]["cta_label"] == "HR 시스템 연결 필요"


def test_action_draft_edit_approve_and_reject_flow(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "I lost my company laptop. What should I do?"},
        )
        assert answer_response.status_code == 200
        answer_payload = answer_response.json()
        assert answer_payload["action_proposal"]["tool_name"] == "create_helpdesk_ticket"
        assert answer_payload["action_proposal"]["draft_field_sources"]["category"] == "default"
        assert answer_payload["action_proposal"]["draft_field_sources"]["title"] == "extracted"
        run_id = answer_payload["run_id"]

        edit_response = client.put(
            f"/runs/{run_id}/action-draft",
            json={
                "draft_payload": {
                    "category": "Security Incident",
                    "title": "Report lost company laptop",
                    "description": "My work laptop was lost at the airport security line around 7 PM.",
                    "priority": "High",
                }
            },
        )
        assert edit_response.status_code == 200
        edit_payload = edit_response.json()
        assert edit_payload["proposal_status"] == "action_editing"
        assert edit_payload["action_proposal"]["proposal_revision"] == 2
        assert edit_payload["action_proposal"]["draft_field_sources"]["title"] == "extracted"
        assert edit_payload["action_proposal"]["draft_field_sources"]["description"] == "user_edited"
        assert edit_payload["action_proposal"]["draft_field_sources"]["category"] == "default"
        assert len(edit_payload["proposal_revision_history"]) == 2

        stale_approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 1},
        )
        assert stale_approval_response.status_code == 409

        approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 2},
        )
        assert approval_response.status_code == 200
        approval_payload = approval_response.json()
        assert approval_payload["proposal_status"] == "executed"
        assert approval_payload["execution_status"] == "succeeded"
        assert approval_payload["approved_payload_snapshot"]["proposal_revision"] == 2
        assert approval_payload["approved_payload_snapshot"]["draft_field_sources"]["title"] == "extracted"
        assert approval_payload["approved_payload_snapshot"]["draft_field_sources"]["description"] == "user_edited"
        assert approval_payload["execution_result"]["status"] == "succeeded"
        assert approval_payload["execution_result"]["output"]["contract_version"] == "tool_adapter.contract.v1"
        assert approval_payload["execution_result"]["output"]["adapter_name"] == "mock.file_backed.v1"
        assert approval_payload["execution_result"]["output"]["adapter_kind"] == "mock.file_backed"
        assert approval_payload["execution_result"]["output"]["target_system"] == "internal.helpdesk"
        artifact_path = Path(approval_payload["execution_result"]["output"]["artifact_path"])
        assert artifact_path.exists()
        artifact_payload = json.loads(artifact_path.read_text(encoding="utf-8"))
        assert artifact_payload["contract_version"] == "tool_adapter.contract.v1"
        assert artifact_payload["tool_name"] == "create_helpdesk_ticket"
        assert artifact_payload["adapter_name"] == "mock.file_backed.v1"
        assert artifact_payload["target_system"] == "internal.helpdesk"
        assert artifact_payload["request"]["run_id"] == run_id
        assert artifact_payload["request"]["proposal_revision"] == 2
        assert artifact_payload["request"]["payload"]["priority"] == "High"
        assert artifact_payload["response"]["execution_id"] == approval_payload["execution_result"]["output"]["execution_id"]
        assert artifact_payload["response"]["idempotency_key"] == approval_payload["execution_result"]["output"]["idempotency_key"]
        assert approval_payload["execution_result"]["output"]["queue"] == "security-incident-response"
        assert approval_payload["execution_result"]["output"]["assigned_team"] == "IT Security"
        assert approval_payload["execution_result"]["output"]["sla"] == "1 hour"

        reject_after_execution = client.post(f"/runs/{run_id}/reject")
        assert reject_after_execution.status_code == 409


def test_reject_action_proposal_closes_run(tmp_path: Path, monkeypatch) -> None:
    seed_dir = tmp_path / "seed"
    storage_dir = tmp_path / "storage"
    db_path = storage_dir / "test.db"
    _write_seed(seed_dir)

    _configure_scratch_corpus(seed_dir, storage_dir, db_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={"question": "I lost my company laptop. What should I do?"},
        )
        run_id = answer_response.json()["run_id"]

        reject_response = client.post(f"/runs/{run_id}/reject")
        assert reject_response.status_code == 200
        reject_payload = reject_response.json()
        assert reject_payload["proposal_status"] == "rejected"
        assert reject_payload["rejected_at"] is not None

        update_after_reject = client.put(
            f"/runs/{run_id}/action-draft",
            json={
                "draft_payload": {
                    "category": "Security Incident",
                    "title": "Report lost company laptop",
                    "description": "My work laptop was lost at the airport security line around 7 PM.",
                    "priority": "High",
                }
            },
        )
        assert update_after_reject.status_code == 409


def test_evaluation_suite_runs_against_repo_corpus(tmp_path: Path, monkeypatch) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        seed_response = client.post("/seed/import")
        assert seed_response.status_code == 201

        evaluation_response = client.post("/evaluations/run", json={})

    assert evaluation_response.status_code == 200
    payload = evaluation_response.json()
    assert payload["suite_id"] == "policypilot_eval_v1"
    assert payload["evaluation_id"].startswith("policypilot_eval_v1_")
    assert payload["summary"]["total_cases"] >= 7
    assert payload["summary"]["passed_cases"] == payload["summary"]["total_cases"]
    assert Path(payload["artifact_path"]).exists()
    assert payload["metadata"]["duration_ms"] >= 0
    assert payload["metadata"]["requested_answer_mode"] == "deterministic"
    assert payload["metadata"]["requested_decision_mode"] == "deterministic"
    assert payload["metadata"]["failed_case_ids"] == []
    assert payload["metadata"]["corpus_snapshot"]["document_count"] >= 1
    assert payload["metadata"]["corpus_snapshot"]["chunk_count"] >= payload["metadata"]["corpus_snapshot"]["document_count"]
    assert sum(payload["metadata"]["actual_tool_counts"].values()) == payload["summary"]["total_cases"]
    assert sum(payload["metadata"]["answer_status_counts"].values()) == payload["summary"]["total_cases"]
    assert sum(payload["metadata"]["answer_mode_counts"].values()) == payload["summary"]["total_cases"]
    assert payload["metadata"]["answer_mode_counts"]["deterministic"] == payload["summary"]["total_cases"]
    assert payload["metadata"]["provider_counts"]["none"] == payload["summary"]["total_cases"]
    assert payload["metadata"]["degraded_run_count"] == 0
    assert payload["metadata"]["decision_source_counts"]["answer"]["deterministic"] == payload["summary"]["total_cases"]

    with TestClient(app) as client:
        history_response = client.get("/evaluations")
        assert history_response.status_code == 200
        history_payload = history_response.json()
        assert history_payload["total"] >= 1
        assert any(
            run["evaluation_id"] == payload["evaluation_id"]
            for run in history_payload["runs"]
        )
        matching_run = next(
            run
            for run in history_payload["runs"]
            if run["evaluation_id"] == payload["evaluation_id"]
        )
        assert matching_run["metadata"]["duration_ms"] >= 0
        assert matching_run["metadata"]["requested_answer_mode"] == "deterministic"
        assert matching_run["metadata"]["requested_decision_mode"] == "deterministic"
        assert matching_run["metadata"]["failed_case_ids"] == []

        detail_response = client.get(f"/evaluations/{payload['evaluation_id']}")
        assert detail_response.status_code == 200
        detail_payload = detail_response.json()
        assert detail_payload["evaluation_id"] == payload["evaluation_id"]
        assert detail_payload["artifact_path"] == payload["artifact_path"]
        assert len(detail_payload["cases"]) == payload["summary"]["total_cases"]
        assert detail_payload["metadata"]["actual_tool_counts"] == payload["metadata"]["actual_tool_counts"]


def test_evaluation_suite_records_provider_counts_for_local_llm_fallback(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)
    monkeypatch.setenv("POLICYPILOT_EVALUATION_DECISION_MODE", "local_llm_assisted")
    clear_settings_cache()

    monkeypatch.setattr(
        questions_service,
        "generate_llm_decision_bundle",
        lambda **_: LLMDecisionAttempt(
            bundle=None,
            failure_reason="provider_unreachable",
        ),
    )

    with TestClient(app) as client:
        seed_response = client.post("/seed/import")
        assert seed_response.status_code == 201

        evaluation_response = client.post(
            "/evaluations/run",
            json={"requested_decision_mode": "local_llm_assisted"},
        )

    assert evaluation_response.status_code == 200
    payload = evaluation_response.json()
    assert payload["metadata"]["requested_decision_mode"] == "local_llm_assisted"
    assert payload["metadata"]["provider_counts"]["ollama_local"] == payload["summary"]["total_cases"]
    assert payload["metadata"]["degraded_run_count"] == payload["summary"]["total_cases"]
    assert payload["metadata"]["decision_source_counts"]["answer"]["deterministic"] == payload["summary"]["total_cases"]


def test_evaluation_history_supports_legacy_artifact_without_metadata(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)
    storage_dir = tmp_path / "storage"
    evaluation_dir = storage_dir / "evaluations"
    evaluation_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = evaluation_dir / "legacy_eval.json"
    artifact_path.write_text(
        json.dumps(
            {
                "suite_id": "legacy_suite",
                "description": "legacy compatibility artifact",
                "generated_at": "2026-03-17T09:00:00Z",
                "summary": {
                    "total_cases": 1,
                    "passed_cases": 0,
                    "failed_cases": 1,
                    "retrieval_hit_rate": 0.0,
                    "citation_hit_rate": 0.0,
                    "tool_match_rate": 0.0,
                    "answer_fact_rate": 0.0,
                },
                "cases": [
                    {
                        "case_id": "legacy_case",
                        "question": "Legacy question?",
                        "passed": False,
                        "answer_status": "unsupported",
                        "confidence": "low",
                        "expected_tool": "none",
                        "actual_tool": "none",
                        "expected_documents": [],
                        "actual_documents": [],
                        "retrieval_hit": True,
                        "citation_hit": True,
                        "answer_fact_hits": [],
                        "missing_answer_facts": [],
                        "payload_assertions_passed": True,
                        "payload_assertion_failures": [],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    with TestClient(app) as client:
        history_response = client.get("/evaluations")
        assert history_response.status_code == 200
        history_payload = history_response.json()
        legacy_run = next(
            run for run in history_payload["runs"] if run["evaluation_id"] == "legacy_eval"
        )
        assert legacy_run["metadata"]["duration_ms"] == 0
        assert legacy_run["metadata"]["requested_answer_mode"] == "deterministic"
        assert legacy_run["metadata"]["requested_decision_mode"] == "deterministic"
        assert legacy_run["metadata"]["failed_case_ids"] == ["legacy_case"]
        assert legacy_run["metadata"]["answer_status_counts"]["unsupported"] == 1
        assert legacy_run["metadata"]["answer_mode_counts"]["deterministic"] == 1
        assert legacy_run["metadata"]["actual_tool_counts"]["none"] == 1
        assert legacy_run["metadata"]["provider_counts"]["none"] == 1


def test_evaluation_history_supports_metadata_artifact_missing_answer_mode_fields(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)
    storage_dir = tmp_path / "storage"
    evaluation_dir = storage_dir / "evaluations"
    evaluation_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = evaluation_dir / "legacy_with_metadata.json"
    artifact_path.write_text(
        json.dumps(
            {
                "suite_id": "legacy_suite",
                "description": "legacy metadata artifact",
                "generated_at": "2026-03-17T09:05:00Z",
                "summary": {
                    "total_cases": 1,
                    "passed_cases": 1,
                    "failed_cases": 0,
                    "retrieval_hit_rate": 1.0,
                    "citation_hit_rate": 1.0,
                    "tool_match_rate": 1.0,
                    "answer_fact_rate": 1.0,
                },
                "metadata": {
                    "duration_ms": 42,
                    "failed_case_ids": [],
                    "answer_status_counts": {"answered": 1},
                    "actual_tool_counts": {"none": 1},
                    "corpus_snapshot": {
                        "document_count": 2,
                        "chunk_count": 3,
                    },
                },
                "cases": [
                    {
                        "case_id": "legacy_case",
                        "question": "Legacy question?",
                        "passed": True,
                        "answer_status": "answered",
                        "confidence": "high",
                        "expected_tool": "none",
                        "actual_tool": "none",
                        "expected_documents": [],
                        "actual_documents": [],
                        "retrieval_hit": True,
                        "citation_hit": True,
                        "answer_fact_hits": [],
                        "missing_answer_facts": [],
                        "payload_assertions_passed": True,
                        "payload_assertion_failures": [],
                    }
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    with TestClient(app) as client:
        history_response = client.get("/evaluations")
        assert history_response.status_code == 200
        history_payload = history_response.json()
        legacy_run = next(
            run
            for run in history_payload["runs"]
            if run["evaluation_id"] == "legacy_with_metadata"
        )
        assert legacy_run["metadata"]["duration_ms"] == 42
        assert legacy_run["metadata"]["requested_answer_mode"] == "deterministic"
        assert legacy_run["metadata"]["requested_decision_mode"] == "deterministic"
        assert legacy_run["metadata"]["answer_mode_counts"]["deterministic"] == 1
        assert legacy_run["metadata"]["provider_counts"]["none"] == 1


def test_helpdesk_payload_extracts_device_location_and_time(tmp_path: Path, monkeypatch) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "I lost my work laptop at Incheon Airport around 7 pm and it may contain customer data. What should I do?"
            },
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    proposal_payload = payload["action_proposal"]["draft_payload"]
    assert payload["action_proposal"]["tool_name"] == "create_helpdesk_ticket"
    assert proposal_payload["title"] == "Report lost company laptop"
    assert "Incheon Airport" in proposal_payload["description"]
    assert "7 PM" in proposal_payload["description"]
    assert "customer data" in proposal_payload["description"]


def test_calendar_payload_extracts_date_time_and_attendees(tmp_path: Path, monkeypatch) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "My approved PTO on 2026-04-03 from 1 pm to 3 pm should be added to the team calendar with alex.kim and payroll@policypilot.example."
            },
        )

    assert answer_response.status_code == 200
    payload = answer_response.json()
    proposal_payload = payload["action_proposal"]["draft_payload"]
    assert payload["action_proposal"]["tool_name"] == "create_calendar_event"
    assert proposal_payload["date"] == "2026-04-03"
    assert proposal_payload["time_range"] == "13:00-15:00"
    assert proposal_payload["title"] == "Approved PTO - 2026-04-03"
    assert payload["action_proposal"]["draft_field_sources"]["date"] == "extracted"
    assert payload["action_proposal"]["draft_field_sources"]["time_range"] == "extracted"
    assert payload["action_proposal"]["draft_field_sources"]["attendees"] == "extracted"
    assert proposal_payload["attendees"] == [
        "payroll@policypilot.example",
        "alex.kim",
    ]
    assert payload["action_proposal"]["draft_list_item_sources"]["attendees"] == [
        "extracted",
        "extracted",
    ]


def test_checklist_and_email_payloads_use_question_specific_context(tmp_path: Path, monkeypatch) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")

        email_response = client.post(
            "/questions/ask",
            json={
                "question": "Can you draft an email asking about my $240 monitor reimbursement and whether manager approval is required?"
            },
        )
        checklist_response = client.post(
            "/questions/ask",
            json={
                "question": "Can you make me a checklist for remote work on 2026-04-08? I need to confirm VPN access and my headset."
            },
        )

    assert email_response.status_code == 200
    email_payload = email_response.json()["action_proposal"]["draft_payload"]
    assert email_payload["subject"] == "Home office reimbursement for monitor purchase"
    assert "$240 monitor" in email_payload["body"]
    assert "manager approval" in email_payload["body"]

    assert checklist_response.status_code == 200
    checklist_action = checklist_response.json()["action_proposal"]
    checklist_payload = checklist_action["draft_payload"]
    assert checklist_payload["title"] == "Remote work checklist for 2026-04-08"
    assert any("2026-04-08" in item for item in checklist_payload["items"])
    assert any("VPN access" in item for item in checklist_payload["items"])
    assert any("accessories" in item for item in checklist_payload["items"])
    assert checklist_action["draft_field_sources"]["items"] == "mixed"
    assert checklist_action["draft_list_item_sources"]["items"][0] == "default"
    assert checklist_action["draft_list_item_sources"]["items"][1] == "mixed"
    assert checklist_action["draft_list_item_sources"]["items"][2] == "mixed"
    assert checklist_action["draft_list_item_sources"]["items"][3] == "mixed"
    assert checklist_action["draft_list_item_sources"]["items"][-1] == "default"


def test_checklist_item_provenance_is_preserved_across_edit_and_approval(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "Can you make me a checklist for remote work on 2026-04-08? I need to confirm VPN access and my headset."
            },
        )
        answer_payload = answer_response.json()
        run_id = answer_payload["run_id"]
        original_items = answer_payload["action_proposal"]["draft_payload"]["items"]

        edit_response = client.put(
            f"/runs/{run_id}/action-draft",
            json={
                "draft_payload": {
                    "title": answer_payload["action_proposal"]["draft_payload"]["title"],
                    "items": [
                        original_items[0],
                        original_items[1],
                        "Confirm office Wi-Fi access before the remote-work day starts.",
                        *original_items[3:],
                    ],
                }
            },
        )
        assert edit_response.status_code == 200
        edit_payload = edit_response.json()
        item_sources = edit_payload["action_proposal"]["draft_list_item_sources"]["items"]
        assert item_sources[0] == "default"
        assert item_sources[1] == "mixed"
        assert item_sources[2] == "user_edited"
        assert item_sources[-1] == "default"

        approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 2},
        )

    assert approval_response.status_code == 200
    approval_payload = approval_response.json()
    approved_item_sources = approval_payload["approved_payload_snapshot"][
        "draft_list_item_sources"
    ]["items"]
    assert approved_item_sources[0] == "default"
    assert approved_item_sources[1] == "mixed"
    assert approved_item_sources[2] == "user_edited"


def test_attendee_item_provenance_is_preserved_across_edit_and_approval(
    tmp_path: Path, monkeypatch
) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "My approved PTO on 2026-04-03 from 1 pm to 3 pm should be added to the team calendar with alex.kim and payroll@policypilot.example."
            },
        )
        answer_payload = answer_response.json()
        run_id = answer_payload["run_id"]
        original_payload = answer_payload["action_proposal"]["draft_payload"]

        edit_response = client.put(
            f"/runs/{run_id}/action-draft",
            json={
                "draft_payload": {
                    "title": original_payload["title"],
                    "date": original_payload["date"],
                    "time_range": original_payload["time_range"],
                    "attendees": [
                        "payroll@policypilot.example",
                        "alex.kim",
                        "manager.ops",
                    ],
                    "notes": original_payload["notes"],
                }
            },
        )
        assert edit_response.status_code == 200
        edit_payload = edit_response.json()
        attendee_sources = edit_payload["action_proposal"]["draft_list_item_sources"][
            "attendees"
        ]
        assert attendee_sources[0] == "extracted"
        assert attendee_sources[1] == "extracted"
        assert attendee_sources[2] == "user_edited"

        approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 2},
        )

    assert approval_response.status_code == 200
    approval_payload = approval_response.json()
    approved_attendee_sources = approval_payload["approved_payload_snapshot"][
        "draft_list_item_sources"
    ]["attendees"]
    assert approved_attendee_sources[0] == "extracted"
    assert approved_attendee_sources[1] == "extracted"
    assert approved_attendee_sources[2] == "user_edited"


def test_calendar_execution_result_includes_schedule_metadata(tmp_path: Path, monkeypatch) -> None:
    _configure_repo_corpus(tmp_path, monkeypatch)

    with TestClient(app) as client:
        client.post("/seed/import")
        answer_response = client.post(
            "/questions/ask",
            json={
                "question": "My approved PTO on 2026-04-03 from 1 pm to 3 pm should be added to the team calendar with alex.kim."
            },
        )
        run_id = answer_response.json()["run_id"]

        approval_response = client.post(
            f"/runs/{run_id}/approve",
            json={"proposal_revision": 1},
        )

    assert approval_response.status_code == 200
    payload = approval_response.json()
    assert payload["execution_result"]["status"] == "succeeded"
    assert payload["execution_result"]["output"]["contract_version"] == "tool_adapter.contract.v1"
    assert payload["execution_result"]["output"]["adapter_name"] == "mock.file_backed.v1"
    assert payload["execution_result"]["output"]["target_system"] == "internal.calendar"
    artifact_path = Path(payload["execution_result"]["output"]["artifact_path"])
    assert artifact_path.exists()
    artifact_payload = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert artifact_payload["request"]["tool_name"] == "create_calendar_event"
    assert artifact_payload["response"]["target_system"] == "internal.calendar"
    assert payload["execution_result"]["output"]["calendar_name"] == "Team Operations"
    assert payload["execution_result"]["output"]["starts_at"] == "2026-04-03T13:00:00"
    assert payload["execution_result"]["output"]["ends_at"] == "2026-04-03T15:00:00"
    assert payload["execution_result"]["output"]["attendee_count"] == 1
    assert payload["approved_payload_snapshot"]["draft_field_sources"]["attendees"] == "extracted"
