from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.core.answer_modes import (
    DECISION_MODE_VALUES,
    DEFAULT_DECISION_MODE,
    DEFAULT_EVALUATION_DECISION_MODE,
    DEFAULT_LLM_DECISION_SURFACES,
    DEFAULT_LLM_PROVIDER,
    DecisionMode,
    LLMDecisionSurface,
    LLMProvider,
    LLM_DECISION_SURFACE_VALUES,
    LLM_PROVIDER_VALUES,
)


ALLOWED_CATEGORIES = (
    "remote_work",
    "leave",
    "expenses",
    "security",
    "it_support",
    "travel",
    "conduct",
    "manager_guidance",
)


@dataclass(frozen=True)
class Settings:
    project_name: str
    repository_root: Path
    storage_dir: Path
    evaluation_output_dir: Path
    execution_output_dir: Path
    seed_dir: Path
    evaluation_suite_path: Path
    db_path: Path
    import_lock_path: Path
    frontend_origin: str
    decision_mode: DecisionMode
    evaluation_decision_mode: DecisionMode
    llm_provider: LLMProvider
    llm_base_url: str | None
    llm_model: str
    llm_timeout_seconds: float
    llm_api_key: str | None
    external_llm_enabled: bool
    llm_decision_surfaces: tuple[LLMDecisionSurface, ...]
    allowed_categories: tuple[str, ...]


def _resolve_path(repository_root: Path, raw_value: str) -> Path:
    candidate = Path(raw_value)
    if candidate.is_absolute():
        return candidate
    return (repository_root / candidate).resolve()


def _read_decision_mode_env(
    env_name: str,
    default: DecisionMode,
) -> DecisionMode:
    raw_value = os.getenv(env_name, default).strip().lower()
    if raw_value not in DECISION_MODE_VALUES:
        allowed_values = ", ".join(DECISION_MODE_VALUES)
        raise ValueError(
            f"{env_name} must be one of: {allowed_values}. Got {raw_value!r}."
        )
    return raw_value  # type: ignore[return-value]


def _read_llm_provider_env() -> LLMProvider:
    raw_value = os.getenv(
        "POLICYPILOT_LLM_PROVIDER",
        DEFAULT_LLM_PROVIDER,
    ).strip().lower()
    if raw_value not in LLM_PROVIDER_VALUES:
        allowed_values = ", ".join(LLM_PROVIDER_VALUES)
        raise ValueError(
            f"POLICYPILOT_LLM_PROVIDER must be one of: {allowed_values}. Got {raw_value!r}."
        )
    return raw_value  # type: ignore[return-value]


def _read_bool_env(env_name: str, default: bool) -> bool:
    raw_value = os.getenv(env_name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def _read_decision_surfaces() -> tuple[LLMDecisionSurface, ...]:
    raw_value = os.getenv(
        "POLICYPILOT_LLM_DECISION_SURFACES",
        ",".join(DEFAULT_LLM_DECISION_SURFACES),
    ).strip()
    if not raw_value:
        return ()

    parsed_values: list[LLMDecisionSurface] = []
    for token in raw_value.split(","):
        normalized = token.strip().lower()
        if not normalized or normalized == "none":
            continue
        if normalized not in LLM_DECISION_SURFACE_VALUES:
            allowed_values = ", ".join(LLM_DECISION_SURFACE_VALUES)
            raise ValueError(
                "POLICYPILOT_LLM_DECISION_SURFACES must contain only "
                f"{allowed_values}. Got {normalized!r}."
            )
        surface = normalized  # type: ignore[assignment]
        if surface not in parsed_values:
            parsed_values.append(surface)
    return tuple(parsed_values)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    repository_root = Path(__file__).resolve().parents[3]
    storage_dir = _resolve_path(
        repository_root,
        os.getenv("POLICYPILOT_STORAGE_DIR", "storage"),
    )
    seed_dir = _resolve_path(
        repository_root,
        os.getenv("POLICYPILOT_SEED_DIR", "data/policy_corpus"),
    )
    evaluation_suite_path = _resolve_path(
        repository_root,
        os.getenv(
            "POLICYPILOT_EVALUATION_SUITE_PATH",
            "data/evaluation/policypilot_eval_v1.json",
        ),
    )
    db_path = _resolve_path(
        repository_root,
        os.getenv("POLICYPILOT_DB_PATH", "storage/policypilot.db"),
    )
    import_lock_path = db_path.parent / "seed_import.lock"

    return Settings(
        project_name="PolicyPilot API",
        repository_root=repository_root,
        storage_dir=storage_dir,
        evaluation_output_dir=storage_dir / "evaluations",
        execution_output_dir=_resolve_path(
            repository_root,
            os.getenv(
                "POLICYPILOT_EXECUTION_OUTPUT_DIR",
                str(storage_dir / "tool_executions"),
            ),
        ),
        seed_dir=seed_dir,
        evaluation_suite_path=evaluation_suite_path,
        db_path=db_path,
        import_lock_path=import_lock_path,
        frontend_origin=os.getenv(
            "POLICYPILOT_FRONTEND_ORIGIN", "http://localhost:3000"
        ),
        decision_mode=_read_decision_mode_env(
            "POLICYPILOT_DECISION_MODE",
            DEFAULT_DECISION_MODE,
        ),
        evaluation_decision_mode=_read_decision_mode_env(
            "POLICYPILOT_EVALUATION_DECISION_MODE",
            DEFAULT_EVALUATION_DECISION_MODE,
        ),
        llm_provider=_read_llm_provider_env(),
        llm_base_url=os.getenv("POLICYPILOT_LLM_BASE_URL"),
        llm_model=os.getenv(
            "POLICYPILOT_LLM_MODEL",
            os.getenv("POLICYPILOT_OPENAI_MODEL", "qwen3.5:9b"),
        ),
        llm_timeout_seconds=float(
            os.getenv(
                "POLICYPILOT_LLM_TIMEOUT_SECONDS",
                os.getenv("POLICYPILOT_OPENAI_TIMEOUT_SECONDS", "45"),
            )
        ),
        llm_api_key=os.getenv(
            "POLICYPILOT_LLM_API_KEY",
            os.getenv("OPENAI_API_KEY"),
        ),
        external_llm_enabled=_read_bool_env(
            "POLICYPILOT_EXTERNAL_LLM_ENABLED",
            False,
        ),
        llm_decision_surfaces=_read_decision_surfaces(),
        allowed_categories=ALLOWED_CATEGORIES,
    )


def ensure_runtime_directories() -> None:
    settings = get_settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.evaluation_output_dir.mkdir(parents=True, exist_ok=True)
    settings.execution_output_dir.mkdir(parents=True, exist_ok=True)
    settings.seed_dir.mkdir(parents=True, exist_ok=True)


def clear_settings_cache() -> None:
    get_settings.cache_clear()
