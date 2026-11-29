import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

from yarn_stash_mcp.store import (
    StashError,
    StashStore,
    normalize_needle_type,
    normalize_status,
    normalize_weight,
)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "stash.json"
        self.store = StashStore(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_rios(self, **overrides):
        values = {
            "name": "Rios",
            "brand": "Malabrigo",
            "weight": "worsted",
            "color": "Cielo y Tierra",
            "dye_lot": "22B",
            "yardage_per_skein": 210,
            "skeins": 3,
            "grams_per_skein": 100,
            "fiber": "100% merino",
            "location": "Bin 4",
        }
        values.update(overrides)
        return self.store.add_yarn(**values)

    def test_add_yarn_returns_record_and_total(self):
        record = self.add_rios()
        self.assertTrue(record["id"].startswith("yarn_"))
        self.assertEqual(record["name"], "Rios")
        self.assertEqual(record["weight"], "worsted")
        self.assertEqual(record["total_yardage"], 630)
        self.assertEqual(record["grams_per_skein"], 100)
        self.assertTrue(record["added_at"].endswith("Z"))
        self.assertTrue(self.path.exists())

    def test_add_yarn_defaults(self):
        record = self.store.add_yarn(
            name="Sock blank",
            weight="fingering",
            color="Natural",
            yardage_per_skein=400,
        )
        self.assertEqual(record["dye_lot"], "unknown")
        self.assertEqual(record["skeins"], 1)
        self.assertEqual(record["brand"], "")
        self.assertIsNone(record["grams_per_skein"])
        self.assertEqual(record["total_yardage"], 400)

    def test_weight_aliases(self):
        self.assertEqual(normalize_weight("Worsted Weight"), "worsted")
        self.assertEqual(normalize_weight("4ply"), "fingering")
        self.assertEqual(normalize_weight("Chunky"), "bulky")
        self.assertEqual(normalize_weight("super bulky"), "super-bulky")
        self.assertEqual(normalize_weight("DK weight"), "dk")
        with self.assertRaises(StashError):
            normalize_weight("mystery weight")

    def test_status_and_needle_aliases(self):
        self.assertEqual(normalize_status("in progress"), "in_progress")
        self.assertEqual(normalize_status("done"), "finished")
        self.assertEqual(normalize_needle_type("dpn"), "double-pointed")
        self.assertEqual(normalize_needle_type("hook"), "crochet-hook")
        with self.assertRaises(StashError):
            normalize_status("sleeping")
        with self.assertRaises(StashError):
            normalize_needle_type("spoon")

    def test_invalid_yarn_values(self):
        with self.assertRaises(StashError):
            self.add_rios(name="   ")
        with self.assertRaises(StashError):
            self.add_rios(weight="mystery")
        with self.assertRaises(StashError):
            self.add_rios(yardage_per_skein=0)
        with self.assertRaises(StashError):
            self.add_rios(skeins=0)
        with self.assertRaises(StashError):
            self.add_rios(grams_per_skein=-1)
        with self.assertRaises(StashError):
            self.add_rios(color="")

    def test_list_yarn_filters(self):
        self.add_rios()
        self.add_rios(
            name="Socks",
            brand="Hedgehog",
            weight="fingering",
            color="Sea Glass",
            dye_lot="7",
            yardage_per_skein=400,
            skeins=1,
        )
        self.add_rios(name="Rios", color="Coral", dye_lot="23A", skeins=1)
        self.assertEqual(len(self.store.list_yarn(weight="fingering")), 1)
        self.assertEqual(len(self.store.list_yarn(color="blue")), 0)
        self.assertEqual(len(self.store.list_yarn(color="sea")), 1)
        self.assertEqual(len(self.store.list_yarn(brand="mala")), 2)
        self.assertEqual(len(self.store.list_yarn(dye_lot="22b")), 1)
        self.assertEqual(len(self.store.list_yarn(min_yardage=500)), 1)
        self.assertEqual(len(self.store.list_yarn(in_stock_only=True)), 3)
        coral = self.store.list_yarn(color="Coral")[0]
        self.store.adjust_yarn(yarn_id=coral["id"], set_skeins=0)
        self.assertEqual(len(self.store.list_yarn(in_stock_only=True)), 2)
        self.assertEqual(len(self.store.list_yarn(min_yardage=0)), 3)

    def test_get_yarn_unknown(self):
        with self.assertRaises(StashError):
            self.store.get_yarn("yarn_missing")

    def test_adjust_yarn(self):
        record = self.add_rios()
        updated = self.store.adjust_yarn(
            yarn_id=record["id"], delta_skeins=-1, note="Finished a hat"
        )
        self.assertEqual(updated["skeins"], 2)
        self.assertEqual(updated["total_yardage"], 420)
        self.assertIn("Finished a hat", updated["notes"])
        self.assertIn("[", updated["notes"])
        set_zero = self.store.adjust_yarn(yarn_id=record["id"], set_skeins=0)
        self.assertEqual(set_zero["skeins"], 0)
        with self.assertRaises(StashError):
            self.store.adjust_yarn(yarn_id=record["id"], delta_skeins=-5)
        with self.assertRaises(StashError):
            self.store.adjust_yarn(yarn_id=record["id"], delta_skeins=1, set_skeins=2)
        with self.assertRaises(StashError):
            self.store.adjust_yarn(yarn_id=record["id"])

    def test_fractional_skeins(self):
        record = self.add_rios(skeins=1.5)
        self.assertEqual(record["total_yardage"], 315)
        updated = self.store.adjust_yarn(yarn_id=record["id"], delta_skeins=0.5)
        self.assertEqual(updated["skeins"], 2)
        self.assertEqual(updated["total_yardage"], 420)

    def test_persistence(self):
        record = self.add_rios()
        reloaded = StashStore(self.path)
        items = reloaded.list_yarn()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], record["id"])
        self.assertEqual(items[0]["total_yardage"], 630)

    def test_file_permissions(self):
        self.add_rios()
        mode = stat.S_IMODE(os.stat(self.path).st_mode)
        self.assertEqual(mode, 0o600)

    def test_corrupt_file(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(StashError):
            StashStore(self.path)

    def test_wrong_schema_version(self):
        self.path.write_text(
            json.dumps(
                {"schema_version": 2, "yarn": [], "projects": [], "needles": []}
            ),
            encoding="utf-8",
        )
        with self.assertRaises(StashError):
            StashStore(self.path)
        self.path.write_text(
            json.dumps(
                {"schema_version": True, "yarn": [], "projects": [], "needles": []}
            ),
            encoding="utf-8",
        )
        with self.assertRaises(StashError):
            StashStore(self.path)

    def test_malformed_records(self):
        self.path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "yarn": [{"name": "No id"}],
                    "projects": [],
                    "needles": [],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(StashError):
            StashStore(self.path)
        self.path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "yarn": [{"id": "yarn_1234567890"}, {"id": "yarn_1234567890"}],
                    "projects": [],
                    "needles": [],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(StashError):
            StashStore(self.path)
        self.path.write_text(
            json.dumps(
                {"schema_version": 1, "yarn": ["nope"], "projects": [], "needles": []}
            ),
            encoding="utf-8",
        )
        with self.assertRaises(StashError):
            StashStore(self.path)

    def test_empty_file(self):
        self.path.write_text("", encoding="utf-8")
        with self.assertRaises(StashError):
            StashStore(self.path)

    def test_needles(self):
        needle = self.store.add_needle(
            size_mm=4.0,
            size_us="6",
            type="circular",
            length_cm=80,
            material="Metal",
            quantity=2,
        )
        self.assertTrue(needle["id"].startswith("needle_"))
        self.assertEqual(needle["type"], "circular")
        self.assertEqual(needle["quantity"], 2)
        hook = self.store.add_needle(size_mm=5.0, type="hook", size_us="H-8")
        self.assertEqual(hook["type"], "crochet-hook")
        self.assertEqual(len(self.store.list_needles()), 2)
        self.assertEqual(len(self.store.list_needles(type="dpn")), 0)
        self.assertEqual(len(self.store.list_needles(material="met")), 1)
        self.assertEqual(len(self.store.list_needles(size_mm=5)), 1)
        with self.assertRaises(StashError):
            self.store.add_needle(size_mm=0)
        with self.assertRaises(StashError):
            self.store.add_needle(size_mm=4, quantity=0)
        with self.assertRaises(StashError):
            self.store.add_needle(size_mm=4, type="spoon")

    def test_projects_links_and_shortfall(self):
        yarn = self.add_rios()
        needle = self.store.add_needle(size_mm=4.0, type="circular", size_us="6")
        project = self.store.add_project(
            name="Flax Cardigan",
            pattern="Flax by Tin Can Knits",
            status="in progress",
            yarn_ids=[yarn["id"]],
            needle_ids=[needle["id"]],
            required_yardage=800,
        )
        self.assertTrue(project["id"].startswith("project_"))
        self.assertEqual(project["status"], "in_progress")
        self.assertEqual(project["linked_yardage"], 630)
        self.assertEqual(project["yardage_shortfall"], 170)
        self.assertEqual(project["yarn"][0]["name"], "Rios")
        self.assertEqual(project["needles"][0]["size_us"], "6")
        with self.assertRaises(StashError):
            self.store.add_project(name="Bad", yarn_ids=["yarn_missing"])
        with self.assertRaises(StashError):
            self.store.add_project(name="Bad", needle_ids=["needle_missing"])
        with self.assertRaises(StashError):
            self.store.add_project(name="Bad", status="sleeping")
        self.assertEqual(len(self.store.list_projects(status="in_progress")), 1)
        self.assertEqual(len(self.store.list_projects(status="finished")), 0)

    def test_project_without_required_yardage(self):
        project = self.store.add_project(name="Scrap blanket")
        self.assertIsNone(project["required_yardage"])
        self.assertIsNone(project["yardage_shortfall"])
        self.assertEqual(project["linked_yardage"], 0)

    def test_summary(self):
        yarn = self.add_rios()
        self.store.add_yarn(
            name="Scrap", weight="dk", color="Grey", yardage_per_skein=100, skeins=1
        )
        self.store.add_yarn(
            name="Empty", weight="bulky", color="Black", yardage_per_skein=50, skeins=1
        )
        empty = self.store.list_yarn(color="Black")[0]
        self.store.adjust_yarn(yarn_id=empty["id"], set_skeins=0)
        needle = self.store.add_needle(size_mm=4.0)
        self.store.add_project(
            name="Flax", yarn_ids=[yarn["id"]], needle_ids=[needle["id"]]
        )
        summary = self.store.summary()
        self.assertEqual(summary["yarn_count"], 3)
        self.assertEqual(summary["total_skeins"], 4)
        self.assertEqual(summary["total_yardage"], 730)
        self.assertEqual(summary["by_weight"]["worsted"]["skeins"], 3)
        self.assertEqual(summary["by_weight"]["worsted"]["yardage"], 630)
        self.assertEqual(len(summary["running_low"]), 1)
        self.assertEqual(len(summary["out_of_stock"]), 1)
        self.assertEqual(summary["project_count"], 1)
        self.assertEqual(summary["projects_by_status"], {"planned": 1})
        self.assertEqual(summary["needle_count"], 1)
        self.assertEqual(summary["needle_quantity"], 1)

    def test_blank_optional_numbers_become_none(self):
        yarn = self.store.add_yarn(
            name="Rios",
            weight="worsted",
            color="Blue",
            yardage_per_skein=210,
            grams_per_skein="",
        )
        self.assertIsNone(yarn["grams_per_skein"])
        project = self.store.add_project(name="Flax", required_yardage="")
        self.assertIsNone(project["required_yardage"])
        needle = self.store.add_needle(size_mm=4, length_cm="")
        self.assertIsNone(needle["length_cm"])

    def test_zero_skeins_persists(self):
        record = self.add_rios()
        self.store.adjust_yarn(yarn_id=record["id"], set_skeins=0)
        reloaded = StashStore(self.path)
        self.assertEqual(reloaded.get_yarn(record["id"])["skeins"], 0)
        self.assertEqual(reloaded.get_yarn(record["id"])["total_yardage"], 0)

    def test_needle_quantity_summary(self):
        self.store.add_needle(size_mm=4, quantity=2)
        self.store.add_needle(size_mm=5, quantity=3)
        summary = self.store.summary()
        self.assertEqual(summary["needle_count"], 2)
        self.assertEqual(summary["needle_quantity"], 5)

    def load_modified(self, mutate):
        self.add_rios()
        data = json.loads(self.path.read_text(encoding="utf-8"))
        mutate(data)
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(StashError) as context:
            StashStore(self.path)
        return str(context.exception)

    def test_load_rejects_missing_required_field(self):
        def mutate(data):
            del data["yarn"][0]["weight"]

        message = self.load_modified(mutate)
        self.assertIn("yarn[0]", message)
        self.assertIn("weight", message)

    def test_load_rejects_bad_numeric_field(self):
        def mutate(data):
            data["yarn"][0]["skeins"] = "three"

        message = self.load_modified(mutate)
        self.assertIn("yarn[0].skeins", message)
        self.assertIn("must be a number", message)

    def test_load_rejects_unknown_enum(self):
        def mutate(data):
            data["yarn"][0]["weight"] = "mystery"

        message = self.load_modified(mutate)
        self.assertIn("yarn[0].weight", message)
        self.assertIn("must be one of", message)

    def test_load_rejects_extra_field(self):
        def mutate(data):
            data["yarn"][0]["extra"] = "nope"

        message = self.load_modified(mutate)
        self.assertIn("unexpected field", message)

    def test_load_rejects_bad_id(self):
        def mutate(data):
            data["yarn"][0]["id"] = "yarn_123"

        message = self.load_modified(mutate)
        self.assertIn("yarn[0].id", message)
        self.assertIn("lowercase hex", message)

    def test_load_rejects_bad_timestamp(self):
        def mutate(data):
            data["yarn"][0]["added_at"] = "yesterday"

        message = self.load_modified(mutate)
        self.assertIn("yarn[0].added_at", message)
        self.assertIn("ISO 8601", message)

    def test_load_rejects_bad_project_id_list(self):
        yarn = self.add_rios()
        self.store.add_project(name="Flax", yarn_ids=[yarn["id"]])
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data["projects"][0]["yarn_ids"] = "not-a-list"
        self.path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(StashError) as context:
            StashStore(self.path)
        self.assertIn("projects[0].yarn_ids", str(context.exception))
        self.assertIn("must be a list", str(context.exception))


if __name__ == "__main__":
    unittest.main()
