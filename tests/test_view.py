"""Tests for native scaling, F11 / resizing during a game, and Esc twice in the lobby."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import copy
import tempfile
import unittest
from unittest import mock
import pygame
import common
import main
import motion
import settings
import sounds
import view

SIZES = ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160), (900, 800), (2560, 1080))


def _key(key):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0})


def _click(app, design_pos):
    """Click like a real mouse: the event holds window pixels, not design units."""
    x, y = view.pt(design_pos)
    pos = (x + view.frame.left, y + view.frame.top)
    app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1}))


class TestView(unittest.TestCase):
    def tearDown(self):
        view.set_size((1280, 720))

    def test_one_scale_and_mouse_round_trip(self):
        for size in SIZES:
            with self.subTest(size=size):
                view.set_size(size)
                self.assertEqual(view.scale, min(size[0] / 1280, size[1] / 720))
                self.assertTrue(pygame.Rect((0, 0), size).contains(view.frame))
                for point in ((0, 0), (640, 360), (1279, 719)):
                    x, y = view.pt(point)
                    back = view.to_design((x + view.frame.left, y + view.frame.top))
                    self.assertIsInstance(back[0], int)     # games use it to index their boards
                    self.assertLessEqual(abs(back[0] - point[0]), 1)
                    self.assertLessEqual(abs(back[1] - point[1]), 1)

    def test_neighbouring_rectangles_always_touch(self):
        for size in SIZES:
            view.set_size(size)
            for i in range(8):
                self.assertEqual(view.rect((44 + i * 78, 80, 78, 78)).right, view.rect((122 + i * 78, 80, 78, 78)).left)


class TestResizeAndEscape(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._path = settings.PATH
        settings.PATH = os.path.join(self._tmp.name, "settings.json")
        settings.load()
        self.app = main.App(pygame.Surface((1280, 720)))
        motion.set_reduced(True)    # no fades, so each step is immediate

    def tearDown(self):
        self.app.close()
        settings.PATH = self._path
        motion.set_reduced(False)
        sounds._muted = False
        view.set_size((1280, 720))
        self._tmp.cleanup()

    def _start(self, module):
        button = next(b for _t, m, b in self.app.game_buttons if m == module)
        _click(self.app, button.rect.center)
        _click(self.app, self.app.btn_2p.rect.center)
        self.assertEqual(self.app.state, "game")
        return self.app.game

    def test_resizing_during_a_game_keeps_the_game(self):
        game = self._start("tictactoe")
        _click(self.app, game._cell_rect(4).center)
        board = copy.copy(game.board)
        for size in ((1920, 1080), (1000, 700), (1280, 720)):
            self.app.resize(pygame.Surface(size))
            self.app.update(0.05)
            self.app.draw()
            self.assertIs(self.app.game, game)
            self.assertEqual(game.board, board)
        # Clicks still land on the right square after the size changed.
        self.app.resize(pygame.Surface((1920, 1080)))
        self.app.update(0.05)
        _click(self.app, game._cell_rect(8).center)
        self.assertEqual(game.board[8], "O")

    def test_f11_toggles_the_real_window_and_keeps_the_game(self):
        game = self._start("tictactoe")
        _click(self.app, game._cell_rect(0).center)
        self.app.owns_window = self.app.fullscreen = True
        with mock.patch("main._create_window", side_effect=lambda full: pygame.Surface((1920, 1080) if full else (1280, 720))):
            self.app.handle_event(_key(pygame.K_F11))
            self.assertFalse(self.app.fullscreen)
            self.app.handle_event(_key(pygame.K_F11))
            self.assertTrue(self.app.fullscreen)
        self.assertEqual(view.size, (1920, 1080))
        self.assertIs(self.app.game, game)
        self.assertEqual(game.board[0], "X")

    def test_every_screen_draws_at_every_size_without_black_bars(self):
        motion.set_reduced(False)
        for size in SIZES:
            with self.subTest(size=size):
                self.app.resize(pygame.Surface(size))
                self.app.screen.fill((255, 0, 0))
                self.app.draw()
                for corner in ((0, 0), (size[0] - 1, 0), (0, size[1] - 1), (size[0] - 1, size[1] - 1)):
                    red, _green, blue, _alpha = self.app.screen.get_at(corner)
                    self.assertLess(red, 60)            # painted over
                    self.assertGreaterEqual(blue, common.BG[2])

    def test_old_escape_press_does_not_close_after_a_game(self):
        self.app.handle_event(_key(pygame.K_ESCAPE))
        self._start("tictactoe")
        self.app.handle_event(_key(pygame.K_ESCAPE))        # leaves the game
        self.app.handle_event(_key(pygame.K_ESCAPE))        # first press in the lobby
        self.assertTrue(self.app.running)

    def test_escape_twice_in_the_lobby_closes_the_program(self):
        self.app.handle_event(_key(pygame.K_ESCAPE))
        self.assertTrue(self.app.running)
        self.assertIn("Esc", self.app.status_message)
        for _ in range(60):
            self.app.update(0.05)
        self.assertEqual(self.app.status_message, "")       # the offer expires
        self.app.handle_event(_key(pygame.K_ESCAPE))
        self.assertTrue(self.app.running)
        self.app.handle_event(_key(pygame.K_ESCAPE))
        self.assertFalse(self.app.running)


if __name__ == "__main__":
    unittest.main()
