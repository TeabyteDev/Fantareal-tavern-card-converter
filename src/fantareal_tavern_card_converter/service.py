"""Line-delimited JSON-RPC 2.0 service for Fantareal ExtensionProcessHost."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO

from . import __version__
from .converter import convert_card_file, convert_worldbook_file
from .errors import ConverterError
from .workspace import ExtensionWorkspace

EXTENSION_ID = "com.fantareal.tavern-card-converter"
PROTOCOL = "fantareal.extension.v1"
INPUT_ERROR_REASONS = {
    "absolute_path",
    "path_traversal",
    "input_outside_workspace",
    "input_not_found",
    "empty_input",
}


class RpcFailure(Exception):
    def __init__(self, code: int, message: str, data: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


class ConverterService:
    def __init__(self) -> None:
        self.workspace: ExtensionWorkspace | None = None
        self.should_stop = False

    def dispatch(self, method: str, params: Any) -> Any:
        if not isinstance(params, dict):
            raise RpcFailure(-32602, "params must be an object")

        if method == "extension.health":
            return {
                "extensionId": EXTENSION_ID,
                "version": __version__,
                "protocol": PROTOCOL,
                "initialized": self.workspace is not None,
            }
        if method == "extension.initialize":
            workspace = params.get("workspace")
            if not isinstance(workspace, str) or not workspace.strip():
                raise RpcFailure(-32602, "workspace must be a non-empty string")
            path = Path(workspace)
            if not path.is_absolute():
                raise RpcFailure(-32602, "workspace must be an absolute path")
            self.workspace = ExtensionWorkspace(path)
            return {
                "extensionId": EXTENSION_ID,
                "version": __version__,
                "protocol": PROTOCOL,
                "capabilities": ["converter.card", "converter.worldbook"],
            }
        if method == "extension.shutdown":
            self.should_stop = True
            return {"stopping": True}

        workspace = self._require_workspace()
        if method == "converter.convertCard":
            input_path = params.get("input")
            mode = params.get("mode", "general")
            if not isinstance(input_path, str) or not isinstance(mode, str):
                raise RpcFailure(-32602, "input and mode must be strings")
            return convert_card_file(workspace, input_path, mode=mode)
        if method == "converter.convertWorldbook":
            input_path = params.get("input")
            if not isinstance(input_path, str):
                raise RpcFailure(-32602, "input must be a string")
            return convert_worldbook_file(workspace, input_path)
        raise RpcFailure(-32601, "Method not found")

    def _require_workspace(self) -> ExtensionWorkspace:
        if self.workspace is None:
            raise RpcFailure(-32001, "extension.initialize must be called first")
        return self.workspace


def _error_response(request_id: Any, failure: RpcFailure) -> dict[str, Any]:
    error: dict[str, Any] = {"code": failure.code, "message": failure.message}
    if failure.data:
        error["data"] = failure.data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def handle_request(service: ConverterService, payload: Any) -> dict[str, Any] | None:
    request_id = payload.get("id") if isinstance(payload, dict) else None
    try:
        if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
            raise RpcFailure(-32600, "Invalid Request")
        method = payload.get("method")
        if not isinstance(method, str) or not method:
            raise RpcFailure(-32600, "Invalid Request")
        result = service.dispatch(method, payload.get("params", {}))
        if "id" not in payload:
            return None
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    except ConverterError as exc:
        data = {"reason": exc.reason, **exc.data}
        if exc.reason == "input_too_large":
            code = -32011
        elif exc.reason in INPUT_ERROR_REASONS:
            code = -32010
        elif exc.reason == "invalid_mode":
            code = -32602
        else:
            code = -32020
        return _error_response(request_id, RpcFailure(code, exc.message, data))
    except RpcFailure as exc:
        return _error_response(request_id, exc)
    except Exception:
        return _error_response(request_id, RpcFailure(-32603, "Internal error"))


def run(input_stream: TextIO, output_stream: TextIO) -> int:
    service = ConverterService()
    for line in input_stream:
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            response = _error_response(None, RpcFailure(-32700, "Parse error"))
        else:
            response = handle_request(service, payload)
        if response is not None:
            output_stream.write(
                json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n"
            )
            output_stream.flush()
        if service.should_stop:
            break
    return 0


def main() -> None:
    raise SystemExit(run(sys.stdin, sys.stdout))


if __name__ == "__main__":
    main()
