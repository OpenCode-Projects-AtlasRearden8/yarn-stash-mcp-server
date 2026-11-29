import json
import tempfile
import unittest
from pathlib import Path

from yarn_stash_mcp.server import TOOLS
from yarn_stash_mcp.store import StashStore

try:
    import jsonschema
except ImportError:
    jsonschema = None


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "stash.schema.json"


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "stash.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def build_store(self):
        store = StashStore(self.path)
        yarn = store.add_yarn(
            name="Rios",
            brand="Malabrigo",
            weight="worsted",
            color="Cielo y Tierra",
            dye_lot="22B",
            yardage_per_skein=210,
            skeins=3,
            grams_per_skein=100,
            fiber="100% merino",
            location="Bin 4",
            notes="",
        )
        needle = store.add_needle(
            size_mm=4.0,
            type="circular",
            size_us="6",
            length_cm=80,
            material="Metal",
            quantity=2,
        )
        store.add_project(
            name="Flax Cardigan",
            pattern="Flax by Tin Can Knits",
            status="in_progress",
            yarn_ids=[yarn["id"]],
            needle_ids=[needle["id"]],
            required_yardage=800,
        )
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_schema_structure(self):
        self.assertEqual(
            self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema"
        )
        self.assertEqual(self.schema["type"], "object")
        self.assertEqual(
            set(self.schema["required"]),
            {"schema_version", "yarn", "projects", "needles"},
        )
        self.assertEqual(set(self.schema["$defs"]), {"yarn", "project", "needle"})
        self.assertEqual(
            self.schema["$defs"]["yarn"]["properties"]["weight"]["enum"],
            [
                "lace",
                "fingering",
                "sport",
                "dk",
                "worsted",
                "aran",
                "bulky",
                "super-bulky",
            ],
        )

    def test_generated_file_matches_schema(self):
        data = self.build_store()
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(len(data["yarn"]), 1)
        self.assertEqual(len(data["projects"]), 1)
        self.assertEqual(len(data["needles"]), 1)
        if jsonschema is not None:
            jsonschema.validate(data, self.schema)
        else:
            self.assertEqual(
                set(data), {"schema_version", "yarn", "projects", "needles"}
            )
            yarn = data["yarn"][0]
            self.assertEqual(
                set(yarn),
                set(self.schema["$defs"]["yarn"]["required"]),
            )
            self.assertEqual(
                set(data["projects"][0]),
                set(self.schema["$defs"]["project"]["required"]),
            )
            self.assertEqual(
                set(data["needles"][0]),
                set(self.schema["$defs"]["needle"]["required"]),
            )

    def test_tool_schemas_are_consistent(self):
        for tool in TOOLS:
            schema = tool["inputSchema"]
            self.assertEqual(schema["type"], "object")
            self.assertIn("properties", schema)
            for required in schema.get("required", []):
                self.assertIn(required, schema["properties"])
            for prop in schema["properties"].values():
                self.assertIn("type", prop)

    def test_zero_skeins_matches_schema(self):
        data = self.build_store()
        store = StashStore(self.path)
        store.adjust_yarn(yarn_id=data["yarn"][0]["id"], set_skeins=0)
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["yarn"][0]["skeins"], 0)
        self.assertEqual(
            self.schema["$defs"]["yarn"]["properties"]["skeins"]["minimum"], 0
        )
        if jsonschema is not None:
            jsonschema.validate(data, self.schema)


if __name__ == "__main__":
    unittest.main()
