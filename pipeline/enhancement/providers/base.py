"""Provider interfaces for optional AI-assisted enhancement (Phase 5).

Rules enforced by the runner, whatever the provider:
* Nothing runs unless the user configured credentials in pipeline/.env.
* Outputs never overwrite measured/procedural assets; they are written beside them and
  registered with status "ai_generated" (or "estimated") plus provider, model, prompt
  and input references in metadata.json.
* AI output is never placed into campus.json automatically when it claims to depict a
  real building; it must first be reviewed (and, for 3D, aligned with control points).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class EnhancementResult:
    provider: str
    model: str | None
    kind: str                      # facade_texture | roof_texture | vegetation | detail | world | mesh
    files: list[Path] = field(default_factory=list)
    remote_ids: dict = field(default_factory=dict)
    prompt: str | None = None
    inputs: list[str] = field(default_factory=list)
    status: str = "ai_generated"
    notes: str = ""


class ProviderUnavailable(RuntimeError):
    pass


class TextureProvider(ABC):
    name = "texture"

    @abstractmethod
    def facade_texture(self, building: dict, references: list[Path], prompt: str, out_dir: Path) -> EnhancementResult: ...

    @abstractmethod
    def roof_texture(self, building: dict, prompt: str, out_dir: Path) -> EnhancementResult: ...


class ImageTo3DProvider(ABC):
    name = "image_to_3d"

    @abstractmethod
    def generate(self, images: list[str], prompt: str | None, out_dir: Path) -> EnhancementResult: ...
