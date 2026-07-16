"""SillyTavern PNG parsing and Fantareal role-card conversion."""

from __future__ import annotations

import base64
import io
import json
import struct
from dataclasses import asdict, dataclass
from typing import Any

from PIL import Image, UnidentifiedImageError

from .errors import ConverterError


@dataclass(frozen=True, slots=True)
class PngMetadata:
    format: str
    width: int
    height: int
    metadata_keys: tuple[str, ...]
    chunk_type: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def strip_chara_metadata(file_bytes: bytes) -> bytes:
    """Return a visually equivalent PNG without text metadata."""

    try:
        with Image.open(io.BytesIO(file_bytes)) as image:
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            return buffer.getvalue()
    except (OSError, ValueError):
        return file_bytes


def _extract_chara_raw(file_bytes: bytes) -> tuple[str, str] | None:
    if not file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return None

    offset = 8
    while offset + 12 <= len(file_bytes):
        length = struct.unpack(">I", file_bytes[offset : offset + 4])[0]
        chunk_end = offset + 12 + length
        if chunk_end > len(file_bytes):
            return None
        chunk_type = file_bytes[offset + 4 : offset + 8]
        chunk_data = file_bytes[offset + 8 : offset + 8 + length]
        offset = chunk_end
        if chunk_type not in {b"tEXt", b"iTXt"}:
            continue
        parts = chunk_data.split(b"\x00")
        if not parts or parts[0] != b"chara":
            continue
        encoded = next((part for part in reversed(parts[1:]) if part), b"")
        try:
            decoded = base64.b64decode(encoded, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise ConverterError(
                "invalid_chara_metadata",
                "PNG 中的 chara 元数据不是有效的 base64 UTF-8 数据。",
            ) from exc
        return decoded, chunk_type.decode("ascii")
    return None


def extract_tavern_card(file_bytes: bytes) -> tuple[dict[str, Any], PngMetadata]:
    """Extract SillyTavern JSON from PNG `chara` metadata."""

    try:
        image = Image.open(io.BytesIO(file_bytes))
    except (UnidentifiedImageError, OSError) as exc:
        raise ConverterError("invalid_image", "输入文件不是有效图片。") from exc

    with image:
        image_format = (image.format or "unknown").upper()
        if image_format != "PNG":
            raise ConverterError("not_png", f"输入文件是 {image_format}，需要 PNG 角色卡。")

        json_text: str | None = None
        chunk_type = ""
        encoded = image.info.get("chara") if image.info else None
        if isinstance(encoded, str):
            try:
                json_text = base64.b64decode(encoded, validate=True).decode("utf-8")
                chunk_type = "iTXt"
            except (ValueError, UnicodeDecodeError):
                json_text = None

        if json_text is None:
            raw_result = _extract_chara_raw(file_bytes)
            if raw_result is not None:
                json_text, chunk_type = raw_result

        if json_text is None:
            available = sorted(str(key) for key in (image.info or {}))
            raise ConverterError(
                "missing_chara_metadata",
                "PNG 中没有找到 SillyTavern chara 元数据。",
                data={"metadataKeys": available},
            )

        try:
            tavern_data = json.loads(json_text)
        except json.JSONDecodeError as exc:
            raise ConverterError("invalid_card_json", "chara 元数据中的 JSON 无法解析。") from exc
        if not isinstance(tavern_data, dict):
            raise ConverterError("invalid_card_shape", "角色卡 JSON 顶层必须是 object。")

        metadata = PngMetadata(
            format=image_format,
            width=image.width,
            height=image.height,
            metadata_keys=tuple(sorted(str(key) for key in (image.info or {}))),
            chunk_type=chunk_type,
        )
        return tavern_data, metadata


def card_source(tavern_data: dict[str, Any]) -> dict[str, Any]:
    data = tavern_data.get("data")
    return data if isinstance(data, dict) else tavern_data


def has_meaningful_card(source: dict[str, Any]) -> bool:
    if not str(source.get("name") or "").strip():
        return False
    fields = (
        "description",
        "personality",
        "first_mes",
        "mes_example",
        "scenario",
        "creator_notes",
    )
    return any(len(str(source.get(field) or "").strip()) > 50 for field in fields)


def _is_non_empty(value: Any) -> bool:
    if value is None or value in ("", [], {}):
        return False
    return not (isinstance(value, str) and not value.strip())


def detect_non_character_content(source: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    character_book = source.get("character_book")
    if isinstance(character_book, dict):
        entries = character_book.get("entries")
        count = len(entries) if isinstance(entries, (list, dict)) else 0
        if count:
            found.append({"type": "worldbook", "label": "内嵌世界书", "count": count})

    extensions = source.get("extensions")
    if not isinstance(extensions, dict):
        return found

    labels = {
        "depth_prompt": "深度提示",
        "regex_scripts": "正则脚本",
        "tavern_helper": "酒馆辅助配置",
        "xiaobaix-tasks": "小白任务配置",
        "world": "世界设定",
        "talkativeness": "话量设定",
        "fav": "收藏标记",
    }
    for key, label in labels.items():
        if _is_non_empty(extensions.get(key)):
            found.append({"type": key, "label": label})
    unknown = sorted(
        str(key) for key, value in extensions.items() if key not in labels and _is_non_empty(value)
    )
    if unknown:
        found.append({"type": "extensions", "label": "其他扩展字段", "keys": unknown})
    return found


def convert_role_card(tavern_data: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Map a SillyTavern card to the current Fantareal role-card shape."""

    source = card_source(tavern_data)
    name = str(source.get("name") or "").strip()
    description = str(source.get("description") or "").strip()
    personality = str(source.get("personality") or "").strip()
    scenario = str(source.get("scenario") or "").strip()
    creator_notes = str(source.get("creator_notes") or "").strip()
    tags = source.get("tags")
    if not isinstance(tags, list):
        tags = []

    preserved: list[str] = []
    blocks: list[str] = []

    def preserve_text(field: str, title: str) -> None:
        value = str(source.get(field) or "").strip()
        if value:
            blocks.append(f"【{title}】\n{value}")
            preserved.append(field)

    preserve_text("system_prompt", "系统提示（来自 SillyTavern system_prompt）")
    preserve_text("post_history_instructions", "对话后指令")

    greetings = source.get("alternate_greetings")
    if isinstance(greetings, list) and greetings:
        rendered = "\n".join(
            f"{index}. {str(value).strip()}" for index, value in enumerate(greetings, 1)
        )
        blocks.append(f"【备选开场白】\n{rendered}")
        preserved.append("alternate_greetings")

    for field, title in (
        ("creator", "原作者"),
        ("character_version", "角色卡版本"),
        ("avatar", "原头像 URL"),
    ):
        preserve_text(field, title)

    extensions = source.get("extensions")
    if isinstance(extensions, dict) and extensions:
        blocks.append(
            "【扩展数据（来自 SillyTavern extensions）】\n"
            + json.dumps(extensions, ensure_ascii=False, indent=2)
        )
        preserved.append("extensions")

    if blocks:
        separator = "\n\n" + "─" * 40 + "\n\n"
        creator_notes = (
            separator.join([creator_notes, *blocks]) if creator_notes else separator.join(blocks)
        )

    card: dict[str, Any] = {
        "name": name,
        "description": description,
        "personality": personality,
        "first_mes": str(source.get("first_mes") or "").strip(),
        "mes_example": str(source.get("mes_example") or "").strip(),
        "scenario": scenario,
        "creator_notes": creator_notes,
        "tags": tags,
        "personas": {
            "1": {
                "name": name,
                "description": description,
                "personality": personality,
                "scenario": scenario,
                "creator_notes": creator_notes,
            }
        },
    }
    return card, preserved


def convert_general_card(tavern_data: dict[str, Any]) -> dict[str, Any]:
    """Split embedded lorebook, role-card, and known extension data into sections."""

    from .worldbook import convert_worldbook

    source = card_source(tavern_data)
    name = str(source.get("name") or "").strip() or "未命名角色"
    sections: list[dict[str, Any]] = []
    character_book = source.get("character_book")
    if isinstance(character_book, dict):
        entries = character_book.get("entries")
        if isinstance(entries, (list, dict)) and entries:
            worldbook, info = convert_worldbook(character_book)
            sections.append(
                {
                    "type": "worldbook",
                    "title": "世界书",
                    "hasContent": True,
                    "value": worldbook,
                    "suggestedName": f"{name}的世界书.json",
                    "conversionInfo": info,
                }
            )
    if not any(section["type"] == "worldbook" for section in sections):
        sections.append(
            {
                "type": "worldbook",
                "title": "世界书",
                "hasContent": False,
                "reason": "未检测到内嵌世界书",
            }
        )

    if has_meaningful_card(source):
        card, preserved = convert_role_card(tavern_data)
        sections.append(
            {
                "type": "card",
                "title": "角色卡",
                "hasContent": True,
                "value": card,
                "suggestedName": f"{name}的人设卡.json",
                "preservedFields": preserved,
            }
        )
    else:
        sections.append(
            {
                "type": "card",
                "title": "角色卡",
                "hasContent": False,
                "reason": "未检测到足够的角色信息",
            }
        )

    extensions = source.get("extensions")
    labels = {
        "depth_prompt": "深度提示",
        "regex_scripts": "正则脚本",
        "tavern_helper": "酒馆辅助配置",
        "xiaobaix-tasks": "小白任务配置",
        "world": "世界设定",
        "talkativeness": "话量设定",
        "fav": "收藏标记",
    }
    if isinstance(extensions, dict):
        for key, title in labels.items():
            value = extensions.get(key)
            if _is_non_empty(value):
                sections.append({"type": key, "title": title, "hasContent": True, "value": value})

    all_empty = not any(section["hasContent"] for section in sections)
    return {
        "sections": sections,
        "isPureCharacter": not any(
            section["type"] == "worldbook" and section["hasContent"] for section in sections
        ),
        "warning": "empty_card" if all_empty else None,
        "tavernSpec": tavern_data.get("spec", "unknown"),
        "tavernSpecVersion": tavern_data.get("spec_version", "unknown"),
    }
