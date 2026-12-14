"""Versioned system and user prompt builders for specialist and synthesis agents."""

from app.prompts.macro import (
    MACRO_PROMPT_VERSION,
    MACRO_SYSTEM_PROMPT,
    SYNTHESIS_MACRO_BOUNDARY_RULE,
    build_macro_regime_user_prompt,
)

__all__ = [
    "MACRO_PROMPT_VERSION",
    "MACRO_SYSTEM_PROMPT",
    "SYNTHESIS_MACRO_BOUNDARY_RULE",
    "build_macro_regime_user_prompt",
]
