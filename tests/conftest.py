from __future__ import annotations

import base64
import io
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from fantareal_tavern_card_converter.workspace import ExtensionWorkspace


def make_tavern_png(card: dict[str, Any]) -> bytes:
    image = Image.new("RGB", (64, 96), (42, 80, 72))
    metadata = PngInfo()
    encoded = base64.b64encode(json.dumps(card, ensure_ascii=False).encode()).decode("ascii")
    metadata.add_itxt("chara", encoded)
    buffer = io.BytesIO()
    image.save(buffer, "PNG", pnginfo=metadata)
    return buffer.getvalue()


@pytest.fixture
def sample_card() -> dict[str, Any]:
    return {
        "spec": "chara_card_v2",
        "spec_version": "2.0",
        "data": {
            "name": "示例角色",
            "description": "这是一个用于测试的角色描述。" * 8,
            "personality": "冷静、可靠",
            "scenario": "在测试环境中",
            "first_mes": "你好。",
            "mes_example": "<START>\n{{char}}: 示例",
            "creator_notes": "原始备注",
            "tags": ["测试"],
            "system_prompt": "保持角色一致。",
            "alternate_greetings": ["早上好", "晚上好"],
            "character_book": {
                "name": "示例世界书",
                "entries": [
                    {
                        "key": ["港口", "码头"],
                        "content": "港口位于城市东侧。",
                        "position": "after_character",
                        "probability": 75,
                    }
                ],
            },
            "extensions": {"depth_prompt": {"prompt": "深层提示"}},
        },
    }


@pytest.fixture
def workspace(tmp_path: Path) -> ExtensionWorkspace:
    return ExtensionWorkspace(tmp_path / "workspace")
