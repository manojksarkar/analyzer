"""The settings, strictly typed. Server settings come from the environment; document settings from a
project's config file over the shipped defaults."""

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _folders(value: object) -> object:
    """A component is one folder or several: `"Sample/Core"` or `["Direction", "Types"]`."""
    return (value,) if isinstance(value, str) else value


Folders = Annotated[tuple[str, ...], BeforeValidator(_folders), Field(min_length=1)]
Provider = Literal["ollama", "openai", "anthropic", "standin"]
"""`standin` answers from the code itself, with no server: for tests and a demo without an LLM."""


def _headers(value: object) -> object:
    """Extra request headers, given as a JSON object in one variable."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            raise ValueError("not a JSON object") from None
    return value


class ClangSettings(_Strict):
    std: str
    args: tuple[str, ...]


class LlmSettings(_Strict):
    enabled: bool
    batch_size: int = Field(ge=1, le=64)


class LayerSettings(_Strict):
    path: str
    groups: dict[str, dict[str, Folders]] = Field(min_length=1)
    ranges: dict[str, str] = {}
    """Type name -> Data Range: the layer's data dictionary. It wins over the range the target gives."""


class FileSettings(_Strict):
    skip_names: tuple[str, ...]
    """A file whose name holds one of these (any case) is not read: an emulator, a test stub."""


class DocxSettings(_Strict):
    project: str
    purpose: str
    scope: str
    terms: dict[str, str]


class Swe4Settings(_Strict):
    """The fixed fields of every SWE.4 spec, and the document's own Purpose and Scope."""

    eval_equipment: str
    test_platform: str
    test_environment: str
    priority: str
    purpose: str
    scope: str


class DocumentConfig(_Strict):
    clang: ClangSettings
    llm: LlmSettings
    files: FileSettings
    docx: DocxSettings
    swe4: Swe4Settings
    layers: dict[str, LayerSettings] = Field(min_length=1)


class LlmServer(_Strict):
    provider: Provider
    base_url: str
    model: str
    api_key: SecretStr | None
    timeout_s: float = Field(gt=0)
    max_in_flight: int = Field(ge=1, le=64)
    pause_s: float = Field(ge=0)
    """Seconds between the starts of two requests, for a gateway that limits the rate; 0: no pause."""
    headers: Annotated[dict[str, str], BeforeValidator(_headers)]
    """Extra headers a gateway asks for, sent with every request."""


class Toolchain(_Strict):
    libclang_path: Path | None
    clang_include: Path | None
    node_path: str
    """Node.js, which runs the flowchart renderer."""


class ServerConfig(_Strict):
    llm: LlmServer | None
    toolchain: Toolchain


class Config(_Strict):
    server: ServerConfig
    document: DocumentConfig
