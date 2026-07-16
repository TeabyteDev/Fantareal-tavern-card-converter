"""SillyTavern lorebook to Fantareal worldbook conversion."""

from __future__ import annotations

from typing import Any

WORLDBOOK_SETTINGS: dict[str, Any] = {
    "enabled": True,
    "debug_enabled": False,
    "max_hits": 20,
    "default_case_sensitive": False,
    "default_whole_word": False,
    "default_match_mode": "any",
    "default_secondary_mode": "all",
    "default_entry_type": "keyword",
    "default_group_operator": "and",
    "default_chance": 100,
    "default_sticky_turns": 0,
    "default_cooldown_turns": 0,
    "default_insertion_position": "after_char_defs",
    "default_injection_depth": 0,
    "default_injection_role": "system",
    "default_injection_order": 100,
    "default_prompt_layer": "follow_position",
    "recursive_scan_enabled": False,
    "recursion_max_depth": 2,
}

ENTRY_DEFAULTS: dict[str, Any] = {
    "entry_type": "keyword",
    "case_sensitive": False,
    "whole_word": False,
    "match_mode": "any",
    "secondary_mode": "all",
    "group_operator": "and",
    "chance": 100,
    "sticky_turns": 0,
    "cooldown_turns": 0,
    "order": 100,
    "injection_depth": 0,
    "injection_role": "system",
    "prompt_layer": "follow_position",
    "enabled": True,
    "note": "",
}

DROPPED_ENTRY_FIELDS = [
    "uid",
    "id",
    "selective",
    "selectiveLogic",
    "addMemo",
    "excludeRecursion",
    "displayIndex",
    "characterFilter",
    "extensions",
    "insertion_order",
    "secondary_keys",
    "useProbability",
]
DROPPED_TOP_FIELDS = ["description", "is_creation", "extensions"]


def _to_int(
    value: Any, fallback: int, *, minimum: int | None = None, maximum: int | None = None
) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = fallback
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result


def _entry_list(tavern_worldbook: dict[str, Any]) -> list[dict[str, Any]]:
    entries = tavern_worldbook.get("entries")
    if isinstance(entries, dict):
        values = list(entries.values())
    elif isinstance(entries, list):
        values = entries
    else:
        return []
    return [entry for entry in values if isinstance(entry, dict)]


def _insertion_position(value: Any) -> str:
    position = str(value or "").strip().lower()
    mapping = {
        "0": "before_char_defs",
        "1": "after_char_defs",
        "4": "in_chat",
        "before_character": "before_char_defs",
        "before_char": "before_char_defs",
        "after_character": "after_char_defs",
        "after_char": "after_char_defs",
        "depth": "in_chat",
        "at_depth": "in_chat",
        "in-chat": "in_chat",
        "inchat": "in_chat",
        "d_system": "at_depth_system",
        "depth_system": "at_depth_system",
        "at_depth_sys": "at_depth_system",
        "d_user": "at_depth_user",
        "depth_user": "at_depth_user",
        "d_ai": "at_depth_assistant",
        "d_assistant": "at_depth_assistant",
        "depth_ai": "at_depth_assistant",
        "depth_assistant": "at_depth_assistant",
        "assistant": "at_depth_assistant",
        "ai": "at_depth_assistant",
    }
    normalized = mapping.get(position, position or "after_char_defs")
    allowed = {
        "before_char_defs",
        "after_char_defs",
        "in_chat",
        "at_depth_system",
        "at_depth_user",
        "at_depth_assistant",
    }
    return normalized if normalized in allowed else "after_char_defs"


def _injection_role(value: Any, position: str) -> str:
    role = str(value if value is not None else "system").strip().lower()
    role = {
        "0": "system",
        "1": "user",
        "2": "assistant",
        "ai": "assistant",
        "model": "assistant",
    }.get(role, role)
    if position == "at_depth_system":
        return "system"
    if position == "at_depth_user":
        return "user"
    if position == "at_depth_assistant":
        return "assistant"
    return role if role in {"system", "user", "assistant"} else "system"


def convert_worldbook(tavern_worldbook: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convert list- or dict-shaped SillyTavern entries."""

    entries = _entry_list(tavern_worldbook)
    settings = dict(WORLDBOOK_SETTINGS)
    if tavern_worldbook.get("recursive_scanning"):
        settings["recursive_scan_enabled"] = True
    if "scan_depth" in tavern_worldbook:
        settings["recursion_max_depth"] = _to_int(
            tavern_worldbook["scan_depth"], settings["recursion_max_depth"], minimum=1
        )
    if "token_budget" in tavern_worldbook:
        settings["max_hits"] = max(
            settings["max_hits"], _to_int(tavern_worldbook["token_budget"], 20, minimum=1)
        )

    converted: list[dict[str, Any]] = []
    for entry in entries:
        keys = entry.get("key") or entry.get("keys") or []
        if not isinstance(keys, list):
            keys = []
        clean_keys = [str(key).strip() for key in keys if str(key).strip()]

        if "priority" in entry:
            raw_order = entry["priority"]
        elif "insertion_order" in entry:
            raw_order = entry["insertion_order"]
        else:
            raw_order = entry.get("order", ENTRY_DEFAULTS["order"])

        position = _insertion_position(entry.get("position"))
        name = str(entry.get("name") or "").strip()
        comment = str(entry.get("comment") or "").strip()
        note_parts = [
            part for part in (f"name: {name}" if name and name != comment else "", comment) if part
        ]

        converted.append(
            {
                **ENTRY_DEFAULTS,
                "trigger": clean_keys[0] if clean_keys else "",
                "secondary_trigger": ", ".join(clean_keys[1:]),
                "content": str(entry.get("content") or "").strip(),
                "entry_type": "constant" if bool(entry.get("constant")) else "keyword",
                "order": _to_int(raw_order, ENTRY_DEFAULTS["order"]),
                "insertion_position": position,
                "injection_depth": _to_int(
                    entry.get("depth"), ENTRY_DEFAULTS["injection_depth"], minimum=0, maximum=999
                ),
                "injection_role": _injection_role(entry.get("role"), position),
                "chance": _to_int(
                    entry.get("probability"), ENTRY_DEFAULTS["chance"], minimum=0, maximum=100
                ),
                "enabled": not bool(entry.get("disable")),
                "note": "\n".join(note_parts),
            }
        )

    worldbook = {"settings": settings, "entries": converted}
    conversion_info = {
        "inputEntries": len(entries),
        "outputEntries": len(converted),
        "mappedFields": [
            "key[0] -> trigger",
            "key[1:] -> secondary_trigger",
            "content -> content",
            "constant -> entry_type",
            "priority/insertion_order/order -> order",
            "depth -> injection_depth",
            "role -> injection_role",
            "probability -> chance",
            "disable -> enabled",
            "comment+name -> note",
            "position -> insertion_position",
        ],
        "topFieldsMergedToSettings": [
            "recursive_scanning -> recursive_scan_enabled",
            "scan_depth -> recursion_max_depth",
            "token_budget -> max_hits",
        ],
        "droppedEntryFields": DROPPED_ENTRY_FIELDS,
        "droppedTopFields": DROPPED_TOP_FIELDS,
    }
    return worldbook, conversion_info
