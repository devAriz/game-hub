"""Unit and integration tests for Snakes and Ladders."""

import os

# Must be set before importing pygame so tests never open a real window or audio device.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import random
import unittest
import pygame

import common
import sounds
import snakes_ladders as sl


def make_click(pos, button=1):
    """Build a synthetic mouse click event at pixel coordinate pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": button})


def step_game(game, seconds, dt=0.05):
    """Advance game by the given number of seconds in small dt steps."""
    elapsed = 0.0
    while elapsed < seconds:
        step = min(dt, seconds - elapsed)
        game.update(step)
        elapsed += step


def finish_current_turn(game, surface=None, max_seconds=10.0):
    """Step the game until the active animation finishes (or the round ends)."""
    elapsed = 0.0
    dt = 0.05
    while elapsed < max_seconds:
        if game.over or game.phase == "idle":
            return True
        game.update(dt)
        if surface is not None:
            game.draw(surface)
        elapsed += dt
    return game.over or game.phase == "idle"


class TestSnakesAndLaddersRules(unittest.TestCase):
    """Pure rule tests (no drawing required)."""

    def test_metadata(self):
        self.assertEqual(sl.Game.TITLE, "Snakes and Ladders")
        self.assertFalse(sl.Game.HAS_DIFFICULTY)

    def test_square_to_grid_and_pixel_zigzag(self):
        # Check key corners and row transitions across the 10x10 zigzag board.
        expected_grid = {
            1: (9, 0),    # bottom-left
            2: (9, 1),    # moving right on bottom row
            10: (9, 9),   # bottom-right
            11: (8, 9),   # directly above 10, moving left
            20: (8, 0),   # directly above 1
            21: (7, 0),   # moving right again
            50: (5, 9),   # right edge
            51: (4, 9),   # directly above 50
            91: (0, 9),   # top-right
            100: (0, 0),  # top-left
        }
        for sq, (row, col) in expected_grid.items():
            self.assertEqual(sl.square_to_grid(sq), (row, col))
            px, py = sl.square_to_pixel(sq)
            self.assertEqual(px, sl.BOARD_LEFT + col * sl.CELL_SIZE + sl.CELL_SIZE // 2)
            self.assertEqual(py, sl.BOARD_TOP + row * sl.CELL_SIZE + sl.CELL_SIZE // 2)

        # Zigzag direction checks in pixel coordinates.
        self.assertLess(sl.square_to_pixel(1)[0], sl.square_to_pixel(10)[0])
        self.assertGreater(sl.square_to_pixel(11)[0], sl.square_to_pixel(20)[0])
        self.assertEqual(sl.square_to_pixel(10)[0], sl.square_to_pixel(11)[0])
        self.assertEqual(sl.square_to_pixel(20)[0], sl.square_to_pixel(21)[0])
        self.assertGreater(sl.square_to_pixel(1)[1], sl.square_to_pixel(100)[1])

        with self.assertRaises(ValueError):
            sl.square_to_grid(0)
        with self.assertRaises(ValueError):
            sl.square_to_grid(101)

    def test_jumps_dictionary_validity(self):
        ladders = {s: e for s, e in sl.JUMPS.items() if e > s}
        snakes = {s: e for s, e in sl.JUMPS.items() if e < s}

        self.assertEqual(len(ladders), 8)
        self.assertEqual(len(snakes), 8)
        self.assertEqual(len(ladders) + len(snakes), len(sl.JUMPS))

        starts = set(sl.JUMPS.keys())
        ends = set(sl.JUMPS.values())

        # No start square of one is the end of another, and none on 1 or 100.
        self.assertTrue(starts.isdisjoint(ends))
        self.assertEqual(len(ends), len(sl.JUMPS))
        for sq in starts | ends:
            self.assertGreater(sq, 1)
            self.assertLess(sq, 100)

    def test_every_snake_and_ladder_in_move_result(self):
        for start_sq, end_sq in sl.JUMPS.items():
            # Pick a legal starting position 1..6 squares before start_sq.
            roll = min(3, start_sq)
            from_sq = start_sq - roll
            landing, final = sl.move_result(from_sq, roll)
            self.assertEqual(landing, start_sq)
            self.assertEqual(final, end_sq)

    def test_normal_move_exact_100_and_overshoot(self):
        # Starting off the board (position 0).
        self.assertEqual(sl.move_result(0, 1), (1, 1))
        self.assertEqual(sl.move_result(0, 2), (2, 2))
        self.assertEqual(sl.move_result(0, 3), (3, sl.JUMPS[3]))

        # Exact roll to 100 wins.
        self.assertEqual(sl.move_result(97, 3), (100, 100))
        self.assertEqual(sl.move_result(99, 1), (100, 100))
        self.assertEqual(sl.move_result(94, 6), (100, 100))

        # Overshoot stays on the same square.
        self.assertEqual(sl.move_result(97, 4), (97, 97))
        self.assertEqual(sl.move_result(97, 6), (97, 97))
        self.assertEqual(sl.move_result(99, 2), (99, 99))
        self.assertEqual(sl.move_result(99, 6), (99, 99))

    def test_roll_die_range_and_all_faces_appear(self):
        rng = random.Random(12345)
        seen = set()
        for _ in range(250):
            value = sl.roll_die(rng)
            self.assertIn(value, (1, 2, 3, 4, 5, 6))
            seen.add(value)
        self.assertEqual(seen, {1, 2, 3, 4, 5, 6})


class TestSnakesAndLaddersGame(unittest.TestCase):
    """Full Game class tests using synthetic pygame events and surfaces."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.font.init()
        sounds.init()
        cls.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def test_turn_changes_and_click_on_button_or_dice(self):
        game = sl.Game(common.MODE_2P, rng=random.Random(10))
        self.assertEqual(game.positions, [0, 0])
        self.assertEqual(game.current, 0)
        self.assertEqual(game.phase, "idle")

        # Player 1 clicks the Roll button.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        self.assertEqual(game.phase, "rolling")
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertEqual(game.current, 1)
        self.assertGreater(game.positions[0], 0)
        self.assertEqual(game.positions[1], 0)

        # Player 2 clicks the dice directly.
        game.handle_event(make_click(sl.DICE_RECT.center))
        self.assertEqual(game.phase, "rolling")
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertEqual(game.current, 0)
        self.assertGreater(game.positions[1], 0)

        game.close()

    def test_clicks_during_animations_are_ignored(self):
        # Craft a deterministic sequence: roll 3 from 0 -> lands on ladder 3 -> 22.
        class FixedRng:
            def __init__(self, rolls):
                self.rolls = list(rolls)
                self.index = 0

            def randint(self, a, b):
                val = self.rolls[self.index]
                self.index = (self.index + 1) % len(self.rolls)
                return val

            def choice(self, seq):
                return seq[0]

        game = sl.Game(common.MODE_2P, rng=FixedRng([3, 5, 4]))

        # Start rolling.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        self.assertEqual(game.phase, "rolling")
        saved_roll = game.dice_value

        # Clicks during rolling must be ignored.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        game.handle_event(make_click(sl.DICE_RECT.center))
        self.assertEqual(game.dice_value, saved_roll)
        self.assertEqual(game.phase, "rolling")

        # Advance into walking phase.
        step_game(game, sl.ROLL_DURATION + 0.05)
        self.assertEqual(game.phase, "walking")
        steps_left = len(game.step_queue)

        # Clicks during walking must be ignored.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        game.handle_event(make_click(sl.DICE_RECT.center))
        self.assertEqual(game.phase, "walking")
        self.assertEqual(len(game.step_queue), steps_left)

        # Advance into jumping phase (climbing ladder 3 -> 22).
        while game.phase == "walking":
            game.update(0.05)
        self.assertEqual(game.phase, "jumping")

        # Clicks during jumping must be ignored.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        game.handle_event(make_click(sl.DICE_RECT.center))
        self.assertEqual(game.phase, "jumping")
        self.assertEqual(game.dice_value, 3)

        # Finish ladder climb and verify final square and turn switch.
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertEqual(game.positions[0], 22)
        self.assertEqual(game.current, 1)
        game.close()

    def test_overshoot_stays_put_with_message(self):
        class FixedRng:
            def randint(self, a, b):
                return 5

            def choice(self, seq):
                return seq[0]

        game = sl.Game(common.MODE_2P, rng=FixedRng())
        game.positions[0] = 98  # Needs 2 to win; rolling 5 overshoots.

        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertEqual(game.positions[0], 98)
        self.assertFalse(game.over)
        self.assertIn("need 2", game.message)
        self.assertEqual(game.current, 1)
        game.close()

    def test_two_tokens_on_same_square_stay_distinct(self):
        game = sl.Game(common.MODE_2P, rng=random.Random(1))
        # At position 0 (Start tray).
        self.assertNotEqual(game._token_rest_pos(0), game._token_rest_pos(1))

        # On the same board square (e.g., square 14).
        game.positions = [14, 14]
        p1_pos = game._token_rest_pos(0)
        p2_pos = game._token_rest_pos(1)
        self.assertNotEqual(p1_pos, p2_pos)
        self.assertGreaterEqual(abs(p1_pos[0] - p2_pos[0]), 16)
        game.draw(self.surface)
        game.close()

    def test_computer_rolls_automatically_without_input(self):
        game = sl.Game(common.MODE_AI, rng=random.Random(42))

        # Player 1 rolls and completes turn.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertEqual(game.current, 1)
        self.assertTrue(game.is_ai_turn())

        # Human click during AI turn must be ignored.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        self.assertEqual(game.phase, "idle")

        # Without any input, AI waits a short pause and rolls by itself.
        step_game(game, sl.AI_ROLL_DELAY + 0.05)
        self.assertEqual(game.phase, "rolling")
        self.assertTrue(finish_current_turn(game, self.surface))

        self.assertGreater(game.positions[1], 0)
        self.assertEqual(game.current, 0)
        game.close()

    def test_restart_during_animations(self):
        class FixedRng:
            def __init__(self, roll):
                self.roll = roll

            def randint(self, a, b):
                return self.roll

            def choice(self, seq):
                return seq[0]

        # 1. Restart while rolling.
        game = sl.Game(common.MODE_2P, rng=FixedRng(4))
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        step_game(game, 0.15)
        self.assertEqual(game.phase, "rolling")
        game.restart()
        self.assertEqual(game.phase, "idle")
        self.assertEqual(game.positions, [0, 0])
        self.assertEqual(game.current, 0)
        step_game(game, 1.0)
        self.assertEqual(game.positions, [0, 0])

        # 2. Restart while walking.
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        step_game(game, sl.ROLL_DURATION + 0.1)
        self.assertEqual(game.phase, "walking")
        game.restart()
        self.assertEqual(game.phase, "idle")
        self.assertEqual(game.positions, [0, 0])
        self.assertIsNone(game.active_token_pos)
        step_game(game, 1.0)
        self.assertEqual(game.positions, [0, 0])

        # 3. Restart while sliding down a snake (from 35 roll 1 -> 36 -> 16).
        game = sl.Game(common.MODE_2P, rng=FixedRng(1))
        game.positions[0] = 35
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        while game.phase in ("rolling", "walking"):
            game.update(0.05)
        self.assertEqual(game.phase, "jumping")
        self.assertTrue(game.jump_is_snake)
        game.update(0.15)
        game.restart()
        self.assertEqual(game.phase, "idle")
        self.assertEqual(game.positions, [0, 0])
        self.assertIsNone(game.active_token_pos)
        step_game(game, 1.0)
        self.assertEqual(game.positions, [0, 0])
        game.close()

    def test_full_game_2p_seeded_to_winner_restart_and_close(self):
        game = sl.Game(common.MODE_2P, rng=random.Random(101))
        game.draw(self.surface)

        turns = 0
        while not game.over and turns < 400:
            self.assertEqual(game.phase, "idle")
            # Alternate clicking the Roll button and the dice.
            target = sl.ROLL_BUTTON_RECT.center if turns % 2 == 0 else sl.DICE_RECT.center
            game.handle_event(make_click(target))
            self.assertTrue(finish_current_turn(game))
            if turns % 10 == 0:
                game.draw(self.surface)
            turns += 1

        self.assertTrue(game.over, "2-player seeded game did not finish in 400 turns")
        self.assertIn(game.winner, (0, 1))
        self.assertEqual(game.positions[game.winner], 100)
        self.assertEqual(game.scores[game.winner], 1)

        # Advance past WINNER_DELAY so the winner overlay becomes visible.
        step_game(game, common.BaseGame.WINNER_DELAY + 0.1)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        # Click the overlay Restart button: scores must stay, board must reset.
        saved_scores = list(game.scores)
        game.handle_event(make_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.positions, [0, 0])
        self.assertEqual(game.current, 0)
        self.assertEqual(game.scores, saved_scores)
        game.draw(self.surface)
        game.close()

    def test_full_game_ai_seeded_to_winner_restart_and_close(self):
        game = sl.Game(common.MODE_AI, rng=random.Random(202))
        game.draw(self.surface)

        turns = 0
        while not game.over and turns < 400:
            if game.is_ai_turn():
                # No clicks on AI's turn: wait for AI to roll and complete its move.
                step_game(game, sl.AI_ROLL_DELAY + 0.05)
                self.assertTrue(finish_current_turn(game))
            else:
                game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
                self.assertTrue(finish_current_turn(game))
            if turns % 10 == 0:
                game.draw(self.surface)
            turns += 1

        self.assertTrue(game.over, "vs AI seeded game did not finish in 400 turns")
        self.assertIn(game.winner, (0, 1))
        self.assertEqual(game.positions[game.winner], 100)
        self.assertEqual(game.scores[game.winner], 1)

        step_game(game, common.BaseGame.WINNER_DELAY + 0.1)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        saved_scores = list(game.scores)
        game.handle_event(make_click(game.restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.positions, [0, 0])
        self.assertEqual(game.current, 0)
        self.assertEqual(game.scores, saved_scores)
        game.draw(self.surface)
        game.close()


class TestSnakesAndLaddersRedesign(unittest.TestCase):
    """Tests for keyboard play, theme switching, and reduced motion."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.font.init()
        sounds.init()
        cls.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def setUp(self):
        import tempfile
        import settings
        import motion

        self._tmp = tempfile.TemporaryDirectory()
        self._old_settings_path = settings.PATH
        settings.PATH = os.path.join(self._tmp.name, "settings.json")
        common.set_theme("midnight")
        motion.set_reduced(False)

    def tearDown(self):
        import settings
        import motion

        motion.set_reduced(False)
        common.set_theme("midnight")
        settings.PATH = self._old_settings_path
        self._tmp.cleanup()

    def test_full_keyboard_move(self):
        game = sl.Game(common.MODE_2P, rng=random.Random(17))
        targets = game.keyboard_targets()
        self.assertEqual(len(targets), 1)
        self.assertEqual(len(targets[0]), 2)

        # Activate cursor on the die, move right to Roll Dice, press Enter to roll.
        for key in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RETURN):
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0}))
            game.draw(self.surface)

        self.assertEqual(game.phase, "rolling")
        self.assertEqual(game.keyboard_targets(), [])
        self.assertTrue(finish_current_turn(game, self.surface))
        self.assertGreater(game.positions[0], 0)
        self.assertEqual(game.current, 1)
        game.close()

    def test_theme_rebuild_and_reduced_motion(self):
        import motion

        game = sl.Game(common.MODE_2P, rng=random.Random(21))
        game.draw(self.surface)
        midnight_board = game._board_surface

        common.set_theme("contrast")
        game.draw(self.surface)
        self.assertIsNot(game._board_surface, midnight_board)
        self.assertEqual(game._board_theme, "contrast")

        # Under reduced motion, pawns glide without vertical hop lift.
        motion.set_reduced(True)
        game.handle_event(make_click(sl.ROLL_BUTTON_RECT.center))
        step_game(game, sl.ROLL_DURATION + 0.05)
        self.assertEqual(game.phase, "walking")
        self.assertEqual(game._current_hop_height(), 0.0)
        game.draw(self.surface)
        self.assertTrue(finish_current_turn(game, self.surface))
        game.close()


if __name__ == "__main__":
    unittest.main()
