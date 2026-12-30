"""Unit and UI integration tests for draughts.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import time
import unittest
import pygame
import common
import sounds
import draughts


def _left_click(pos):
    """Build a synthetic left mouse button click at pixel position pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _empty_board():
    """Return an empty 8x8 draughts board."""
    return [[draughts.EMPTY for _ in range(8)] for _ in range(8)]


def _plain_minimax(board, depth, maximizing, ai_player):
    """Unpruned reference minimax used to verify alpha_beta returns identical scores."""
    turn = ai_player if maximizing else (1 - ai_player)
    moves = draughts.get_legal_moves(board, turn)
    if not moves:
        return (-draughts.WIN_SCORE - depth) if maximizing else (draughts.WIN_SCORE + depth)
    if depth == 0:
        return draughts.evaluate_board(board, ai_player)

    if maximizing:
        best = -draughts.INF
        for move in moves:
            val = _plain_minimax(draughts.apply_move(board, move), depth - 1, False, ai_player)
            if val > best:
                best = val
        return best

    best = draughts.INF
    for move in moves:
        val = _plain_minimax(draughts.apply_move(board, move), depth - 1, True, ai_player)
        if val < best:
            best = val
    return best


def _finish_animation(game, surface=None):
    """Advance game.update() in normal frame steps until no piece is animating."""
    steps = 0
    while game._is_animating():
        game.update(0.05)
        if surface is not None:
            game.draw(surface)
        steps += 1
        if steps > 100:
            raise AssertionError("Animation did not finish")


def _click_move(game, move, surface=None):
    """Drive a full human move (including multi-jumps) using synthetic clicks."""
    start_px = game._square_center(move[0])
    game.handle_event(_left_click(start_px))
    if surface is not None:
        game.draw(surface)

    for target_sq in move[1:]:
        target_px = game._square_center(target_sq)
        game.handle_event(_left_click(target_px))
        _finish_animation(game, surface=surface)


class TestDraughtsRules(unittest.TestCase):
    """Tests for English draughts rules without needing a display."""

    def test_opening_has_seven_moves_and_valid_setup(self):
        board = draughts.create_board()
        self.assertEqual(draughts.count_pieces(board, 0), 12)
        self.assertEqual(draughts.count_pieces(board, 1), 12)

        # All pieces sit strictly on dark squares.
        for r in range(8):
            for c in range(8):
                if not draughts.is_dark_square(r, c):
                    self.assertEqual(board[r][c], draughts.EMPTY)

        p1_moves = draughts.get_legal_moves(board, 0)
        p2_moves = draughts.get_legal_moves(board, 1)
        self.assertEqual(len(p1_moves), 7)
        self.assertEqual(len(p2_moves), 7)
        for move in p1_moves:
            self.assertEqual(len(move), 2)
            self.assertFalse(draughts.is_capture_move(move))
            self.assertEqual(move[1][0], move[0][0] - 1)

    def test_forced_capture(self):
        board = _empty_board()
        board[5][2] = draughts.P1_MAN
        board[5][6] = draughts.P1_MAN  # Has simple moves, no capture
        board[4][3] = draughts.P2_MAN  # Can be captured by (5, 2) -> (3, 4)

        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(moves, [[(5, 2), (3, 4)]])

        # When a second piece can also capture, both captures are allowed.
        board[4][5] = draughts.P2_MAN
        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(len(moves), 2)
        self.assertIn([(5, 2), (3, 4)], moves)
        self.assertIn([(5, 6), (3, 4)], moves)

    def test_men_never_capture_backwards(self):
        # Player 1 man moves up only, so enemies behind (row + 1) cannot be jumped.
        board = _empty_board()
        board[3][4] = draughts.P1_MAN
        board[4][3] = draughts.P2_MAN
        board[4][5] = draughts.P2_MAN
        p1_moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(sorted(p1_moves), [[(3, 4), (2, 3)], [(3, 4), (2, 5)]])
        for move in p1_moves:
            self.assertFalse(draughts.is_capture_move(move))

        # Player 2 man moves down only, so enemies behind (row - 1) cannot be jumped.
        board2 = _empty_board()
        board2[4][3] = draughts.P2_MAN
        board2[3][2] = draughts.P1_MAN
        board2[3][4] = draughts.P1_MAN
        p2_moves = draughts.get_legal_moves(board2, 1)
        self.assertEqual(sorted(p2_moves), [[(4, 3), (5, 2)], [(4, 3), (5, 4)]])
        for move in p2_moves:
            self.assertFalse(draughts.is_capture_move(move))

    def test_kings_move_and_capture_one_step_all_four_diagonals(self):
        board = _empty_board()
        board[4][3] = draughts.P1_KING
        moves = draughts.get_legal_moves(board, 0)
        expected = [
            [(4, 3), (3, 2)],
            [(4, 3), (3, 4)],
            [(4, 3), (5, 2)],
            [(4, 3), (5, 4)],
        ]
        self.assertEqual(sorted(moves), sorted(expected))

        # Surround the king with four enemies; all four diagonal captures are legal.
        board[3][2] = draughts.P2_MAN
        board[3][4] = draughts.P2_MAN
        board[5][2] = draughts.P2_MAN
        board[5][4] = draughts.P2_MAN
        captures = draughts.get_legal_moves(board, 0)
        expected_caps = [
            [(4, 3), (2, 1)],
            [(4, 3), (2, 5)],
            [(4, 3), (6, 1)],
            [(4, 3), (6, 5)],
        ]
        self.assertEqual(sorted(captures), sorted(expected_caps))

    def test_double_and_triple_jumps(self):
        # Double jump: (6, 1) -> (4, 3) -> (2, 5).
        board = _empty_board()
        board[6][1] = draughts.P1_MAN
        board[5][2] = draughts.P2_MAN
        board[3][4] = draughts.P2_MAN

        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(moves, [[(6, 1), (4, 3), (2, 5)]])
        after = draughts.apply_move(board, moves[0])
        self.assertEqual(after[6][1], draughts.EMPTY)
        self.assertEqual(after[5][2], draughts.EMPTY)
        self.assertEqual(after[3][4], draughts.EMPTY)
        self.assertEqual(after[2][5], draughts.P1_MAN)

        # Triple jump: (6, 1) -> (4, 3) -> (2, 5) -> (0, 3), ending with crowning.
        board[1][4] = draughts.P2_MAN
        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(moves, [[(6, 1), (4, 3), (2, 5), (0, 3)]])
        after = draughts.apply_move(board, moves[0])
        self.assertEqual(draughts.count_pieces(after, 1), 0)
        self.assertEqual(after[0][3], draughts.P1_KING)

    def test_branching_jumps(self):
        board = _empty_board()
        board[5][2] = draughts.P1_MAN
        board[4][3] = draughts.P2_MAN
        board[2][3] = draughts.P2_MAN
        board[2][5] = draughts.P2_MAN

        moves = draughts.get_legal_moves(board, 0)
        expected = [
            [(5, 2), (3, 4), (1, 2)],
            [(5, 2), (3, 4), (1, 6)],
        ]
        self.assertEqual(sorted(moves), sorted(expected))

    def test_jump_must_be_completed(self):
        board = _empty_board()
        board[5][0] = draughts.P1_MAN
        board[4][1] = draughts.P2_MAN
        board[2][3] = draughts.P2_MAN

        moves = draughts.get_legal_moves(board, 0)
        self.assertNotIn([(5, 0), (3, 2)], moves)
        self.assertEqual(moves, [[(5, 0), (3, 2), (1, 4)]])

    def test_piece_cannot_be_jumped_twice_in_one_move(self):
        # Diamond of 4 enemy pieces around a king: king can jump all 4 in a loop
        # back to its starting square, but never jump the same piece twice.
        board = _empty_board()
        board[4][3] = draughts.P1_KING
        board[3][2] = draughts.P2_MAN
        board[1][2] = draughts.P2_MAN
        board[1][4] = draughts.P2_MAN
        board[3][4] = draughts.P2_MAN

        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(len(moves), 2)  # Clockwise and counter-clockwise 4-jumps
        for move in moves:
            self.assertEqual(len(move), 5)
            self.assertEqual(move[0], (4, 3))
            self.assertEqual(move[-1], (4, 3))
            jumped = [
                ((move[i][0] + move[i + 1][0]) // 2, (move[i][1] + move[i + 1][1]) // 2)
                for i in range(len(move) - 1)
            ]
            self.assertEqual(len(jumped), len(set(jumped)))
            after = draughts.apply_move(board, move)
            self.assertEqual(draughts.count_pieces(after, 1), 0)
            self.assertEqual(after[4][3], draughts.P1_KING)

    def test_crowning_ends_the_turn(self):
        # P1 man jumps to row 0 where a king would have another jump over (1, 4).
        board = _empty_board()
        board[2][1] = draughts.P1_MAN
        board[1][2] = draughts.P2_MAN
        board[1][4] = draughts.P2_MAN

        moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(moves, [[(2, 1), (0, 3)]])
        after = draughts.apply_move(board, moves[0])
        self.assertEqual(after[0][3], draughts.P1_KING)
        self.assertEqual(after[1][4], draughts.P2_MAN)

        # An existing king on the same square DOES continue jumping.
        board[2][1] = draughts.P1_KING
        king_moves = draughts.get_legal_moves(board, 0)
        self.assertEqual(king_moves, [[(2, 1), (0, 3), (2, 5)]])

        # Same crowning stop rule for P2 man reaching row 7.
        board2 = _empty_board()
        board2[5][2] = draughts.P2_MAN
        board2[6][3] = draughts.P1_MAN
        board2[6][5] = draughts.P1_MAN
        p2_moves = draughts.get_legal_moves(board2, 1)
        self.assertEqual(p2_moves, [[(5, 2), (7, 4)]])
        after2 = draughts.apply_move(board2, p2_moves[0])
        self.assertEqual(after2[7][4], draughts.P2_KING)
        self.assertEqual(after2[6][5], draughts.P1_MAN)

    def test_win_by_no_pieces(self):
        board = _empty_board()
        board[4][3] = draughts.P1_KING
        self.assertEqual(draughts.get_winner(board, 1), 0)
        self.assertEqual(draughts.check_game_result(board, 1), ("win", 0))
        self.assertIsNone(draughts.get_winner(board, 0))

    def test_win_by_no_moves(self):
        # P1 man is trapped in the bottom-left corner with both diagonal squares blocked.
        board = _empty_board()
        board[7][0] = draughts.P1_MAN
        board[6][1] = draughts.P2_MAN
        board[5][2] = draughts.P2_MAN

        self.assertEqual(draughts.count_pieces(board, 0), 1)
        self.assertEqual(draughts.get_legal_moves(board, 0), [])
        self.assertEqual(draughts.get_winner(board, 0), 1)
        self.assertEqual(draughts.check_game_result(board, 0), ("win", 1))

    def test_repetition_draw(self):
        board = _empty_board()
        board[4][3] = draughts.P1_KING
        board[0][1] = draughts.P2_KING
        key0 = draughts.position_key(board, 0)
        key1 = draughts.position_key(board, 1)
        self.assertNotEqual(key0, key1)

        counts = {key0: 2}
        self.assertFalse(draughts.is_draw(counts, key0, 0))
        self.assertEqual(draughts.check_game_result(board, 0, counts, 0), (None, None))

        counts[key0] = 3
        self.assertTrue(draughts.is_draw(counts, key0, 0))
        self.assertEqual(draughts.check_game_result(board, 0, counts, 0), ("draw", None))

    def test_forty_move_draw(self):
        board = _empty_board()
        board[4][3] = draughts.P1_KING
        board[0][1] = draughts.P2_KING

        self.assertFalse(draughts.is_draw({}, draughts.position_key(board, 0), 79))
        self.assertTrue(draughts.is_draw({}, draughts.position_key(board, 0), 80))
        self.assertEqual(draughts.check_game_result(board, 0, {}, 80), ("draw", None))


class TestDraughtsAI(unittest.TestCase):
    """Tests for evaluation, alpha-beta equivalence, and AI move selection."""

    def _sample_positions(self):
        """Return several diverse (board, player) positions for AI testing."""
        positions = []

        # 1. Starting board.
        positions.append((draughts.create_board(), 1))

        # 2. Tactical midgame with capture choice.
        b2 = _empty_board()
        b2[1][2] = draughts.P2_MAN
        b2[2][1] = draughts.P2_MAN
        b2[3][2] = draughts.P1_MAN
        b2[5][4] = draughts.P1_MAN
        b2[5][0] = draughts.P1_MAN
        positions.append((b2, 1))

        # 3. King endgame.
        b3 = _empty_board()
        b3[2][3] = draughts.P2_KING
        b3[4][5] = draughts.P1_KING
        b3[6][1] = draughts.P1_MAN
        b3[1][6] = draughts.P2_MAN
        positions.append((b3, 1))

        # 4. Position where Player 1 is to move with multiple options.
        b4 = _empty_board()
        b4[5][2] = draughts.P1_MAN
        b4[5][4] = draughts.P1_MAN
        b4[2][3] = draughts.P2_MAN
        b4[2][5] = draughts.P2_MAN
        positions.append((b4, 0))

        # 5. Forced branching jump.
        b5 = _empty_board()
        b5[1][2] = draughts.P2_MAN
        b5[2][3] = draughts.P1_MAN
        b5[4][3] = draughts.P1_MAN
        b5[4][5] = draughts.P1_MAN
        b5[6][1] = draughts.P1_MAN
        positions.append((b5, 1))

        return positions

    def test_ai_always_returns_legal_move_without_mutating_board(self):
        for board, player in self._sample_positions():
            snapshot = draughts.copy_board(board)
            legal = draughts.get_legal_moves(board, player)

            for diff in (common.EASY, common.HARD):
                deadline = time.monotonic() + 0.15
                move = draughts.choose_ai_move(
                    board, player, diff, stop=lambda d=deadline: time.monotonic() >= d
                )
                self.assertIn(move, legal)
                self.assertEqual(board, snapshot)

    def test_ai_takes_obvious_double_jump(self):
        # AI (Player 2) can take a single jump from (1, 0) OR a double jump from (1, 4).
        board = _empty_board()
        board[1][0] = draughts.P2_MAN
        board[2][1] = draughts.P1_MAN  # Single jump: (1, 0) -> (3, 2)

        board[1][4] = draughts.P2_MAN
        board[2][5] = draughts.P1_MAN
        board[4][5] = draughts.P1_MAN  # Double jump: (1, 4) -> (3, 6) -> (5, 4)

        board[7][0] = draughts.P1_MAN  # Extra piece so game continues cleanly

        double_jump = [(1, 4), (3, 6), (5, 4)]
        for diff in (common.EASY, common.HARD):
            deadline = time.monotonic() + 0.3
            move = draughts.choose_ai_move(
                board, 1, diff, stop=lambda d=deadline: time.monotonic() >= d
            )
            self.assertEqual(move, double_jump)

    def test_alpha_beta_matches_plain_minimax(self):
        for idx, (board, player) in enumerate(self._sample_positions()):
            max_depth = 3 if idx == 0 else 4
            for depth in range(1, max_depth + 1):
                for maximizing in (True, False):
                    ai_player = player if maximizing else (1 - player)
                    expected = _plain_minimax(board, depth, maximizing, ai_player)
                    actual = draughts.alpha_beta(
                        board, depth, -draughts.INF, draughts.INF, maximizing, ai_player
                    )
                    self.assertEqual(
                        actual,
                        expected,
                        f"Mismatch on pos {idx}, depth {depth}, max={maximizing}",
                    )

    def test_ai_returns_legal_fallback_when_stopped_immediately(self):
        board = draughts.create_board()
        legal = draughts.get_legal_moves(board, 1)
        move = draughts.choose_ai_move(board, 1, common.HARD, stop=lambda: True)
        self.assertIn(move, legal)


class TestDraughtsGameUI(unittest.TestCase):
    """Integration tests driving the real Game class with synthetic pygame events."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        self.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def test_interactive_branching_multijump_and_click_blocking(self):
        game = draughts.Game(common.MODE_2P, common.EASY)
        # Set up a branching double jump for Player 1 and an extra P1 piece.
        board = _empty_board()
        board[5][2] = draughts.P1_MAN
        board[6][7] = draughts.P1_MAN
        board[4][3] = draughts.P2_MAN
        board[2][3] = draughts.P2_MAN
        board[2][5] = draughts.P2_MAN
        board[0][7] = draughts.P2_MAN
        game.board = board
        game.turn_moves = draughts.get_legal_moves(game.board, 0)
        game._update_status_message()

        # Forced capture message is shown and only the capturing piece is movable.
        self.assertIn("Forced capture", game.message)
        self.assertEqual(game._movable_squares(), {(5, 2)})

        # Clicking the non-capturing piece does not select it.
        game.handle_event(_left_click(game._square_center((6, 7))))
        self.assertIsNone(game.selected)

        # Select the capturing piece and click the first jump target (3, 4).
        game.handle_event(_left_click(game._square_center((5, 2))))
        self.assertEqual(game.selected, (5, 2))
        self.assertEqual(set(game._current_target_map().keys()), {(3, 4)})
        game.draw(self.surface)

        game.handle_event(_left_click(game._square_center((3, 4))))
        self.assertTrue(game._is_animating())

        # Clicks during animation are ignored.
        game.handle_event(_left_click(game._square_center((1, 6))))
        self.assertEqual(game.board[2][5], draughts.P2_MAN)

        # Finish first hop: jumped piece at (4, 3) disappears, turn stays on Player 1.
        _finish_animation(game, self.surface)
        self.assertEqual(game.board[4][3], draughts.EMPTY)
        self.assertEqual(game.board[3][4], draughts.P1_MAN)
        self.assertEqual(game.current, 0)
        self.assertTrue(game.locked_multi_jump)
        self.assertEqual(game.selected, (3, 4))

        # Both branches (1, 2) and (1, 6) are selectable.
        self.assertEqual(set(game._current_target_map().keys()), {(1, 2), (1, 6)})
        game.draw(self.surface)

        # Trying to click another piece while locked mid-multi-jump is ignored.
        game.handle_event(_left_click(game._square_center((6, 7))))
        self.assertEqual(game.selected, (3, 4))

        # Click the right branch (1, 6) to complete the double jump.
        game.handle_event(_left_click(game._square_center((1, 6))))
        _finish_animation(game, self.surface)
        self.assertEqual(game.board[2][5], draughts.EMPTY)
        self.assertEqual(game.board[1][6], draughts.P1_MAN)
        self.assertEqual(game.board[2][3], draughts.P2_MAN)
        self.assertEqual(game.current, 1)
        self.assertFalse(game.locked_multi_jump)
        game.close()

    def test_2p_whole_round_to_winner_restart_and_close(self):
        game = draughts.Game(common.MODE_2P, common.EASY)
        game.draw(self.surface)

        # Play a complete real game from the opening using synthetic clicks.
        # Player 1 uses depth-1 evaluation; Player 2 picks the first legal move.
        turn_limit = 200
        for _ in range(turn_limit):
            if game.over:
                break
            moves = draughts.get_legal_moves(game.board, game.current)
            self.assertTrue(moves)
            if game.current == 0:
                move = draughts.choose_ai_move(game.board, 0, common.EASY)
            else:
                move = moves[-1]
            _click_move(game, move, self.surface)

        self.assertTrue(game.over, "2P game should finish within turn limit")
        self.assertFalse(game.winner_screen_visible())

        # Advance past WINNER_DELAY and render the winner screen.
        for _ in range(20):
            game.update(0.05)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        expected_scores = list(game.scores)
        self.assertEqual(sum(expected_scores), 1)

        # Restart via synthetic click on the winner overlay Restart button.
        game.handle_event(_left_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.scores, expected_scores)
        self.assertEqual(draughts.count_pieces(game.board, 0), 12)
        self.assertEqual(draughts.count_pieces(game.board, 1), 12)
        game.draw(self.surface)
        game.close()

    def test_ai_whole_round_to_winner_restart_and_close(self):
        game = draughts.Game(common.MODE_AI, common.EASY)
        game.draw(self.surface)

        # Play a full real round against the Easy AI until win or draw.
        turn_limit = 250
        for _ in range(turn_limit):
            if game.over:
                break
            if game.current == 0:
                moves = draughts.get_legal_moves(game.board, 0)
                self.assertTrue(moves)
                _click_move(game, moves[0], self.surface)
            else:
                # Let the real AIWorker search and animate its move.
                deadline = time.monotonic() + 5.0
                while game.current == 1 and not game.over:
                    game.update(0.05)
                    game.draw(self.surface)
                    if time.monotonic() > deadline:
                        self.fail("Timed out waiting for AI turn to complete")
                    if game.ai.busy:
                        time.sleep(0.005)

        self.assertTrue(game.over, "vs AI round should finish cleanly")
        for _ in range(20):
            game.update(0.05)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        saved_scores = list(game.scores)
        self.assertEqual(sum(saved_scores), 1)

        # Click side-panel Restart button and verify reset keeps scores.
        game.handle_event(_left_click(game.restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.current, 0)
        self.assertEqual(game.scores, saved_scores)
        self.assertEqual(draughts.count_pieces(game.board, 0), 12)
        self.assertEqual(draughts.count_pieces(game.board, 1), 12)
        game.close()

    def test_game_repetition_draw_through_clicks(self):
        game = draughts.Game(common.MODE_2P, common.EASY)
        board = _empty_board()
        board[7][0] = draughts.P1_KING
        board[0][7] = draughts.P2_KING
        game.board = board
        game.position_counts = {draughts.position_key(game.board, 0): 1}
        game.turn_moves = draughts.get_legal_moves(game.board, 0)

        # Repeat the exact same starting position twice more (total 3 occurrences).
        for _ in range(2):
            _click_move(game, [(7, 0), (6, 1)])
            _click_move(game, [(0, 7), (1, 6)])
            _click_move(game, [(6, 1), (7, 0)])
            _click_move(game, [(1, 6), (0, 7)])

        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertEqual(game.scores, [0, 0, 1])
        game.close()

    def test_game_forty_move_draw_through_clicks(self):
        game = draughts.Game(common.MODE_2P, common.EASY)
        p1_loop = [(6, 1), (5, 0), (4, 1), (5, 2), (4, 3), (5, 4), (6, 5), (7, 4), (6, 3), (7, 2)]
        p2_loop = [(0, 5), (1, 4), (2, 5), (3, 6), (2, 7), (1, 6)]

        board = _empty_board()
        board[p1_loop[0][0]][p1_loop[0][1]] = draughts.P1_KING
        board[p2_loop[0][0]][p2_loop[0][1]] = draughts.P2_KING
        game.board = board
        game.position_counts = {draughts.position_key(game.board, 0): 1}
        game.turn_moves = draughts.get_legal_moves(game.board, 0)

        # Two simple disjoint cycles of lengths 10 and 6 (lcm = 30 full moves):
        # no position reaches 3 occurrences before 80 half-moves (40 moves each).
        p1_idx = 0
        p2_idx = 0
        for ply in range(80):
            self.assertFalse(game.over, f"Ended early at ply {ply}: {game.message}")
            if game.current == 0:
                nxt = (p1_idx + 1) % len(p1_loop)
                _click_move(game, [p1_loop[p1_idx], p1_loop[nxt]])
                p1_idx = nxt
            else:
                nxt = (p2_idx + 1) % len(p2_loop)
                _click_move(game, [p2_loop[p2_idx], p2_loop[nxt]])
                p2_idx = nxt

        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertIn("40-move", game.message)
        game.close()

    def test_update_fast_and_restart_and_close_while_ai_thinking(self):
        game = draughts.Game(common.MODE_AI, common.HARD)

        # Player 1 makes an opening move so it becomes Hard AI's turn.
        opening_move = draughts.get_legal_moves(game.board, 0)[0]
        _click_move(game, opening_move, self.surface)
        self.assertEqual(game.current, 1)

        # First update launches the Hard AI search in the background thread.
        t0 = time.monotonic()
        game.update(0.016)
        start_elapsed = time.monotonic() - t0
        self.assertLess(start_elapsed, 0.05)
        self.assertTrue(game.ai.busy)

        # Polling update() while AI is thinking must stay well under 50 ms.
        for _ in range(5):
            t1 = time.monotonic()
            game.update(0.016)
            elapsed = time.monotonic() - t1
            self.assertLess(elapsed, 0.05)
            game.draw(self.surface)

        # Board clicks are ignored while AI is thinking.
        game.handle_event(_left_click(game._square_center((5, 2))))
        self.assertIsNone(game.selected)

        # Restart while AI is thinking cancels immediately and resets cleanly.
        t2 = time.monotonic()
        game.restart()
        self.assertLess(time.monotonic() - t2, 0.05)
        self.assertFalse(game.ai.busy)
        self.assertEqual(game.current, 0)
        self.assertEqual(draughts.count_pieces(game.board, 0), 12)

        # Trigger Hard AI thinking again, then test close() while busy.
        opening_move = draughts.get_legal_moves(game.board, 0)[0]
        _click_move(game, opening_move, self.surface)
        game.update(0.016)
        self.assertTrue(game.ai.busy)

        t3 = time.monotonic()
        game.close()
        self.assertLess(time.monotonic() - t3, 0.05)
        self.assertFalse(game.ai.busy)

    def test_full_keyboard_move_themes_and_reduced_motion(self):
        import tempfile
        import motion
        import settings

        prev_path = settings.PATH
        prev_theme = common.CURRENT_THEME
        prev_reduced = motion.is_reduced()
        with tempfile.TemporaryDirectory() as tmp:
            settings.PATH = os.path.join(tmp, "settings.json")
            game = draughts.Game(common.MODE_2P, common.EASY)
            try:
                targets = game.keyboard_targets()
                self.assertEqual(len(targets), 8)
                self.assertTrue(all(len(row) == 4 for row in targets))

                # First arrow press activates cursor at row 0, col 0 -> square (0, 1).
                # Move down 5 rows to row 5, col 0 -> square (5, 0) which holds a movable P1 man.
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DOWN}))
                for _ in range(5):
                    game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DOWN}))
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}))
                self.assertEqual(game.selected, (5, 0))

                # Move up one row to row 4 -> square (4, 1), then press Space to move there.
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_UP}))
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_SPACE}))
                _finish_animation(game, self.surface)
                self.assertEqual(game.board[5][0], draughts.EMPTY)
                self.assertEqual(game.board[4][1], draughts.P1_MAN)
                self.assertEqual(game.current, 1)

                # Both themes and reduced motion draw cleanly and rebuild cached boards.
                for theme_name in ("midnight", "contrast"):
                    common.set_theme(theme_name)
                    board_surf = draughts._get_board_surface()
                    self.assertEqual(board_surf.get_size(), common.BOARD_AREA.size)
                    game.draw(self.surface)
                self.assertIsNot(draughts._BOARD_CACHE["midnight"], draughts._BOARD_CACHE["contrast"])

                motion.set_reduced(True)
                game.update(0.016)
                game.draw(self.surface)
            finally:
                game.close()
                common.set_theme(prev_theme)
                motion.set_reduced(prev_reduced)
                settings.PATH = prev_path


if __name__ == "__main__":
    unittest.main()
