from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import yaml

from app.core.config import get_settings


REQUIRED_FRONT_MATTER_FIELDS = ("document_id", "title", "category", "version")
OPTIONAL_FRONT_MATTER_FIELDS = ("effective_date", "source_path")
FRONT_MATTER_PATTERN = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.*)$")


@dataclass(frozen=True)
class ParsedChunk:
    chunk_id: str
    document_id: str
    section_title: str
    chunk_index: int
    text: str
    token_count: int


@dataclass(frozen=True)
class ParsedDocument:
    document_id: str
    title: str
    category: str
    version: str
    effective_date: str | None
    source_path: str
    source_format: str
    chunk_count: int


def _split_front_matter(raw_text: str) -> tuple[dict[str, object], str]:
    match = FRONT_MATTER_PATTERN.match(raw_text)
    if match is None:
        raise ValueError("Markdown seed file must start with YAML front matter.")

    front_matter = yaml.safe_load(match.group(1)) or {}
    if not isinstance(front_matter, dict):
        raise ValueError("YAML front matter must decode to a mapping.")

    return front_matter, match.group(2).strip()


def _validate_front_matter(front_matter: dict[str, object], source_path: Path) -> None:
    missing = [
        field for field in REQUIRED_FRONT_MATTER_FIELDS if field not in front_matter
    ]
    if missing:
        raise ValueError(
            f"{source_path.name} is missing required front matter fields: {', '.join(missing)}"
        )

    settings = get_settings()
    category = str(front_matter["category"])
    if category not in settings.allowed_categories:
        allowed = ", ".join(settings.allowed_categories)
        raise ValueError(
            f"{source_path.name} uses unsupported category '{category}'. Allowed: {allowed}"
        )


def _extract_sections(markdown_body: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_title = "Overview"
    current_lines: list[str] = []

    for line in markdown_body.splitlines():
        heading_match = HEADING_PATTERN.match(line.strip())
        if heading_match is not None:
            text = "\n".join(current_lines).strip()
            if text:
                sections.append((current_title, text))
            current_title = heading_match.group(2).strip()
            current_lines = []
            continue
        current_lines.append(line)

    trailing = "\n".join(current_lines).strip()
    if trailing:
        sections.append((current_title, trailing))

    return sections


def _token_count(text: str) -> int:
    return len(text.split())


def parse_seed_directory(seed_dir: Path) -> tuple[list[ParsedDocument], list[ParsedChunk]]:
    documents: list[ParsedDocument] = []
    chunks: list[ParsedChunk] = []

    source_files = sorted(seed_dir.glob("*.md"))
    if not source_files:
        raise ValueError(f"No Markdown seed files were found in {seed_dir}.")

    for source_path in source_files:
        raw_text = source_path.read_text(encoding="utf-8")
        front_matter, body = _split_front_matter(raw_text)
        _validate_front_matter(front_matter, source_path)

        try:
            relative_source_path = str(
                source_path.resolve().relative_to(get_settings().repository_root)
            )
        except ValueError:
            relative_source_path = str(source_path.resolve())
        document_id = str(front_matter["document_id"])
        section_pairs = _extract_sections(body)

        document_chunks: list[ParsedChunk] = []
        for chunk_index, (section_title, section_text) in enumerate(section_pairs, start=1):
            document_chunks.append(
                ParsedChunk(
                    chunk_id=f"{document_id}:{chunk_index}",
                    document_id=document_id,
                    section_title=section_title,
                    chunk_index=chunk_index,
                    text=section_text,
                    token_count=_token_count(section_text),
                )
            )

        documents.append(
            ParsedDocument(
                document_id=document_id,
                title=str(front_matter["title"]),
                category=str(front_matter["category"]),
                version=str(front_matter["version"]),
                effective_date=(
                    str(front_matter["effective_date"])
                    if front_matter.get("effective_date") is not None
                    else None
                ),
                source_path=str(front_matter.get("source_path") or relative_source_path),
                source_format="markdown_front_matter",
                chunk_count=len(document_chunks),
            )
        )
        chunks.extend(document_chunks)

    return documents, chunks
