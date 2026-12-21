"""Synthetic coordinate layers remain explicit and internally consistent."""
import sys
import unittest
from pathlib import Path
from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "platform" / "api"))
from modules.map_points import TOPIC_MODULES, load_points  # noqa: E402
from modules.stadtkarte import MODULE as MAP_MODULE  # noqa: E402
from modules.lichtsignalanlagen import MODULE as SIGNAL_MODULE  # noqa: E402
from modules.markierung import MODULE as MARKING_MODULE  # noqa: E402
from app import map_objects  # noqa: E402


class MapLayersTest(unittest.TestCase):
    def test_topic_points_match_their_submodules(self):
        source_at, points = load_points()
        self.assertIsNotNone(source_at.utcoffset())
        for topic, module in (("lsa", SIGNAL_MODULE), ("markierung", MARKING_MODULE)):
            child = next(item for item in module.submodules if item.id == TOPIC_MODULES[topic])
            self.assertEqual(child.value_type, "table")
            self.assertIn("map", child.allowed_views)
            self.assertEqual(len(child.value["rows"]), sum(point["topic"] == topic for point in points))
            self.assertTrue(all(8.35 <= row[2] <= 8.55 for row in child.value["rows"]))

    def test_city_map_layers_are_coordinate_lists(self):
        self.assertEqual(len(MAP_MODULE.submodules), 5)
        for child in MAP_MODULE.submodules:
            self.assertEqual(child.value_type, "table")
            self.assertIn("map", child.allowed_views)
            self.assertTrue(child.value["rows"])
            self.assertTrue(all(49.4 <= row[1] <= 49.55 for row in child.value["rows"]))

    def test_map_rejects_empty_layer_filter_and_excessive_bounds(self):
        admin = {"id": "admin", "role": "admin", "scope": "demo"}
        with self.assertRaises(HTTPException) as empty:
            map_objects(admin, 8.35, 49.40, 8.55, 49.55, module_ids=[])
        self.assertEqual(empty.exception.status_code, 422)
        with self.assertRaises(HTTPException) as bounds:
            map_objects(admin, 7.0, 49.40, 10.0, 49.55, module_ids=["legacy.map.abfall"])
        self.assertEqual(bounds.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
