"""Generic HTTP texture provider for facade / roof textures.

Talks to an OpenAI-compatible images endpoint (`POST {TEXTURE_API_BASE_URL}/images/generations`)
or any service you expose with the same shape. Configure TEXTURE_* in pipeline/.env.
The prompt always describes a *generic material* (e.g. "seamless light grey cut-stone
masonry with sash windows"), derived from references the user selected, so that the
texture is not presented as a photograph of a specific real facade.
"""
from __future__ import annotations

import base64
import os
from pathlib import Path

import requests

from enhancement.providers.base import EnhancementResult, ProviderUnavailable, TextureProvider


class HttpTextureProvider(TextureProvider):
    name = "http_texture"

    def __init__(self):
        self.base = os.environ.get("TEXTURE_API_BASE_URL", "").rstrip("/")
        self.key = os.environ.get("TEXTURE_API_KEY")
        self.model = os.environ.get("TEXTURE_MODEL") or None
        if not self.base or not self.key:
            raise ProviderUnavailable("TEXTURE_API_BASE_URL / TEXTURE_API_KEY not set")

    def _gen(self, prompt: str, out: Path) -> Path:
        r = requests.post(f"{self.base}/images/generations",
                          headers={"Authorization": f"Bearer {self.key}"},
                          json={"model": self.model, "prompt": prompt, "size": "1024x1024", "n": 1},
                          timeout=300)
        r.raise_for_status()
        d = r.json()["data"][0]
        out.parent.mkdir(parents=True, exist_ok=True)
        if d.get("b64_json"):
            out.write_bytes(base64.b64decode(d["b64_json"]))
        else:
            out.write_bytes(requests.get(d["url"], timeout=120).content)
        return out

    def facade_texture(self, building, references, prompt, out_dir):
        f = self._gen(f"Seamless tileable PBR facade texture, orthographic, no perspective: {prompt}",
                      out_dir / f"{building['id']}_facade.png")
        return EnhancementResult(self.name, self.model, "facade_texture", [f], {}, prompt,
                                 [str(p) for p in references], status="ai_generated",
                                 notes="Material approximation, not a photograph of the real facade")

    def roof_texture(self, building, prompt, out_dir):
        f = self._gen(f"Seamless tileable top-down roof material texture: {prompt}",
                      out_dir / f"{building['id']}_roof.png")
        return EnhancementResult(self.name, self.model, "roof_texture", [f], {}, prompt, [],
                                 status="ai_generated")
