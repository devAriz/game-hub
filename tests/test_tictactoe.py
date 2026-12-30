"""Unit tests for tictactoe.py (rules, exhaustive minimax proof, and Game UI)."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import time
import unittest
import pygame
import common
import sounds
import tictactoe


def _left_click(pos):
    """Create a synthetic left mouse button click event at pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _mouse_move(pos):
    """Create a synthetic mouse movement event at pos."""
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos})


def _step_game(game, total_seconds, surface=None, dt=0.02):
    """Advance game.update(dt) in realistic frames, optionally drawing each step."""
    elapsed = 0.0
    while elapsed < total_seconds:
        step = min(dt, total_seconds - elapsed)
        game.update(step)
        if surface is not None:
            game.draw(surface)
        elapsed += step


class TestTicTacToeRules(unittest.TestCase):
    """Tests for the pure board and rule helper functions."""

    def test_new_board_and_legal_moves(self):
        board = tictactoe.new_board()
        self.assertEqual(len(board), 9)
        self.assertEqual(tictactoe.legal_moves(board), list(range(9)))
        self.assertFalse(tictactoe.is_full(board))
        self.assertEqual(tictactoe.check_winner(board), (None, None))

        board[0] = tictactoe.X
        board[4] = tictactoe.O
        self.assertEqual(tictactoe.legal_moves(board), [1, 2, 3, 5, 6, 7, 8])

    def test_other_player(self):
        self.assertEqual(tictactoe.other_player(tictactoe.X), tictactoe.O)
        self.assertEqual(tictactoe.other_player(tictactoe.O), tictactoe.X)

    def test_all_eight_winning_lines_for_both_players(self):
        expected_lines = [
            (0, 1, 2), (3, 4, 5), (6, 7, 8),
            (0, 3, 6), (1, 4, 7), (2, 5, 8),
            (0, 4, 8), (2, 4, 6),
        ]
        for mark in (tictactoe.X, tictactoe.O):
            for line in expected_lines:
                board = tictactoe.new_board()
                for idx in line:
                    board[idx] = mark
                winner, win_line = tictactoe.check_winner(board)
                self.assertEqual(winner, mark)
                self.assertEqual(win_line, line)

    def test_draw_board(self):
        # Full board with no three in a row:
        # X O X
        # X O O
        # O X X
        board = [
            tictactoe.X, tictactoe.O, tictactoe.X,
            tictactoe.X, tictactoe.O, tictactoe.O,
            tictactoe.O, tictactoe.X, tictactoe.X,
        ]
        self.assertTrue(tictactoe.is_full(board))
        self.assertEqual(tictactoe.legal_moves(board), [])
        self.assertEqual(tictactoe.check_winner(board), (None, None))

    def test_full_board_with_win_on_last_move(self):
        # X wins on the 9th move (square 8), completing diagonal (0, 4, 8):
        # X O X
        # O X O
        # O X X
        board = [
            tictactoe.X, tictactoe.O, tictactoe.X,
            tictactoe.O, tictactoe.X, tictactoe.O,
            tictactoe.O, tictactoe.X, tictactoe.X,
        ]
        self.assertTrue(tictactoe.is_full(board))
        winner, line = tictactoe.check_winner(board)
        self.assertEqual(winner, tictactoe.X)
        self.assertEqual(line, (0, 4, 8))


class TestTicTacToeAI(unittest.TestCase):
    """Tests for Hard (minimax) and Easy AI functions."""

    def test_best_move_prefers_quicker_win(self):
        # O has two in a row at (0, 1) and can win immediately at 2.
        # Playing 6 would also eventually win (forking), but 2 wins right now.
        # O O .
        # X X .
        # . . .
        board = [
            tictactoe.O, tictactoe.O, tictactoe.EMPTY,
            tictactoe.X, tictactoe.X, tictactoe.EMPTY,
            tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY,
        ]
        before = list(board)
        move = tictactoe.best_move(board, tictactoe.O)
        self.assertEqual(move, 2)
        self.assertEqual(board, before)  # Board must not be mutated.

    def test_best_move_prefers_slower_loss(self):
        # Legal position after X=0, O=1, X=4:
        # X O .
        # . X .
        # . . .
        # X threatens an immediate diagonal win at 8. Even though X still has a
        # forced win after O blocks 8 (via X=6 creating a double threat), blocking
        # at 8 loses in 4 plies instead of losing immediately in 2 plies.
        board = [
            tictactoe.X, tictactoe.O, tictactoe.EMPTY,
            tictactoe.EMPTY, tictactoe.X, tictactoe.EMPTY,
            tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY,
        ]
        move = tictactoe.best_move(board, tictactoe.O)
        self.assertEqual(move, 8)

    def test_best_move_and_easy_move_on_full_board(self):
        full = [
            tictactoe.X, tictactoe.O, tictactoe.X,
            tictactoe.X, tictactoe.O, tictactoe.O,
            tictactoe.O, tictactoe.X, tictactoe.X,
        ]
        self.assertIsNone(tictactoe.best_move(full, tictactoe.O))
        self.assertIsNone(tictactoe.easy_move(full, tictactoe.O))

    def test_easy_move_is_always_legal_and_sometimes_non_optimal(self):
        # Test across several board stages from empty to 1 square left.
        boards = [
            tictactoe.new_board(),
            [tictactoe.X, tictactoe.EMPTY, tictactoe.EMPTY,
             tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY,
             tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY],
            [tictactoe.X, tictactoe.X, tictactoe.EMPTY,
             tictactoe.O, tictactoe.EMPTY, tictactoe.EMPTY,
             tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY],
            [tictactoe.X, tictactoe.O, tictactoe.X,
             tictactoe.O, tictactoe.X, tictactoe.O,
             tictactoe.O, tictactoe.X, tictactoe.EMPTY],
        ]
        for board in boards:
            legal = set(tictactoe.legal_moves(board))
            for _ in range(30):
                move = tictactoe.easy_move(board, tictactoe.O)
                self.assertIn(move, legal)

        # On a board where 2 is the unique optimal block, Easy should pick both
        # 2 (minimax) and other legal squares (random) over many trials.
        threat_board = [
            tictactoe.X, tictactoe.X, tictactoe.EMPTY,
            tictactoe.O, tictactoe.EMPTY, tictactoe.EMPTY,
            tictactoe.EMPTY, tictactoe.EMPTY, tictactoe.EMPTY,
        ]
        seen_moves = {tictactoe.easy_move(threat_board, tictactoe.O) for _ in range(80)}
        self.assertTrue(seen_moves.issubset(set(tictactoe.legal_moves(threat_board))))
        self.assertIn(2, seen_moves)
        self.assertGreater(len(seen_moves), 1)

    def _prove_hard_never_loses(self, ai_goes_first):
        """Exhaustively walk every legal human move sequence against best_move."""
        ai_mark = tictactoe.X if ai_goes_first else tictactoe.O
        human_mark = tictactoe.other_player(ai_mark)

        ai_move_cache = {}
        verified_states = set()
        terminal_outcomes = {"ai_win": 0, "draw": 0}

        def walk(board, ai_turn):
            state_key = (tuple(board), ai_turn)
            if state_key in verified_states:
                return

            winner, _ = tictactoe.check_winner(board)
            if winner is not None:
                self.assertNotEqual(
                    winner,
                    human_mark,
                    f"Hard AI ({ai_mark}) lost on board {board}",
                )
                terminal_outcomes["ai_win"] += 1
                verified_states.add(state_key)
                return

            if tictactoe.is_full(board):
                terminal_outcomes["draw"] += 1
                verified_states.add(state_key)
                return

            if ai_turn:
                board_key = tuple(board)
                if board_key not in ai_move_cache:
                    ai_move_cache[board_key] = tictactoe.best_move(board, ai_mark)
                move = ai_move_cache[board_key]
                self.assertIn(move, tictactoe.legal_moves(board))
                board[move] = ai_mark
                walk(board, False)
                board[move] = tictactoe.EMPTY
            else:
                for move in tictactoe.legal_moves(board):
                    board[move] = human_mark
                    walk(board, True)
                    board[move] = tictactoe.EMPTY

            verified_states.add(state_key)

        walk(tictactoe.new_board(), ai_goes_first)
        self.assertGreater(len(verified_states), 100)
        self.assertGreater(terminal_outcomes["ai_win"], 0)
        self.assertGreater(terminal_outcomes["draw"], 0)

    def test_exhaustive_hard_never_loses_as_second_player(self):
        self._prove_hard_never_loses(ai_goes_first=False)

    def test_exhaustive_hard_never_loses_as_first_player(self):
        self._prove_hard_never_loses(ai_goes_first=True)


class TestTicTacToeGame(unittest.TestCase):
    """End-to-end tests driving the real Game class with synthetic pygame events."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        sounds._muted = False
        self.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def _click_cell(self, game, cell_index):
        center = game._cell_rect(cell_index).center
        game.handle_event(_mouse_move(center))
        game.handle_event(_left_click(center))

    def _wait_for_ai_turn(self, game, max_wait=3.0):
        """Advance the game loop until the AI finishes its turn and animation."""
        deadline = time.monotonic() + max_wait
        max_update_ms = 0.0
        while time.monotonic() < deadline and not game.over:
            if not game.is_ai_turn() and not game._is_animating():
                break
            t0 = time.perf_counter()
            game.update(0.02)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            if elapsed_ms > max_update_ms:
                max_update_ms = elapsed_ms
            game.draw(self.surface)
            time.sleep(0.002)
        return max_update_ms

    def test_two_player_full_round_win_restart_draw_and_close(self):
        game = tictactoe.Game(common.MODE_2P, common.EASY)
        self.assertEqual(game.TITLE, "Tic Tac Toe")
        self.assertTrue(game.HAS_DIFFICULTY)

        # Hover over an empty square and draw the initial screen.
        game.handle_event(_mouse_move(game._cell_rect(4).center))
        self.assertEqual(game.hover_cell, 4)
        game.draw(self.surface)

        # Clicking outside the board does nothing.
        game.handle_event(_left_click((5, 5)))
        self.assertEqual(game.board, tictactoe.new_board())

        # Play X: 0, O: 3, X: 1, O: 4, X: 2 -> X wins top row.
        self._click_cell(game, 0)
        self.assertEqual(game.board[0], tictactoe.X)
        # Click while X is still animating must be ignored.
        self._click_cell(game, 3)
        self.assertEqual(game.board[3], tictactoe.EMPTY)

        _step_game(game, 0.30, self.surface)
        # Clicking an already occupied cell must be ignored.
        self._click_cell(game, 0)
        self.assertEqual(game.current, 1)

        for cell in (3, 1, 4, 2):
            self._click_cell(game, cell)
            _step_game(game, 0.30, self.surface)

        self.assertTrue(game.over)
        self.assertEqual(game.winner, 0)
        self.assertEqual(game.win_line, (0, 1, 2))
        self.assertEqual(game.scores, [1, 0, 0])

        # Advance past winning line animation and winner overlay delay.
        _step_game(game, 0.70, self.surface)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        # Restart via the winner overlay Restart button: scores kept, board cleared.
        game.handle_event(_left_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.board, tictactoe.new_board())
        self.assertEqual(game.scores, [1, 0, 0])

        # Play a full round ending in a draw:
        # X:0, O:1, X:2, O:4, X:3, O:5, X:7, O:6, X:8
        for cell in (0, 1, 2, 4, 3, 5, 7, 6, 8):
            self._click_cell(game, cell)
            _step_game(game, 0.30, self.surface)

        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertEqual(game.scores, [1, 0, 1])

        _step_game(game, 0.90, self.surface)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        # Restart via side panel and test a win on the 9th square (full board win).
        game.handle_event(_left_click(game.restart_button.rect.center))
        # X:0, O:1, X:2, O:3, X:4, O:5, X:7, O:6, X:8 -> X wins diagonal (0, 4, 8) on move 9.
        for cell in (0, 1, 2, 3, 4, 5, 7, 6, 8):
            self._click_cell(game, cell)
            _step_game(game, 0.30, self.surface)

        self.assertTrue(game.over)
        self.assertEqual(game.winner, 0)
        self.assertEqual(game.win_line, (0, 4, 8))
        self.assertEqual(game.scores, [2, 0, 1])

        game.close()

    def test_vs_ai_hard_full_round_fast_update_restart_and_close(self):
        game = tictactoe.Game(common.MODE_AI, common.HARD)
        self.assertEqual(game.names, ["Player 1", "Computer"])

        # Play until the round ends by clicking the first available square each human turn.
        max_update_ms = 0.0
        while not game.over:
            if not game.is_ai_turn() and not game._is_animating():
                moves = tictactoe.legal_moves(game.board)
                self.assertTrue(moves)
                self._click_cell(game, moves[0])
                # Click during AI thinking must be ignored.
                if len(moves) > 1:
                    self._click_cell(game, moves[1])
            step_ms = self._wait_for_ai_turn(game)
            if step_ms > max_update_ms:
                max_update_ms = step_ms

        # Hard AI must never lose, and update() must never freeze the window.
        self.assertIn(game.winner, (1, None))
        self.assertLess(max_update_ms, 50.0)

        # Advance to winner overlay and draw it.
        _step_game(game, 0.90, self.surface)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        score_after_round = list(game.scores)
        game.restart()
        self.assertFalse(game.over)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.board, tictactoe.new_board())
        self.assertEqual(game.scores, score_after_round)

        game.close()

    def test_vs_ai_easy_full_round_restart_and_close(self):
        game = tictactoe.Game(common.MODE_AI, common.EASY)
        while not game.over:
            if not game.is_ai_turn() and not game._is_animating():
                moves = tictactoe.legal_moves(game.board)
                self._click_cell(game, moves[0])
            max_ms = self._wait_for_ai_turn(game)
            self.assertLess(max_ms, 50.0)

        _step_game(game, 0.90, self.surface)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        game.restart()
        self.assertFalse(game.over)
        self.assertEqual(game.board, tictactoe.new_board())
        game.close()

    def test_restart_and_close_while_ai_is_thinking(self):
        game = tictactoe.Game(common.MODE_AI, common.HARD)

        # Human plays square 0 -> AIWorker immediately starts thinking.
        self._click_cell(game, 0)
        self.assertTrue(game.is_ai_turn())
        self.assertTrue(game.ai.busy)

        # update() during active AI thinking must return well under 50 ms.
        t0 = time.perf_counter()
        game.update(0.02)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 50.0)
        game.draw(self.surface)

        # Restart while AI is still busy: must cancel cleanly and reset state.
        game.restart()
        self.assertFalse(game.ai.busy)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.board, tictactoe.new_board())

        # Advancing afterwards must not apply any stale AI move.
        _step_game(game, 0.60, self.surface)
        self.assertEqual(game.board, tictactoe.new_board())
        self.assertFalse(game.ai.busy)

        # Trigger AI again, then call close() while it is thinking.
        self._click_cell(game, 4)
        self.assertTrue(game.ai.busy)
        game.close()
        self.assertFalse(game.ai.busy)


class TestTicTacToeRedesign(unittest.TestCase):
    """Tests for keyboard play, theme switching, and reduced motion."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        import tempfile
        import settings
        import motion

        self._tmp = tempfile.TemporaryDirectory()
        self._old_settings_path = settings.PATH
        settings.PATH = os.path.join(self._tmp.name, "settings.json")
        common.set_theme("midnight")
        motion.set_reduced(False)
        self.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def tearDown(self):
        import settings
        import motion

        motion.set_reduced(False)
        common.set_theme("midnight")
        settings.PATH = self._old_settings_path
        self._tmp.cleanup()

    def test_full_keyboard_move(self):
        game = tictactoe.Game(common.MODE_2P, common.EASY)
        targets = game.keyboard_targets()
        self.assertEqual(len(targets), 3)
        self.assertTrue(all(len(row) == 3 for row in targets))

        # Activate cursor (0, 0), move right to (0, 1), down to (1, 1) = centre cell 4, press Enter.
        for key in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_RETURN):
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0}))
            game.draw(self.surface)

        self.assertEqual(game.board[4], tictactoe.X)
        _step_game(game, 0.30, self.surface)
        self.assertEqual(game.current, 1)
        # Filled cell 4 is no longer listed as a clickable keyboard target.
        remaining = sum(len(row) for row in game.keyboard_targets())
        self.assertEqual(remaining, 8)
        game.close()

    def test_theme_rebuild_and_reduced_motion(self):
        import motion

        game = tictactoe.Game(common.MODE_2P, common.EASY)
        game.draw(self.surface)
        midnight_slab = game._slab_surface

        common.set_theme("contrast")
        game.draw(self.surface)
        self.assertIsNot(game._slab_surface, midnight_slab)
        self.assertEqual(game._slab_theme, "contrast")

        # Under reduced motion, placing a mark settles immediately without animation delay.
        motion.set_reduced(True)
        center = game._cell_rect(0).center
        game.handle_event(_left_click(center))
        self.assertEqual(game.board[0], tictactoe.X)
        self.assertFalse(game._is_animating())
        game.draw(self.surface)
        game.close()


if __name__ == "__main__":
    unittest.main()
