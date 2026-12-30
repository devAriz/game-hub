"""Unit tests for theme.py and settings.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import json
import stat
import tempfile
import unittest
import pygame
import common
import settings
import theme

EXPECTED_COLOUR_KEYS = {
    "BG",
    "SURFACE",
    "SURFACE_LIGHT",
    "BORDER",
    "TEXT",
    "MUTED",
    "P1_COLOUR",
    "P2_COLOUR",
    "PLAYER_COLOURS",
    "ACCENT",
    "ACCENT_HOVER",
    "SUCCESS",
    "WARNING",
    "DANGER",
    "WHITE",
    "BLACK",
    "BOARD_LIGHT",
    "BOARD_DARK",
    "HIGHLIGHT",
    "LEGAL_MOVE",
    "OVERLAY",
}

EXPECTED_GAMES = (
    "tictactoe",
    "draughts",
    "chess_game",
    "rps",
    "connect_four",
    "snakes_ladders",
)


class TestThemes(unittest.TestCase):
    def tearDown(self):
        common.set_theme("midnight")

    def test_both_themes_contain_every_colour_constant(self):
        self.assertEqual(set(theme.PALETTES.keys()), {"midnight", "contrast"})
        self.assertEqual(set(theme.THEME_NAMES.keys()), {"midnight", "contrast"})
        for name, palette in theme.PALETTES.items():
            with self.subTest(theme=name):
                self.assertEqual(set(palette.keys()), EXPECTED_COLOUR_KEYS)
                self.assertEqual(
                    palette["PLAYER_COLOURS"],
                    (palette["P1_COLOUR"], palette["P2_COLOUR"]),
                )

    def test_set_theme_updates_all_common_constants(self):
        common.set_theme("contrast")
        self.assertEqual(common.CURRENT_THEME, "contrast")
        for key, value in theme.PALETTES["contrast"].items():
            self.assertEqual(getattr(common, key), value, f"common.{key} did not update to contrast")

        self.assertNotEqual(common.BG, theme.PALETTES["midnight"]["BG"])
        self.assertNotEqual(common.BORDER, theme.PALETTES["midnight"]["BORDER"])

        common.set_theme("midnight")
        self.assertEqual(common.CURRENT_THEME, "midnight")
        for key, value in theme.PALETTES["midnight"].items():
            self.assertEqual(getattr(common, key), value, f"common.{key} did not restore to midnight")

    def test_text_contrast_meets_wcag_aa_in_both_themes(self):
        for name, palette in theme.PALETTES.items():
            for fg_key in ("TEXT", "MUTED"):
                for bg_key in ("BG", "SURFACE", "SURFACE_LIGHT"):
                    with self.subTest(theme=name, fg=fg_key, bg=bg_key):
                        ratio = theme.contrast_ratio(palette[fg_key], palette[bg_key])
                        self.assertGreaterEqual(
                            ratio,
                            4.5,
                            f"{name}: {fg_key} on {bg_key} has contrast {ratio:.2f} < 4.5",
                        )

    def test_game_info_covers_all_games_and_fallback(self):
        for mod in EXPECTED_GAMES:
            with self.subTest(module=mod):
                info = theme.game_info(mod)
                self.assertEqual(set(info.keys()), {"accent", "category", "tagline", "how_to"})
                self.assertEqual(len(info["accent"]), 3)
                self.assertTrue(info["category"])
                self.assertTrue(info["tagline"])
                self.assertGreaterEqual(len(info["how_to"]), 3)
                self.assertLessEqual(len(info["how_to"]), 5)
                for step in info["how_to"]:
                    self.assertIsInstance(step, str)
                    self.assertTrue(step.strip())

        fallback = theme.game_info("unknown_test_module")
        self.assertEqual(set(fallback.keys()), {"accent", "category", "tagline", "how_to"})
        self.assertGreaterEqual(len(fallback["how_to"]), 3)

    def test_font_file_preferences_defined(self):
        for attr in (
            "DISPLAY_BOLD_FONT_FILES",
            "DISPLAY_FONT_FILES",
            "UI_BOLD_FONT_FILES",
            "UI_FONT_FILES",
        ):
            files = getattr(theme, attr)
            self.assertTrue(files)
            for name in files:
                self.assertTrue(name.endswith(".ttf"))


class TestSettings(unittest.TestCase):
    def setUp(self):
        self._old_path = settings.PATH
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.settings_file = os.path.join(self._tmp_dir.name, "settings.json")
        settings.PATH = self.settings_file
        settings.load()

    def tearDown(self):
        # Ensure any read-only test file is writable before TemporaryDirectory deletes it.
        if os.path.exists(self.settings_file):
            try:
                os.chmod(self.settings_file, stat.S_IWRITE | stat.S_IREAD)
            except OSError:
                pass
        settings.PATH = self._old_path
        settings._loaded_path = None
        self._tmp_dir.cleanup()

    def test_round_trip_and_recent_limit(self):
        # Missing file starts with defaults.
        self.assertEqual(settings.get("theme"), "midnight")
        self.assertFalse(settings.get("reduced_motion"))
        self.assertFalse(settings.get("muted"))
        self.assertEqual(settings.get("recent"), [])

        settings.set("theme", "contrast")
        settings.set("reduced_motion", True)
        settings.set("muted", True)
        settings.add_recent("tictactoe")
        settings.add_recent("chess_game")
        settings.add_recent("rps")
        settings.add_recent("draughts")
        # Re-playing an older game moves it to the front without duplicates.
        settings.add_recent("chess_game")

        # Reload from disk and verify every setting round-tripped cleanly.
        settings.load()
        self.assertEqual(settings.get("theme"), "contrast")
        self.assertTrue(settings.get("reduced_motion"))
        self.assertTrue(settings.get("muted"))
        self.assertEqual(settings.get("recent"), ["chess_game", "draughts", "rps"])

        with open(self.settings_file, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        self.assertEqual(raw["theme"], "contrast")
        self.assertEqual(raw["recent"], ["chess_game", "draughts", "rps"])

    def test_broken_json_file_never_raises(self):
        with open(self.settings_file, "w", encoding="utf-8") as handle:
            handle.write("{not valid json!!!")

        loaded = settings.load()
        self.assertEqual(loaded["theme"], "midnight")
        self.assertFalse(loaded["reduced_motion"])
        self.assertFalse(loaded["muted"])
        self.assertEqual(loaded["recent"], [])

        # Non-dict JSON and invalid field types also fall back cleanly.
        with open(self.settings_file, "w", encoding="utf-8") as handle:
            json.dump(["not", "a", "dict"], handle)
        self.assertEqual(settings.load()["theme"], "midnight")

        with open(self.settings_file, "w", encoding="utf-8") as handle:
            json.dump(
                {"theme": "nonexistent", "muted": "yes", "recent": [123, "rps", "rps", "chess_game"]},
                handle,
            )
        loaded = settings.load()
        self.assertEqual(loaded["theme"], "midnight")
        self.assertFalse(loaded["muted"])
        self.assertEqual(loaded["recent"], ["rps", "chess_game"])

    def test_read_only_and_unwritable_path_never_raises(self):
        settings.set("theme", "contrast")
        os.chmod(self.settings_file, stat.S_IREAD)

        # Writing to a read-only file must not raise an exception.
        settings.set("muted", True)
        settings.add_recent("connect_four")
        self.assertFalse(settings.save())
        self.assertTrue(settings.get("muted"))

        # Pointing PATH at a directory (always unwritable as a file) must not raise either.
        settings.PATH = self._tmp_dir.name
        self.assertEqual(settings.load()["theme"], "midnight")
        settings.set("reduced_motion", True)
        self.assertFalse(settings.save())
        self.assertTrue(settings.get("reduced_motion"))


if __name__ == "__main__":
    unittest.main()
