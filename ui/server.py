# Purpose: Standard-library HTTP server for the Smart Campus web interface and JSON API.

from __future__ import annotations

import json
import mimetypes
import sys
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import unquote, urlparse

from ui.api import (
    ApiError,
    get_graph,
    get_meta,
    get_scenarios,
    handle_ann_predict,
    handle_ann_report,
    handle_kb_fact,
    handle_kb_query,
    handle_kb_reset,
    handle_kb_state,
    handle_kb_truth_table,
    handle_request,
    handle_route,
    handle_route_compare,
    handle_scenarios_run,
    handle_scheduler_compare,
    handle_scheduler_state,
    handle_scheduler_viva,
)

STATIC_DIR = (Path(__file__).resolve().parent / "static").resolve()
MAX_BODY_BYTES = 64 * 1024

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class SmartCampusHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving static assets and /api/* JSON endpoints."""

    server_version = "SmartCampusUI/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        """Suppress noisy per-request access logs unless debugging."""
        return

    def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
        """Serialize a dict as UTF-8 JSON and write the HTTP response."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if status_code == 413:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        self.wfile.write(body)

    def _send_ok(self, data: Any) -> None:
        """Send a success envelope {"ok": true, "data": ...}."""
        self._send_json(HTTPStatus.OK, {"ok": True, "data": data})

    def _send_error_envelope(
        self,
        status_code: int,
        error_type: str,
        message: str,
        field: Optional[str] = None,
    ) -> None:
        """Send a failure envelope {"ok": false, "error": {...}}."""
        self._send_json(
            status_code,
            {
                "ok": False,
                "error": {
                    "type": error_type,
                    "message": message,
                    "field": field,
                },
            },
        )

    def _read_json_body(self) -> Dict[str, Any]:
        """Read and parse a JSON object body up to MAX_BODY_BYTES."""
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            return {}
        try:
            length = int(length_header)
        except ValueError as exc:
            raise ApiError(
                400, "ValidationError", "Invalid Content-Length header."
            ) from exc

        if length < 0:
            raise ApiError(400, "ValidationError", "Negative Content-Length.")
        if length > MAX_BODY_BYTES:
            raise ApiError(
                413,
                "PayloadTooLarge",
                f"Request body exceeds {MAX_BODY_BYTES} bytes limit.",
            )
        if length == 0:
            return {}

        raw_bytes = self.rfile.read(length)
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ApiError(
                400, "ValidationError", f"Invalid JSON body: {exc}"
            ) from exc

        if not isinstance(parsed, dict):
            raise ApiError(
                400, "ValidationError", "JSON body must be an object."
            )
        return parsed

    def _serve_static(self, raw_path: str) -> None:
        """Serve a file from ui/static while strictly blocking path traversal."""
        decoded = unquote(raw_path)
        if ".." in decoded.split("/") or "\\" in decoded:
            self._send_error_envelope(404, "NotFound", "Resource not found.")
            return

        rel = decoded.lstrip("/")
        if rel == "":
            rel = "index.html"

        target = (STATIC_DIR / rel).resolve()
        if not target.is_relative_to(STATIC_DIR) or not target.is_file():
            self._send_error_envelope(404, "NotFound", "Resource not found.")
            return

        content_type, _ = mimetypes.guess_type(str(target))
        if content_type is None:
            content_type = "application/octet-stream"
        if content_type.startswith("text/") or content_type in (
            "application/javascript",
            "image/svg+xml",
        ):
            content_type = f"{content_type}; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _dispatch_api(
        self,
        routes: Dict[str, Callable[..., Any]],
        path: str,
        with_body: bool,
    ) -> None:
        """Route an API request, catch ApiError/unexpected errors, and send JSON."""
        handler = routes.get(path)
        if handler is None:
            self._send_error_envelope(404, "NotFound", f"Unknown API endpoint: {path}")
            return
        try:
            if with_body:
                body = self._read_json_body()
                result = handler(body)
            else:
                result = handler()
            self._send_ok(result)
        except ApiError as exc:
            self._send_error_envelope(
                exc.status_code, exc.error_type, exc.message, exc.field
            )
        except Exception:
            traceback.print_exc(file=sys.stderr)
            self._send_error_envelope(
                500,
                "InternalError",
                "An unexpected server error occurred.",
            )

    def do_GET(self) -> None:
        """Handle GET requests for /api/* and static files."""
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api"):
            get_routes: Dict[str, Callable[[], Any]] = {
                "/api/meta": get_meta,
                "/api/graph": get_graph,
                "/api/kb": handle_kb_state,
                "/api/scheduler/state": handle_scheduler_state,
                "/api/ann/report": handle_ann_report,
                "/api/scenarios": get_scenarios,
            }
            self._dispatch_api(get_routes, path, with_body=False)
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        """Handle POST requests for /api/* endpoints."""
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api"):
            self._send_error_envelope(404, "NotFound", "Endpoint not found.")
            return

        post_routes: Dict[str, Callable[[Dict[str, Any]], Any]] = {
            "/api/request": handle_request,
            "/api/route": handle_route,
            "/api/route/compare": handle_route_compare,
            "/api/kb/query": handle_kb_query,
            "/api/kb/fact": handle_kb_fact,
            "/api/kb/reset": lambda _body: handle_kb_reset(),
            "/api/kb/truth-table": handle_kb_truth_table,
            "/api/scheduler/viva": handle_scheduler_viva,
            "/api/scheduler/compare": handle_scheduler_compare,
            "/api/ann/predict": handle_ann_predict,
            "/api/scenarios/run": handle_scenarios_run,
        }
        self._dispatch_api(post_routes, path, with_body=True)


def create_server(port: int = 8765, max_attempts: int = 20) -> Tuple[ThreadingHTTPServer, int]:
    """Bind a ThreadingHTTPServer to 127.0.0.1 starting at port, trying next ports if busy."""
    last_error: Optional[OSError] = None
    for offset in range(max_attempts):
        candidate = port + offset
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), SmartCampusHandler)
            return server, int(server.server_port)
        except OSError as exc:
            last_error = exc
            continue
    raise OSError(
        f"Could not bind to 127.0.0.1 on ports {port}..{port + max_attempts - 1}: {last_error}"
    )
