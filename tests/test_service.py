from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

from fantareal_tavern_card_converter.service import ConverterService, handle_request, run


def test_service_requires_initialize() -> None:
    response = handle_request(
        ConverterService(),
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "converter.convertWorldbook",
            "params": {"input": "input/a.json"},
        },
    )

    assert response is not None
    assert response["error"]["code"] == -32001


def test_service_maps_workspace_and_size_errors(tmp_path: Path) -> None:
    service = ConverterService()
    handle_request(
        service,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "extension.initialize",
            "params": {"workspace": str(tmp_path)},
        },
    )

    outside = handle_request(
        service,
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "converter.convertWorldbook",
            "params": {"input": "../outside.json"},
        },
    )
    assert outside is not None
    assert outside["error"]["code"] == -32010

    oversized = tmp_path / "input" / "large.json"
    oversized.write_bytes(b" " * (5 * 1024 * 1024 + 1))
    too_large = handle_request(
        service,
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "converter.convertWorldbook",
            "params": {"input": "input/large.json"},
        },
    )
    assert too_large is not None
    assert too_large["error"]["code"] == -32011


def test_line_protocol_initialize_health_shutdown(tmp_path: Path) -> None:
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "extension.initialize",
            "params": {"workspace": str(tmp_path)},
        },
        {"jsonrpc": "2.0", "id": 2, "method": "extension.health", "params": {}},
        {"jsonrpc": "2.0", "id": 3, "method": "extension.shutdown", "params": {}},
    ]
    input_stream = io.StringIO("".join(json.dumps(request) + "\n" for request in requests))
    output_stream = io.StringIO()

    assert run(input_stream, output_stream) == 0
    responses = [json.loads(line) for line in output_stream.getvalue().splitlines()]
    assert responses[0]["result"]["protocol"] == "fantareal.extension.v1"
    assert responses[1]["result"]["initialized"] is True
    assert responses[2]["result"]["stopping"] is True


def test_service_process_smoke(tmp_path: Path) -> None:
    payload = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "extension.initialize",
                    "params": {"workspace": str(tmp_path)},
                }
            ),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "extension.shutdown", "params": {}}),
            "",
        ]
    )
    completed = subprocess.run(
        [sys.executable, "-m", "fantareal_tavern_card_converter.service"],
        input=payload,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0
    responses = [json.loads(line) for line in completed.stdout.splitlines()]
    assert responses[0]["result"]["extensionId"] == "com.fantareal.tavern-card-converter"
    assert responses[1]["result"]["stopping"] is True
