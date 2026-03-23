from __future__ import annotations

from collections import Counter
import re

from app.repositories.document_repository import list_chunks_for_retrieval


TOKEN_PATTERN = re.compile(r"[a-z0-9]+|[가-힣]+")
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "be",
    "can",
    "company",
    "do",
    "for",
    "how",
    "i",
    "if",
    "in",
    "is",
    "it",
    "me",
    "my",
    "of",
    "on",
    "or",
    "policy",
    "the",
    "to",
    "what",
    "when",
    "with",
    "나",
    "내",
    "저",
    "제",
    "몇",
    "몇일",
    "며칠",
    "얼마나",
    "어떻게",
    "뭐",
    "무엇",
    "관련",
    "문의",
    "정책",
}
SYNONYMS = {
    "pto": "leave",
    "vacation": "leave",
    "approval": "approve",
    "approved": "approve",
    "added": "add",
    "ill": "sick",
    "illness": "sick",
    "laptop": "device",
    "phone": "device",
    "preparing": "prepare",
    "stolen": "lost",
    "stole": "lost",
    "ticket": "helpdesk",
    "calendar": "schedule",
    "휴가": "leave",
    "연차": "leave",
    "병가": "sick",
    "재택": "remote",
    "원격": "remote",
    "출장": "travel",
    "정산": "reimbursement",
    "환급": "reimbursement",
    "영수증": "receipt",
    "기기": "device",
    "노트북": "laptop",
    "분실": "lost",
    "도난": "lost",
    "승인": "approve",
    "관리자": "manager",
    "캘린더": "schedule",
    "일정": "schedule",
    "체크리스트": "checklist",
    "준비": "prepare",
    "티켓": "helpdesk",
}
PHRASE_EXPANSIONS = {
    "재택근무": ("remote", "work"),
    "원격근무": ("remote", "work"),
    "원격 근무": ("remote", "work"),
    "재택 근무": ("remote", "work"),
    "휴가": ("leave", "pto", "vacation"),
    "연차": ("leave", "pto", "vacation"),
    "병가": ("sick", "leave"),
    "출장": ("travel", "business"),
    "출장비": ("travel", "expense"),
    "비용 정산": ("expense", "reimbursement"),
    "경비 정산": ("expense", "reimbursement"),
    "비용": ("expense",),
    "정산": ("expense", "reimbursement"),
    "환급": ("expense", "reimbursement"),
    "영수증": ("receipt", "documentation"),
    "노트북": ("laptop", "device"),
    "휴대폰": ("phone", "device"),
    "핸드폰": ("phone", "device"),
    "기기": ("device",),
    "분실": ("lost",),
    "도난": ("lost",),
    "관리자 승인": ("manager", "approve", "approval"),
    "승인": ("approve", "approval"),
    "캘린더": ("calendar", "schedule"),
    "일정": ("calendar", "schedule"),
    "체크리스트": ("checklist", "prepare", "steps"),
    "준비": ("prepare",),
    "헬프데스크": ("helpdesk", "ticket"),
    "티켓": ("helpdesk", "ticket"),
}


def _normalize_token(token: str) -> str:
    normalized = SYNONYMS.get(token, token)
    if normalized.endswith("ies") and len(normalized) > 4:
        return f"{normalized[:-3]}y"
    if normalized.endswith("s") and len(normalized) > 3:
        return normalized[:-1]
    return normalized


def tokenize(text: str) -> list[str]:
    lowered_text = text.lower()
    tokens = [_normalize_token(token) for token in TOKEN_PATTERN.findall(lowered_text)]
    expanded_tokens: set[str] = set()
    for phrase, mapped_tokens in PHRASE_EXPANSIONS.items():
        if phrase in lowered_text:
            expanded_tokens.update(mapped_tokens)

    tokens.extend(_normalize_token(token) for token in sorted(expanded_tokens))
    return [token for token in tokens if token not in STOPWORDS and len(token) > 1]


def search_policy_chunks(question: str, limit: int = 5) -> list[dict[str, object]]:
    query_tokens = tokenize(question)
    if not query_tokens:
        return []

    query_counts = Counter(query_tokens)
    ranked_chunks: list[dict[str, object]] = []

    for chunk in list_chunks_for_retrieval():
        chunk_tokens = tokenize(
            " ".join(
                [
                    str(chunk["title"]),
                    str(chunk["category"]),
                    str(chunk["section_title"]),
                    str(chunk["text"]),
                ]
            )
        )
        chunk_counts = Counter(chunk_tokens)
        overlap_score = float(
            sum(min(query_counts[token], chunk_counts[token]) for token in query_counts)
        )
        if overlap_score == 0:
            continue

        title_hits = sum(
            1.0 for token in query_counts if token in tokenize(str(chunk["title"]))
        )
        section_hits = sum(
            1.0 for token in query_counts if token in tokenize(str(chunk["section_title"]))
        )
        score = overlap_score + (title_hits * 1.3) + (section_hits * 1.8)

        ranked_chunks.append(
            {
                **chunk,
                "score": round(score, 3),
            }
        )

    ranked_chunks.sort(
        key=lambda item: (float(item["score"]), -int(item["chunk_index"])),
        reverse=True,
    )
    return ranked_chunks[:limit]
