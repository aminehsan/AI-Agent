from decimal import Decimal
from functools import cached_property
from os import name as os_name
from pathlib import Path
from typing import Annotated, ClassVar

from pydantic import (
    AnyHttpUrl,
    DirectoryPath,
    Field,
    PositiveFloat,
    PositiveInt,
    SecretStr,
    StringConstraints,
    field_validator,
    validate_call,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

NonNegativeDecimal = Annotated[Decimal, Field(ge=0)]
RelativePath = Annotated[str, StringConstraints(pattern=r"^\./")]


class _Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().with_name(".env"),
        env_file_encoding="utf-8",
        env_parse_none_str="None",
        extra="ignore",
    )

    project_state_directory_name: ClassVar[str] = ".agent"
    run_max_turns: ClassVar[PositiveInt | None] = None
    session_history_limit: ClassVar[PositiveInt | None] = None
    model_rate_unit: ClassVar[Decimal] = Decimal(1_000_000)

    model_base_url: AnyHttpUrl
    model_api_key: SecretStr
    model_name: str

    model_input_rate: NonNegativeDecimal
    model_cache_read_rate: NonNegativeDecimal
    model_cache_write_rate: NonNegativeDecimal
    model_output_rate: NonNegativeDecimal

    model_reasoning_effort: str | None
    model_max_retries: PositiveInt | None
    model_compaction_threshold: PositiveInt | None
    model_timeout: PositiveFloat | None

    agent_name: str
    agent_instructions: str

    session_id: str
    project_root: DirectoryPath
    excluded_relative_paths: frozenset[RelativePath] | None

    @field_validator("project_root")
    @classmethod
    def validate_project_root(cls, path: Path) -> Path:
        if not path.is_absolute():
            raise ValueError("PROJECT_ROOT must be an absolute path.")
        return path.resolve()

    @validate_call(validate_return=True)
    def ensure_project_state_directory(self) -> DirectoryPath:
        state_directory = self.project_root / self.project_state_directory_name
        state_directory.mkdir(parents=True, exist_ok=True)
        if os_name == "nt":
            from stat import FILE_ATTRIBUTE_HIDDEN

            from win32api import SetFileAttributes

            SetFileAttributes(str(state_directory), FILE_ATTRIBUTE_HIDDEN)
        gitignore = state_directory / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text("*\n", encoding="utf-8")
        return state_directory

    @cached_property
    def session_database_path(self) -> Path:
        return self.ensure_project_state_directory() / "conversation.db"

    @cached_property
    def excluded_project_paths(self) -> frozenset[Path]:
        relative_paths = (
            self.project_state_directory_name,
            *(self.excluded_relative_paths or ()),
        )
        absolute_paths = frozenset(self.project_root / path for path in relative_paths)
        return absolute_paths.union(path.resolve() for path in absolute_paths)


settings = _Settings()
