"""Adaptadores CLI: solo Cursor y Gemini (cuentas propias del jurado)."""
from .cursor_cli import CursorCLI
from .gemini_cli import GeminiCLI

CLIS: dict[str, CursorCLI | GeminiCLI] = {
    "cursor": CursorCLI(),
    "gemini": GeminiCLI(),
}

__all__ = ["CLIS", "CursorCLI", "GeminiCLI"]
