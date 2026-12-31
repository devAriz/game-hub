"""Unit tests for main.py (App lifecycle, navigation, settings, transitions, window flags)."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import sys
import tempfile
import types
import unittest
from unittest import mock
import pygame
import common
import lobby
import main
import motion
import settings
import sounds


def _left_click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _key_down(key, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": mod})


def _make_fake_module(title, has_difficulty):
    """Build a lightweight fake game module matching PLAN.md section 4."""
    mod = types.ModuleType("fake_game_mod")

    class Game(common.BaseGame):
        TITLE = title
        HAS_DIFFICULTY = has_difficulty

        def __init__(self, mode, difficulty=common.EASY):
            self.closed = False
            self.dts = []
            super().__init__(mode, difficulty)

        def new_round(self):
            pass

        def handle_board_event(self, event):
            pass

        def update_game(self, dt):
            self.dts.append(dt)

        def draw_board(self, surface):
            pygame.draw.rect(surface, common.BOARD_DARK, common.BOARD_AREA)

        def close(self):
            self.closed = True
            super().close()

    mod.Game = Game
    return mod


class TestMainApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_settings_path = settings.PATH
        settings.PATH = os.path.join(self._tmpdir.name, "settings.json")
        settings.load()
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False
        lobby.clear_ui_cache()
        self._saved_modules = {}
        self.app = main.App(screen=pygame.Surface((common.WIDTH, common.HEIGHT)))

    def tearDown(self):
        self.app.close()
        for name, old in self._saved_modules.items():
            if old is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = old
        settings.PATH = self._orig_settings_path
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False
        lobby.clear_ui_cache()
        self._tmpdir.cleanup()

    def _register_fake(self, mod_name, title, has_difficulty):
        if mod_name not in self._saved_modules:
            self._saved_modules[mod_name] = sys.modules.get(mod_name)
        sys.modules[mod_name] = _make_fake_module(title, has_difficulty)

    def _button_for(self, mod_name):
        for _title, name, btn in self.app.game_buttons:
            if name == mod_name:
                return btn
        self.fail(f"No menu button for {mod_name}")

    def test_games_table_order(self):
        names = [mod_name for _title, mod_name in main.GAMES]
        self.assertEqual(
            names,
            ["tictactoe", "draughts", "chess_game", "rps", "connect_four", "snakes_ladders"],
        )

    def test_contract_attributes_present(self):
        for attr in (
            "state",
            "setup_step",
            "game_buttons",
            "btn_2p",
            "btn_ai",
            "btn_easy",
            "btn_hard",
            "btn_back",
            "mute_button",
            "status_message",
            "selected_module",
        ):
            self.assertTrue(hasattr(self.app, attr), f"Missing attribute: {attr}")

    def test_navigation_with_difficulty_and_back_buttons(self):
        self._register_fake("tictactoe", "Tic Tac Toe", True)

        # Open setup for Tic Tac Toe.
        self.app.handle_event(_left_click(self._button_for("tictactoe").rect.center))
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "mode")
        self.app.draw()

        # Choose vs AI -> shows difficulty step.
        self.app.handle_event(_left_click(self.app.btn_ai.rect.center))
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "difficulty")
        self.app.draw()

        # Back from difficulty returns to mode selection.
        self.app.handle_event(_left_click(self.app.btn_back.rect.center))
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "mode")

        # Back from mode returns to main menu.
        self.app.handle_event(_left_click(self.app.btn_back.rect.center))
        self.assertEqual(self.app.state, "menu")

        # Re-enter and pick vs AI -> Hard.
        self.app.handle_event(_left_click(self._button_for("tictactoe").rect.center))
        self.app.handle_event(_left_click(self.app.btn_ai.rect.center))
        self.app.handle_event(_left_click(self.app.btn_hard.rect.center))

        self.assertEqual(self.app.state, "game")
        self.assertIsNotNone(self.app.game)
        self.assertEqual(self.app.game.mode, common.MODE_AI)
        self.assertEqual(self.app.game.difficulty, common.HARD)
        self.app.draw()

    def test_escape_key_navigates_back_on_setup(self):
        self._register_fake("chess_game", "Chess", True)

        self.app.handle_event(_left_click(self._button_for("chess_game").rect.center))
        self.app.handle_event(_left_click(self.app.btn_ai.rect.center))
        self.assertEqual(self.app.setup_step, "difficulty")

        self.app.handle_event(_key_down(pygame.K_ESCAPE))
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "mode")

        self.app.handle_event(_key_down(pygame.K_ESCAPE))
        self.assertEqual(self.app.state, "menu")

    def test_two_players_starts_immediately_and_records_recent(self):
        self._register_fake("chess_game", "Chess", True)

        self.app.handle_event(_left_click(self._button_for("chess_game").rect.center))
        self.app.handle_event(_left_click(self.app.btn_2p.rect.center))

        self.assertEqual(self.app.state, "game")
        self.assertEqual(self.app.game.mode, common.MODE_2P)
        self.assertEqual(settings.get("recent"), ["chess_game"])
        self.assertEqual(self.app.lobby.featured_mod, "chess_game")
        self.assertTrue(self.app.lobby.featured_is_recent)

    def test_game_without_difficulty_skips_easy_hard(self):
        self._register_fake("rps", "Rock Paper Scissors", False)

        self.app.handle_event(_left_click(self._button_for("rps").rect.center))
        self.assertEqual(self.app.state, "setup")
        self.assertFalse(self.app.has_difficulty)

        # Clicking vs AI must launch straight into the game.
        self.app.handle_event(_left_click(self.app.btn_ai.rect.center))
        self.assertEqual(self.app.state, "game")
        self.assertEqual(self.app.game.mode, common.MODE_AI)

    def test_want_menu_calls_close_and_returns_to_menu(self):
        self._register_fake("connect_four", "Connect Four", True)

        self.app.handle_event(_left_click(self._button_for("connect_four").rect.center))
        self.app.handle_event(_left_click(self.app.btn_2p.rect.center))
        game = self.app.game
        self.assertFalse(game.closed)

        # Clicking the game's Back to Menu button sets want_menu and closes the game.
        self.app.handle_event(_left_click(game.menu_button.rect.center))
        self.assertTrue(game.closed)
        self.assertIsNone(self.app.game)
        self.assertEqual(self.app.state, "menu")

        # Also check want_menu set during update() closes the game.
        self.app.handle_event(_left_click(self._button_for("connect_four").rect.center))
        self.app.handle_event(_left_click(self.app.btn_2p.rect.center))
        game2 = self.app.game
        game2.want_menu = True
        self.app.update(0.016)
        self.assertTrue(game2.closed)
        self.assertIsNone(self.app.game)
        self.assertEqual(self.app.state, "menu")

    def test_quit_event_closes_active_game(self):
        self._register_fake("draughts", "Draughts", True)

        self.app.handle_event(_left_click(self._button_for("draughts").rect.center))
        self.app.handle_event(_left_click(self.app.btn_2p.rect.center))
        game = self.app.game

        self.app.handle_event(pygame.event.Event(pygame.QUIT))
        self.assertFalse(self.app.running)
        self.assertTrue(game.closed)
        self.assertIsNone(self.app.game)

    def test_update_caps_dt_at_0_05(self):
        self._register_fake("snakes_ladders", "Snakes and Ladders", False)

        self.app.handle_event(_left_click(self._button_for("snakes_ladders").rect.center))
        self.app.handle_event(_left_click(self.app.btn_2p.rect.center))

        self.app.update(0.5)
        self.app.update(0.02)
        self.assertEqual(self.app.game.dts, [0.05, 0.02])

    def test_topbar_controls_save_and_reload_on_startup(self):
        # Toggle theme, motion, and mute via topbar buttons.
        self.app.handle_event(_left_click(self.app.theme_button.rect.center))
        self.app.handle_event(_left_click(self.app.motion_button.rect.center))
        self.app.handle_event(_left_click(self.app.mute_button.rect.center))

        self.assertEqual(common.CURRENT_THEME, "contrast")
        self.assertTrue(motion.is_reduced())
        self.assertTrue(sounds.is_muted())

        # Reset runtime state and verify a new App loads saved preferences.
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False

        reloaded = main.App(screen=pygame.Surface((common.WIDTH, common.HEIGHT)))
        try:
            self.assertEqual(common.CURRENT_THEME, "contrast")
            self.assertTrue(motion.is_reduced())
            self.assertTrue(sounds.is_muted())
            reloaded.draw()
            self.assertEqual(reloaded.mute_button.text, "Sound: OFF")
        finally:
            reloaded.close()

    def test_packaged_settings_are_saved_beside_the_exe(self):
        exe = os.path.join(self._tmpdir.name, "GameHub.exe")
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "executable", exe):
            self.assertEqual(settings._default_path(), os.path.join(self._tmpdir.name, "settings.json"))

    def test_transition_runs_and_finishes_smoothly(self):
        self._register_fake("tictactoe", "Tic Tac Toe", True)
        self.app.draw()
        self.app.handle_event(_left_click(self._button_for("tictactoe").rect.center))
        self.assertTrue(self.app.transition.active)

        # Advance frames across the 0.22s transition until it completes.
        for _ in range(10):
            self.app.update(0.04)
            self.app.draw()
        self.assertFalse(self.app.transition.active)
        self.assertIsNone(self.app._transition_snapshot)

    def test_borderless_fullscreen_with_window_fallback(self):
        fallback_surf = pygame.Surface((common.WIDTH, common.HEIGHT))
        calls = []

        def fake_set_mode(size, flags=0):
            calls.append((size, flags))
            if flags & pygame.NOFRAME:
                raise pygame.error("full screen unavailable")
            return fallback_surf

        with mock.patch.dict(os.environ, {"SDL_VIDEODRIVER": "windows"}), mock.patch(
            "pygame.display.set_mode", side_effect=fake_set_mode
        ), mock.patch("pygame.display.get_desktop_sizes", return_value=[(1920, 1080)]):
            screen = main._create_window()

        self.assertIs(screen, fallback_surf)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], ((1920, 1080), pygame.NOFRAME))
        self.assertEqual(calls[1], (main.WINDOW_SIZE, pygame.RESIZABLE))

    def test_missing_module_shows_message_without_crashing(self):
        self._saved_modules["tictactoe"] = sys.modules.get("tictactoe")
        sys.modules["tictactoe"] = None
        self.app.handle_event(_left_click(self._button_for("tictactoe").rect.center))
        self.assertEqual(self.app.state, "menu")
        self.assertIn("Tic Tac Toe", self.app.status_message)
        self.app.draw()


if __name__ == "__main__":
    unittest.main()
