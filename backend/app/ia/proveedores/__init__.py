"""Adaptadores CLI: Cursor, Gemini y Codex local."""
from .cursor_cli import CursorCLI
from .gemini_cli import GeminiCLI
from .codex_local import CodexLocal
from .antigravity_local import AntigravityLocal
from .base import ProveedorCLI

CLIS: dict[str, ProveedorCLI] = {
    "codex": CodexLocal(),
    "antigravity": AntigravityLocal(),
    "cursor": CursorCLI(),
    "gemini": GeminiCLI(),
}

__all__ = ["CLIS", "CursorCLI", "GeminiCLI"]
