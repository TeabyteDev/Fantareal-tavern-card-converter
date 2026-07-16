"""Standalone command line interface."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .converter import convert_card_file, convert_worldbook_file
from .errors import ConverterError
from .workspace import ExtensionWorkspace


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert SillyTavern data for Fantareal")
    subparsers = parser.add_subparsers(dest="command", required=True)

    card = subparsers.add_parser("card", help="convert a SillyTavern PNG card")
    card.add_argument("input", type=Path)
    card.add_argument("--mode", choices=("role", "general"), default="general")
    card.add_argument("--output", type=Path, required=True)

    worldbook = subparsers.add_parser("worldbook", help="convert a lorebook JSON")
    worldbook.add_argument("input", type=Path)
    worldbook.add_argument("--output", type=Path, required=True)
    return parser


def _copy_artifacts(
    workspace: ExtensionWorkspace, result: dict[str, Any], output: Path
) -> list[str]:
    output.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for artifact in result.get("artifacts", []):
        source = workspace.root / artifact["path"]
        target = output / artifact["suggestedName"]
        if target.exists():
            stem, suffix = target.stem, target.suffix
            index = 2
            while target.exists():
                target = output / f"{stem}-{index}{suffix}"
                index += 1
        shutil.copy2(source, target)
        copied.append(str(target.resolve()))
    return copied


def execute(args: argparse.Namespace) -> dict[str, Any]:
    input_path = args.input.expanduser().resolve()
    if not input_path.is_file():
        raise ConverterError("input_not_found", "输入文件不存在。")

    with tempfile.TemporaryDirectory(prefix="fantareal-tcc-") as temp_dir:
        workspace = ExtensionWorkspace(Path(temp_dir))
        staged = workspace.input_dir / input_path.name
        shutil.copy2(input_path, staged)
        relative = workspace.relative(staged)
        if args.command == "card":
            result = convert_card_file(workspace, relative, mode=args.mode)
        else:
            result = convert_worldbook_file(workspace, relative)
        copied = _copy_artifacts(workspace, result, args.output.expanduser().resolve())
        return {"success": True, "artifacts": copied, "summary": result}


def main() -> None:
    args = _parser().parse_args()
    try:
        result = execute(args)
    except ConverterError as exc:
        print(
            json.dumps(
                {"success": False, "reason": exc.reason, "message": exc.message}, ensure_ascii=False
            )
        )
        raise SystemExit(2) from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
