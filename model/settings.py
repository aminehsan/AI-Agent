from agents import ModelSettings
from openai.types import Reasoning
from openai.types.responses.response_create_params import ContextManagement, PromptCacheOptions

from settings import settings


def create_model_settings() -> ModelSettings:
    return ModelSettings(
        tool_choice="auto",
        parallel_tool_calls=False,
        truncation="auto",
        max_tokens=settings.model_max_output_tokens,
        reasoning=Reasoning(
            effort=settings.model_reasoning_effort,
            summary="concise",
            context="current_turn",
        ),
        verbosity=settings.model_verbosity,
        store=False,
        context_management=[
            ContextManagement(
                type="compaction",
                compact_threshold=settings.model_compaction_threshold,
            )
        ],
        prompt_cache_options=PromptCacheOptions(
            mode=settings.model_cache_mode, ttl=settings.model_cache_ttl
        ),
        preserve_raw_usage=True,
    )


def create_summarizer_model_settings() -> ModelSettings:
    return ModelSettings(
        tool_choice="none",
        parallel_tool_calls=False,
        truncation="auto",
        max_tokens=None,
        reasoning=Reasoning(effort="high", summary="concise", context="current_turn"),
        verbosity="high",
        store=False,
        context_management=[ContextManagement(type="compaction")],
        prompt_cache_options=PromptCacheOptions(mode="explicit"),
        preserve_raw_usage=True,
    )
