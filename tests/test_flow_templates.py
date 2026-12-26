"""完整流程模板的导入导出测试。"""
import json
import tempfile
import unittest
from pathlib import Path

from app.core import flow_templates as templates


class FlowTemplateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.images = self.root / "images"
        self.images.mkdir()
        self.session = {
            "nodes": {
                "a": {"type_": "flow.StartNode"},
                "b": {"type_": "flow.StepNode", "custom": {
                    "step_json": json.dumps({"type": "click_image", "image": "button.png"})
                }},
                "c": {"type_": "flow.EndNode"},
            },
            "connections": [
                {"out": ["a", "out"], "in": ["b", "in"]},
                {"out": ["b", "out"], "in": ["c", "in"]},
            ],
        }

    def test_round_trip_preserves_existing_image_on_conflict(self):
        (self.images / "button.png").write_bytes(b"original")
        template = templates.make_template(self.session, self.images, True)
        file = self.root / "flow.json"
        templates.write_template(file, template)
        (self.images / "button.png").write_bytes(b"other")
        loaded = templates.read_template(file)
        session = templates.prepare_template(loaded, self.images)
        name = json.loads(session["nodes"]["b"]["custom"]["step_json"])["image"]
        self.assertNotEqual(name, "button.png")
        self.assertEqual((self.images / name).read_bytes(), b"original")
        self.assertEqual((self.images / "button.png").read_bytes(), b"other")
        self.assertTrue(loaded["use_flow_for_schedule"])

    def test_rejects_path_traversal(self):
        self.session["nodes"]["b"]["custom"]["step_json"] = json.dumps(
            {"type": "click_image", "image": "../outside.png"}
        )
        with self.assertRaises(ValueError):
            templates.validate_session(self.session)

    def test_rejects_unknown_node_and_broken_connection(self):
        self.session["nodes"]["a"]["type_"] = "other.Node"
        with self.assertRaises(ValueError):
            templates.validate_session(self.session)
        self.session["nodes"]["a"]["type_"] = "flow.StartNode"
        self.session["connections"][0]["in"] = ["missing", "in"]
        with self.assertRaises(ValueError):
            templates.validate_session(self.session)


if __name__ == "__main__":
    unittest.main()
