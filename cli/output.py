from sys import stdout

from agents import ReasoningItem, RunResult, ToolCallItem

from settings import settings


def _configure_stdout() -> None:
    if hasattr(stdout, "reconfigure"):
        stdout.reconfigure(encoding="utf-8")


def _format_usage(run_result: RunResult) -> str:
    usage = run_result.context_wrapper.usage
    total_input_tokens = usage.input_tokens
    cache_read_tokens = usage.input_tokens_details.cached_tokens
    cache_write_tokens = usage.input_tokens_details.cache_write_tokens
    regular_input_tokens = total_input_tokens - cache_read_tokens - cache_write_tokens
    total_output_tokens = usage.output_tokens
    reasoning_tokens = usage.output_tokens_details.reasoning_tokens
    regular_output_tokens = total_output_tokens - reasoning_tokens
    return (
        "Usage:\n"
        f"  requests: {usage.requests:,}\n"
        f"  total input tokens: {total_input_tokens:,}\n"
        f"    regular input tokens: {regular_input_tokens:,}\n"
        f"    cache read tokens: {cache_read_tokens:,}\n"
        f"    cache write tokens: {cache_write_tokens:,}\n"
        f"  total output tokens: {total_output_tokens:,}\n"
        f"    regular output tokens: {regular_output_tokens:,}\n"
        f"    reasoning tokens: {reasoning_tokens:,}\n"
        f"  total tokens: {usage.total_tokens:,}"
    )


def _format_cost(run_result: RunResult) -> str:
    usage = run_result.context_wrapper.usage
    total_input_tokens = usage.input_tokens
    cache_read_tokens = usage.input_tokens_details.cached_tokens
    cache_write_tokens = usage.input_tokens_details.cache_write_tokens
    regular_input_tokens = total_input_tokens - cache_read_tokens - cache_write_tokens
    total_output_tokens = usage.output_tokens
    reasoning_tokens = usage.output_tokens_details.reasoning_tokens
    regular_output_tokens = total_output_tokens - reasoning_tokens
    regular_input_cost = regular_input_tokens * settings.model_input_rate / settings.model_rate_unit
    cache_read_cost = cache_read_tokens * settings.model_cache_read_rate / settings.model_rate_unit
    cache_write_cost = (
        cache_write_tokens * settings.model_cache_write_rate / settings.model_rate_unit
    )
    total_input_cost = regular_input_cost + cache_read_cost + cache_write_cost
    regular_output_cost = (
        regular_output_tokens * settings.model_output_rate / settings.model_rate_unit
    )
    reasoning_cost = reasoning_tokens * settings.model_output_rate / settings.model_rate_unit
    total_output_cost = regular_output_cost + reasoning_cost
    total_cost = total_input_cost + total_output_cost
    return (
        "Cost:\n"
        f"  total input cost: {total_input_cost:.6f}\n"
        f"    regular input cost: {regular_input_cost:.6f}\n"
        f"    cache read cost: {cache_read_cost:.6f}\n"
        f"    cache write cost: {cache_write_cost:.6f}\n"
        f"  total output cost: {total_output_cost:.6f}\n"
        f"    regular output cost: {regular_output_cost:.6f}\n"
        f"    reasoning cost: {reasoning_cost:.6f}\n"
        f"  total cost: {total_cost:.6f}"
    )


def _format_tool_calls(run_result: RunResult) -> str:
    tool_names = [
        item.tool_name
        for item in run_result.new_items
        if isinstance(item, ToolCallItem) and item.tool_name
    ]
    formatted_tool_names = "\n".join(
        f" {number}: {tool_name}" for number, tool_name in enumerate(tool_names, start=1)
    )
    return f"Tools:\n{formatted_tool_names}"


def _format_reasoning_summaries(run_result: RunResult) -> str:
    reasoning_summaries = [
        reasoning.text.strip()
        for item in run_result.new_items
        if isinstance(item, ReasoningItem)
        for reasoning in (
            item.raw_item.summary if item.raw_item.summary else item.raw_item.content or []
        )
        if reasoning.text.strip()
    ]
    formatted_summaries = "\n\n".join(
        f"{number})\n{summary}" for number, summary in enumerate(reasoning_summaries, start=1)
    )
    return f"Reasoning:\n{formatted_summaries}"


def _format_final_answer(run_result: RunResult) -> str:
    final_answer = run_result.final_output.strip()
    return f"Answer:\n{final_answer}"


def show_run_result(run_result: RunResult) -> None:
    _configure_stdout()
    print(f"\n{_format_usage(run_result)}")
    print(f"\n{_format_cost(run_result)}")
    print(f"\n{_format_tool_calls(run_result)}")
    # print(f"\n{_format_reasoning_summaries(run_result)}")
    print(f"\n{_format_final_answer(run_result)}")
