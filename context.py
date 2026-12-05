from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class _Context:
    pass


context = _Context()
