"""Unit and integration tests for connect_four.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import time
import unittest
import pygame
import common
import sounds
import connect_four as cf


def _left_click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _mouse_move(pos):
    return pygame.event.Event(pygame.MOUSEMOTION, {"pos": pos})


def _plain_minimax(board, depth, maximizing, ai_player):
    """Reference minimax WITHOUT alpha-beta pruning for verifying alpha_beta()."""
    win_player, _ = cf.winner(board)
    if win_player == ai_player:
        return cf.WIN_SCORE + depth, None
    if win_player is not None:
        return -cf.WIN_SCORE - depth, None

    cols = cf.ordered_legal_columns(board)
    if not cols:
        return 0, None
    if depth == 0:
        return cf.evaluate(board, ai_player), None

    if maximizing:
        best_score = -cf.INF
        best_col = cols[0]
        for col in cols:
            next_board, _ = cf.drop(board, col, ai_player)
            score, _ = _plain_minimax(next_board, depth - 1, False, ai_player)
            if score > best_score:
                best_score = score
                best_col = col
        return best_score, best_col

    opponent = cf.other_player(ai_player)
    best_score = cf.INF
    best_col = cols[0]
    for col in cols:
        next_board, _ = cf.drop(board, col, opponent)
        score, _ = _plain_minimax(next_board, depth - 1, True, ai_player)
        if score < best_score:
            best_score = score
            best_col = col
    return best_score, best_col


def _make_full_draw_board():
    """Return a completely full 6x7 board (21 discs each) with no four in a row."""
    board = cf.new_board()
    even_col = [0, 0, 1, 1, 0, 1]  # 3 zeros, 3 ones
    odd_col = [1, 1, 0, 0, 1, 0]   # 3 zeros, 3 ones
    for r in range(cf.ROWS):
        for c in range(cf.COLS):
            board[r][c] = even_col[r] if c % 2 == 0 else odd_col[r]
    return board


class TestConnectFourRules(unittest.TestCase):
    def test_new_board_and_basic_drop(self):
        board = cf.new_board()
        self.assertEqual(len(board), 6)
        self.assertTrue(all(len(row) == 7 for row in board))
        self.assertEqual(cf.legal_columns(board), [0, 1, 2, 3, 4, 5, 6])
        self.assertFalse(cf.is_full(board))
        self.assertEqual(cf.winner(board), (None, []))

        # drop() must be pure and leave the original board untouched.
        result = cf.drop(board, 3, 0)
        self.assertIsNotNone(result)
        updated, row = result
        self.assertEqual(row, 5)
        self.assertIs(board[5][3], cf.EMPTY)
        self.assertEqual(updated[5][3], 0)

        # Second drop in the same column stacks on row 4.
        updated2, row2 = cf.drop(updated, 3, 1)
        self.assertEqual(row2, 4)
        self.assertEqual(updated2[4][3], 1)

    def test_all_69_winning_lines_both_players(self):
        # Independently enumerate all 69 valid 4-in-a-row lines on a 6x7 grid.
        expected_lines = []
        # 24 horizontal lines
        for r in range(6):
            for c in range(4):
                expected_lines.append([(r, c + i) for i in range(4)])
        # 21 vertical lines
        for r in range(3):
            for c in range(7):
                expected_lines.append([(r + i, c) for i in range(4)])
        # 12 down-right diagonal lines
        for r in range(3):
            for c in range(4):
                expected_lines.append([(r + i, c + i) for i in range(4)])
        # 12 up-right diagonal lines
        for r in range(3, 6):
            for c in range(4):
                expected_lines.append([(r - i, c + i) for i in range(4)])

        self.assertEqual(len(expected_lines), 69)

        for player in (0, 1):
            for line in expected_lines:
                board = cf.new_board()
                for r, c in line:
                    board[r][c] = player
                win_player, win_cells = cf.winner(board)
                self.assertEqual(win_player, player, f"Missed win for player {player} on {line}")
                self.assertEqual(len(win_cells), 4)
                self.assertEqual(set(win_cells), set(line))
                # Fast local check must agree at every cell of the winning line.
                for r, c in line:
                    self.assertTrue(cf.is_winning_move(board, r, c, player))

    def test_no_false_win_with_three_or_across_edges(self):
        # Three in a row in every direction must not win.
        three_patterns = [
            [(5, 0), (5, 1), (5, 2)],          # horizontal
            [(5, 3), (4, 3), (3, 3)],          # vertical
            [(2, 2), (3, 3), (4, 4)],          # down-right
            [(4, 1), (3, 2), (2, 3)],          # up-right
            [(5, 0), (5, 1), (5, 3), (5, 4)],  # broken by gap at (5, 2)
        ]
        # Four cells wrapping across board edges must not win.
        edge_wrap_patterns = [
            [(4, 5), (4, 6), (5, 0), (5, 1)],  # horizontal wrap across right edge
            [(3, 6), (4, 0), (4, 1), (4, 2)],  # horizontal wrap 1+3
            [(2, 5), (3, 6), (4, 0), (5, 1)],  # down-right wrap across right edge
            [(5, 5), (4, 6), (3, 0), (2, 1)],  # up-right wrap across right edge
            [(4, 2), (5, 2), (0, 2), (1, 2)],  # vertical wrap across bottom/top
        ]

        for player in (0, 1):
            for cells in three_patterns + edge_wrap_patterns:
                board = cf.new_board()
                for r, c in cells:
                    board[r][c] = player
                self.assertEqual(
                    cf.winner(board),
                    (None, []),
                    f"False win for player {player} on {cells}",
                )

    def test_full_column_and_invalid_column_refused(self):
        board = cf.new_board()
        for i in range(cf.ROWS):
            board, row = cf.drop(board, 2, i % 2)
            self.assertEqual(row, cf.ROWS - 1 - i)

        self.assertNotIn(2, cf.legal_columns(board))
        self.assertIsNone(cf.landing_row(board, 2))
        snapshot = cf.copy_board(board)
        self.assertIsNone(cf.drop(board, 2, 0))
        self.assertIsNone(cf.drop(board, -1, 0))
        self.assertIsNone(cf.drop(board, 7, 0))
        self.assertEqual(board, snapshot)

    def test_full_board_draw(self):
        board = _make_full_draw_board()
        p0_count = sum(cell == 0 for row in board for cell in row)
        p1_count = sum(cell == 1 for row in board for cell in row)
        self.assertEqual((p0_count, p1_count), (21, 21))
        self.assertTrue(cf.is_full(board))
        self.assertEqual(cf.legal_columns(board), [])
        self.assertEqual(cf.winner(board), (None, []))

    def test_win_on_very_last_disc_is_a_win(self):
        # Start from the full draw board, clear top of col 3, and set up a
        # horizontal 4-in-a-row on row 0 that finishes on the 42nd disc.
        board = _make_full_draw_board()
        board[0][0] = 0
        board[0][1] = 0
        board[0][2] = 0
        board[0][3] = cf.EMPTY  # Last remaining open slot on the entire board!
        board[0][4] = 1
        # Ensure no accidental winner before the 42nd disc.
        self.assertEqual(cf.winner(board), (None, []))
        self.assertFalse(cf.is_full(board))
        self.assertEqual(cf.legal_columns(board), [3])

        final_board, row = cf.drop(board, 3, 0)
        self.assertEqual(row, 0)
        self.assertTrue(cf.is_full(final_board))
        win_player, win_cells = cf.winner(final_board)
        self.assertEqual(win_player, 0)
        self.assertEqual(set(win_cells), {(0, 0), (0, 1), (0, 2), (0, 3)})


class TestConnectFourAI(unittest.TestCase):
    def _build_board(self, drops):
        board = cf.new_board()
        for col, player in drops:
            board, _ = cf.drop(board, col, player)
        return board

    def test_hard_ai_takes_immediate_win_all_directions(self):
        cases = [
            # Horizontal win at col 3 (row 5)
            ("horizontal", [(0, 1), (1, 1), (2, 1), (0, 0), (1, 0)], 3),
            # Vertical win at col 4 (row 2)
            ("vertical", [(4, 1), (4, 1), (4, 1), (0, 0), (1, 0), (2, 0)], 4),
            # Up-right diagonal win at col 3 (row 2): (5,0), (4,1), (3,2), (2,3)
            (
                "up_right_diag",
                [
                    (0, 1),
                    (1, 0), (1, 1),
                    (2, 0), (2, 0), (2, 1),
                    (3, 0), (3, 1), (3, 0),
                ],
                3,
            ),
            # Down-right diagonal win at col 3 (row 5): (2,0), (3,1), (4,2), (5,3)
            (
                "down_right_diag",
                [
                    (0, 0), (0, 1), (0, 0), (0, 1),
                    (1, 0), (1, 0), (1, 1),
                    (2, 0), (2, 1),
                ],
                3,
            ),
        ]

        for label, drops, expected_col in cases:
            board = self._build_board(drops)
            self.assertEqual(cf.winner(board), (None, []), f"Bad setup for {label}")
            move = cf.choose_ai_move(board, ai_player=1, difficulty=common.HARD)
            self.assertEqual(move, expected_col, f"Hard AI missed {label} win")

    def test_hard_ai_blocks_immediate_loss_all_directions(self):
        cases = [
            # Opponent (0) threatens horizontal win at col 3
            ("horizontal", [(0, 0), (1, 0), (2, 0), (6, 1), (6, 1)], 3),
            # Opponent (0) threatens vertical win at col 2
            ("vertical", [(2, 0), (2, 0), (2, 0), (0, 1), (6, 1)], 2),
            # Opponent (0) threatens up-right diagonal win at col 3 (row 2)
            (
                "up_right_diag",
                [
                    (0, 0),
                    (1, 1), (1, 0),
                    (2, 0), (2, 1), (2, 0),
                    (3, 1), (3, 1), (3, 0),
                ],
                3,
            ),
            # Opponent (0) threatens down-right diagonal win at col 3 (row 5)
            (
                "down_right_diag",
                [
                    (0, 1), (0, 0), (0, 1), (0, 0),
                    (1, 0), (1, 1), (1, 0),
                    (2, 1), (2, 0),
                ],
                3,
            ),
        ]

        for label, drops, expected_col in cases:
            board = self._build_board(drops)
            self.assertEqual(cf.winner(board), (None, []), f"Bad setup for {label}")
            # Confirm AI has no immediate win and opponent truly threatens expected_col.
            for col in cf.legal_columns(board):
                next_b, _ = cf.drop(board, col, 1)
                self.assertIsNone(cf.winner(next_b)[0], f"Setup {label} gave AI a win in col {col}")
            opp_win_board, _ = cf.drop(board, expected_col, 0)
            self.assertEqual(cf.winner(opp_win_board)[0], 0, f"Setup {label} not an immediate threat")

            move = cf.choose_ai_move(board, ai_player=1, difficulty=common.HARD)
            self.assertEqual(move, expected_col, f"Hard AI failed to block {label} threat")

    def test_ai_always_legal_and_board_unchanged_by_search(self):
        # Almost-full board with only column 5 open.
        almost_full = _make_full_draw_board()
        almost_full[0][5] = cf.EMPTY

        boards = [
            cf.new_board(),
            self._build_board([(3, 0), (3, 1), (2, 0), (4, 1), (2, 0), (5, 1)]),
            almost_full,
        ]

        for board in boards:
            legal = cf.legal_columns(board)
            snapshot = cf.copy_board(board)

            # Easy AI
            move_easy = cf.choose_ai_move(board, 1, common.EASY)
            self.assertIn(move_easy, legal)
            self.assertEqual(board, snapshot)

            # Hard AI with tight stop
            deadline = time.monotonic() + 0.12
            move_hard = cf.choose_ai_move(
                board, 1, common.HARD, stop=lambda: time.monotonic() >= deadline
            )
            self.assertIn(move_hard, legal)
            self.assertEqual(board, snapshot)

            # Immediate stop fallback must still return a legal move and leave board untouched.
            move_fallback = cf.choose_ai_move(board, 1, common.HARD, stop=lambda: True)
            self.assertIn(move_fallback, legal)
            self.assertEqual(board, snapshot)

            # Direct alpha_beta call (normal and interrupted) leaves board untouched.
            score, col = cf.alpha_beta(board, 3, -cf.INF, cf.INF, True, 1)
            self.assertIn(col, legal)
            self.assertIsInstance(score, int)
            self.assertEqual(board, snapshot)

            counter = [0]

            def stop_after_ten():
                counter[0] += 1
                return counter[0] > 10

            try:
                cf.alpha_beta(board, 5, -cf.INF, cf.INF, True, 1, stop=stop_after_ten)
            except common.SearchStopped:
                pass
            self.assertEqual(board, snapshot)

    def test_alpha_beta_equals_plain_minimax_at_low_depth(self):
        boards = [
            cf.new_board(),
            self._build_board([(3, 0), (2, 1), (3, 0), (4, 1)]),
            self._build_board([(0, 0), (1, 0), (2, 0), (3, 1), (4, 1)]),
            self._build_board([(3, 1), (3, 0), (2, 1), (2, 0), (4, 1), (5, 0), (1, 1)]),
        ]

        for idx, board in enumerate(boards):
            for depth in (1, 2, 3):
                ab_score, ab_col = cf.alpha_beta(board, depth, -cf.INF, cf.INF, True, 1)
                mm_score, mm_col = _plain_minimax(board, depth, True, 1)
                self.assertEqual(
                    ab_score,
                    mm_score,
                    f"Score mismatch on board {idx} at depth {depth}",
                )
                self.assertEqual(
                    ab_col,
                    mm_col,
                    f"Move mismatch on board {idx} at depth {depth}",
                )


class TestConnectFourGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def _finish_fall(self, game, surface, max_steps=120):
        """Step update/draw until any falling disc finishes landing."""
        for _ in range(max_steps):
            if game.falling is None:
                return
            game.update(0.02)
            game.draw(surface)
        self.fail("Falling disc animation did not finish in time")

    def test_two_player_full_round_animation_restart_and_close(self):
        surface = pygame.Surface((common.WIDTH, common.HEIGHT))
        game = cf.Game(common.MODE_2P, common.EASY)
        game.draw(surface)

        # Hover over column 3 updates hover_col and draws ghost/landing cleanly.
        col3_pos = game.cell_center(2, 3)
        game.handle_event(_mouse_move(col3_pos))
        self.assertEqual(game.hover_col, 3)
        game.draw(surface)

        # Click column 3 to start a falling disc, verify acceleration + bounce,
        # and verify clicks are ignored while animating.
        game.handle_event(_left_click(col3_pos))
        self.assertIsNotNone(game.falling)

        saw_acceleration = False
        saw_bounce = False
        prev_vy = 0.0
        for _ in range(120):
            if game.falling is None:
                break
            # Clicking another column mid-fall must be ignored.
            game.handle_event(_left_click(game.cell_center(2, 0)))
            game.update(0.02)
            game.draw(surface)
            if game.falling is not None:
                if game.falling["vy"] > prev_vy and not game.falling["bounced"]:
                    saw_acceleration = True
                if game.falling["bounced"]:
                    saw_bounce = True
                prev_vy = game.falling["vy"]

        self.assertTrue(saw_acceleration)
        self.assertTrue(saw_bounce)
        self.assertIsNone(game.falling)
        self.assertEqual(game.board[5][3], 0)
        self.assertIs(game.board[5][0], cf.EMPTY)  # Ignored mid-fall click
        self.assertEqual(game.current, 1)

        # Finish a horizontal win for Player 1 across cols 3, 2, 1, 0.
        # Player 1 already has (5, 3); sequence: P2->6, P1->2, P2->6, P1->1, P2->6, P1->0.
        for col in (6, 2, 6, 1, 6, 0):
            game.handle_event(_left_click(game.cell_center(2, col)))
            self._finish_fall(game, surface)

        self.assertTrue(game.over)
        self.assertEqual(game.winner, 0)
        self.assertEqual(len(game.win_cells), 4)
        self.assertEqual(set(game.win_cells), {(5, 0), (5, 1), (5, 2), (5, 3)})
        self.assertEqual(game.scores, [1, 0, 0])

        # Advance past WINNER_DELAY so the winner screen appears and draws cleanly.
        for _ in range(25):
            game.update(0.04)
            game.draw(surface)
        self.assertTrue(game.winner_screen_visible())

        # Click the overlay Restart button: board clears, scores persist.
        game.handle_event(_left_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.scores, [1, 0, 0])
        self.assertEqual(game.board, cf.new_board())
        self.assertEqual(game.win_cells, [])
        game.draw(surface)

        game.close()

    def test_full_column_click_refused_and_last_disc_win_in_game(self):
        surface = pygame.Surface((common.WIDTH, common.HEIGHT))
        game = cf.Game(common.MODE_2P, common.EASY)

        # Fill column 0 with 6 alternating discs.
        for _ in range(6):
            game.handle_event(_left_click(game.cell_center(2, 0)))
            self._finish_fall(game, surface)
        self.assertNotIn(0, cf.legal_columns(game.board))

        # Clicking full column 0 must not start a drop or change turns.
        turn_before = game.current
        game.handle_event(_left_click(game.cell_center(2, 0)))
        self.assertIsNone(game.falling)
        self.assertEqual(game.current, turn_before)

        # Test winning on the very last (42nd) disc inside Game: must be a win, not draw.
        game.restart()
        board = _make_full_draw_board()
        board[0][0] = 0
        board[0][1] = 0
        board[0][2] = 0
        board[0][3] = cf.EMPTY
        board[0][4] = 1
        game.board = board
        game.current = 0

        game.handle_event(_left_click(game.cell_center(0, 3)))
        self._finish_fall(game, surface)
        self.assertTrue(game.over)
        self.assertEqual(game.winner, 0)
        self.assertEqual(game.scores, [1, 0, 0])
        game.close()

    def test_vs_ai_full_round_restart_and_close(self):
        surface = pygame.Surface((common.WIDTH, common.HEIGHT))
        game = cf.Game(common.MODE_AI, common.EASY)
        game.draw(surface)

        # Play a full vs AI round to the winner screen using real clicks and AIWorker.
        deadline = time.monotonic() + 12.0
        while not game.over and time.monotonic() < deadline:
            if game.falling is not None:
                game.update(0.03)
                game.draw(surface)
            elif game.is_ai_turn():
                game.update(0.02)
                game.draw(surface)
                time.sleep(0.005)
            else:
                legal = cf.ordered_legal_columns(game.board)
                self.assertTrue(legal)
                col = legal[0]
                game.handle_event(_mouse_move(game.cell_center(2, col)))
                game.handle_event(_left_click(game.cell_center(2, col)))
                game.draw(surface)

        self.assertTrue(game.over, "vs AI round did not finish within time limit")
        self.assertEqual(sum(game.scores), 1)

        # Step until winner screen is visible and render it.
        for _ in range(25):
            game.update(0.04)
            game.draw(surface)
        self.assertTrue(game.winner_screen_visible())

        # Restart keeps scores and resets board.
        scores_before = list(game.scores)
        game.restart()
        self.assertFalse(game.over)
        self.assertEqual(game.scores, scores_before)
        self.assertEqual(game.board, cf.new_board())
        game.draw(surface)
        game.close()

    def test_ai_worker_update_speed_restart_and_close_while_thinking(self):
        surface = pygame.Surface((common.WIDTH, common.HEIGHT))
        game = cf.Game(common.MODE_AI, common.HARD)

        # Human drops in column 3, then let disc land so Hard AI starts thinking.
        game.handle_event(_left_click(game.cell_center(2, 3)))
        self._finish_fall(game, surface)
        self.assertTrue(game.is_ai_turn())

        # First update launches the background Hard AI search and must return < 50 ms.
        t0 = time.monotonic()
        game.update(0.016)
        first_dt = time.monotonic() - t0
        self.assertLess(first_dt, 0.05, f"update() took {first_dt:.3f}s when starting AI")
        self.assertTrue(game.ai.busy)

        # Subsequent updates while thinking must also return quickly (< 50 ms),
        # and human board clicks must be ignored while AI is thinking.
        for _ in range(5):
            game.handle_event(_left_click(game.cell_center(2, 0)))
            self.assertIsNone(game.falling)
            t0 = time.monotonic()
            game.update(0.016)
            step_dt = time.monotonic() - t0
            self.assertLess(step_dt, 0.05, f"update() blocked for {step_dt:.3f}s during AI search")
            game.draw(surface)

        # Restart while AI is thinking must cancel immediately and reset cleanly.
        t0 = time.monotonic()
        game.restart()
        restart_dt = time.monotonic() - t0
        self.assertLess(restart_dt, 0.05)
        self.assertFalse(game.ai.busy)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.board, cf.new_board())

        # Trigger another Hard AI search, then test close() while AI is thinking.
        game.handle_event(_left_click(game.cell_center(2, 3)))
        self._finish_fall(game, surface)
        game.update(0.016)
        self.assertTrue(game.ai.busy)

        t0 = time.monotonic()
        game.close()
        close_dt = time.monotonic() - t0
        self.assertLess(close_dt, 0.05)
        self.assertFalse(game.ai.busy)


class TestConnectFourRedesign(unittest.TestCase):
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
        game = cf.Game(common.MODE_2P, common.EASY)
        targets = game.keyboard_targets()
        self.assertEqual(len(targets), 1)
        self.assertEqual(len(targets[0]), cf.COLS)

        # Activate cursor on col 0, move right twice to col 2, then press Enter to drop.
        for key in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RETURN):
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": 0}))
            game.draw(self.surface)

        self.assertIsNotNone(game.falling)
        self.assertEqual(game.falling["col"], 2)
        for _ in range(120):
            if game.falling is None:
                break
            game.update(0.02)
            game.draw(self.surface)
        self.assertIsNone(game.falling)
        self.assertEqual(game.board[5][2], 0)
        self.assertEqual(game.current, 1)
        game.close()

    def test_theme_rebuild_and_reduced_motion(self):
        import motion

        game = cf.Game(common.MODE_2P, common.EASY)
        game.draw(self.surface)
        midnight_front = game.board_front

        common.set_theme("contrast")
        game.draw(self.surface)
        self.assertIsNot(game.board_front, midnight_front)
        self.assertEqual(game._board_theme, "contrast")

        # Under reduced motion, falling disc drops directly without bouncing.
        motion.set_reduced(True)
        game.handle_event(_left_click(game.cell_center(0, 3)))
        self.assertIsNotNone(game.falling)
        saw_bounce = False
        for _ in range(120):
            if game.falling is None:
                break
            game.update(0.02)
            if game.falling is not None and game.falling["bounced"]:
                saw_bounce = True
            game.draw(self.surface)
        self.assertFalse(saw_bounce)
        self.assertEqual(game.board[5][3], 0)
        game.close()


if __name__ == "__main__":
    unittest.main()
