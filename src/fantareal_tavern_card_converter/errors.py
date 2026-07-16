"""Stable conversion errors shared by the CLI and JSON-RPC service."""

from __future__ import annotations

from typing import Any


class ConverterError(Exception):
    """An expected input, workspace, or conversion failure."""

    def __init__(self, reason: str, message: str, *, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.data = data or {}
