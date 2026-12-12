"""Configuration from environment variables. No secrets are hardcoded.

Archil key = infrastructure (disks, sandboxes). Model key = the LLM.
They are different credentials; Archil does not provide a model key.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    archil_api_key: str | None = None
    archil_region: str = "aws-us-east-1"
    archil_disk_id: str | None = None
    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-5"
    gemini_model: str = "gemini-2.5-flash"
    openai_model: str = "gpt-4o-mini"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            archil_api_key=os.environ.get("ARCHIL_API_KEY") or None,
            archil_region=os.environ.get("ARCHIL_REGION", "aws-us-east-1"),
            archil_disk_id=os.environ.get("ARCHIL_DISK_ID") or None,
            anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            gemini_api_key=os.environ.get("GEMINI_API_KEY") or None,
            openai_api_key=os.environ.get("OPENAI_API_KEY") or None,
            anthropic_model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
            openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        )

    @property
    def model_provider(self) -> str:
        """Which LLM provider is available, in priority order. 'offline' if none."""
        if self.anthropic_api_key:
            return "anthropic"
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return "offline"

    @property
    def has_archil_key(self) -> bool:
        return bool(self.archil_api_key)
