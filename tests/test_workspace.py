from __future__ import annotations

from pathlib import Path

import pytest

from fantareal_tavern_card_converter.errors import ConverterError
from fantareal_tavern_card_converter.workspace import ExtensionWorkspace, safe_filename


def test_workspace_rejects_absolute_and_parent_paths(
    workspace: ExtensionWorkspace, tmp_path: Path
) -> None:
    with pytest.raises(ConverterError, match="相对路径"):
        workspace.resolve_input(str(tmp_path / "outside.png"), max_bytes=100)
    with pytest.raises(ConverterError, match="不能离开"):
        workspace.resolve_input("../outside.png", max_bytes=100)


def test_safe_filename_removes_windows_path_characters() -> None:
    assert safe_filename('a<b>:c"d/e\\f|g?h*.json', "fallback.json") == "f_g_h_.json"
