from __future__ import annotations

import json

from fantareal_tavern_card_converter.converter import convert_worldbook_file
from fantareal_tavern_card_converter.workspace import ExtensionWorkspace
from fantareal_tavern_card_converter.worldbook import convert_worldbook


def test_worldbook_accepts_dict_entries_and_maps_fields() -> None:
    source = {
        "recursive_scanning": True,
        "scan_depth": 4,
        "entries": {
            "7": {
                "key": ["雪山", "北境"],
                "content": "北境终年积雪。",
                "constant": False,
                "priority": "42",
                "depth": 3,
                "role": "2",
                "probability": 80,
                "disable": True,
                "position": "d_ai",
                "name": "北境",
                "comment": "地理",
            }
        },
    }

    converted, info = convert_worldbook(source)
    entry = converted["entries"][0]

    assert converted["settings"]["recursive_scan_enabled"] is True
    assert converted["settings"]["recursion_max_depth"] == 4
    assert entry["trigger"] == "雪山"
    assert entry["secondary_trigger"] == "北境"
    assert entry["order"] == 42
    assert entry["injection_role"] == "assistant"
    assert entry["insertion_position"] == "at_depth_assistant"
    assert entry["enabled"] is False
    assert info["inputEntries"] == info["outputEntries"] == 1


def test_worldbook_file_returns_artifact(workspace: ExtensionWorkspace) -> None:
    source = {"name": "测试世界", "entries": [{"key": ["城镇"], "content": "一座城镇。"}]}
    input_path = workspace.input_dir / "worldbook.json"
    input_path.write_text(json.dumps(source, ensure_ascii=False), encoding="utf-8")

    result = convert_worldbook_file(workspace, "input/worldbook.json")

    assert result["entryCount"] == 1
    assert result["artifacts"][0]["kind"] == "fantareal.worldbook"
    assert (workspace.root / result["artifacts"][0]["path"]).is_file()
