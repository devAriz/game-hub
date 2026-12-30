"""End-to-end tests for the real App in main.py across all six games.

Drives the full application with dummy SDL video and audio drivers so no real
window or sound device is opened.
"""

import os
import tempfile

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import time
import unittest
from unittest import mock

import chess
import pygame

import chess_game
import common
import connect_four
import draughts
import main
import rps
import settings
import snakes_ladders
import sounds
import tictactoe


# Games that should offer Easy / Hard difficulty in vs AI mode.
GAMES_WITH_DIFFICULTY = {"tictactoe", "draughts", "chess_game", "connect_four"}

# Games that run an AI search in the background AIWorker thread.
BACKGROUND_AI_GAMES = ("tictactoe", "draughts", "chess_game", "connect_four")


def left_click(pos):
    """Build a left mouse button down event at screen position pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def key_press(key):
    """Build a key down event (used for Rock Paper Scissors 2-player keys)."""
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


def click_at(app, pos):
    """Send a left click at pos to app."""
    app.handle_event(left_click(pos))


def find_game_button(app, module_name):
    """Find the main menu Button for a game module name."""
    for _title, mod_name, button in app.game_buttons:
        if mod_name == module_name:
            return button
    raise AssertionError(f"No menu button found for {module_name}")


def run_frames(app, count, dt=0.05):
    """Advance the app by count frames and redraw each frame."""
    for _ in range(count):
        app.update(dt)
        app.draw()


def open_game(test_case, app, module_name, mode, difficulty=None):
    """Click from the main menu through setup into a game and check setup rules."""
    expected_diff = module_name in GAMES_WITH_DIFFICULTY

    # Step 1: click the game card on the main menu.
    app.draw()
    click_at(app, find_game_button(app, module_name).rect.center)
    test_case.assertEqual(app.state, "setup")
    test_case.assertEqual(app.setup_step, "mode")
    test_case.assertEqual(app.has_difficulty, expected_diff)
    app.draw()

    # Step 2: choose 2 Players or vs AI.
    if mode == common.MODE_2P:
        click_at(app, app.btn_2p.rect.center)
        test_case.assertEqual(app.state, "game")
        test_case.assertIsNotNone(app.game)
        test_case.assertEqual(app.game.mode, common.MODE_2P)
        return app.game

    click_at(app, app.btn_ai.rect.center)

    # Games without difficulty must start right away without a difficulty step.
    if not expected_diff:
        test_case.assertEqual(app.state, "game")
        test_case.assertIsNotNone(app.game)
        test_case.assertEqual(app.game.mode, common.MODE_AI)
        return app.game

    # Games with difficulty must show the Easy / Hard screen next.
    test_case.assertEqual(app.state, "setup")
    test_case.assertEqual(app.setup_step, "difficulty")
    app.draw()

    if difficulty == common.HARD:
        click_at(app, app.btn_hard.rect.center)
    else:
        click_at(app, app.btn_easy.rect.center)

    test_case.assertEqual(app.state, "game")
    test_case.assertIsNotNone(app.game)
    test_case.assertEqual(app.game.mode, common.MODE_AI)
    test_case.assertEqual(app.game.difficulty, difficulty)
    return app.game


def make_legal_first_move(app, module_name):
    """Make one legal opening move in the active game."""
    game = app.game

    if module_name == "tictactoe":
        # Click the centre square (cell 4).
        click_at(app, game._cell_rect(4).center)

    elif module_name == "draughts":
        # Select Player 1's man at (5, 0) and move diagonally to (4, 1).
        click_at(app, game._square_rect(5, 0).center)
        click_at(app, game._square_rect(4, 1).center)

    elif module_name == "chess_game":
        # Select White's e2 pawn and move it to e4.
        click_at(app, chess_game.square_center(chess.E2))
        click_at(app, chess_game.square_center(chess.E4))

    elif module_name == "rps":
        if game.mode == common.MODE_AI:
            # Click the Rock hand card.
            click_at(app, game.choice_cards[rps.ROCK].center)
        else:
            # In 2-player mode, choices are made with keys A/S/D and J/K/L.
            app.handle_event(key_press(pygame.K_a))
            app.handle_event(key_press(pygame.K_k))

    elif module_name == "connect_four":
        # Drop a disc in the centre column (column 3).
        click_at(app, game.cell_center(0, 3))

    elif module_name == "snakes_ladders":
        # Click the Roll Dice button.
        click_at(app, game.roll_button.rect.center)

    else:
        raise AssertionError(f"Unknown game module: {module_name}")


def check_first_move_played(test_case, app, module_name):
    """Run frames until the opening move settles and verify it took effect."""
    game = app.game

    if module_name == "tictactoe":
        test_case.assertEqual(game.board[4], tictactoe.X)
        run_frames(app, 6)

    elif module_name == "draughts":
        test_case.assertTrue(game._is_animating())
        run_frames(app, 6)
        test_case.assertEqual(game.board[4][1], draughts.P1_MAN)

    elif module_name == "chess_game":
        test_case.assertEqual(len(game.move_history_san), 1)
        test_case.assertEqual(game.board.piece_at(chess.E4), chess.Piece(chess.PAWN, chess.WHITE))
        run_frames(app, 6)

    elif module_name == "rps":
        test_case.assertEqual(game.phase, "shaking")
        test_case.assertEqual(game.p1_choice, rps.ROCK)
        test_case.assertIsNotNone(game.p2_choice)
        run_frames(app, 18)
        test_case.assertEqual(len(game.round_history), 1)

    elif module_name == "connect_four":
        test_case.assertIsNotNone(game.falling)
        run_frames(app, 24)
        test_case.assertEqual(game.board[5][3], 0)

    elif module_name == "snakes_ladders":
        test_case.assertEqual(game.phase, "rolling")
        # Step enough frames for the roll and token walk to finish.
        run_frames(app, 40)
        test_case.assertGreater(game.positions[0], 0)


def board_snapshot(module_name, game):
    """Return a plain copy of the game's board state for later comparison."""
    if module_name == "tictactoe":
        return list(game.board)
    if module_name == "draughts":
        return draughts.copy_board(game.board)
    if module_name == "chess_game":
        return game.board.fen()
    if module_name == "rps":
        return (list(game.round_scores), len(game.round_history), game.phase)
    if module_name == "connect_four":
        return connect_four.copy_board(game.board)
    if module_name == "snakes_ladders":
        return (list(game.positions), game.phase)
    raise AssertionError(f"Unknown game module: {module_name}")


def check_game_reset(test_case, module_name, game):
    """Verify the game is cleanly back at the start of a fresh round."""
    test_case.assertEqual(game.current, 0)
    test_case.assertFalse(game.over)
    test_case.assertFalse(game.ai.busy)

    if module_name == "tictactoe":
        test_case.assertEqual(game.board, tictactoe.new_board())
    elif module_name == "draughts":
        test_case.assertEqual(game.board, draughts.create_board())
        test_case.assertFalse(game._is_animating())
    elif module_name == "chess_game":
        test_case.assertEqual(game.board.fen(), chess.Board().fen())
        test_case.assertEqual(game.move_history_san, [])
        test_case.assertEqual(game.animations, [])
    elif module_name == "rps":
        test_case.assertEqual(game.round_scores, [0, 0])
        test_case.assertEqual(game.round_history, [])
        test_case.assertEqual(game.phase, "choosing")
        test_case.assertIsNone(game.p1_choice)
    elif module_name == "connect_four":
        test_case.assertEqual(game.board, connect_four.new_board())
        test_case.assertIsNone(game.falling)
    elif module_name == "snakes_ladders":
        test_case.assertEqual(game.positions, [0, 0])
        test_case.assertEqual(game.phase, "idle")


def step_until_ai_busy(app, max_frames=35):
    """Advance frames until the game's AIWorker becomes busy."""
    for _ in range(max_frames):
        if app.game.ai.busy:
            return True
        app.update(0.05)
        app.draw()
    return app.game.ai.busy


class TestApp(unittest.TestCase):
    """Full end-to-end tests driving main.App with clicks."""

    def setUp(self):
        # Use a temporary settings file so tests never change the player's own settings.
        self._tmpdir = tempfile.TemporaryDirectory()
        self._old_settings_path = settings.PATH
        settings.PATH = os.path.join(self._tmpdir.name, "settings.json")
        sounds._muted = False
        self.app = main.App()

    def tearDown(self):
        self.app.close()
        sounds._muted = False
        settings.PATH = self._old_settings_path
        self._tmpdir.cleanup()

    def test_every_game_every_mode_move_restart_and_back_to_menu(self):
        """Play a first move, restart, and return to menu in every game and mode."""
        for _title, mod_name in main.GAMES:
            if mod_name in GAMES_WITH_DIFFICULTY:
                configs = [
                    (common.MODE_2P, None),
                    (common.MODE_AI, common.EASY),
                    (common.MODE_AI, common.HARD),
                ]
            else:
                configs = [
                    (common.MODE_2P, None),
                    (common.MODE_AI, None),
                ]

            for mode, difficulty in configs:
                with self.subTest(game=mod_name, mode=mode, difficulty=difficulty):
                    game = open_game(self, self.app, mod_name, mode, difficulty)
                    self.app.draw()

                    # Make one legal first move and run some frames.
                    make_legal_first_move(self.app, mod_name)
                    check_first_move_played(self, self.app, mod_name)

                    # Click Restart and verify the board resets cleanly.
                    click_at(self.app, game.restart_button.rect.center)
                    check_game_reset(self, mod_name, game)

                    # Wait briefly and run more frames: no late AI result may arrive.
                    time.sleep(0.04)
                    run_frames(self.app, 5)
                    check_game_reset(self, mod_name, game)
                    self.assertIsNone(game.ai.poll())

                    # Click Back to Menu and verify the menu is shown cleanly.
                    saved_snapshot = board_snapshot(mod_name, game)
                    click_at(self.app, game.menu_button.rect.center)
                    self.assertEqual(self.app.state, "menu")
                    self.assertIsNone(self.app.game)
                    self.assertFalse(game.ai.busy)

                    # Run frames on the menu and verify no late AI result is accepted.
                    time.sleep(0.04)
                    run_frames(self.app, 4)
                    self.assertEqual(self.app.state, "menu")
                    self.assertIsNone(self.app.game)
                    self.assertIsNone(game.ai.poll())
                    self.assertEqual(board_snapshot(mod_name, game), saved_snapshot)

    def test_setup_back_buttons_return_correctly(self):
        """Back on difficulty returns to mode; Back on mode returns to menu."""
        # Game with difficulty: Menu -> Mode -> Difficulty -> Mode -> Menu.
        click_at(self.app, find_game_button(self.app, "chess_game").rect.center)
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "mode")

        click_at(self.app, self.app.btn_ai.rect.center)
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "difficulty")

        click_at(self.app, self.app.btn_back.rect.center)
        self.assertEqual(self.app.state, "setup")
        self.assertEqual(self.app.setup_step, "mode")

        click_at(self.app, self.app.btn_back.rect.center)
        self.assertEqual(self.app.state, "menu")

        # Game without difficulty: Menu -> Mode -> Menu.
        click_at(self.app, find_game_button(self.app, "snakes_ladders").rect.center)
        self.assertEqual(self.app.state, "setup")
        self.assertFalse(self.app.has_difficulty)
        click_at(self.app, self.app.btn_back.rect.center)
        self.assertEqual(self.app.state, "menu")

    def test_leave_while_ai_is_thinking(self):
        """Leaving via Back to Menu while AI is thinking cancels it immediately."""
        for mod_name in BACKGROUND_AI_GAMES:
            with self.subTest(game=mod_name):
                game = open_game(self, self.app, mod_name, common.MODE_AI, common.HARD)
                make_legal_first_move(self.app, mod_name)

                # Advance until the AI worker has started searching.
                self.assertTrue(
                    step_until_ai_busy(self.app),
                    f"Expected AI to be busy in {mod_name}",
                )
                old_job = game.ai._job
                self.assertIsNotNone(old_job)
                before_leave = board_snapshot(mod_name, game)

                # Click Back to Menu right away while AI is busy.
                start_time = time.monotonic()
                click_at(self.app, game.menu_button.rect.center)
                elapsed = time.monotonic() - start_time

                self.assertLess(elapsed, 0.25)
                self.assertEqual(self.app.state, "menu")
                self.assertIsNone(self.app.game)
                self.assertFalse(game.ai.busy)
                self.assertTrue(old_job.cancelled)

                # Give any background thread time to stop and verify no late move lands.
                time.sleep(0.12)
                run_frames(self.app, 5)
                self.assertEqual(self.app.state, "menu")
                self.assertIsNone(game.ai.poll())
                self.assertEqual(board_snapshot(mod_name, game), before_leave)

                # Re-entering the same game must start fresh with no stray AI move.
                fresh_game = open_game(self, self.app, mod_name, common.MODE_AI, common.HARD)
                run_frames(self.app, 4)
                check_game_reset(self, mod_name, fresh_game)
                click_at(self.app, fresh_game.menu_button.rect.center)
                self.assertEqual(self.app.state, "menu")

        # Also leave Snakes and Ladders during the Computer's automatic turn.
        sl_game = open_game(self, self.app, "snakes_ladders", common.MODE_AI)
        make_legal_first_move(self.app, "snakes_ladders")
        # Step until it is the Computer's turn (and rolling or waiting to roll).
        for _ in range(50):
            if sl_game.is_ai_turn():
                break
            self.app.update(0.05)
        self.assertTrue(sl_game.is_ai_turn())
        run_frames(self.app, 12)  # Computer begins rolling
        click_at(self.app, sl_game.menu_button.rect.center)
        self.assertEqual(self.app.state, "menu")
        self.assertIsNone(self.app.game)
        run_frames(self.app, 3)

    def test_mute_from_menu_stays_muted_inside_game(self):
        """Muting on the main menu keeps sound muted inside games."""
        self.assertFalse(sounds.is_muted())
        self.app.draw()
        self.assertEqual(self.app.mute_button.text, "Sound: ON")

        # Click Mute on the main menu.
        click_at(self.app, self.app.mute_button.rect.center)
        self.assertTrue(sounds.is_muted())
        self.app.draw()
        self.assertEqual(self.app.mute_button.text, "Sound: OFF")

        # Open a game and check mute is preserved on the side panel button too.
        game = open_game(self, self.app, "tictactoe", common.MODE_2P)
        self.app.draw()
        self.assertTrue(sounds.is_muted())
        self.assertEqual(game.mute_button.text, "Sound: OFF")

        # Make a move while muted, then unmute inside the game and return to menu.
        make_legal_first_move(self.app, "tictactoe")
        self.assertTrue(sounds.is_muted())
        click_at(self.app, game.mute_button.rect.center)
        self.assertFalse(sounds.is_muted())
        self.app.draw()
        self.assertEqual(game.mute_button.text, "Sound: ON")

        click_at(self.app, game.menu_button.rect.center)
        self.app.draw()
        self.assertFalse(sounds.is_muted())
        self.assertEqual(self.app.mute_button.text, "Sound: ON")

    def test_start_app_with_no_audio_device(self):
        """App must start and play normally when pygame.mixer.init raises pygame.error."""
        self.app.close()
        pygame.mixer.quit()

        try:
            with mock.patch(
                "pygame.mixer.init", side_effect=pygame.error("No audio device")
            ) as mock_mixer_init:
                silent_app = main.App()
                try:
                    mock_mixer_init.assert_called_once()
                    self.assertFalse(sounds._ready)
                    self.assertEqual(sounds._sounds, {})
                    self.assertEqual(silent_app.state, "menu")
                    self.assertEqual(silent_app.screen.get_size(), (common.WIDTH, common.HEIGHT))
                    silent_app.draw()

                    # Open a game, play a move, click mute, restart, and go back to menu.
                    game = open_game(self, silent_app, "tictactoe", common.MODE_2P)
                    make_legal_first_move(silent_app, "tictactoe")
                    run_frames(silent_app, 6)
                    click_at(silent_app, game.mute_button.rect.center)
                    click_at(silent_app, game.restart_button.rect.center)
                    check_game_reset(self, "tictactoe", game)
                    click_at(silent_app, game.menu_button.rect.center)
                    self.assertEqual(silent_app.state, "menu")
                    silent_app.draw()
                finally:
                    silent_app.close()
        finally:
            # Restore dummy audio for any tests that run afterwards.
            sounds.init()


if __name__ == "__main__":
    unittest.main()
