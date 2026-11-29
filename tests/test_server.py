import io
import json
import tempfile
import unittest
from pathlib import Path

from yarn_stash_mcp.server import TOOLS, YarnStashServer
from yarn_stash_mcp.store import StashStore


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "stash.json"
        self.server = YarnStashServer(StashStore(self.path))
        self.server.running = True

    def tearDown(self):
        self.temp_dir.cleanup()

    def request(self, method, params=None, request_id=1):
        message = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = params
        return self.server.handle_message(message)

    def call(self, name, arguments=None, request_id=1):
        return self.request(
            "tools/call",
            {"name": name, "arguments": arguments if arguments is not None else {}},
            request_id,
        )

    def data(self, response):
        self.assertFalse(
            response["result"]["isError"], response["result"]["content"][0]["text"]
        )
        return json.loads(response["result"]["content"][0]["text"])

    def test_initialize(self):
        response = self.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test"},
            },
        )
        result = response["result"]
        self.assertEqual(result["protocolVersion"], "2024-11-05")
        self.assertEqual(result["serverInfo"]["name"], "yarn-stash-mcp")
        self.assertIn("tools", result["capabilities"])
        self.assertTrue(result["instructions"])

    def test_initialize_unsupported_version(self):
        response = self.request("initialize", {"protocolVersion": "1999-01-01"})
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")

    def test_tools_list(self):
        response = self.request("tools/list")
        tools = response["result"]["tools"]
        self.assertEqual(len(tools), 11)
        names = {tool["name"] for tool in tools}
        self.assertEqual(
            names,
            {
                "add_yarn",
                "list_yarn",
                "get_yarn",
                "adjust_yarn",
                "add_project",
                "set_project_status",
                "list_projects",
                "add_needle",
                "list_needles",
                "what_can_i_make",
                "stash_summary",
            },
        )
        for tool in tools:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        self.assertEqual(len(TOOLS), 11)

    def test_ping(self):
        response = self.request("ping")
        self.assertEqual(response["result"], {})

    def test_notification_has_no_response(self):
        self.assertIsNone(
            self.server.handle_message(
                {"jsonrpc": "2.0", "method": "notifications/initialized"}
            )
        )
        self.assertTrue(self.server.running)
        self.assertIsNone(self.server.handle_message({"jsonrpc": "2.0"}))
        self.assertTrue(self.server.running)

    def test_exit_notification_stops_server(self):
        self.assertIsNone(
            self.server.handle_message({"jsonrpc": "2.0", "method": "exit"})
        )
        self.assertFalse(self.server.running)

    def test_shutdown(self):
        response = self.request("shutdown")
        self.assertIsNone(response["result"])
        self.assertFalse(self.server.running)

    def test_unknown_method(self):
        response = self.request("resources/list")
        self.assertEqual(response["error"]["code"], -32601)

    def test_add_list_and_get_yarn(self):
        added = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "brand": "Malabrigo",
                    "weight": "Worsted Weight",
                    "color": "Cielo y Tierra",
                    "dye_lot": "22B",
                    "yardage_per_skein": 210,
                    "skeins": 3,
                    "location": "Bin 4",
                },
            )
        )
        self.assertEqual(added["weight"], "worsted")
        self.assertEqual(added["total_yardage"], 630)
        listed = self.data(self.call("list_yarn", {"weight": "worsted"}))
        self.assertEqual(listed["count"], 1)
        fetched = self.data(self.call("get_yarn", {"yarn_id": added["id"]}))
        self.assertEqual(fetched["id"], added["id"])
        self.assertEqual(fetched["dye_lot"], "22B")

    def test_adjust_yarn_tool(self):
        added = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 2,
                },
            )
        )
        adjusted = self.data(
            self.call(
                "adjust_yarn",
                {"yarn_id": added["id"], "delta_skeins": -1, "note": "Used one"},
            )
        )
        self.assertEqual(adjusted["skeins"], 1)
        self.assertIn("Used one", adjusted["notes"])

    def test_unknown_tool(self):
        response = self.call("does_not_exist")
        self.assertTrue(response["result"]["isError"])
        self.assertIn("Unknown tool", response["result"]["content"][0]["text"])

    def test_missing_tool_name_is_jsonrpc_error(self):
        response = self.request("tools/call", {"arguments": {}})
        self.assertEqual(response["error"]["code"], -32602)

    def test_invalid_arguments_are_tool_errors(self):
        missing = self.call(
            "add_yarn", {"weight": "worsted", "color": "Blue", "yardage_per_skein": 200}
        )
        self.assertTrue(missing["result"]["isError"])
        self.assertIn("name is required", missing["result"]["content"][0]["text"])
        unknown = self.call("stash_summary", {"extra": True})
        self.assertTrue(unknown["result"]["isError"])
        self.assertIn("Unknown argument", unknown["result"]["content"][0]["text"])

    def test_what_can_i_make_from_yarn(self):
        added = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 3,
                },
            )
        )
        result = self.data(self.call("what_can_i_make", {"yarn_id": added["id"]}))
        self.assertEqual(result["available_yardage"], 630)
        self.assertEqual(result["weight"], "worsted")
        self.assertEqual(result["basis"]["type"], "stored_yarn")
        names = {item["name"] for item in result["projects"]}
        self.assertIn("Hat", names)
        self.assertIn("Shawl", names)
        self.assertNotIn("Sweater", names)

    def test_what_can_i_make_from_yardage(self):
        result = self.data(
            self.call("what_can_i_make", {"yardage": 1000, "weight": "DK"})
        )
        self.assertEqual(result["weight"], "dk")
        self.assertEqual(result["basis"], {"type": "yardage"})
        names = {item["name"] for item in result["projects"]}
        self.assertIn("Sweater", names)

    def test_what_can_i_make_without_weight(self):
        result = self.data(self.call("what_can_i_make", {"yardage": 1000}))
        self.assertEqual(result["weight"], "any")
        self.assertGreater(len(result["projects"]), 0)

    def test_what_can_i_make_validation(self):
        both = self.call(
            "what_can_i_make", {"yardage": 500, "yarn_id": "yarn_1234567890"}
        )
        self.assertTrue(both["result"]["isError"])
        neither = self.call("what_can_i_make", {})
        self.assertTrue(neither["result"]["isError"])
        bad_weight = self.call("what_can_i_make", {"yardage": 500, "weight": "mystery"})
        self.assertTrue(bad_weight["result"]["isError"])
        boolean_yardage = self.call("what_can_i_make", {"yardage": True})
        self.assertTrue(boolean_yardage["result"]["isError"])

    def test_project_and_needle_tools(self):
        yarn = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 3,
                },
            )
        )
        needle = self.data(
            self.call(
                "add_needle",
                {"size_mm": 4.0, "size_us": "6", "type": "circular", "length_cm": 80},
            )
        )
        project = self.data(
            self.call(
                "add_project",
                {
                    "name": "Flax",
                    "status": "in progress",
                    "yarn_ids": [yarn["id"]],
                    "needle_ids": [needle["id"]],
                    "required_yardage": 800,
                },
            )
        )
        self.assertEqual(project["status"], "in_progress")
        self.assertEqual(project["yardage_shortfall"], 170)
        projects = self.data(self.call("list_projects", {"status": "in_progress"}))
        self.assertEqual(projects["count"], 1)
        needles = self.data(self.call("list_needles", {"type": "circular"}))
        self.assertEqual(needles["count"], 1)

    def test_set_project_status(self):
        project = self.data(self.call("add_project", {"name": "Flax"}))
        updated = self.data(
            self.call(
                "set_project_status",
                {"project_id": project["id"], "status": "finished"},
            )
        )
        self.assertEqual(updated["status"], "finished")
        self.assertEqual(
            self.data(self.call("list_projects", {"status": "finished"}))["count"], 1
        )
        missing = self.call(
            "set_project_status",
            {"project_id": "project_0000000000", "status": "finished"},
        )
        self.assertTrue(missing["result"]["isError"])

    def test_blank_optional_filters(self):
        self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 1,
                },
            )
        )
        listed = self.data(
            self.call("list_yarn", {"weight": "", "color": "", "min_yardage": ""})
        )
        self.assertEqual(listed["count"], 1)
        projects = self.data(self.call("list_projects", {"status": ""}))
        self.assertEqual(projects["count"], 0)

    def test_summary_tool(self):
        self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 2,
                },
            )
        )
        summary = self.data(self.call("stash_summary"))
        self.assertEqual(summary["yarn_count"], 1)
        self.assertEqual(summary["total_yardage"], 420)
        self.assertEqual(summary["by_weight"]["worsted"]["skeins"], 2)

    def test_list_yarn_boolean_string(self):
        self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 1,
                },
            )
        )
        listed = self.data(self.call("list_yarn", {"in_stock_only": "false"}))
        self.assertEqual(listed["count"], 1)
        bad = self.call("list_yarn", {"in_stock_only": "maybe"})
        self.assertTrue(bad["result"]["isError"])

    def test_serve_stream(self):
        payload = (
            "\n".join(
                [
                    json.dumps(
                        {
                            "jsonrpc": "2.0",
                            "id": 1,
                            "method": "initialize",
                            "params": {"protocolVersion": "2024-11-05"},
                        }
                    ),
                    json.dumps(
                        {"jsonrpc": "2.0", "method": "notifications/initialized"}
                    ),
                    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
                    json.dumps({"jsonrpc": "2.0", "method": "exit"}),
                ]
            )
            + "\n"
        )
        output = io.StringIO()
        self.server.serve(io.StringIO(payload), output)
        lines = [line for line in output.getvalue().splitlines() if line]
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["id"], 1)
        self.assertEqual(json.loads(lines[1])["id"], 2)

    def test_serve_parse_error(self):
        output = io.StringIO()
        self.server.serve(io.StringIO("not json\n"), output)
        response = json.loads(output.getvalue())
        self.assertEqual(response["error"]["code"], -32700)

    def test_serve_batch(self):
        payload = (
            json.dumps(
                [
                    {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                    {"jsonrpc": "2.0", "id": 2, "method": "ping"},
                ]
            )
            + "\n"
        )
        output = io.StringIO()
        self.server.serve(io.StringIO(payload), output)
        responses = json.loads(output.getvalue())
        self.assertEqual([item["id"] for item in responses], [1, 2])

    def test_serve_empty_batch(self):
        output = io.StringIO()
        self.server.serve(io.StringIO("[]\n"), output)
        response = json.loads(output.getvalue())
        self.assertEqual(response["error"]["code"], -32600)

    def test_serve_notification_only_batch(self):
        payload = (
            json.dumps(
                [
                    {"jsonrpc": "2.0", "method": "notifications/initialized"},
                    {"jsonrpc": "2.0", "method": "exit"},
                ]
            )
            + "\n"
        )
        output = io.StringIO()
        self.server.serve(io.StringIO(payload), output)
        self.assertEqual(output.getvalue(), "")
        self.assertFalse(self.server.running)

    def test_initialize_newer_protocol(self):
        response = self.request("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(response["result"]["protocolVersion"], "2025-06-18")

    def test_what_can_i_make_zero_yardage(self):
        added = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 1,
                },
            )
        )
        self.data(self.call("adjust_yarn", {"yarn_id": added["id"], "set_skeins": 0}))
        result = self.data(self.call("what_can_i_make", {"yarn_id": added["id"]}))
        self.assertEqual(result["available_yardage"], 0)
        self.assertEqual(result["projects"], [])
        self.assertIn("no yardage left", result["message"])

    def test_what_can_i_make_yarn_and_weight_rejected(self):
        added = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 1,
                },
            )
        )
        response = self.call(
            "what_can_i_make", {"yarn_id": added["id"], "weight": "worsted"}
        )
        self.assertTrue(response["result"]["isError"])
        self.assertIn(
            "Do not pass weight with yarn_id",
            response["result"]["content"][0]["text"],
        )

    def test_summary_needle_quantity(self):
        self.data(self.call("add_needle", {"size_mm": 4, "quantity": 2}))
        summary = self.data(self.call("stash_summary"))
        self.assertEqual(summary["needle_count"], 1)
        self.assertEqual(summary["needle_quantity"], 2)

    def test_add_project_deduplicates_ids(self):
        yarn = self.data(
            self.call(
                "add_yarn",
                {
                    "name": "Rios",
                    "weight": "worsted",
                    "color": "Blue",
                    "yardage_per_skein": 210,
                    "skeins": 1,
                },
            )
        )
        project = self.data(
            self.call(
                "add_project",
                {"name": "Flax", "yarn_ids": [yarn["id"], yarn["id"]]},
            )
        )
        self.assertEqual(len(project["yarn"]), 1)


if __name__ == "__main__":
    unittest.main()
