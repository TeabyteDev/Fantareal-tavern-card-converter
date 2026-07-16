"""Private extension workspace and artifact helpers."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .errors import ConverterError

INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


@dataclass(frozen=True, slots=True)
class Artifact:
    id: str
    kind: str
    media_type: str
    path: str
    suggested_name: str

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        return {
            "id": raw["id"],
            "kind": raw["kind"],
            "mediaType": raw["media_type"],
            "path": raw["path"],
            "suggestedName": raw["suggested_name"],
        }


def safe_filename(name: str, fallback: str) -> str:
    cleaned = INVALID_FILENAME.sub("_", Path(name).name).strip(" .")
    return cleaned[:180] or fallback


class ExtensionWorkspace:
    """Restrict protocol-visible paths to a per-session root."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.input_dir = self.root / "input"
        self.output_dir = self.root / "output"
        self.input_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def resolve_input(self, relative_path: str, *, max_bytes: int) -> Path:
        path = self._resolve_relative(relative_path)
        if path != self.input_dir and self.input_dir not in path.parents:
            raise ConverterError("input_outside_workspace", "输入文件必须位于 workspace/input。")
        if not path.is_file():
            raise ConverterError("input_not_found", "输入文件不存在。")
        size = path.stat().st_size
        if size == 0:
            raise ConverterError("empty_input", "输入文件不能为空。")
        if size > max_bytes:
            raise ConverterError(
                "input_too_large",
                "输入文件超过插件限制。",
                data={"maxBytes": max_bytes, "actualBytes": size},
            )
        return path

    def write_bytes(self, suggested_name: str, content: bytes) -> tuple[Path, str]:
        filename = safe_filename(suggested_name, "artifact.bin")
        target = self._available_output_path(filename)
        target.write_bytes(content)
        return target, filename

    def write_text(self, suggested_name: str, content: str) -> tuple[Path, str]:
        filename = safe_filename(suggested_name, "artifact.json")
        target = self._available_output_path(filename)
        target.write_text(content, encoding="utf-8")
        return target, filename

    def relative(self, path: Path) -> str:
        resolved = path.resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise ConverterError("artifact_outside_workspace", "artifact 路径越界。")
        return resolved.relative_to(self.root).as_posix()

    def _resolve_relative(self, relative_path: str) -> Path:
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise ConverterError("absolute_path", "协议只接受 workspace 相对路径。")
        resolved = (self.root / candidate).resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise ConverterError("path_traversal", "路径不能离开 extension workspace。")
        return resolved

    def _available_output_path(self, filename: str) -> Path:
        target = self.output_dir / filename
        if not target.exists():
            return target
        stem = target.stem
        suffix = target.suffix
        for index in range(2, 1000):
            candidate = self.output_dir / f"{stem}-{index}{suffix}"
            if not candidate.exists():
                return candidate
        raise ConverterError("artifact_collision", "无法为输出文件分配唯一名称。")
