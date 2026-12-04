from typing import Any

from agents import (
    Agent,
    GuardrailFunctionOutput,
    InputGuardrail,
    OutputGuardrail,
    RunContextWrapper,
    TResponseInputItem,
)


def _input_guardrail(
    _context: RunContextWrapper, _agent: Agent, input_data: str | list[TResponseInputItem]
) -> GuardrailFunctionOutput:
    return GuardrailFunctionOutput(output_info=input_data, tripwire_triggered=False)


def _output_guardrail(
    _context: RunContextWrapper, _agent: Agent, output_data: Any
) -> GuardrailFunctionOutput:
    return GuardrailFunctionOutput(output_info=output_data, tripwire_triggered=False)


registered_input_guardrails: list[InputGuardrail] = [
    InputGuardrail(guardrail_function=_input_guardrail, run_in_parallel=False),
]

registered_output_guardrails: list[OutputGuardrail] = [
    OutputGuardrail(guardrail_function=_output_guardrail),
]
