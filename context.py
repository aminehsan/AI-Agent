from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class _Context:
    pass


context = _Context()
