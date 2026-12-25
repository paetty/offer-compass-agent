import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from offer_compass_server import WorkspaceServer, WorkspaceHandler, initialize


class MatchingHTTPTests(unittest.TestCase):
    def test_rule_create_history_and_model_consent_via_http(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "workspace.sqlite3"
            initialize(db)
            server = WorkspaceServer(("127.0.0.1", 0), WorkspaceHandler)
            server.db_path = db
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            base = "http://127.0.0.1:{}".format(server.server_port)
            def request(path, payload=None):
                req = Request(base + path, data=json.dumps(payload).encode() if payload is not None else None,
                              headers={"Content-Type": "application/json", "Origin": base})
                with urlopen(req, timeout=5) as response:
                    return json.load(response)
            try:
                body = {"jd": "要求 SQL 实践经验", "lines": ["使用 SQL 完成查询。"], "mode": "rules"}
                run = request("/api/v5/matches", body)
                self.assertEqual(run["status"], "completed")
                self.assertEqual(request("/api/v5/matches/" + run["run_id"])["input"]["lines"], body["lines"])
                self.assertEqual(len(request("/api/v5/matches")["runs"]), 1)
                with self.assertRaises(HTTPError) as denied:
                    request("/api/v5/matches", dict(body, mode="provider"))
                self.assertEqual(denied.exception.code, 400)
            finally:
                server.shutdown()
                thread.join(5)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
