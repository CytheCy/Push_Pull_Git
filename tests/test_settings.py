from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from git_repo_sync.settings import AppSettings


class SettingsTests(unittest.TestCase):
    def test_appearance_is_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            AppSettings(appearance="dark").save(path)

            self.assertEqual(AppSettings.load(path).appearance, "dark")

    def test_missing_or_invalid_appearance_uses_light(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"appearance": "unknown"}), encoding="utf-8")

            self.assertEqual(AppSettings.load(path).appearance, "light")

    def test_window_geometry_is_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            AppSettings(window_geometry="980x740+120+80").save(path)

            self.assertEqual(AppSettings.load(path).window_geometry, "980x740+120+80")

    def test_invalid_window_geometry_uses_default(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"window_geometry": "invalid"}), encoding="utf-8")

            self.assertEqual(AppSettings.load(path).window_geometry, "860x620")


if __name__ == "__main__":
    unittest.main()
