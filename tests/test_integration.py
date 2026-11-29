import json
import os
import select
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import jsonschema
except ImportError:
    jsonschema = None


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "stash.schema.json"


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_path = Path(self.temp_dir.name) / "stash.json"
        env = os.environ.copy()
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "yarn_stash_mcp.server",
                "--data",
                str(self.data_path),
            ],
            cwd=str(ROOT),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )

    def tearDown(self):
        if self.process.poll() is None:
            self.process.kill()
        try:
            self.process.communicate(timeout=10)
        except ValueError:
            pass
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            if stream is not None and not stream.closed:
                stream.close()
        self.temp_dir.cleanup()

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def send_notification(self, method, params=None):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self.send(message)

    def read_response(self):
        ready, _, _ = select.select([self.process.stdout], [], [], 10)
        if not ready:
            self.process.kill()
            stderr = self.process.stderr.read()
            self.fail(f"Timed out waiting for a response. stderr: {stderr}")
        line = self.process.stdout.readline()
        if not line:
            self.process.kill()
            stderr = self.process.stderr.read()
            self.fail(f"Server closed stdout unexpectedly. stderr: {stderr}")
        return json.loads(line)

    def rpc(self, method, params=None, request_id=1):
        message = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        self.send(message)
        response = self.read_response()
        self.assertEqual(response.get("id"), request_id, response)
        self.assertIn("jsonrpc", response)
        return response

    def tool(self, name, arguments=None, request_id=1):
        response = self.rpc(
            "tools/call",
            {"name": name, "arguments": arguments if arguments is not None else {}},
            request_id,
        )
        self.assertFalse(
            response["result"]["isError"], response["result"]["content"][0]["text"]
        )
        return json.loads(response["result"]["content"][0]["text"])

    def test_full_stdio_session(self):
        init = self.rpc(
            "initialize", {"protocolVersion": "2024-11-05", "capabilities": {}}, 1
        )
        self.assertEqual(init["result"]["serverInfo"]["name"], "yarn-stash-mcp")

        self.send_notification("notifications/initialized")
        ping = self.rpc("ping", request_id=2)
        self.assertEqual(ping["result"], {})

        tools = self.rpc("tools/list", request_id=3)["result"]["tools"]
        self.assertEqual(len(tools), 11)

        yarn = self.tool(
            "add_yarn",
            {
                "name": "Rios",
                "brand": "Malabrigo",
                "weight": "worsted",
                "color": "Cielo y Tierra",
                "dye_lot": "22B",
                "yardage_per_skein": 210,
                "skeins": 3,
                "grams_per_skein": 100,
                "location": "Bin 4",
            },
            request_id=4,
        )
        self.assertEqual(yarn["total_yardage"], 630)

        needle = self.tool(
            "add_needle",
            {
                "size_mm": 4.0,
                "size_us": "6",
                "type": "circular",
                "length_cm": 80,
                "material": "Metal",
            },
            request_id=5,
        )
        self.assertEqual(needle["type"], "circular")

        project = self.tool(
            "add_project",
            {
                "name": "Flax Cardigan",
                "pattern": "Flax by Tin Can Knits",
                "status": "in progress",
                "yarn_ids": [yarn["id"]],
                "needle_ids": [needle["id"]],
                "required_yardage": 800,
            },
            request_id=6,
        )
        self.assertEqual(project["yardage_shortfall"], 170)

        listed = self.tool("list_yarn", {"weight": "worsted"}, request_id=7)
        self.assertEqual(listed["count"], 1)

        ideas = self.tool("what_can_i_make", {"yarn_id": yarn["id"]}, request_id=8)
        self.assertEqual(ideas["available_yardage"], 630)
        self.assertEqual(ideas["weight"], "worsted")
        self.assertIn("Hat", {item["name"] for item in ideas["projects"]})

        raw_ideas = self.tool(
            "what_can_i_make", {"yardage": 1000, "weight": "dk"}, request_id=9
        )
        self.assertIn("Sweater", {item["name"] for item in raw_ideas["projects"]})

        summary = self.tool("stash_summary", request_id=10)
        self.assertEqual(summary["yarn_count"], 1)
        self.assertEqual(summary["total_yardage"], 630)
        self.assertEqual(summary["project_count"], 1)
        self.assertEqual(summary["needle_count"], 1)
        self.assertEqual(summary["needle_quantity"], 1)

        projects = self.tool("list_projects", {"status": "in_progress"}, request_id=11)
        self.assertEqual(projects["count"], 1)

        finished = self.tool(
            "set_project_status",
            {"project_id": project["id"], "status": "finished"},
            request_id=12,
        )
        self.assertEqual(finished["status"], "finished")

        shutdown = self.rpc("shutdown", request_id=13)
        self.assertIsNone(shutdown["result"])
        self.process.wait(timeout=10)
        self.assertEqual(self.process.returncode, 0)
        stderr = self.process.stderr.read()
        self.assertEqual(stderr, "")

        data = json.loads(self.data_path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(len(data["yarn"]), 1)
        self.assertEqual(len(data["projects"]), 1)
        self.assertEqual(len(data["needles"]), 1)
        self.assertEqual(data["yarn"][0]["dye_lot"], "22B")
        if jsonschema is not None:
            schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
            jsonschema.validate(data, schema)

    def test_parse_error_and_recovery(self):
        self.process.stdin.write("this is not json\n")
        self.process.stdin.flush()
        response = self.read_response()
        self.assertEqual(response["error"]["code"], -32700)
        pong = self.rpc("ping", request_id=2)
        self.assertEqual(pong["result"], {})
        self.rpc("shutdown", request_id=3)
        self.process.wait(timeout=10)
        self.assertEqual(self.process.returncode, 0)

    def test_persistence_across_restarts(self):
        self.rpc("initialize", {"protocolVersion": "2024-11-05"}, 1)
        self.tool(
            "add_yarn",
            {
                "name": "Socks",
                "weight": "fingering",
                "color": "Sea Glass",
                "dye_lot": "7",
                "yardage_per_skein": 400,
                "skeins": 2,
            },
            request_id=2,
        )
        self.rpc("shutdown", request_id=3)
        self.process.wait(timeout=10)
        self.assertEqual(self.process.returncode, 0)

        env = os.environ.copy()
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
        second = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "yarn_stash_mcp.server",
                "--data",
                str(self.data_path),
            ],
            cwd=str(ROOT),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )
        try:
            second.stdin.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": "list_yarn", "arguments": {}},
                    }
                )
                + "\n"
            )
            second.stdin.flush()
            ready, _, _ = select.select([second.stdout], [], [], 10)
            self.assertTrue(ready)
            response = json.loads(second.stdout.readline())
            payload = json.loads(response["result"]["content"][0]["text"])
            self.assertEqual(payload["count"], 1)
            self.assertEqual(payload["yarn"][0]["total_yardage"], 800)
            second.stdin.write(
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "shutdown"}) + "\n"
            )
            second.stdin.flush()
            second.stdout.readline()
            second.wait(timeout=10)
            self.assertEqual(second.returncode, 0)
        finally:
            if second.poll() is None:
                second.kill()
            second.communicate(timeout=10)

    def test_eof_exits_cleanly(self):
        self.rpc("initialize", {"protocolVersion": "2024-11-05"}, 1)
        self.process.stdin.close()
        self.process.wait(timeout=10)
        self.assertEqual(self.process.returncode, 0)
        self.assertEqual(self.process.stderr.read(), "")

    def test_invalid_store_fails_startup(self):
        bad_path = Path(self.temp_dir.name) / "bad.json"
        bad_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "yarn": [{"id": "yarn_1234567890"}],
                    "projects": [],
                    "needles": [],
                }
            ),
            encoding="utf-8",
        )
        env = os.environ.copy()
        existing = env.get("PYTHONPATH")
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "yarn_stash_mcp.server",
                "--data",
                str(bad_path),
            ],
            check=False,
            cwd=str(ROOT),
            input="",
            text=True,
            capture_output=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("yarn[0]", result.stderr)
        self.assertIn("missing field", result.stderr)


if __name__ == "__main__":
    unittest.main()
