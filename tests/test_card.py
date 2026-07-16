from __future__ import annotations

import io
import json

from PIL import Image

from fantareal_tavern_card_converter.converter import convert_card_file
from fantareal_tavern_card_converter.png_card import (
    convert_role_card,
    extract_tavern_card,
    strip_chara_metadata,
)
from fantareal_tavern_card_converter.workspace import ExtensionWorkspace

from .conftest import make_tavern_png


def test_extract_and_strip_png_metadata(sample_card: dict) -> None:
    raw = make_tavern_png(sample_card)

    extracted, metadata = extract_tavern_card(raw)
    clean = strip_chara_metadata(raw)

    assert extracted == sample_card
    assert metadata.width == 64
    assert metadata.height == 96
    assert metadata.chunk_type == "iTXt"
    with Image.open(io.BytesIO(clean)) as clean_image:
        assert "chara" not in clean_image.info


def test_role_card_preserves_unmapped_fields(sample_card: dict) -> None:
    card, preserved = convert_role_card(sample_card)

    assert card["name"] == "示例角色"
    assert card["personas"]["1"]["description"] == card["description"]
    assert "system_prompt" in preserved
    assert "alternate_greetings" in preserved
    assert "保持角色一致" in card["creator_notes"]


def test_general_conversion_writes_workspace_artifacts(
    workspace: ExtensionWorkspace, sample_card: dict
) -> None:
    input_path = workspace.input_dir / "card.png"
    input_path.write_bytes(make_tavern_png(sample_card))

    result = convert_card_file(workspace, "input/card.png", mode="general")

    kinds = {artifact["kind"] for artifact in result["artifacts"]}
    assert kinds == {
        "fantareal.role-card",
        "fantareal.worldbook",
        "sillytavern.extension-data",
        "image.png",
    }
    assert len(result["sections"]) == 3
    for artifact in result["artifacts"]:
        artifact_path = workspace.root / artifact["path"]
        assert artifact_path.is_file()
        if artifact["mediaType"] == "application/json":
            json.loads(artifact_path.read_text(encoding="utf-8"))
