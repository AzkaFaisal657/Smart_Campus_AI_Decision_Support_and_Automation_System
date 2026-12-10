# Purpose: Unit and API integration tests for the Smart Campus web UI server.

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.logic_kb import reset_kb
from modules.request_router import execute_pipeline
from ui.server import create_server


class TestUiApi(unittest.TestCase):
    """Verify all /api/* endpoints, error envelopes, and static security rules."""

    server = None
    thread = None
    base_url = ""

    @classmethod
    def setUpClass(cls) -> None:
        """Start the UI HTTP server on an ephemeral 127.0.0.1 port."""
        reset_kb()
        cls.server, port = create_server(port=0)
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        """Shut down the test HTTP server."""
        if cls.server is not None:
            cls.server.shutdown()
            cls.server.server_close()

    def _get(self, path: str) -> Tuple[int, Dict[str, Any]]:
        """Perform a GET request and return (status_code, parsed_json)."""
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def _post_raw(self, path: str, raw_bytes: bytes) -> Tuple[int, Dict[str, Any]]:
        """Perform a POST request with raw bytes and return (status_code, parsed_json)."""
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=raw_bytes,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            finally:
                exc.close()

    def _post(self, path: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        """Perform a JSON POST request and return (status_code, parsed_json)."""
        return self._post_raw(path, json.dumps(payload).encode("utf-8"))

    def test_sample_requests_match_execute_pipeline(self) -> None:
        """Every request in data/sample_requests.json matches execute_pipeline()."""
        samples_path = ROOT / "data" / "sample_requests.json"
        samples = json.loads(samples_path.read_text(encoding="utf-8"))
        self.assertGreater(len(samples), 0)

        for sample in samples:
            expected = execute_pipeline(dict(sample))
            status, body = self._post("/api/request", dict(sample))
            self.assertEqual(status, 200, f"Failed on {sample.get('request_id')}: {body}")
            self.assertTrue(body["ok"])
            data = body["data"]

            self.assertEqual(
                data["final_response"].get("decision"),
                expected["final_response"].get("decision"),
                sample.get("request_id"),
            )
            self.assertEqual(
                data.get("rejection_stage"),
                expected.get("rejection_stage"),
                sample.get("request_id"),
            )
            self.assertEqual(
                data.get("assignment", {}).get("assigned_room"),
                expected.get("assignment", {}).get("assigned_room"),
                sample.get("request_id"),
            )
            self.assertEqual(
                data.get("assignment", {}).get("assigned_slot"),
                expected.get("assignment", {}).get("assigned_slot"),
                sample.get("request_id"),
            )
            self.assertEqual(
                data.get("priority", {}).get("final_priority"),
                expected.get("priority", {}).get("final_priority"),
                sample.get("request_id"),
            )
            self.assertEqual(
                data.get("route", {}).get("cost"),
                expected.get("route", {}).get("cost"),
                sample.get("request_id"),
            )

    def test_specific_demo_outcomes(self) -> None:
        """REQ201, REQ301, and REQ302 produce expected route, rejection, and priority."""
        samples = json.loads((ROOT / "data" / "sample_requests.json").read_text(encoding="utf-8"))
        by_id = {item["request_id"]: item for item in samples}

        _, res201 = self._post("/api/request", by_id["REQ201"])
        route201 = res201["data"]["route"]
        self.assertEqual(route201["algorithm_used"], "astar")
        self.assertEqual(route201["cost"], 6.0)
        self.assertEqual(route201["steps"], 3)

        _, res301 = self._post("/api/request", by_id["REQ301"])
        self.assertTrue(res301["data"]["rejected"])
        self.assertEqual(res301["data"]["rejection_stage"], "Logic_KB")

        _, res302 = self._post("/api/request", by_id["REQ302"])
        self.assertTrue(res302["data"]["priority"].get("final_priority"))
        self.assertTrue(res302["data"]["rejected"])
        self.assertEqual(res302["data"]["rejection_stage"], "Logic_KB")

    def test_invalid_role_returns_400_envelope(self) -> None:
        """An invalid role returns HTTP 400 with valid roles listed in the message."""
        status, body = self._post(
            "/api/request",
            {
                "name": "Ali",
                "role": "dean",
                "request_type": "Navigation_Only",
                "current_location": "Hostel",
                "destination": "AI_Lab",
            },
        )
        self.assertEqual(status, 400)
        self.assertFalse(body["ok"])
        self.assertEqual(body["error"]["type"], "ValidationError")
        self.assertEqual(body["error"]["field"], "role")
        self.assertIn("student", body["error"]["message"])
        self.assertIn("instructor", body["error"]["message"])
        self.assertIn("staff", body["error"]["message"])

    def test_path_traversal_blocked(self) -> None:
        """Path traversal attempts like /../run_ui.py return 404."""
        for bad_path in ("/../run_ui.py", "/%2e%2e/run_ui.py", "/..\\run_ui.py"):
            status, body = self._get(bad_path)
            self.assertEqual(status, 404, f"Expected 404 for {bad_path}, got {status}")
            self.assertFalse(body["ok"])

    def test_malformed_and_oversized_json_rejected(self) -> None:
        """Malformed JSON returns 400 and oversized payloads (>64KB) return 413."""
        status_bad, body_bad = self._post_raw("/api/request", b"{not valid json")
        self.assertEqual(status_bad, 400)
        self.assertFalse(body_bad["ok"])

        big_payload = b'{"name": "' + (b"a" * 70000) + b'"}'
        status_big, body_big = self._post_raw("/api/request", big_payload)
        self.assertEqual(status_big, 413)
        self.assertFalse(body_big["ok"])

    def test_route_compare_endpoint(self) -> None:
        """Compare endpoint returns 9 algorithms with UCS and A* cost 6 for Hostel->AI_Lab."""
        status, body = self._post(
            "/api/route/compare",
            {"start": "Hostel", "goal": "AI_Lab", "graph_type": "weighted"},
        )
        self.assertEqual(status, 200)
        rows = body["data"]["rows"]
        self.assertEqual(len(rows), 9)
        by_algo = {row["algorithm_used"]: row for row in rows}
        self.assertEqual(by_algo["ucs"]["cost"], 6.0)
        self.assertEqual(by_algo["astar"]["cost"], 6.0)

    def test_kb_query_sara_not_entailed(self) -> None:
        """KB query Eligible(sara, AI) is not entailed."""
        status, body = self._post("/api/kb/query", {"query": "Eligible(sara, AI)"})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertFalse(body["data"]["entailed"])

    def test_meta_graph_scheduler_ann_endpoints(self) -> None:
        """Smoke-test /api/meta, /api/graph, /api/scheduler/*, and /api/ann/*."""
        st_meta, meta = self._get("/api/meta")
        self.assertEqual(st_meta, 200)
        self.assertEqual(len(meta["data"]["locations"]), 13)

        st_graph, graph = self._get("/api/graph")
        self.assertEqual(st_graph, 200)
        self.assertEqual(len(graph["data"]["nodes"]), 13)
        self.assertEqual(len(graph["data"]["edges"]), 19)

        st_sched, sched = self._get("/api/scheduler/state")
        self.assertEqual(st_sched, 200)
        self.assertEqual(len(sched["data"]["viva_groups"]), 6)

        st_cmp, cmp_data = self._post(
            "/api/scheduler/compare",
            {"group_id": "G4", "preferred_slot": 2},
        )
        self.assertEqual(st_cmp, 200)
        self.assertIn("with_heuristics", cmp_data["data"])
        self.assertIn("without_heuristics", cmp_data["data"])

        st_ann, ann_rep = self._get("/api/ann/report")
        self.assertEqual(st_ann, 200)
        self.assertGreater(ann_rep["data"]["mlp"]["accuracy"], 0.85)


if __name__ == "__main__":
    unittest.main()
