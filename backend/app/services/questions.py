from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
import re
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, status

from app.core.answer_modes import (
    AnswerMode,
    ConfiguredAnswerMode,
    DecisionMode,
    LLMDecisionSource,
    LLMDecisionSurface,
    LLMProvider,
)
from app.core.config import get_settings
from app.repositories.run_repository import create_run
from app.schemas.questions import (
    ActionProposal,
    AnswerConfidence,
    AnswerStatus,
    Citation,
    DecisionSources,
    ProposalFieldSource,
    QuestionAskResponse,
    RetrievedChunk,
    SupportCard,
)
from app.services.llm_answers import (
    generate_llm_decision_bundle,
    resolve_configured_llm_provider,
)
from app.services.proposals import normalize_action_payload_for_tool
from app.services.retrieval import search_policy_chunks, tokenize
from app.services.system_status import get_system_status


MONTH_LOOKUP = {
    name.lower(): month_number
    for month_number, name in enumerate(calendar.month_name)
    if name
}
MONTH_LOOKUP.update(
    {
        name.lower(): month_number
        for month_number, name in enumerate(calendar.month_abbr)
        if name
    }
)
WEEKDAY_LOOKUP = {
    name.lower(): weekday
    for weekday, name in enumerate(calendar.day_name)
}
WEEKDAY_LOOKUP.update(
    {
        name.lower(): weekday
        for weekday, name in enumerate(calendar.day_abbr)
    }
)
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
MENTION_PATTERN = re.compile(r"(?<!\w)@([A-Za-z0-9._-]+)\b")
ISO_DATE_PATTERN = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
MONTH_DAY_PATTERN = re.compile(
    r"\b("
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|"
    r"jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|sept|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
    r")\s+(\d{1,2})(?:,\s*(20\d{2}))?\b",
    re.IGNORECASE,
)
WEEKDAY_PATTERN = re.compile(
    r"\b(?:(next|this)\s+)?(monday|mon|tuesday|tue|wednesday|wed|thursday|thu|friday|fri|saturday|sat|sunday|sun)\b",
    re.IGNORECASE,
)
TIME_RANGE_PATTERN = re.compile(
    r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(?:to|-)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
    re.IGNORECASE,
)
TIME_HINT_PATTERN = re.compile(
    r"\b(?:around|at)\s+(\d{1,2}(?::\d{2})?\s*(?:am|pm))\b",
    re.IGNORECASE,
)
RELATIVE_TIME_HINTS = {
    "this morning": "this morning",
    "this afternoon": "this afternoon",
    "this evening": "this evening",
    "yesterday morning": "yesterday morning",
    "yesterday afternoon": "yesterday afternoon",
    "yesterday evening": "yesterday evening",
}
LOCATION_PATTERN = re.compile(
    r"\b(?:at|in|near)\s+([A-Za-z0-9][A-Za-z0-9\s-]{1,40}?"
    r"(?:airport|hotel|office|station|cafe|taxi|train|bus|lobby|security|terminal|gate|home|hq))\b",
    re.IGNORECASE,
)
AMOUNT_PATTERN = re.compile(
    r"(?:\$\s?(\d{2,4}(?:\.\d{1,2})?)|(\d{2,4}(?:\.\d{1,2})?)\s*(?:usd|dollars?))",
    re.IGNORECASE,
)
ATTENDEE_SEGMENT_PATTERN = re.compile(
    r"\b(?:with|include|invite|attendees?|cc)\s+([^\n?]+)",
    re.IGNORECASE,
)
ALIAS_TOKEN_PATTERN = re.compile(r"\b[A-Za-z0-9][A-Za-z0-9._-]{2,}\b")
ATTENDEE_STOPWORDS = {
    "calendar",
    "team",
    "leave",
    "travel",
    "approved",
    "pto",
    "remote",
    "work",
    "email",
    "event",
}
EXPENSE_ITEM_LABELS = {
    "monitor": "monitor",
    "chair": "chair",
    "keyboard": "keyboard",
    "desk": "desk",
    "webcam": "webcam",
    "headset": "headset",
    "mouse": "mouse",
    "dock": "dock",
}
DEVICE_LABELS = {
    "laptop": "laptop",
    "phone": "phone",
    "tablet": "tablet",
    "badge": "badge",
    "device": "device",
}
VALID_TOOL_NAMES = {
    "create_helpdesk_ticket",
    "draft_email",
    "create_calendar_event",
    "create_checklist",
}
TOOL_DECISION_REASON = {
    "create_helpdesk_ticket": "The lost-device policy requires an IT helpdesk report within one hour.",
    "draft_email": "The reimbursement policy directs documentation questions to Finance Operations.",
    "create_calendar_event": "The cited policy says the approved plan should be added to the team calendar.",
    "create_checklist": "The remote-work and manager-guidance policies describe several recurring preparation steps.",
}
TOOL_CITATION_REQUIREMENTS = {
    "create_helpdesk_ticket": {"lost-device-incident-policy"},
    "draft_email": {"expense-reimbursement-policy"},
    "create_calendar_event": {
        "leave-and-pto-policy",
        "business-travel-policy",
    },
    "create_checklist": {
        "remote-work-policy",
        "manager-approval-guidelines",
    },
}
DATE_VALUE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RANGE_VALUE_PATTERN = re.compile(r"^\d{2}:\d{2}-\d{2}:\d{2}$")
KOREAN_TEXT_PATTERN = re.compile(r"[가-힣]")


@dataclass(frozen=True)
class GeneratedAnswer:
    answer_text: str
    answer_status: AnswerStatus
    confidence: AnswerConfidence
    answer_mode: AnswerMode
    requested_answer_mode: ConfiguredAnswerMode
    llm_provider: LLMProvider
    llm_model: str | None
    decision_sources: DecisionSources
    degraded_from_llm: bool
    fallback_reason: str | None
    support_card: SupportCard | None
    rationale: str
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    action_proposal: ActionProposal | None
    latency_ms: int


def _iso_timestamp() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _truncate(text: str, limit: int) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return f"{normalized[: limit - 3].rstrip()}..."


def _split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    for sentence in text.replace("\n", " ").split(". "):
        normalized = sentence.strip()
        if not normalized:
            continue
        if not normalized.endswith("."):
            normalized = f"{normalized}."
        parts.append(normalized)
    return parts


def _sentence_score(sentence: str, query_tokens: list[str], base_score: float) -> float:
    sentence_tokens = set(tokenize(sentence))
    overlap = sum(1.0 for token in query_tokens if token in sentence_tokens)
    return base_score + overlap


def _build_citations(
    search_results: list[dict[str, object]],
    query_tokens: list[str],
) -> tuple[list[Citation], list[RetrievedChunk]]:
    citations: list[Citation] = []
    retrieved_chunks: list[RetrievedChunk] = []
    selected_results: list[dict[str, object]] = []
    seen_documents: set[str] = set()

    for result in search_results:
        document_id = str(result["document_id"])
        if document_id in seen_documents:
            continue
        selected_results.append(result)
        seen_documents.add(document_id)
        if len(selected_results) == 3:
            break

    if len(selected_results) < 3:
        for result in search_results:
            if result in selected_results:
                continue
            selected_results.append(result)
            if len(selected_results) == 3:
                break

    for result in selected_results:
        text = str(result["text"])
        sentences = _split_sentences(text)
        best_sentence = max(
            sentences,
            key=lambda sentence: _sentence_score(
                sentence, query_tokens, float(result["score"])
            ),
            default=text,
        )
        citations.append(
            Citation(
                chunk_id=str(result["chunk_id"]),
                document_id=str(result["document_id"]),
                title=str(result["title"]),
                section_title=str(result["section_title"]),
                snippet=_truncate(best_sentence, 220),
                source_path=str(result["source_path"]),
                score=float(result["score"]),
            )
        )
        retrieved_chunks.append(
            RetrievedChunk(
                chunk_id=str(result["chunk_id"]),
                document_id=str(result["document_id"]),
                title=str(result["title"]),
                section_title=str(result["section_title"]),
                text=text,
                source_path=str(result["source_path"]),
                score=float(result["score"]),
            )
        )

    return citations, retrieved_chunks


def _compose_answer(
    question: str,
    search_results: list[dict[str, object]],
    query_tokens: list[str],
) -> tuple[str, AnswerStatus, AnswerConfidence, str]:
    if not search_results:
        return (
            _localized_unsupported_answer(
                question,
                "현재 코퍼스에서 이 질문을 직접 뒷받침하는 정책 근거를 찾지 못했습니다.",
                "I could not find grounded policy evidence for that question in the current corpus.",
            ),
            "unsupported",
            "low",
            _localized_unsupported_answer(
                question,
                "질문과 강하게 일치하는 정책 조각을 검색하지 못했습니다.",
                "No retrieved chunks matched the question terms strongly enough.",
            ),
        )

    if _is_leave_balance_query(question, query_tokens):
        return (
            _localized_unsupported_answer(
                question,
                "현재 PolicyPilot은 정책 문서만 근거로 답합니다. 개인별 남은 휴가 일수나 연차 잔여 수량은 HR 시스템 데이터가 필요해서 여기서는 확인할 수 없습니다.",
                "The current PolicyPilot corpus explains leave rules, but it does not include employee-specific PTO balances or remaining leave data.",
            ),
            "unsupported",
            "low",
            _localized_unsupported_answer(
                question,
                "휴가 신청 규정은 찾았지만 개인 잔여 일수 데이터는 코퍼스에 없습니다.",
                "The leave policy was available, but the corpus does not contain personal leave balances.",
            ),
        )

    top_score = float(search_results[0]["score"])
    if top_score < 3.0 and len(query_tokens) >= 3:
        return (
            _localized_unsupported_answer(
                question,
                "현재 코퍼스에서 이 질문을 직접 뒷받침하는 정책 근거를 찾지 못했습니다.",
                "I could not find grounded policy evidence for that question in the current corpus.",
            ),
            "unsupported",
            "low",
            _localized_unsupported_answer(
                question,
                "약한 일치만 발견되어 신뢰 가능한 답변을 만들지 않았습니다.",
                "Only weak evidence matches were found, so the system did not answer confidently.",
            ),
        )

    supporting_results = [
        result
        for result in search_results
        if float(result["score"]) >= max(2.5, top_score * 0.55)
    ]

    candidate_sentences: list[str] = []
    for result in supporting_results[:3]:
        best_sentence = max(
            _split_sentences(str(result["text"])),
            key=lambda sentence: _sentence_score(
                sentence, query_tokens, float(result["score"])
            ),
            default=_truncate(str(result["text"]), 220),
        )
        if best_sentence not in candidate_sentences:
            candidate_sentences.append(best_sentence)
        if len(candidate_sentences) == 2:
            break

    if not candidate_sentences:
        candidate_sentences.append(_truncate(str(search_results[0]["text"]), 220))

    if top_score >= 6 or (top_score >= 4 and len(supporting_results) >= 2):
        answer_status: AnswerStatus = "answered"
        confidence: AnswerConfidence = "high" if top_score >= 6 else "medium"
        rationale = "Multiple relevant policy chunks supported the answer."
        answer_text = " ".join(candidate_sentences)
    elif top_score >= 3:
        answer_status = "answered"
        confidence = "medium"
        rationale = "A primary policy chunk supported the answer."
        answer_text = " ".join(candidate_sentences)
    else:
        answer_status = "partially_answered"
        confidence = "low"
        rationale = "Only a weak evidence match was found, so the answer is conservative."
        answer_text = (
            "The closest grounded policy evidence says: "
            f"{' '.join(candidate_sentences)} Review the cited section before acting."
        )

    return answer_text, answer_status, confidence, rationale


def _contains_korean(text: str) -> bool:
    return bool(KOREAN_TEXT_PATTERN.search(text))


def _localized_unsupported_answer(
    question: str,
    korean_text: str,
    english_text: str,
) -> str:
    return korean_text if _contains_korean(question) else english_text


def _is_leave_balance_query(question: str, query_tokens: list[str]) -> bool:
    lowered_question = question.lower()
    token_set = set(query_tokens)
    leave_related = bool({"leave", "pto", "vacation"} & token_set) or any(
        marker in question
        for marker in ("휴가", "연차", "병가", "PTO", "pto", "vacation", "leave")
    )
    if not leave_related:
        return False

    balance_markers = (
        "balance",
        "remaining",
        "left",
        "available",
        "accrued",
        "남았",
        "남은",
        "잔여",
        "몇일",
        "며칠",
        "남아",
    )
    return any(marker in lowered_question for marker in balance_markers) or any(
        marker in question for marker in ("남았", "남은", "잔여", "몇일", "며칠", "남아")
    )


def _build_support_card(
    question: str,
    answer_status: AnswerStatus,
    query_tokens: list[str],
) -> SupportCard | None:
    if answer_status != "unsupported":
        return None

    if _is_leave_balance_query(question, query_tokens):
        if _contains_korean(question):
            return SupportCard(
                kind="system_integration_required",
                title="HR 시스템 연동이 필요한 질문입니다",
                system_name="HR 시스템",
                body=(
                    "정책 문서만으로는 개인별 남은 휴가 일수를 확인할 수 없습니다. "
                    "이 질문은 사내 인사 시스템의 개인 근태 데이터가 함께 필요합니다."
                ),
                bullets=[
                    "현재 MVP는 정책 문서와 절차 안내만 지원합니다.",
                    "남은 연차, 사용 내역, 이월분은 HR 시스템 또는 그룹웨어 데이터가 필요합니다.",
                    "실서비스에서는 HRIS 연동 후 개인 잔여 휴가 정보를 함께 보여줄 수 있습니다.",
                ],
                cta_label="HR 시스템 연결 필요",
            )

        return SupportCard(
            kind="system_integration_required",
            title="This question needs an HR system integration",
            system_name="HR system",
            body=(
                "Policy documents alone cannot determine a personal PTO balance. "
                "This request needs employee-specific attendance data from the HR system."
            ),
            bullets=[
                "The current MVP supports policy and procedure guidance only.",
                "Remaining leave balance and usage history require HR or groupware data.",
                "A production version would answer this after an HRIS integration.",
            ],
            cta_label="Requires HR system integration",
        )

    return None


def _next_week_monday() -> str:
    today = date.today()
    days_until_monday = (7 - today.weekday()) % 7
    if days_until_monday == 0:
        days_until_monday = 7
    return (today + timedelta(days=days_until_monday)).isoformat()


def _dedupe_strings(values: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []
    for value in values:
        normalized = value.strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(normalized)
    return deduped


def _field_source_from_flag(is_extracted: bool) -> ProposalFieldSource:
    return "extracted" if is_extracted else "default"


def _default_decision_sources() -> dict[str, LLMDecisionSource]:
    return {
        "answer": "deterministic",
        "extraction": "deterministic",
        "routing": "deterministic",
        "proposal": "deterministic",
    }


def _configured_requested_answer_mode(
    requested_decision_mode: DecisionMode,
    enabled_surfaces: tuple[LLMDecisionSurface, ...],
) -> ConfiguredAnswerMode:
    if requested_decision_mode == "deterministic":
        return "deterministic"
    if "answer_composition" in enabled_surfaces:
        return "llm"
    return "deterministic"


def _resolve_requested_decision_mode(
    requested_decision_mode: DecisionMode | None,
) -> DecisionMode:
    if requested_decision_mode is not None:
        return requested_decision_mode
    return get_settings().decision_mode


def _enabled_decision_surfaces(
    requested_decision_mode: DecisionMode,
) -> tuple[LLMDecisionSurface, ...]:
    if requested_decision_mode == "deterministic":
        return ()
    return get_settings().llm_decision_surfaces


def _normalize_optional_text(value: Any) -> str | None:
    normalized = " ".join(str(value or "").split())
    return normalized or None


def _normalize_optional_device_label(value: Any) -> str | None:
    normalized = _normalize_optional_text(value)
    if normalized is None:
        return None
    lowered = normalized.lower()
    if lowered in DEVICE_LABELS:
        return DEVICE_LABELS[lowered]
    return None


def _normalize_optional_date(value: Any) -> str | None:
    normalized = _normalize_optional_text(value)
    if normalized is None or not DATE_VALUE_PATTERN.match(normalized):
        return None
    return normalized


def _normalize_optional_time_range(value: Any) -> str | None:
    normalized = _normalize_optional_text(value)
    if normalized is None or not TIME_RANGE_VALUE_PATTERN.match(normalized):
        return None
    return normalized


def _normalize_optional_attendees(value: Any) -> list[str]:
    if isinstance(value, list):
        items = value
    elif value in (None, ""):
        items = []
    else:
        items = str(value).splitlines()
    normalized = _dedupe_strings([str(item) for item in items])
    valid_attendees: list[str] = []
    for attendee in normalized:
        if "@" in attendee:
            valid_attendees.append(attendee)
            continue
        if "." in attendee or "-" in attendee or "_" in attendee:
            valid_attendees.append(attendee)
    return valid_attendees


def _normalize_optional_checklist_items(value: Any) -> list[str]:
    if isinstance(value, list):
        items = value
    elif value in (None, ""):
        items = []
    else:
        items = str(value).splitlines()
    normalized = _dedupe_strings(
        [" ".join(str(item).split()) for item in items if str(item).strip()]
    )
    return [item for item in normalized if 3 <= len(item) <= 120]


def _collect_deterministic_signals(question: str) -> dict[str, Any]:
    return {
        "date": _extract_date(question),
        "time_range": _extract_time_range(question),
        "attendees": _extract_attendees(question),
        "device_label": _extract_device_label(question),
        "location_hint": _extract_location_hint(question),
        "time_hint": _extract_time_hint(question),
        "sensitivity_hint": _extract_sensitivity_hint(question),
        "reimbursement_amount": _extract_reimbursement_amount(question),
        "expense_item": _extract_expense_item(question),
        "checklist_items": [],
    }


def _normalize_llm_extracted_fields(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "date": _normalize_optional_date(payload.get("date")),
        "time_range": _normalize_optional_time_range(payload.get("time_range")),
        "attendees": _normalize_optional_attendees(payload.get("attendees")),
        "device_label": _normalize_optional_device_label(payload.get("device_label")),
        "location_hint": _normalize_optional_text(payload.get("location_hint")),
        "time_hint": _normalize_optional_text(payload.get("time_hint")),
        "sensitivity_hint": _normalize_optional_text(payload.get("sensitivity_hint")),
        "reimbursement_amount": _normalize_optional_text(
            payload.get("reimbursement_amount")
        ),
        "expense_item": _normalize_optional_text(payload.get("expense_item")),
        "checklist_items": _normalize_optional_checklist_items(
            payload.get("checklist_items")
        ),
    }


def _merge_signals(
    deterministic_signals: dict[str, Any],
    llm_signals: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    merged = dict(deterministic_signals)
    used_llm_signal = False

    for key, value in llm_signals.items():
        if value in (None, "", []):
            continue
        if merged.get(key) != value:
            merged[key] = value
            used_llm_signal = True

    return merged, used_llm_signal


def _extract_date(question: str) -> str | None:
    if iso_match := ISO_DATE_PATTERN.search(question):
        return iso_match.group(1)

    lowered = question.lower()
    today = date.today()

    if "today" in lowered:
        return today.isoformat()
    if "tomorrow" in lowered:
        return (today + timedelta(days=1)).isoformat()

    if month_day_match := MONTH_DAY_PATTERN.search(question):
        month_label, day_label, year_label = month_day_match.groups()
        month_value = MONTH_LOOKUP[month_label.lower()]
        year_value = int(year_label) if year_label else today.year
        candidate = date(year_value, month_value, int(day_label))
        if not year_label and candidate < today:
            candidate = date(today.year + 1, month_value, int(day_label))
        return candidate.isoformat()

    if weekday_match := WEEKDAY_PATTERN.search(question):
        relative_label, weekday_label = weekday_match.groups()
        target_weekday = WEEKDAY_LOOKUP[weekday_label.lower()]
        days_until_target = (target_weekday - today.weekday()) % 7
        if relative_label and relative_label.lower() == "next":
            days_until_target = days_until_target or 7
        elif days_until_target == 0:
            days_until_target = 7
        return (today + timedelta(days=days_until_target)).isoformat()

    return None


def _normalize_clock(
    hour_label: str,
    minute_label: str | None,
    meridiem: str | None,
    fallback_meridiem: str | None = None,
) -> tuple[int, int]:
    hour_value = int(hour_label)
    minute_value = int(minute_label or "0")
    applied_meridiem = (meridiem or fallback_meridiem or "").lower()

    if applied_meridiem:
        if hour_value == 12:
            hour_value = 0 if applied_meridiem == "am" else 12
        elif applied_meridiem == "pm":
            hour_value += 12

    return hour_value, minute_value


def _extract_time_range(question: str) -> str | None:
    best_match: re.Match[str] | None = None
    best_score = -1

    for match in TIME_RANGE_PATTERN.finditer(question):
        matched_text = match.group(0).lower()
        start_hour, start_minute, start_meridiem, end_hour, end_minute, end_meridiem = match.groups()
        score = 0
        if start_meridiem or end_meridiem:
            score += 2
        if start_minute or end_minute or ":" in matched_text:
            score += 1
        if " to " in matched_text:
            score += 1

        if score > best_score:
            best_match = match
            best_score = score

    if best_match is None or best_score < 1:
        if "all day" in question.lower() or "full day" in question.lower():
            return "09:00-18:00"
        return None

    start_hour, start_minute, start_meridiem, end_hour, end_minute, end_meridiem = best_match.groups()
    start_clock = _normalize_clock(
        start_hour,
        start_minute,
        start_meridiem,
        end_meridiem,
    )
    end_clock = _normalize_clock(
        end_hour,
        end_minute,
        end_meridiem,
        start_meridiem,
    )
    return f"{start_clock[0]:02d}:{start_clock[1]:02d}-{end_clock[0]:02d}:{end_clock[1]:02d}"


def _extract_attendees(question: str) -> list[str]:
    attendees: list[str] = []
    emails = EMAIL_PATTERN.findall(question)
    attendees.extend(emails)
    attendees.extend(MENTION_PATTERN.findall(question))

    for segment in ATTENDEE_SEGMENT_PATTERN.findall(question):
        for raw_part in re.split(r",|\band\b", segment):
            candidate = raw_part.strip().strip(".")
            if not candidate:
                continue
            candidate_without_emails = candidate
            for email in emails:
                candidate_without_emails = candidate_without_emails.replace(email, " ")
            for alias_match in ALIAS_TOKEN_PATTERN.findall(candidate_without_emails):
                if alias_match.lower() in ATTENDEE_STOPWORDS:
                    continue
                if "." in alias_match or "-" in alias_match or "_" in alias_match:
                    attendees.append(alias_match)

    return _dedupe_strings(attendees)


def _extract_device_label(question: str) -> str:
    lowered = question.lower()
    for token, label in DEVICE_LABELS.items():
        if token in lowered:
            return label
    return "device"


def _extract_location_hint(question: str) -> str | None:
    match = LOCATION_PATTERN.search(question)
    if match is None:
        return None
    return " ".join(match.group(1).split())


def _extract_time_hint(question: str) -> str | None:
    match = TIME_HINT_PATTERN.search(question)
    if match is not None:
        return " ".join(match.group(1).upper().split())

    lowered = question.lower()
    for phrase, normalized in RELATIVE_TIME_HINTS.items():
        if phrase in lowered:
            return normalized

    return None


def _extract_sensitivity_hint(question: str) -> str | None:
    lowered = question.lower()
    if "customer data" in lowered:
        return "It may contain customer data."
    if "confidential" in lowered or "sensitive" in lowered or "pii" in lowered:
        return "It may contain sensitive information."
    if "source code" in lowered or "production" in lowered:
        return "It may contain production or engineering information."
    return None


def _extract_reimbursement_amount(question: str) -> str | None:
    match = AMOUNT_PATTERN.search(question)
    if match is None:
        return None
    amount_label = match.group(1) or match.group(2)
    amount_value = float(amount_label)
    if amount_value.is_integer():
        return f"${int(amount_value)}"
    return f"${amount_value:.2f}"


def _extract_expense_item(question: str) -> str | None:
    lowered = question.lower()
    for token, label in EXPENSE_ITEM_LABELS.items():
        if token in lowered:
            return label
    return None


def _build_helpdesk_payload(
    question: str,
    signals: dict[str, Any],
) -> tuple[dict[str, str], dict[str, ProposalFieldSource]]:
    device_label = str(signals.get("device_label") or "device")
    location_hint = signals.get("location_hint")
    time_hint = signals.get("time_hint")
    sensitivity_hint = signals.get("sensitivity_hint")
    device_extracted = device_label != "device"
    description_extracted = bool(
        device_extracted or location_hint or time_hint or sensitivity_hint
    )

    title = (
        f"Report lost company {device_label}"
        if device_label != "device"
        else "Report lost company device"
    )

    description_parts = [
        (
            f"A company-issued {device_label} was lost."
            if device_label != "device"
            else "A company-issued device was lost."
        )
    ]
    if location_hint:
        description_parts.append(f"Last known location: {location_hint}.")
    if time_hint:
        description_parts.append(f"Approximate time of loss: {time_hint}.")
    if sensitivity_hint:
        description_parts.append(sensitivity_hint)
    description_parts.append(
        "Include whether remote wipe or account lock steps may be needed."
    )

    return (
        {
            "category": "Security Incident",
            "title": title,
            "description": " ".join(description_parts),
            "priority": "High",
        },
        {
            "category": "default",
            "title": _field_source_from_flag(device_extracted),
            "description": _field_source_from_flag(description_extracted),
            "priority": "default",
        },
    )


def _build_reimbursement_email_payload(
    question: str,
    signals: dict[str, Any],
) -> tuple[dict[str, str], dict[str, ProposalFieldSource]]:
    amount_label = signals.get("reimbursement_amount")
    item_label = signals.get("expense_item")
    asks_for_approval = "approval" in question.lower() or "manager" in question.lower()
    subject = "Home office reimbursement question"
    if item_label:
        subject = f"Home office reimbursement for {item_label} purchase"

    body_lines = [
        "Hello Finance Operations,",
        "",
        "I am reviewing the home office reimbursement policy and want to confirm my reimbursement details.",
    ]
    if amount_label or item_label:
        detail_parts: list[str] = []
        if amount_label:
            detail_parts.append(amount_label)
        if item_label:
            detail_parts.append(item_label)
        body_lines.append(
            f"My question is about {' '.join(detail_parts)} and whether it is eligible under the current policy."
        )
    if asks_for_approval:
        body_lines.append(
            "Please also confirm whether written manager approval is needed before I submit the request."
        )
    body_lines.extend(["", "Thank you."])

    return (
        {
            "recipient": "finance-ops@policypilot.example",
            "subject": subject,
            "body": "\n".join(body_lines),
        },
        {
            "recipient": "default",
            "subject": _field_source_from_flag(bool(item_label)),
            "body": _field_source_from_flag(
                bool(amount_label or item_label or asks_for_approval)
            ),
        },
    )


def _build_calendar_payload(
    question: str,
    title_prefix: str,
    notes: str,
    signals: dict[str, Any],
) -> tuple[
    dict[str, object],
    dict[str, ProposalFieldSource],
    dict[str, list[ProposalFieldSource]],
]:
    extracted_date = signals.get("date")
    extracted_time_range = signals.get("time_range")
    date_value = extracted_date or _next_week_monday()
    time_range = extracted_time_range or "09:00-18:00"
    attendees = list(signals.get("attendees") or [])
    title = f"{title_prefix} - {date_value}"
    notes_source: ProposalFieldSource = "default"
    attendee_sources = ["extracted" for _ in attendees]

    if attendees:
        notes = (
            f"{notes} Requested attendees were copied from the question."
        )
        notes_source = "mixed"

    return (
        {
            "title": title,
            "date": date_value,
            "time_range": time_range,
            "attendees": attendees,
            "notes": notes,
        },
        {
            "title": _field_source_from_flag(bool(extracted_date)),
            "date": _field_source_from_flag(bool(extracted_date)),
            "time_range": _field_source_from_flag(bool(extracted_time_range)),
            "attendees": _field_source_from_flag(bool(attendees)),
            "notes": notes_source,
        },
        {"attendees": attendee_sources},
    )


def _build_remote_work_checklist_payload(
    question: str,
    signals: dict[str, Any],
) -> tuple[
    dict[str, object],
    dict[str, ProposalFieldSource],
    dict[str, list[ProposalFieldSource]],
]:
    question_tokens = tokenize(question)
    date_value = signals.get("date")
    mentions_setup_detail = any(
        token in question_tokens
        for token in ("vpn", "headset", "monitor", "dock", "charger", "keyboard", "mouse")
    )
    item_entries: list[tuple[str, ProposalFieldSource]] = [
        (
            "Confirm manager approval for the remote-work arrangement.",
            "default",
        ),
        (
            (
                f"Add the planned remote day for {date_value} to the team calendar by 6:00 PM on the previous business day."
                if date_value
                else "Add the planned remote day to the team calendar by 6:00 PM on the previous business day."
            ),
            "mixed" if date_value else "default",
        ),
    ]

    if "vpn" in question_tokens:
        item_entries.append(
            ("Verify VPN access before the remote-work day starts.", "mixed")
        )
    if any(
        token in question_tokens
        for token in ("headset", "monitor", "dock", "charger", "keyboard", "mouse")
    ):
        item_entries.append(
            (
                "Check that company-issued accessories are ready before the remote-work day starts.",
                "mixed",
            )
        )

    for item in signals.get("checklist_items", []):
        item_entries.append((str(item), "mixed"))

    item_entries.extend(
        [
            ("Use a company-issued device while working remotely.", "default"),
            (
                "Use only approved collaboration tools during the remote-work day.",
                "default",
            ),
        ]
    )

    deduped_entries: list[tuple[str, ProposalFieldSource]] = []
    seen_items: set[str] = set()
    for item_text, item_source in item_entries:
        if item_text in seen_items:
            continue
        deduped_entries.append((item_text, item_source))
        seen_items.add(item_text)
        if len(deduped_entries) == 6:
            break

    items = [item_text for item_text, _ in deduped_entries]
    item_sources = [item_source for _, item_source in deduped_entries]

    title = (
        f"Remote work checklist for {date_value}"
        if date_value
        else "Remote work day checklist"
    )
    field_item_source: ProposalFieldSource = (
        "mixed" if date_value or mentions_setup_detail else "default"
    )
    return (
        {
            "title": title,
            "items": items,
        },
        {
            "title": _field_source_from_flag(bool(date_value)),
            "items": field_item_source,
        },
        {"items": item_sources},
    )


def _question_contains(query_tokens: list[str], *candidates: str) -> bool:
    token_set = set(query_tokens)
    return any(candidate in token_set for candidate in candidates)


def _deterministic_route_tool(
    question: str,
    citations: list[Citation],
) -> str | None:
    query_tokens = tokenize(question)
    citation_ids = {citation.document_id for citation in citations}

    if "lost-device-incident-policy" in citation_ids and _question_contains(
        query_tokens,
        "lost",
        "device",
        "security",
        "laptop",
        "phone",
        "helpdesk",
    ):
        return "create_helpdesk_ticket"

    if "expense-reimbursement-policy" in citation_ids and _question_contains(
        query_tokens,
        "expense",
        "reimbursement",
        "home",
        "office",
        "receipt",
        "documentation",
        "limit",
        "approval",
    ):
        return "draft_email"

    if (
        "leave-and-pto-policy" in citation_ids
        and _question_contains(
            query_tokens, "leave", "pto", "vacation", "calendar", "approved", "next"
        )
    ) or (
        "business-travel-policy" in citation_ids
        and _question_contains(query_tokens, "travel", "calendar", "booking", "confirmed")
    ):
        return "create_calendar_event"

    if (
        "remote-work-policy" in citation_ids or "manager-approval-guidelines" in citation_ids
    ) and _question_contains(
        query_tokens,
        "checklist",
        "prepare",
        "preparation",
        "step",
        "steps",
    ):
        return "create_checklist"

    return None


def _tool_supported_by_citations(
    tool_name: str,
    citations: list[Citation],
) -> bool:
    required_citations = TOOL_CITATION_REQUIREMENTS.get(tool_name)
    if required_citations is None:
        return False
    citation_ids = {citation.document_id for citation in citations}
    return bool(required_citations & citation_ids)


def _validated_routed_tool_name(
    candidate_tool_name: str | None,
    citations: list[Citation],
) -> str | None:
    if not candidate_tool_name:
        return None
    normalized = candidate_tool_name.strip()
    if normalized == "none":
        return None
    if normalized not in VALID_TOOL_NAMES:
        return None
    if not _tool_supported_by_citations(normalized, citations):
        return None
    return normalized


def _proposal_reason_for_tool(tool_name: str) -> str:
    return TOOL_DECISION_REASON[tool_name]


def _build_proposal_from_validated_payload(
    *,
    tool_name: str,
    draft_payload: dict[str, Any],
    draft_field_sources: dict[str, ProposalFieldSource],
    draft_list_item_sources: dict[str, list[ProposalFieldSource]] | None = None,
) -> ActionProposal:
    return ActionProposal(
        proposal_id=f"proposal_{uuid4().hex[:10]}",
        status="action_draft",
        tool_name=tool_name,
        reason=_proposal_reason_for_tool(tool_name),
        draft_payload=draft_payload,
        draft_field_sources=draft_field_sources,
        draft_list_item_sources=draft_list_item_sources or {},
        proposal_revision=1,
    )


def _build_proposal_for_tool(
    *,
    question: str,
    citations: list[Citation],
    tool_name: str | None,
    signals: dict[str, Any],
) -> ActionProposal | None:
    if tool_name is None:
        return None

    citation_ids = {citation.document_id for citation in citations}

    if tool_name == "create_helpdesk_ticket":
        draft_payload, draft_field_sources = _build_helpdesk_payload(question, signals)
        return _build_proposal_from_validated_payload(
            tool_name=tool_name,
            draft_payload=draft_payload,
            draft_field_sources=draft_field_sources,
        )

    if tool_name == "draft_email":
        draft_payload, draft_field_sources = _build_reimbursement_email_payload(
            question,
            signals,
        )
        return _build_proposal_from_validated_payload(
            tool_name=tool_name,
            draft_payload=draft_payload,
            draft_field_sources=draft_field_sources,
        )

    if tool_name == "create_calendar_event":
        title = (
            "Approved PTO"
            if "leave-and-pto-policy" in citation_ids
            else "Approved business travel"
        )
        notes = (
            "Approved planned leave should be added to the team calendar so coverage can be adjusted."
            if "leave-and-pto-policy" in citation_ids
            else "Approved travel dates should be added to the team calendar once confirmed."
        )
        (
            draft_payload,
            draft_field_sources,
            draft_list_item_sources,
        ) = _build_calendar_payload(
            question,
            title,
            notes,
            signals,
        )
        return _build_proposal_from_validated_payload(
            tool_name=tool_name,
            draft_payload=draft_payload,
            draft_field_sources=draft_field_sources,
            draft_list_item_sources=draft_list_item_sources,
        )

    if tool_name == "create_checklist":
        (
            draft_payload,
            draft_field_sources,
            draft_list_item_sources,
        ) = _build_remote_work_checklist_payload(question, signals)
        return _build_proposal_from_validated_payload(
            tool_name=tool_name,
            draft_payload=draft_payload,
            draft_field_sources=draft_field_sources,
            draft_list_item_sources=draft_list_item_sources,
        )

    return None


def _proposal_sources_from_llm_payload(
    payload: dict[str, Any],
) -> tuple[
    dict[str, ProposalFieldSource],
    dict[str, list[ProposalFieldSource]],
]:
    field_sources: dict[str, ProposalFieldSource] = {}
    list_item_sources: dict[str, list[ProposalFieldSource]] = {}

    for key, value in payload.items():
        if isinstance(value, list):
            list_source: ProposalFieldSource = "mixed" if value else "default"
            item_source: ProposalFieldSource = "mixed"
            if key == "attendees":
                list_source = "extracted" if value else "default"
                item_source = "extracted"
            field_sources[key] = list_source
            list_item_sources[key] = [item_source for _ in value]
        else:
            field_sources[key] = "extracted" if str(value).strip() else "default"

    return field_sources, list_item_sources


def _build_llm_drafted_proposal(
    *,
    tool_name: str,
    raw_payload: dict[str, Any] | None,
) -> ActionProposal | None:
    if raw_payload is None:
        return None

    try:
        normalized_payload = normalize_action_payload_for_tool(tool_name, raw_payload)
    except HTTPException:
        return None

    (
        draft_field_sources,
        draft_list_item_sources,
    ) = _proposal_sources_from_llm_payload(normalized_payload)
    return _build_proposal_from_validated_payload(
        tool_name=tool_name,
        draft_payload=normalized_payload,
        draft_field_sources=draft_field_sources,
        draft_list_item_sources=draft_list_item_sources,
    )


def _enrich_answer_with_policy_sentence(
    answer_text: str,
    action_proposal: ActionProposal | None,
    citations: list[Citation],
) -> str:
    if action_proposal is None:
        return answer_text

    citation_ids = {citation.document_id for citation in citations}
    additions: list[str] = []

    if (
        action_proposal.tool_name == "create_helpdesk_ticket"
        and "lost-device-incident-policy" in citation_ids
    ):
        additions.append(
            "The fastest approved path is to create a helpdesk ticket with category Security Incident."
        )

    if (
        action_proposal.tool_name == "create_calendar_event"
        and "leave-and-pto-policy" in citation_ids
    ):
        additions.append(
            "Approved planned leave must be added to the team calendar so coverage and meetings can be adjusted."
        )

    if (
        action_proposal.tool_name == "create_checklist"
        and "remote-work-policy" in citation_ids
    ):
        additions.append(
            "Employees are responsible for using company-issued devices and approved collaboration tools while working remotely."
        )

    enriched_answer = answer_text
    for addition in additions:
        if addition not in enriched_answer:
            enriched_answer = f"{enriched_answer} {addition}".strip()

    return enriched_answer


def _build_fallback_reason(reasons: list[str]) -> str | None:
    unique_reasons: list[str] = []
    seen: set[str] = set()

    for reason in reasons:
        normalized = reason.strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        unique_reasons.append(normalized)

    if not unique_reasons:
        return None
    return "; ".join(unique_reasons)


def generate_answer(
    question: str,
    requested_decision_mode: DecisionMode | None = None,
    conversation_messages: list[dict[str, str]] | None = None,
) -> GeneratedAnswer:
    started_at = perf_counter()
    settings = get_settings()
    resolved_decision_mode = _resolve_requested_decision_mode(requested_decision_mode)
    enabled_surfaces = _enabled_decision_surfaces(resolved_decision_mode)
    requested_answer_mode = _configured_requested_answer_mode(
        resolved_decision_mode,
        enabled_surfaces,
    )
    query_tokens = tokenize(question)
    search_results = search_policy_chunks(question)
    deterministic_answer_text, answer_status, confidence, rationale = _compose_answer(
        question,
        search_results,
        query_tokens,
    )
    citations, retrieved_chunks = _build_citations(search_results, query_tokens)
    if answer_status == "unsupported":
        citations = []
        retrieved_chunks = []

    deterministic_signals = _collect_deterministic_signals(question)
    deterministic_tool_name = _validated_routed_tool_name(
        _deterministic_route_tool(question, citations),
        citations,
    )
    support_card = _build_support_card(question, answer_status, query_tokens)
    deterministic_action_proposal = _build_proposal_for_tool(
        question=question,
        citations=citations,
        tool_name=deterministic_tool_name,
        signals=deterministic_signals,
    )
    llm_context_answer = _enrich_answer_with_policy_sentence(
        deterministic_answer_text,
        deterministic_action_proposal,
        citations,
    )

    decision_sources = _default_decision_sources()
    configured_provider = (
        resolve_configured_llm_provider()
        if resolved_decision_mode != "deterministic"
        else "none"
    )
    llm_provider: LLMProvider = configured_provider
    llm_model = settings.llm_model if configured_provider != "none" else None
    fallback_reasons: list[str] = []
    merged_signals = dict(deterministic_signals)
    final_tool_name = deterministic_tool_name
    action_proposal = deterministic_action_proposal
    answer_text = _enrich_answer_with_policy_sentence(
        deterministic_answer_text,
        action_proposal,
        citations,
    )

    llm_attempt = generate_llm_decision_bundle(
        question=question,
        conversation_messages=conversation_messages,
        deterministic_answer=llm_context_answer,
        answer_status=answer_status,
        confidence=confidence,
        rationale=rationale,
        citations=citations,
        retrieved_chunks=retrieved_chunks,
        action_proposal=deterministic_action_proposal,
        enabled_surfaces=enabled_surfaces,
    )

    if llm_attempt.bundle is None:
        if (
            resolved_decision_mode != "deterministic"
            and llm_attempt.failure_reason not in {None, "llm_not_requested"}
        ):
            fallback_reasons.append(llm_attempt.failure_reason)
    else:
        llm_provider = llm_attempt.bundle.provider
        llm_model = llm_attempt.bundle.model

        if "parameter_extraction" in enabled_surfaces:
            llm_signals = _normalize_llm_extracted_fields(
                llm_attempt.bundle.extracted_fields
            )
            merged_signals, used_llm_signal = _merge_signals(
                deterministic_signals,
                llm_signals,
            )
            if used_llm_signal:
                decision_sources["extraction"] = "local_llm"

        if "tool_routing" in enabled_surfaces and llm_attempt.bundle.tool_name is not None:
            routed_tool_name = llm_attempt.bundle.tool_name.strip()
            if routed_tool_name == "none":
                if deterministic_tool_name is not None:
                    decision_sources["routing"] = "local_llm"
                final_tool_name = None
            else:
                validated_tool_name = _validated_routed_tool_name(
                    routed_tool_name,
                    citations,
                )
                if validated_tool_name is None:
                    fallback_reasons.append("invalid_tool_suggestion")
                else:
                    final_tool_name = validated_tool_name
                    if validated_tool_name != deterministic_tool_name:
                        decision_sources["routing"] = "local_llm"

        if final_tool_name is None:
            action_proposal = None
        else:
            llm_drafted_proposal: ActionProposal | None = None
            if "proposal_drafting" in enabled_surfaces:
                llm_drafted_proposal = _build_llm_drafted_proposal(
                    tool_name=final_tool_name,
                    raw_payload=llm_attempt.bundle.draft_payload,
                )
                if (
                    llm_attempt.bundle.draft_payload is not None
                    and llm_drafted_proposal is None
                ):
                    fallback_reasons.append("invalid_proposal_payload")

            if llm_drafted_proposal is not None:
                action_proposal = llm_drafted_proposal
                decision_sources["proposal"] = "local_llm"
            else:
                action_proposal = _build_proposal_for_tool(
                    question=question,
                    citations=citations,
                    tool_name=final_tool_name,
                    signals=merged_signals,
                )

        deterministic_final_answer = _enrich_answer_with_policy_sentence(
            deterministic_answer_text,
            action_proposal,
            citations,
        )
        answer_text = deterministic_final_answer

        if "answer_composition" in enabled_surfaces:
            if llm_attempt.bundle.answer_text:
                answer_text = _enrich_answer_with_policy_sentence(
                    llm_attempt.bundle.answer_text,
                    action_proposal,
                    citations,
                )
                decision_sources["answer"] = "local_llm"
            else:
                fallback_reasons.append("missing_answer_composition")

    answer_mode: AnswerMode = (
        "llm" if decision_sources["answer"] == "local_llm" else "deterministic"
    )
    degraded_from_llm = (
        resolved_decision_mode != "deterministic" and bool(fallback_reasons)
    )
    latency_ms = int((perf_counter() - started_at) * 1000)

    return GeneratedAnswer(
        answer_text=answer_text,
        answer_status=answer_status,
        confidence=confidence,
        answer_mode=answer_mode,
        requested_answer_mode=requested_answer_mode,
        llm_provider=llm_provider,
        llm_model=llm_model,
        decision_sources=DecisionSources.model_validate(decision_sources),
        degraded_from_llm=degraded_from_llm,
        fallback_reason=_build_fallback_reason(fallback_reasons),
        support_card=support_card,
        rationale=rationale,
        citations=citations,
        retrieved_chunks=retrieved_chunks,
        action_proposal=action_proposal,
        latency_ms=latency_ms,
    )


def ask_question(
    question: str,
    requested_decision_mode: DecisionMode | None = None,
) -> QuestionAskResponse:
    from app.services.session_chat import ask_question_compat

    return ask_question_compat(
        question=question,
        requested_decision_mode=requested_decision_mode,
    )
