import unittest

from yarn_stash_mcp.catalog import catalog_for_weight, projects_for_yardage


class CatalogTests(unittest.TestCase):
    def test_worsted_projects_at_1200_yards(self):
        results = projects_for_yardage(1200, "worsted")
        names = {item["name"] for item in results}
        self.assertIn("Sweater", names)
        self.assertIn("Cardigan", names)
        self.assertIn("Baby blanket", names)
        self.assertNotIn("Throw blanket", names)
        cardigan = next(item for item in results if item["name"] == "Cardigan")
        sweater = next(item for item in results if item["name"] == "Sweater")
        self.assertEqual(cardigan["fit"], "tight")
        self.assertEqual(sweater["fit"], "tight")
        self.assertEqual(cardigan["headroom_yardage"], 0)

    def test_comfortable_fit_and_headroom(self):
        results = projects_for_yardage(2000, "worsted")
        cardigan = next(item for item in results if item["name"] == "Cardigan")
        sweater = next(item for item in results if item["name"] == "Sweater")
        self.assertEqual(cardigan["fit"], "comfortable")
        self.assertEqual(cardigan["headroom_yardage"], 0)
        self.assertEqual(sweater["fit"], "comfortable")
        self.assertEqual(sweater["headroom_yardage"], 200)

    def test_not_enough_yardage(self):
        self.assertEqual(projects_for_yardage(50, "worsted"), [])
        self.assertEqual(projects_for_yardage(149, "worsted"), [])
        self.assertEqual(
            projects_for_yardage(150, "worsted")[0]["name"], "Fingerless mitts"
        )

    def test_general_catalog_without_weight(self):
        results = projects_for_yardage(1000)
        names = {item["name"] for item in results}
        self.assertIn("Sweater", names)
        self.assertIn("Baby blanket", names)
        self.assertNotIn("Cardigan", names)

    def test_unknown_weight(self):
        with self.assertRaises(ValueError):
            catalog_for_weight("mystery")
        with self.assertRaises(ValueError):
            projects_for_yardage(1000, "mystery")

    def test_invalid_yardage(self):
        with self.assertRaises(ValueError):
            projects_for_yardage(0, "worsted")
        with self.assertRaises(ValueError):
            projects_for_yardage(-10, "worsted")
        with self.assertRaises(ValueError):
            projects_for_yardage(float("nan"), "worsted")
        with self.assertRaises(ValueError):
            projects_for_yardage(float("inf"), "worsted")

    def test_results_are_sorted_by_minimum_descending(self):
        results = projects_for_yardage(5000, "fingering")
        minimums = [item["min_yardage"] for item in results]
        self.assertEqual(minimums, sorted(minimums, reverse=True))

    def test_catalog_entries_are_copies(self):
        first = catalog_for_weight("worsted")
        first[0]["name"] = "Changed"
        second = catalog_for_weight("worsted")
        self.assertNotEqual(second[0]["name"], "Changed")


if __name__ == "__main__":
    unittest.main()
