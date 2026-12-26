"""配置安全写入与恢复测试，所有文件均位于临时目录。"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.utils import config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "config.json"
        self.backup = self.path.with_name("config.json.bak")

    def test_update_preserves_other_fields_and_previous_version(self):
        config.save_json(self.path, {"accounts": ["a"]})
        config.update_json(self.path, {"mouse_idle_seconds": 9}, "settings")
        self.assertEqual(config.load_json(self.path)["accounts"], ["a"])
        self.assertEqual(config.load_json(self.backup), {"accounts": ["a"]})

    def test_failed_replace_keeps_original(self):
        config.save_json(self.path, {"value": 1})
        with patch.object(config.os, "replace", side_effect=PermissionError("locked")):
            with self.assertRaises(config.ConfigError):
                config.save_json(self.path, {"value": 2})
        self.assertEqual(config.load_json(self.path), {"value": 1})
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_recover_preserves_corrupt_file(self):
        config.save_json(self.path, {"value": 1})
        config.save_json(self.path, {"value": 2})
        self.path.write_text("{broken", encoding="utf-8")
        self.assertTrue(config.recover_json(self.path))
        self.assertEqual(config.load_json(self.path), {"value": 1})
        archives = list(self.path.parent.glob("config.json.corrupt-*"))
        self.assertEqual(len(archives), 1)
        self.assertEqual(archives[0].read_text(encoding="utf-8"), "{broken")

    def test_corrupt_without_backup_is_never_overwritten(self):
        self.path.write_text("{broken", encoding="utf-8")
        with self.assertRaises(config.ConfigError):
            config.recover_json(self.path)
        with self.assertRaises(config.ConfigError):
            config.save_json(self.path, {"value": 2})
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{broken")

    def test_invalid_new_data_does_not_touch_files(self):
        config.save_json(self.path, {"value": 1})
        with self.assertRaises(config.ConfigError):
            config.save_json(self.path, {"value": float("nan")})
        self.assertEqual(config.load_json(self.path), {"value": 1})
        self.assertFalse(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
