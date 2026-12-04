from agents import ModelRetrySettings, ModelSettings
from openai.types import Reasoning
from openai.types.responses.response_create_params import ContextManagement

from settings import settings

from .retry import decide_model_retry


def create_model_settings() -> ModelSettings:
    model_settings = ModelSettings(
        tool_choice="auto",
        parallel_tool_calls=False,
        truncation="auto",
        store=False,
        preserve_raw_usage=True,
        timeout=settings.model_timeout,
    )
    if settings.model_reasoning_effort is not None:
        model_settings.reasoning = Reasoning(
            effort=settings.model_reasoning_effort,
        )
    if settings.model_max_retries is not None:
        model_settings.retry = ModelRetrySettings(
            max_retries=settings.model_max_retries,
            policy=decide_model_retry,
        )
    if settings.model_compaction_threshold is not None:
        model_settings.context_management = [
            ContextManagement(
                type="compaction",
                compact_threshold=settings.model_compaction_threshold,
            )
        ]
    return model_settings


def create_summarizer_model_settings() -> ModelSettings:
    return ModelSettings(
        tool_choice="none",
        parallel_tool_calls=False,
        truncation="auto",
        reasoning=Reasoning(effort="high"),
        store=False,
        preserve_raw_usage=True,
    )
