"""Unit tests for art.py and lobby.py (artwork, lobby view, setup view, focus)."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tempfile
import time
import unittest
from unittest import mock
import pygame
import art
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


class TestArt(unittest.TestCase):
    """Tests for procedural studio-lit artwork in art.py."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((100, 100))

    def setUp(self):
        art.clear_cache()

    def test_every_game_renders_transparent_cached_art_at_150_and_400(self):
        for _title, mod_name in main.GAMES:
            for size in (150, 400):
                with self.subTest(game=mod_name, size=size):
                    surf = art.draw_art(mod_name, size)
                    self.assertIsInstance(surf, pygame.Surface)
                    self.assertEqual(surf.get_size(), (size, size))
                    # Transparent background at outer corners.
                    self.assertEqual(surf.get_at((0, 0)).a, 0)
                    self.assertEqual(surf.get_at((size - 1, 0)).a, 0)
                    # Non-empty artwork near the center region.
                    opaque = 0
                    step = max(1, size // 12)
                    for y in range(size // 6, size * 5 // 6, step):
                        for x in range(size // 6, size * 5 // 6, step):
                            if surf.get_at((x, y)).a > 40:
                                opaque += 1
                    self.assertGreater(opaque, 10)
                    # Second call returns the cached Surface object.
                    self.assertIs(art.draw_art(mod_name, size), surf)

    def test_smoothscale_never_gets_a_one_pixel_image(self):
        """pygame's smoothscale can crash when it enlarges an image 1 pixel wide or high."""
        real = pygame.transform.smoothscale

        def checked(source, size, *args):
            self.assertGreaterEqual(min(source.get_size()), 2)
            return real(source, size, *args)

        with mock.patch("pygame.transform.smoothscale", side_effect=checked) as scaler:
            for _title, mod_name in main.GAMES:
                art.draw_art(mod_name, 156)
        self.assertGreater(scaler.call_count, 0)

    def test_tuple_size_and_unknown_module_fallback(self):
        surf = art.draw_art("unknown_demo_game", (120, 100))
        self.assertEqual(surf.get_size(), (120, 100))
        self.assertEqual(surf.get_at((0, 0)).a, 0)


class TestLobbyAndSetupViews(unittest.TestCase):
    """Tests for LobbyView, SetupView, staggered entrance, hover, and FocusGroup."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_path = settings.PATH
        settings.PATH = os.path.join(self._tmpdir.name, "settings.json")
        settings.load()
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False
        lobby.clear_ui_cache()

        self.surface = pygame.Surface((common.WIDTH, common.HEIGHT))
        self.theme_btn = common.Button((806, 20, 128, 40), "Midnight", font_size=15)
        self.motion_btn = common.Button((946, 20, 146, 40), "Motion: ON", font_size=15)
        self.mute_btn = common.Button((1104, 20, 144, 40), "Sound: ON", font_size=15)
        self.topbar = [self.theme_btn, self.motion_btn, self.mute_btn]

        self.lobby_view = lobby.LobbyView(main.GAMES, self.topbar)

    def tearDown(self):
        settings.PATH = self._orig_path
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False
        lobby.clear_ui_cache()
        self._tmpdir.cleanup()

    def test_featured_defaults_to_tictactoe_and_hides_recent_when_empty(self):
        self.assertEqual(self.lobby_view.featured_mod, "tictactoe")
        self.assertFalse(self.lobby_view.featured_is_recent)
        self.assertEqual(self.lobby_view.recent_buttons, [])
        self.lobby_view.draw(self.surface, (0, 0))

    def test_recent_updates_featured_without_repeating_it_in_the_chips(self):
        self.lobby_view.refresh_recent(["chess_game", "connect_four", "draughts", "rps"])
        self.assertEqual(self.lobby_view.featured_mod, "chess_game")
        self.assertTrue(self.lobby_view.featured_is_recent)
        self.assertEqual([m for m, _b in self.lobby_view.recent_buttons], ["connect_four", "draughts"])
        self.lobby_view.draw(self.surface, (0, 0))

        # Clicking a recent chip opens that game.
        c4_chip = self.lobby_view.recent_buttons[0][1]
        self.assertEqual(self.lobby_view.handle_event(_left_click(c4_chip.rect.center)), ("open", "connect_four"))

    def test_entrance_under_0_6_seconds_and_clicks_work_from_frame_zero(self):
        # Click immediately on frame 0 before any update().
        first_card = self.lobby_view.game_buttons[2][2]  # Chess
        self.assertEqual(self.lobby_view.handle_event(_left_click(first_card.rect.center)), ("open", "chess_game"))

        # Entrance must finish within 0.6 seconds.
        self.assertFalse(self.lobby_view.entrance.done)
        self.lobby_view.update(0.60, (0, 0))
        self.assertTrue(self.lobby_view.entrance.done)

    def test_hover_motion_all_six_games_and_both_themes(self):
        for theme_name in ("midnight", "contrast"):
            common.set_theme(theme_name)
            lobby.clear_ui_cache()
            for _title, mod_name, btn in self.lobby_view.game_buttons:
                pos = (btn.rect.centerx + 20, btn.rect.centery - 10)
                for _ in range(5):
                    self.lobby_view.update(0.05, pos)
                self.assertGreater(self.lobby_view.card_hovers[mod_name].value, 0.5)
                self.lobby_view.draw(self.surface, pos)

    def test_lobby_keyboard_focus_navigation(self):
        # Tab activates keyboard focus on the featured Play button first.
        self.assertIsNone(self.lobby_view.handle_event(_key_down(pygame.K_TAB)))
        self.assertIs(self.lobby_view.focus_group.current, self.lobby_view.featured_play_btn)
        self.assertEqual(self.lobby_view.handle_event(_key_down(pygame.K_RETURN)), ("open", "tictactoe"))

        # Right arrow jumps spatially into the 3 x 2 game cards.
        self.lobby_view.handle_event(_key_down(pygame.K_RIGHT))
        focused = self.lobby_view.focus_group.current
        self.assertIsNotNone(focused)
        self.assertIsNot(focused, self.lobby_view.featured_play_btn)

        # Mouse click clears the focus ring.
        self.lobby_view.handle_event(_left_click((10, 10)))
        self.assertIsNone(self.lobby_view.focus_group.current)

    def test_reduced_motion_makes_entrance_instant(self):
        motion.set_reduced(True)
        self.lobby_view.restart_entrance()
        self.assertTrue(self.lobby_view.entrance.done)
        self.assertEqual(self.lobby_view.entrance.progress(6), 1.0)
        self.lobby_view.draw(self.surface, (0, 0))

    def test_setup_view_events_escape_and_keyboard(self):
        btn_2p = common.Button((0, 0, 10, 10), "2 Players")
        btn_ai = common.Button((0, 0, 10, 10), "vs AI")
        btn_easy = common.Button((0, 0, 10, 10), "Easy")
        btn_hard = common.Button((0, 0, 10, 10), "Hard")
        btn_back = common.Button((0, 0, 10, 10), "Back")
        view = lobby.SetupView(btn_2p, btn_ai, btn_easy, btn_hard, btn_back, self.topbar)

        # Draw both mode and difficulty steps cleanly.
        view.update(0.016, btn_2p.rect.center, "mode")
        view.draw(self.surface, "Chess", "chess_game", "mode", True, btn_2p.rect.center)
        view.sync_step("difficulty")
        view.update(0.016, btn_hard.rect.center, "difficulty")
        view.draw(self.surface, "Chess", "chess_game", "difficulty", True, btn_hard.rect.center)

        # Esc goes back on either step.
        self.assertEqual(view.handle_event(_key_down(pygame.K_ESCAPE), "difficulty"), ("back", None))
        self.assertEqual(view.handle_event(_key_down(pygame.K_ESCAPE), "mode"), ("back", None))

        # FocusGroup Tab + Enter selects the first choice.
        view.sync_step("mode")
        view.handle_event(_key_down(pygame.K_TAB), "mode")
        self.assertEqual(view.handle_event(_key_down(pygame.K_RETURN), "mode"), ("2p", None))
        view.handle_event(_key_down(pygame.K_DOWN), "mode")
        self.assertEqual(view.handle_event(_key_down(pygame.K_SPACE), "mode"), ("ai", None))

    def test_first_lobby_frame_within_budget(self):
        art.clear_cache()
        lobby.clear_ui_cache()
        start = time.perf_counter()
        app = main.App(screen=pygame.Surface((common.WIDTH, common.HEIGHT)))
        app.update(0.016)
        app.draw()
        elapsed = time.perf_counter() - start
        app.close()
        self.assertLess(elapsed, 1.5)


if __name__ == "__main__":
    unittest.main()
