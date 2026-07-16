"""File-oriented orchestration used by the CLI and extension service."""

from __future__ import annotations

import json
from typing import Any

from .errors import ConverterError
from .png_card import (
    card_source,
    convert_general_card,
    convert_role_card,
    detect_non_character_content,
    extract_tavern_card,
    has_meaningful_card,
    strip_chara_metadata,
)
from .workspace import Artifact, ExtensionWorkspace
from .worldbook import convert_worldbook

MAX_CARD_BYTES = 20 * 1024 * 1024
MAX_WORLDBOOK_BYTES = 5 * 1024 * 1024


def _json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def _json_artifact(
    workspace: ExtensionWorkspace,
    *,
    artifact_id: str,
    kind: str,
    suggested_name: str,
    value: Any,
) -> Artifact:
    target, filename = workspace.write_text(suggested_name, _json_text(value))
    return Artifact(
        id=artifact_id,
        kind=kind,
        media_type="application/json",
        path=workspace.relative(target),
        suggested_name=filename,
    )


def _clean_png_artifact(workspace: ExtensionWorkspace, raw: bytes, suggested_name: str) -> Artifact:
    target, filename = workspace.write_bytes(suggested_name, strip_chara_metadata(raw))
    return Artifact(
        id="clean-png",
        kind="image.png",
        media_type="image/png",
        path=workspace.relative(target),
        suggested_name=filename,
    )


def convert_card_file(
    workspace: ExtensionWorkspace, input_path: str, *, mode: str = "general"
) -> dict[str, Any]:
    if mode not in {"role", "general"}:
        raise ConverterError("invalid_mode", "mode 必须是 role 或 general。")
    source_path = workspace.resolve_input(input_path, max_bytes=MAX_CARD_BYTES)
    raw = source_path.read_bytes()
    tavern_data, png_metadata = extract_tavern_card(raw)
    source = card_source(tavern_data)
    name = str(source.get("name") or "").strip() or "未命名角色"
    artifacts: list[Artifact] = []

    if mode == "role":
        if not has_meaningful_card(source):
            extra = detect_non_character_content(source)
            if extra:
                return {
                    "mode": mode,
                    "warning": "worldbook_or_extension_only",
                    "recommendGeneralConversion": True,
                    "nonCharacterContent": extra,
                    "png": png_metadata.to_dict(),
                    "previewPath": workspace.relative(source_path),
                    "artifacts": [],
                }
            raise ConverterError("missing_role_content", "PNG 没有足够的角色卡信息。")
        card, preserved = convert_role_card(tavern_data)
        artifacts.append(
            _json_artifact(
                workspace,
                artifact_id="role-card",
                kind="fantareal.role-card",
                suggested_name=f"{name}的人设卡.json",
                value=card,
            )
        )
        artifacts.append(_clean_png_artifact(workspace, raw, f"{name}（纯图片）.png"))
        extra = detect_non_character_content(source)
        return {
            "mode": mode,
            "warning": "additional_content" if extra else None,
            "recommendGeneralConversion": bool(extra),
            "nonCharacterContent": extra,
            "preservedFields": preserved,
            "card": card,
            "png": png_metadata.to_dict(),
            "previewPath": workspace.relative(source_path),
            "artifacts": [artifact.to_dict() for artifact in artifacts],
            "tavernSpec": tavern_data.get("spec", "unknown"),
            "tavernSpecVersion": tavern_data.get("spec_version", "unknown"),
        }

    result = convert_general_card(tavern_data)
    for index, section in enumerate(result["sections"]):
        if not section["hasContent"] or "value" not in section:
            continue
        section_type = section["type"]
        kind = {
            "card": "fantareal.role-card",
            "worldbook": "fantareal.worldbook",
        }.get(section_type, "sillytavern.extension-data")
        suggested_name = section.get("suggestedName") or f"{name}-{section_type}.json"
        artifacts.append(
            _json_artifact(
                workspace,
                artifact_id=f"section-{index}-{section_type}",
                kind=kind,
                suggested_name=suggested_name,
                value=section["value"],
            )
        )
        section["artifactId"] = artifacts[-1].id
    artifacts.append(_clean_png_artifact(workspace, raw, f"{name}（纯图片）.png"))
    return {
        **result,
        "mode": mode,
        "png": png_metadata.to_dict(),
        "previewPath": workspace.relative(source_path),
        "artifacts": [artifact.to_dict() for artifact in artifacts],
    }


def convert_worldbook_file(workspace: ExtensionWorkspace, input_path: str) -> dict[str, Any]:
    source_path = workspace.resolve_input(input_path, max_bytes=MAX_WORLDBOOK_BYTES)
    try:
        raw = json.loads(source_path.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ConverterError("invalid_worldbook_json", "世界书 JSON 无法解析。") from exc
    if not isinstance(raw, dict):
        raise ConverterError("invalid_worldbook_shape", "世界书 JSON 顶层必须是 object。")

    worldbook, conversion_info = convert_worldbook(raw)
    name = str(raw.get("name") or "").strip() or "未命名世界书"
    artifact = _json_artifact(
        workspace,
        artifact_id="worldbook",
        kind="fantareal.worldbook",
        suggested_name=f"{name}的世界书.json",
        value=worldbook,
    )
    return {
        "warning": "empty_worldbook" if not worldbook["entries"] else None,
        "entryCount": len(worldbook["entries"]),
        "worldbook": worldbook,
        "conversionInfo": conversion_info,
        "artifacts": [artifact.to_dict()],
    }
