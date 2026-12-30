"""Unit tests for common.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import tempfile
import threading
import time
import unittest
from unittest import mock
import pygame
import common
import motion
import settings
import sounds
import theme


def _left_click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _key_down(key, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": mod})


class FakeGame(common.BaseGame):
    """Minimal BaseGame subclass for testing shared lifecycle, UI, and keyboard play."""

    TITLE = "Fake Game"
    HAS_DIFFICULTY = True

    def __init__(self, mode, difficulty=common.EASY, targets=None):
        self.round_count = 0
        self.board_events = []
        self.updated_dts = []
        self.drawn = False
        self._targets = targets if targets is not None else []
        super().__init__(mode, difficulty)

    def new_round(self):
        self.round_count += 1

    def handle_board_event(self, event):
        self.board_events.append(event)

    def update_game(self, dt):
        self.updated_dts.append(dt)

    def draw_board(self, surface):
        self.drawn = True
        pygame.draw.rect(surface, common.BOARD_DARK, common.BOARD_AREA)

    def keyboard_targets(self):
        return self._targets


class TestHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        self._old_settings_path = settings.PATH
        self._tmp_dir = tempfile.TemporaryDirectory()
        settings.PATH = os.path.join(self._tmp_dir.name, "settings.json")

    def tearDown(self):
        common.set_theme("midnight")
        motion.set_reduced(False)
        settings.PATH = self._old_settings_path
        settings._loaded_path = None
        self._tmp_dir.cleanup()

    def test_constants_match_design(self):
        self.assertEqual((common.WIDTH, common.HEIGHT), (1280, 720))
        self.assertEqual(common.FPS, 60)
        self.assertEqual(common.BOARD_AREA, pygame.Rect(40, 90, 600, 600))
        self.assertEqual(common.PANEL, pygame.Rect(670, 90, 290, 600))
        self.assertEqual(common.INFO, pygame.Rect(980, 90, 260, 600))
        self.assertEqual(common.MODE_2P, "2p")
        self.assertEqual(common.MODE_AI, "ai")
        self.assertEqual(common.EASY, "easy")
        self.assertEqual(common.HARD, "hard")

    def test_draw_text_and_font_cache(self):
        surf = pygame.Surface((300, 120))
        r1 = common.draw_text(surf, "Hello", 24, common.TEXT, center=(150, 60), bold=True)
        r2 = common.draw_text(surf, "World", 24, common.MUTED, topleft=(10, 10), bold=True, display=True)
        self.assertEqual(r1.center, (150, 60))
        self.assertEqual(r2.topleft, (10, 10))
        self.assertIn((24, True, False), common._font_cache)
        self.assertIn((24, True, True), common._font_cache)

    def test_fonts_avoid_light_and_synthetic_bold_and_have_fallback(self):
        # Regular UI font must never resolve to Light or Narrow variants.
        ui_path = common._resolve_font_path(bold=False, display=False)
        if ui_path is not None:
            self.assertFalse(common._is_unwanted_font_file(ui_path), f"Unexpected UI font file: {ui_path}")
            if os.name == "nt":
                self.assertEqual(os.path.basename(ui_path).lower(), "segoeui.ttf")

        # Display headings at 18, 24, 34, 56 px and UI text at 14, 15, 18 px render cleanly.
        for size in (18, 24, 34, 56):
            font = common.get_font(size, bold=True, display=True)
            self.assertGreater(font.size("Connect Four 0123")[0], 0)
        for size in (14, 15, 18):
            font = common.get_font(size, bold=False, display=False)
            self.assertGreater(font.size("Your turn to move")[0], 0)

        # Fallback path still works cleanly on non-Windows machines without Windows Fonts.
        saved_paths = dict(common._font_path_cache)
        saved_fonts = dict(common._font_cache)
        try:
            common._font_path_cache.clear()
            common._font_cache.clear()
            with mock.patch("common._windows_fonts_dir", return_value=None):
                for bold in (False, True):
                    for display in (False, True):
                        path = common._resolve_font_path(bold=bold, display=display)
                        if path is not None:
                            self.assertFalse(common._is_unwanted_font_file(path))
                        font = common.get_font(16, bold=bold, display=display)
                        self.assertGreater(font.size("Fallback")[0], 0)
        finally:
            common._font_path_cache.clear()
            common._font_path_cache.update(saved_paths)
            common._font_cache.clear()
            common._font_cache.update(saved_fonts)

    def test_button_kinds_click_hover_and_focus_draw(self):
        surf = pygame.Surface((300, 220))
        for idx, kind in enumerate(("primary", "secondary", "ghost")):
            btn = common.Button(
                (50, 20 + idx * 60, 140, 44),
                kind.title(),
                accent=common.P1_COLOUR,
                kind=kind,
            )
            self.assertFalse(btn.focused)
            self.assertTrue(btn.clicked(_left_click(btn.rect.center)))
            self.assertFalse(btn.clicked(_left_click((5, 5))))
            right_click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": btn.rect.center, "button": 3})
            self.assertFalse(btn.clicked(right_click))
            mouse_up = pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": btn.rect.center, "button": 1})
            self.assertFalse(btn.clicked(mouse_up))

            btn.update(0.1, mouse_pos=btn.rect.center)
            btn.focused = True
            btn.draw(surf)

    def test_tween_number_and_point(self):
        t_num = common.Tween(0, 100, 0.5)
        self.assertFalse(t_num.done)
        self.assertAlmostEqual(t_num.value, 0.0)
        t_num.update(0.25)
        self.assertFalse(t_num.done)
        self.assertGreater(t_num.value, 50.0)  # ease-out is past midpoint halfway through
        self.assertLess(t_num.value, 100.0)
        t_num.update(0.5)
        self.assertTrue(t_num.done)
        self.assertAlmostEqual(t_num.value, 100.0)

        t_pt = common.Tween((10, 20), (110, 220), 0.4)
        t_pt.update(0.2)
        vx, vy = t_pt.value
        self.assertGreater(vx, 10)
        self.assertLess(vx, 110)
        self.assertGreater(vy, 20)
        self.assertLess(vy, 220)
        t_pt.update(0.3)
        self.assertTrue(t_pt.done)
        self.assertEqual(t_pt.value, (110.0, 220.0))

        t_zero = common.Tween(5, 9, 0)
        self.assertTrue(t_zero.done)
        self.assertEqual(t_zero.value, 9)


class TestFocusGroup(unittest.TestCase):
    def setUp(self):
        # 2x2 layout of buttons for testing both Tab order and 2D arrow movement.
        self.tl = common.Button((40, 40, 120, 44), "TL")
        self.tr = common.Button((220, 40, 120, 44), "TR")
        self.bl = common.Button((40, 130, 120, 44), "BL")
        self.br = common.Button((220, 130, 120, 44), "BR")
        self.group = common.FocusGroup([self.tl, self.tr, self.bl, self.br])

    def test_focus_hidden_until_keyboard_and_hides_on_mouse_click(self):
        for btn in self.group.buttons:
            self.assertFalse(btn.focused)
        self.assertIsNone(self.group.current)
        # Enter does nothing before keyboard focus is shown.
        self.assertIsNone(self.group.handle_event(_key_down(pygame.K_RETURN)))

        # Tab shows focus on the first button.
        self.group.handle_event(_key_down(pygame.K_TAB))
        self.assertIs(self.group.current, self.tl)
        self.assertTrue(self.tl.focused)

        # Mouse click hides the ring again.
        self.group.handle_event(_left_click((10, 10)))
        self.assertIsNone(self.group.current)
        for btn in self.group.buttons:
            self.assertFalse(btn.focused)

    def test_tab_shift_tab_and_arrow_navigation(self):
        self.group.handle_event(_key_down(pygame.K_TAB))
        self.assertIs(self.group.current, self.tl)

        self.group.handle_event(_key_down(pygame.K_TAB))
        self.assertIs(self.group.current, self.tr)

        self.group.handle_event(_key_down(pygame.K_TAB, mod=pygame.KMOD_SHIFT))
        self.assertIs(self.group.current, self.tl)

        # Arrow navigation moves spatially across the 2x2 grid.
        self.group.handle_event(_key_down(pygame.K_RIGHT))
        self.assertIs(self.group.current, self.tr)

        self.group.handle_event(_key_down(pygame.K_DOWN))
        self.assertIs(self.group.current, self.br)

        self.group.handle_event(_key_down(pygame.K_LEFT))
        self.assertIs(self.group.current, self.bl)

        self.group.handle_event(_key_down(pygame.K_UP))
        self.assertIs(self.group.current, self.tl)

        # Enter and Space activate the focused button.
        self.assertIs(self.group.handle_event(_key_down(pygame.K_RETURN)), self.tl)
        self.group.handle_event(_key_down(pygame.K_RIGHT))
        self.assertIs(self.group.handle_event(_key_down(pygame.K_SPACE)), self.tr)


class TestAIWorker(unittest.TestCase):
    def _wait_for_result(self, worker, timeout=2.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            res = worker.poll()
            if res is not None:
                return res
            time.sleep(0.005)
        self.fail("Timed out waiting for AIWorker result")

    def test_result_and_busy_lifecycle(self):
        worker = common.AIWorker()
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())

        finished = threading.Event()

        def search(value, stop):
            finished.set()
            return value * 2

        worker.start(search, 21, time_limit=1.0)
        self.assertTrue(worker.busy)
        self.assertTrue(finished.wait(timeout=1.0))
        time.sleep(0.02)
        self.assertTrue(worker.busy)

        result = self._wait_for_result(worker)
        self.assertEqual(result, 42)
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())

    def test_time_limit_triggers_stop(self):
        worker = common.AIWorker()

        def slow_search(stop):
            best = 0
            while not stop():
                best += 1
                time.sleep(0.005)
            return ("stopped", best)

        start = time.monotonic()
        worker.start(slow_search, time_limit=0.06)
        result = self._wait_for_result(worker, timeout=1.0)
        elapsed = time.monotonic() - start

        self.assertEqual(result[0], "stopped")
        self.assertGreaterEqual(result[1], 1)
        self.assertLess(elapsed, 0.5)

    def test_cancel_is_immediate_and_late_result_is_ignored(self):
        worker = common.AIWorker()
        release_old = threading.Event()
        old_finished = threading.Event()

        def old_search(stop):
            release_old.wait(timeout=2.0)
            old_finished.set()
            return "OLD_MOVE"

        def new_search(stop):
            return "NEW_MOVE"

        worker.start(old_search, time_limit=2.0)
        self.assertTrue(worker.busy)

        t0 = time.monotonic()
        worker.cancel()
        cancel_duration = time.monotonic() - t0
        self.assertLess(cancel_duration, 0.05)
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())

        worker.start(new_search, time_limit=1.0)
        self.assertTrue(worker.busy)

        release_old.set()
        self.assertTrue(old_finished.wait(timeout=1.0))

        result = self._wait_for_result(worker)
        self.assertEqual(result, "NEW_MOVE")
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())

    def test_cancel_without_new_start_ignores_late_result(self):
        worker = common.AIWorker()
        release = threading.Event()
        done_flag = threading.Event()

        def search(stop):
            release.wait(timeout=1.0)
            done_flag.set()
            return "LATE"

        worker.start(search, time_limit=2.0)
        worker.cancel()
        release.set()
        self.assertTrue(done_flag.wait(timeout=1.0))
        time.sleep(0.02)
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())

    def test_exception_is_reraised_by_poll(self):
        worker = common.AIWorker()

        def broken_search(stop):
            raise ValueError("search bug")

        worker.start(broken_search, time_limit=1.0)

        deadline = time.monotonic() + 1.0
        raised = False
        while time.monotonic() < deadline:
            try:
                worker.poll()
            except ValueError as err:
                self.assertEqual(str(err), "search bug")
                raised = True
                break
            time.sleep(0.005)

        self.assertTrue(raised)
        self.assertFalse(worker.busy)
        self.assertIsNone(worker.poll())


class TestBaseGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        sounds._muted = False
        motion.set_reduced(False)
        common.set_theme("midnight")

    def tearDown(self):
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False

    def test_init_and_is_ai_turn(self):
        g_2p = FakeGame(common.MODE_2P, common.EASY)
        self.assertEqual(g_2p.round_count, 1)
        self.assertEqual(g_2p.names, ["Player 1", "Player 2"])
        self.assertEqual(g_2p.scores, [0, 0, 0])
        self.assertFalse(g_2p.is_ai_turn())
        g_2p.current = 1
        self.assertFalse(g_2p.is_ai_turn())

        g_ai = FakeGame(common.MODE_AI, common.HARD)
        self.assertEqual(g_ai.names, ["Player 1", "Computer"])
        self.assertFalse(g_ai.is_ai_turn())
        g_ai.current = 1
        self.assertTrue(g_ai.is_ai_turn())
        g_ai.finish(1)
        self.assertFalse(g_ai.is_ai_turn())

    def test_finish_counts_once_plays_sounds_and_celebrates(self):
        with mock.patch("sounds.play") as mock_play:
            g_ai = FakeGame(common.MODE_AI, common.EASY)
            g_ai.finish(1)
            g_ai.finish(0)  # Duplicate finish in same round must be ignored.
            self.assertEqual(g_ai.scores, [0, 1, 0])
            self.assertEqual(g_ai.winner, 1)
            self.assertEqual(g_ai.result_text(), "Computer wins!")
            self.assertIsNone(g_ai._celebration)  # Computer win must not celebrate.
            mock_play.assert_called_once_with("lose")

            mock_play.reset_mock()
            g_ai.restart()
            g_ai.finish(0)
            self.assertEqual(g_ai.scores, [1, 1, 0])
            self.assertEqual(g_ai.result_text(), "Player 1 wins!")
            self.assertIsInstance(g_ai._celebration, motion.Confetti)
            mock_play.assert_called_once_with("win")

            mock_play.reset_mock()
            g_ai.restart()
            g_ai.finish(None)
            self.assertEqual(g_ai.scores, [1, 1, 1])
            self.assertEqual(g_ai.result_text(), "Draw!")
            self.assertIsInstance(g_ai._celebration, motion.Pulse)
            mock_play.assert_called_once_with("draw")

        with mock.patch("sounds.play") as mock_play:
            g_2p = FakeGame(common.MODE_2P, common.EASY)
            g_2p.finish(1)
            self.assertEqual(g_2p.scores, [0, 1, 0])
            self.assertEqual(g_2p.result_text(), "Player 2 wins!")
            self.assertIsInstance(g_2p._celebration, motion.Confetti)
            mock_play.assert_called_once_with("win")

    def test_winner_screen_delay_and_overlay_buttons(self):
        game = FakeGame(common.MODE_AI, common.EASY)
        game.finish(0)
        self.assertFalse(game.winner_screen_visible())

        # Clicking overlay restart before 0.8s should NOT restart yet.
        game.handle_event(_left_click(game.overlay_restart_button.rect.center))
        self.assertTrue(game.over)

        game.update(0.5)
        self.assertFalse(game.winner_screen_visible())
        game.update(0.35)
        self.assertTrue(game.winner_screen_visible())

        # Now clicking overlay restart restarts and keeps scores.
        game.current = 1
        game.handle_event(_left_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.scores, [1, 0, 0])
        self.assertEqual(game.round_count, 2)

        # Finish again and test overlay Back to Menu button.
        game.finish(None)
        game.update(0.9)
        self.assertTrue(game.winner_screen_visible())
        game.handle_event(_left_click(game.overlay_menu_button.rect.center))
        self.assertTrue(game.want_menu)

    def test_side_panel_buttons_work_while_ai_is_busy(self):
        game = FakeGame(common.MODE_AI, common.HARD)
        gate = threading.Event()
        game.ai.start(lambda stop: gate.wait(timeout=1.0), time_limit=2.0)
        self.assertTrue(game.ai.busy)

        game.handle_event(_left_click(game.mute_button.rect.center))
        self.assertTrue(sounds.is_muted())

        game.current = 1
        game.handle_event(_left_click(game.restart_button.rect.center))
        self.assertFalse(game.ai.busy)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.round_count, 2)

        game.ai.start(lambda stop: gate.wait(timeout=1.0), time_limit=2.0)
        self.assertTrue(game.ai.busy)
        game.handle_event(_left_click(game.menu_button.rect.center))
        self.assertTrue(game.want_menu)

        game.close()
        self.assertFalse(game.ai.busy)
        gate.set()

    def test_keyboard_cursor_click_reaches_board_and_blocked_when_over(self):
        targets = [
            [(140, 190), (340, 190)],
            [(140, 390), (340, 390)],
        ]
        game = FakeGame(common.MODE_2P, common.EASY, targets=targets)

        # First arrow reveals cursor at (0, 0); Right then Down moves to (1, 1).
        game.handle_event(_key_down(pygame.K_RIGHT))
        game.handle_event(_key_down(pygame.K_RIGHT))
        game.handle_event(_key_down(pygame.K_DOWN))
        game.handle_event(_key_down(pygame.K_RETURN))

        self.assertEqual(len(game.board_events), 1)
        ev = game.board_events[0]
        self.assertEqual(ev.type, pygame.MOUSEBUTTONDOWN)
        self.assertEqual(ev.button, 1)
        self.assertEqual(ev.pos, (340, 390))

        # Space also triggers a click at the cursor position.
        game.handle_event(_key_down(pygame.K_LEFT))
        game.handle_event(_key_down(pygame.K_SPACE))
        self.assertEqual(len(game.board_events), 2)
        self.assertEqual(game.board_events[1].pos, (140, 390))

        # Tab switches from board cursor to side panel buttons, and Tab returns to board.
        game.handle_event(_key_down(pygame.K_TAB))
        self.assertTrue(game.restart_button.focused)
        game.handle_event(_key_down(pygame.K_DOWN))
        self.assertTrue(game.mute_button.focused)
        game.handle_event(_key_down(pygame.K_RETURN))
        self.assertTrue(sounds.is_muted())

        game.handle_event(_key_down(pygame.K_TAB))
        self.assertFalse(game.mute_button.focused)
        self.assertTrue(game._cursor_active)

        # Once the round is over, keyboard board clicks must be ignored like mouse clicks.
        game.finish(0)
        game.handle_event(_key_down(pygame.K_RETURN))
        game.handle_event(_key_down(pygame.K_SPACE))
        self.assertEqual(len(game.board_events), 2)

    def test_shortcuts_and_rps_keys_pass_through(self):
        game = FakeGame(common.MODE_2P, common.EASY)

        # A/S/D and J/K/L must stay free for Rock Paper Scissors.
        for key in (pygame.K_a, pygame.K_s, pygame.K_d, pygame.K_j, pygame.K_k, pygame.K_l):
            game.handle_event(_key_down(key))
        self.assertEqual(len(game.board_events), 6)

        # M toggles sound.
        self.assertFalse(sounds.is_muted())
        game.handle_event(_key_down(pygame.K_m))
        self.assertTrue(sounds.is_muted())
        game.handle_event(_key_down(pygame.K_m))
        self.assertFalse(sounds.is_muted())

        # R restarts the round.
        game.current = 1
        game.handle_event(_key_down(pygame.K_r))
        self.assertEqual(game.round_count, 2)
        self.assertEqual(game.current, 0)

        # Esc requests return to menu.
        self.assertFalse(game.want_menu)
        game.handle_event(_key_down(pygame.K_ESCAPE))
        self.assertTrue(game.want_menu)

    def test_board_events_blocked_when_over_and_draw_works_in_both_themes(self):
        targets = [[(200, 200), (400, 200)]]
        game = FakeGame(common.MODE_AI, common.EASY, targets=targets)
        surf = pygame.Surface((common.WIDTH, common.HEIGHT))

        board_click = _left_click(common.BOARD_AREA.center)
        game.handle_event(board_click)
        self.assertEqual(len(game.board_events), 1)

        # Draw with active cursor, message, and thinking AI in both themes.
        gate = threading.Event()
        game.message = "Your turn to move on the board"
        game.handle_event(_key_down(pygame.K_RIGHT))
        game.ai.start(lambda stop: gate.wait(timeout=1.0), time_limit=2.0)
        for theme_name in ("midnight", "contrast"):
            common.set_theme(theme_name)
            game.update(0.05)
            game.draw(surf)
        self.assertTrue(game.drawn)
        game.ai.cancel()
        gate.set()

        # Once over, board events are ignored, and win/draw/loss overlays draw cleanly.
        for outcome in (0, None, 1):
            game.restart()
            game.finish(outcome)
            game.handle_event(board_click)
            self.assertEqual(len(game.board_events), 1)
            game.update(1.0)
            game.draw(surf)

    def test_draw_turn_card_can_be_overridden(self):
        class CustomTurnCardGame(FakeGame):
            def __init__(self, mode, difficulty=common.EASY):
                self.custom_turn_card_calls = 0
                super().__init__(mode, difficulty)

            def draw_turn_card(self, surface):
                self.custom_turn_card_calls += 1
                super().draw_turn_card(surface)

        game = CustomTurnCardGame(common.MODE_2P, common.EASY)
        surf = pygame.Surface((common.WIDTH, common.HEIGHT))
        game.draw(surf)
        self.assertEqual(game.custom_turn_card_calls, 1)

    def test_round_over_clears_instruction_messages_but_keeps_results(self):
        instructions = [
            "Click a column to drop a disc.",
            "You play X. Click any empty square.",
            "Select a marked piece to move.",
            "White to move. Select a piece.",
            "Pick Rock, Paper, or Scissors.",
            "Click Roll Dice or the die to begin.",
        ]
        for text in instructions:
            with self.subTest(instruction=text):
                game = FakeGame(common.MODE_AI, common.EASY)
                game.message = text
                game.finish(0)
                self.assertEqual(game.message, "")

        outcomes = [
            "Three in a row!",
            "All squares filled - draw!",
            "All opponent pieces captured.",
            "Player 1 has no legal moves.",
            "Draw by threefold repetition.",
            "Checkmate (Qh7#)",
            "Player 1 won round 3.",
            "All columns are full.",
            "Player 1 reached 100!",
        ]
        for text in outcomes:
            with self.subTest(outcome=text):
                game = FakeGame(common.MODE_AI, common.EASY)
                game.message = text
                game.finish(0)
                self.assertEqual(game.message, text)

    def test_all_six_games_how_to_fit_in_info_column_in_both_themes(self):
        step_text_w = common.INFO.width - 48 - 24
        div_y = common.INFO.top + 348
        max_steps_y = div_y - 10
        surf = pygame.Surface((common.WIDTH, common.HEIGHT))

        for theme_name in theme.PALETTES:
            common.set_theme(theme_name)
            for mod_name in theme.GAME_INFO:
                with self.subTest(theme=theme_name, game=mod_name):
                    info = theme.game_info(mod_name)
                    y = common.INFO.top + 24 + 12 + 28
                    for step in info["how_to"]:
                        lines = common._wrap_text(step, 14, step_text_w)
                        text_h = len(lines) * 19
                        self.assertLessEqual(
                            y + text_h,
                            max_steps_y,
                            f"{mod_name} step overflows INFO divider in {theme_name}: {step}",
                        )
                        y += text_h + 11

                    game = FakeGame(common.MODE_AI, common.EASY)
                    game.info = info
                    game.accent = info["accent"]
                    game._static_backdrop = None
                    game.draw(surf)


if __name__ == "__main__":
    unittest.main()
