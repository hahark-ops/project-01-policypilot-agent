from __future__ import annotations

from typing import Literal, get_args


ConfiguredAnswerMode = Literal["deterministic", "auto", "llm"]
AnswerMode = Literal["deterministic", "llm"]
DecisionMode = Literal["deterministic", "local_llm_assisted"]
LLMDecisionSource = Literal["deterministic", "local_llm"]
LLMProvider = Literal[
    "none",
    "ollama_local",
    "self_hosted_openai_compatible",
    "external_openai_optional",
]
LLMDecisionSurface = Literal[
    "answer_composition",
    "parameter_extraction",
    "tool_routing",
    "proposal_drafting",
]

CONFIGURED_ANSWER_MODE_VALUES = get_args(ConfiguredAnswerMode)
ANSWER_MODE_VALUES = get_args(AnswerMode)
DECISION_MODE_VALUES = get_args(DecisionMode)
LLM_PROVIDER_VALUES = get_args(LLMProvider)
LLM_DECISION_SOURCE_VALUES = get_args(LLMDecisionSource)
LLM_DECISION_SURFACE_VALUES = get_args(LLMDecisionSurface)

DEFAULT_ANSWER_MODE: ConfiguredAnswerMode = "auto"
DEFAULT_EVALUATION_ANSWER_MODE: ConfiguredAnswerMode = "deterministic"
DEFAULT_DECISION_MODE: DecisionMode = "local_llm_assisted"
DEFAULT_EVALUATION_DECISION_MODE: DecisionMode = "deterministic"
DEFAULT_LLM_PROVIDER: LLMProvider = "ollama_local"
DEFAULT_LLM_DECISION_SURFACES: tuple[LLMDecisionSurface, ...] = (
    "answer_composition",
    "parameter_extraction",
    "tool_routing",
    "proposal_drafting",
)
