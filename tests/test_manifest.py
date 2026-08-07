from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


def test_manifest_matches_repository_schema_and_entrypoints_exist() -> None:
    manifest = json.loads((ROOT / "fantareal-extension.json").read_text(encoding="utf-8"))
    schema = json.loads(
        (ROOT / "schemas" / "fantareal-extension.schema.json").read_text(encoding="utf-8")
    )

    Draft202012Validator(schema).validate(manifest)
    assert (ROOT / manifest["entrypoints"]["page"]["path"]).is_file()
    assert (ROOT / manifest["entrypoints"]["service"]["lockfile"]).is_file()
    assert manifest["version"] == "0.1.1"
    assert manifest["contributes"]["artifacts"] == [
        {
            "kind": "fantareal.role-card",
            "mediaTypes": ["application/json"],
        },
        {
            "kind": "fantareal.worldbook",
            "mediaTypes": ["application/json"],
        },
    ]
    assert manifest["permissions"] == [
        "files.user-selected.read",
        "storage.workspace",
        "artifacts.publish",
    ]
