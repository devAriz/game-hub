"""Unit and integration tests for chess_game.py."""

import os
import time
import unittest

# Headless SDL setup must happen before importing pygame.
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import chess
import pygame
import common
import sounds
import chess_game


def make_click(pos):
    """Build a synthetic left mouse button down event at pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"button": 1, "pos": pos})


def click_square(game, square):
    """Send a synthetic left click on the center of a chess square."""
    game.handle_event(make_click(chess_game.square_center(square)))


def finish_animations(game, max_steps=12):
    """Advance game.update until any active piece slide animation finishes."""
    for _ in range(max_steps):
        if not game.animations:
            break
        game.update(0.05)


def play_click_move(game, from_sq, to_sq):
    """Select from_sq and click to_sq, then let the slide animation finish."""
    click_square(game, from_sq)
    click_square(game, to_sq)
    finish_animations(game)


def wait_for_ai_move(game, surface=None, timeout=5.0):
    """Pump game.update (and optional draw) until the AI finishes its move."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        game.update(0.05)
        if surface is not None:
            game.draw(surface)
        if not game.is_ai_turn() and not game.ai.busy and not game.animations:
            return True
        if game.over and not game.animations:
            return True
        time.sleep(0.005)
    return False


class TestChessRulesByClicks(unittest.TestCase):
    """Test chess rules by driving the real Game class with synthetic clicks."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.font.init()
        sounds.init()
        cls.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def test_castling_both_sides_by_clicks(self):
        """Clicking king to g1/c1 castles both sides, moving rook and animating both."""
        # White kingside castling.
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
        click_square(game, chess.E1)
        self.assertIn(chess.G1, game.legal_targets)
        click_square(game, chess.G1)
        # Castling should animate both the king and the rook.
        self.assertEqual(len(game.animations), 2)
        finish_animations(game)
        self.assertEqual(game.board.piece_at(chess.G1), chess.Piece(chess.KING, chess.WHITE))
        self.assertEqual(game.board.piece_at(chess.F1), chess.Piece(chess.ROOK, chess.WHITE))
        self.assertIsNone(game.board.piece_at(chess.H1))

        # Black queenside castling in the same game.
        click_square(game, chess.E8)
        self.assertIn(chess.C8, game.legal_targets)
        click_square(game, chess.C8)
        self.assertEqual(len(game.animations), 2)
        finish_animations(game)
        self.assertEqual(game.board.piece_at(chess.C8), chess.Piece(chess.KING, chess.BLACK))
        self.assertEqual(game.board.piece_at(chess.D8), chess.Piece(chess.ROOK, chess.BLACK))
        self.assertIsNone(game.board.piece_at(chess.A8))

        # White queenside castling.
        game2 = chess_game.Game(common.MODE_2P)
        game2.board = chess.Board("r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1")
        click_square(game2, chess.E1)
        self.assertIn(chess.C1, game2.legal_targets)
        click_square(game2, chess.C1)
        self.assertEqual(len(game2.animations), 2)
        finish_animations(game2)
        self.assertEqual(game2.board.piece_at(chess.C1), chess.Piece(chess.KING, chess.WHITE))
        self.assertEqual(game2.board.piece_at(chess.D1), chess.Piece(chess.ROOK, chess.WHITE))
        self.assertIsNone(game2.board.piece_at(chess.A1))
        game.close()
        game2.close()

    def test_castling_refused_through_check(self):
        """Castling is not allowed if the king would cross an attacked square."""
        # Black rook on f8 attacks f1, so White cannot castle kingside.
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("4kr2/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        click_square(game, chess.E1)
        self.assertNotIn(chess.G1, game.legal_targets)
        self.assertIn(chess.C1, game.legal_targets)

        # Clicking g1 must not move the king or rook.
        click_square(game, chess.G1)
        finish_animations(game)
        self.assertEqual(game.board.piece_at(chess.E1), chess.Piece(chess.KING, chess.WHITE))
        self.assertEqual(game.board.piece_at(chess.H1), chess.Piece(chess.ROOK, chess.WHITE))
        self.assertEqual(game.board.turn, chess.WHITE)
        game.close()

    def test_en_passant_by_clicks(self):
        """En passant capture moves the pawn diagonally and removes the passed pawn."""
        game = chess_game.Game(common.MODE_2P)
        play_click_move(game, chess.E2, chess.E4)
        play_click_move(game, chess.A7, chess.A6)
        play_click_move(game, chess.E4, chess.E5)
        play_click_move(game, chess.D7, chess.D5)

        click_square(game, chess.E5)
        self.assertIn(chess.D6, game.legal_targets)
        click_square(game, chess.D6)
        finish_animations(game)

        self.assertEqual(game.board.piece_at(chess.D6), chess.Piece(chess.PAWN, chess.WHITE))
        self.assertIsNone(game.board.piece_at(chess.D5))
        self.assertIsNone(game.board.piece_at(chess.E5))
        game.close()

    def test_promotion_all_four_pieces_and_cancel(self):
        """Promotion picker lets the player pick Q, R, B, N or cancel by clicking away."""
        # First verify clicking outside cancels the promotion without changing the board.
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        click_square(game, chess.A7)
        click_square(game, chess.A8)
        self.assertEqual(game.pending_promotion, (chess.A7, chess.A8))
        game.draw(self.surface)

        # Click far away from the picker (h1).
        click_square(game, chess.H1)
        self.assertIsNone(game.pending_promotion)
        self.assertEqual(game.board.piece_at(chess.A7), chess.Piece(chess.PAWN, chess.WHITE))
        self.assertIsNone(game.board.piece_at(chess.A8))
        self.assertEqual(game.board.turn, chess.WHITE)

        # Now promote to each of the four pieces via the picker buttons.
        for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            game.board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
            game.current = 0
            game.over = False
            click_square(game, chess.A7)
            click_square(game, chess.A8)
            self.assertIsNotNone(game.pending_promotion)
            rects = game.get_promotion_rects()
            self.assertIn(piece_type, rects)
            game.handle_event(make_click(rects[piece_type].center))
            finish_animations(game)
            self.assertIsNone(game.pending_promotion)
            self.assertEqual(game.board.piece_at(chess.A8), chess.Piece(piece_type, chess.WHITE))
            self.assertIsNone(game.board.piece_at(chess.A7))

        game.close()

    def test_fools_mate_full_2p_round_restart_and_close(self):
        """Play Fool's Mate by clicks to winner screen, verify reason, restart, and close."""
        game = chess_game.Game(common.MODE_2P)
        game.draw(self.surface)

        play_click_move(game, chess.F2, chess.F3)
        play_click_move(game, chess.E7, chess.E5)
        play_click_move(game, chess.G2, chess.G4)
        play_click_move(game, chess.D8, chess.H4)

        self.assertTrue(game.over)
        self.assertEqual(game.winner, 1)
        self.assertEqual(game.scores, [0, 1, 0])
        self.assertIn("Checkmate", game.message)

        # Advance timer so the winner screen overlay becomes visible and render it.
        for _ in range(20):
            game.update(0.05)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        # Restart via the overlay Restart button and check scores are preserved.
        game.handle_event(make_click(game.overlay_restart_button.rect.center))
        self.assertFalse(game.over)
        self.assertEqual(game.scores, [0, 1, 0])
        self.assertEqual(game.board.fen(), chess.STARTING_FEN)
        game.draw(self.surface)
        game.close()

    def test_stalemate_by_clicks(self):
        """Reaching stalemate ends the round as a draw with stalemate in the message."""
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("7k/5Q2/5K2/8/8/8/8/8 w - - 0 1")
        play_click_move(game, chess.F7, chess.G6)
        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertIn("stalemate", game.message.lower())
        self.assertEqual(game.scores, [0, 0, 1])
        game.close()

    def test_insufficient_material_by_clicks(self):
        """Capturing the last minor piece leaves King vs King and ends in a draw."""
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("4k3/8/8/8/4n3/4K3/8/8 w - - 0 1")
        play_click_move(game, chess.E3, chess.E4)
        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertIn("insufficient material", game.message.lower())
        game.close()

    def test_threefold_repetition_only_when_really_reached(self):
        """Game does not end on claimable next-move repetition; ends on the real 3rd time."""
        game = chess_game.Game(common.MODE_2P)
        # First cycle back to starting position (2nd occurrence).
        play_click_move(game, chess.G1, chess.F3)
        play_click_move(game, chess.G8, chess.F6)
        play_click_move(game, chess.F3, chess.G1)
        play_click_move(game, chess.F6, chess.G8)
        self.assertFalse(game.over)

        # Almost complete 2nd cycle: Black's NEXT move Ng8 could repeat a 3rd time.
        play_click_move(game, chess.G1, chess.F3)
        play_click_move(game, chess.G8, chess.F6)
        play_click_move(game, chess.F3, chess.G1)
        # python-chess considers a draw claimable here because Ng8 would repeat,
        # but the position on the board now has only occurred twice.
        self.assertTrue(game.board.can_claim_threefold_repetition())
        self.assertFalse(game.board.is_repetition(3))
        self.assertFalse(game.over)

        # Now Black plays Ng8, reaching the 3rd actual occurrence on the board.
        play_click_move(game, chess.F6, chess.G8)
        self.assertTrue(game.board.is_repetition(3))
        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertIn("repetition", game.message.lower())
        game.close()

    def test_fifty_move_rule_only_when_really_reached(self):
        """Halfmove clock 99 must not end the game; halfmove clock 100 ends in a draw."""
        game = chess_game.Game(common.MODE_2P)
        game.board = chess.Board("4k3/8/8/8/8/8/8/4K2R w - - 98 50")

        # Move 99: claimable on next move, so game must stay alive.
        play_click_move(game, chess.H1, chess.H2)
        self.assertEqual(game.board.halfmove_clock, 99)
        self.assertTrue(game.board.can_claim_fifty_moves())
        self.assertFalse(game.board.is_fifty_moves())
        self.assertFalse(game.over)

        # Move 100: 50-move count is really reached -> draw!
        play_click_move(game, chess.E8, chess.D8)
        self.assertEqual(game.board.halfmove_clock, 100)
        self.assertTrue(game.board.is_fifty_moves())
        self.assertTrue(game.over)
        self.assertIsNone(game.winner)
        self.assertIn("50-move", game.message.lower())
        game.close()

    def test_check_banner_and_san_in_panel_message(self):
        """When a king is in check, the panel message shows Check! and recent SAN."""
        game = chess_game.Game(common.MODE_2P)
        play_click_move(game, chess.E2, chess.E4)
        play_click_move(game, chess.E7, chess.E5)
        play_click_move(game, chess.D1, chess.H5)
        play_click_move(game, chess.G7, chess.G6)
        play_click_move(game, chess.H5, chess.E5)
        self.assertFalse(game.over)
        self.assertIn("Check!", game.message)
        self.assertIn("Qxe5+", game.message)
        game.draw(self.surface)
        game.close()


class TestChessAI(unittest.TestCase):
    """Test chess AI legality, mate-in-one, board immutability, and alpha-beta parity."""

    def test_ai_legal_on_several_positions(self):
        """Both Easy and Hard AI return legal moves across varied positions."""
        fens = [
            chess.STARTING_FEN,
            "r1bqkbnr/pp1ppppp/2n5/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            "rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3",
            "4k3/8/8/8/8/8/4R3/4K3 b - - 0 1",  # Black king in check
        ]
        for fen in fens:
            for diff in (common.EASY, common.HARD):
                board = chess.Board(fen)
                deadline = time.monotonic() + 1.0
                move = chess_game.choose_ai_move(board, diff, stop=lambda d=deadline: time.monotonic() >= d)
                self.assertIn(move, board.legal_moves, f"Illegal move on {fen} ({diff})")

    def test_ai_finds_mate_in_one_as_either_colour(self):
        """AI finds mate in one as White and as Black on both Easy and Hard."""
        white_mate_fen = "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"  # Re8#
        black_mate_fen = "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2"  # Qh4#

        for fen in (white_mate_fen, black_mate_fen):
            for diff in (common.EASY, common.HARD):
                board = chess.Board(fen)
                move = chess_game.choose_ai_move(board, diff)
                self.assertIn(move, board.legal_moves)
                check_board = board.copy()
                check_board.push(move)
                self.assertTrue(
                    check_board.is_checkmate(),
                    f"AI ({diff}) missed mate in 1 on {fen}, played {move}",
                )

    def test_original_board_unchanged_by_search(self):
        """Running the AI must never modify the caller's board or move stack."""
        board = chess.Board()
        board.push_san("e4")
        board.push_san("e5")
        board.push_san("Nf3")
        fen_before = board.fen()
        stack_before = list(board.move_stack)

        chess_game.choose_ai_move(board, common.EASY)
        self.assertEqual(board.fen(), fen_before)
        self.assertEqual(list(board.move_stack), stack_before)

        deadline = time.monotonic() + 0.8
        chess_game.choose_ai_move(board, common.HARD, stop=lambda: time.monotonic() >= deadline)
        self.assertEqual(board.fen(), fen_before)
        self.assertEqual(list(board.move_stack), stack_before)

    def test_alpha_beta_equals_plain_minimax_at_low_depth(self):
        """Alpha-beta pruning returns the exact same score as plain minimax."""
        fens = [
            chess.STARTING_FEN,
            "r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3",
            "4k3/8/8/3q4/4N3/8/5PPP/4R1K1 w - - 0 1",
            "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1",
        ]
        for fen in fens:
            for depth in (1, 2):
                b_plain = chess.Board(fen)
                b_ab = chess.Board(fen)
                score_plain = chess_game.plain_minimax(b_plain, depth)
                score_ab = chess_game.alpha_beta(b_ab, depth, -chess_game.INF, chess_game.INF)
                self.assertEqual(
                    score_ab,
                    score_plain,
                    f"Score mismatch at depth {depth} on {fen}: {score_ab} != {score_plain}",
                )


class TestChessAIModeAndWorker(unittest.TestCase):
    """Test full MODE_AI gameplay, winner screen, non-blocking update, restart, and close."""

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.font.init()
        sounds.init()
        cls.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def test_ai_mode_full_round_to_winner_screen_restart_and_close(self):
        """Drive Game(MODE_AI) with clicks through AI moves to the winner screen, restart, close."""
        game = chess_game.Game(common.MODE_AI, common.EASY)
        # First play one normal opening move from the initial position and let AI reply.
        play_click_move(game, chess.E2, chess.E4)
        self.assertTrue(wait_for_ai_move(game, self.surface, timeout=4.0))
        self.assertEqual(game.board.turn, chess.WHITE)
        self.assertEqual(len(game.board.move_stack), 2)

        # Now finish a complete checkmate round in AI mode where the Computer wins.
        # White plays g4 (allowing Black's AI to deliver Qh4# on its turn).
        game.board = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2")
        game.current = 0
        play_click_move(game, chess.G2, chess.G4)
        self.assertTrue(wait_for_ai_move(game, self.surface, timeout=4.0))

        self.assertTrue(game.over)
        self.assertEqual(game.winner, 1)
        self.assertEqual(game.scores, [0, 1, 0])
        self.assertIn("Checkmate", game.message)

        # Reach winner overlay and draw it.
        for _ in range(20):
            game.update(0.05)
        self.assertTrue(game.winner_screen_visible())
        game.draw(self.surface)

        # Restart and verify clean reset while preserving score.
        game.restart()
        self.assertFalse(game.over)
        self.assertEqual(game.scores, [0, 1, 0])
        self.assertEqual(game.board.fen(), chess.STARTING_FEN)
        game.draw(self.surface)
        game.close()

    def test_update_fast_and_restart_and_close_while_ai_thinking(self):
        """While Hard AI searches, update() stays under 50 ms and restart()/close() stay safe."""
        # Complex midgame position so depth-4 Hard search stays busy long enough to inspect.
        complex_fen = "r1bq1rk1/pp2bppp/2n1pn2/2pp4/2PP4/2N1PN2/PP2BPPP/R1BQ1RK1 w - - 4 8"
        game = chess_game.Game(common.MODE_AI, common.HARD)
        game.board = chess.Board(complex_fen)
        play_click_move(game, chess.B2, chess.B3)

        # Start the background AI search.
        game.update(0.05)
        self.assertTrue(game.ai.busy)

        # update() must return quickly (well under 50 ms) while the search runs.
        start = time.perf_counter()
        game.update(0.05)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.assertLess(elapsed_ms, 50.0)
        game.draw(self.surface)

        # Clicks on the board must be ignored while the AI is thinking.
        fen_during_search = game.board.fen()
        click_square(game, chess.A7)
        self.assertEqual(game.board.fen(), fen_during_search)

        # Restarting while the AI is thinking must cancel immediately and reset cleanly.
        t_restart = time.perf_counter()
        game.restart()
        self.assertLess((time.perf_counter() - t_restart) * 1000.0, 50.0)
        self.assertFalse(game.ai.busy)
        self.assertEqual(game.board.fen(), chess.STARTING_FEN)
        self.assertEqual(game.current, 0)

        # Start another Hard search and call close() while it is thinking.
        game.board = chess.Board(complex_fen)
        play_click_move(game, chess.B2, chess.B3)
        game.update(0.05)
        self.assertTrue(game.ai.busy)

        t_close = time.perf_counter()
        game.close()
        self.assertLess((time.perf_counter() - t_close) * 1000.0, 50.0)
        self.assertFalse(game.ai.busy)

    def test_full_keyboard_move_promotion_themes_and_reduced_motion(self):
        """Play a full chess move and promotion pick via keyboard_targets, in both themes."""
        import tempfile
        import motion
        import settings

        prev_path = settings.PATH
        prev_theme = common.CURRENT_THEME
        prev_reduced = motion.is_reduced()
        with tempfile.TemporaryDirectory() as tmp:
            settings.PATH = os.path.join(tmp, "settings.json")
            game = chess_game.Game(common.MODE_2P, common.EASY)
            try:
                targets = game.keyboard_targets()
                self.assertEqual(len(targets), 8)
                self.assertTrue(all(len(row) == 8 for row in targets))

                # Activate cursor at row 0, col 0 (a8), then move to e2 (row 6, col 4).
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DOWN}))
                for _ in range(6):
                    game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_DOWN}))
                for _ in range(4):
                    game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RIGHT}))
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}))
                self.assertEqual(game.selected_square, chess.E2)

                # Move cursor up 2 rows to e4 and press Space to complete 1. e4.
                for _ in range(2):
                    game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_UP}))
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_SPACE}))
                finish_animations(game)
                self.assertEqual(game.board.piece_at(chess.E4), chess.Piece(chess.PAWN, chess.WHITE))
                self.assertEqual(game.board.turn, chess.BLACK)

                # Keyboard promotion picker targets all 4 choices cleanly.
                game.board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
                game.current = 0
                game.pending_promotion = (chess.A7, chess.A8)
                promo_targets = game.keyboard_targets()
                self.assertEqual(len(promo_targets), 1)
                self.assertEqual(len(promo_targets[0]), 4)
                # Move cursor to index 1 (Rook) and confirm with Enter.
                game._cursor_active = True
                game._cursor_row = 0
                game._cursor_col = 0
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RIGHT}))
                game.handle_event(pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_RETURN}))
                finish_animations(game)
                self.assertEqual(game.board.piece_at(chess.A8), chess.Piece(chess.ROOK, chess.WHITE))

                # Render cleanly in both themes and with reduced motion enabled.
                for theme_name in ("midnight", "contrast"):
                    common.set_theme(theme_name)
                    game.draw(self.surface)
                self.assertIsNot(chess_game._BOARD_CACHE["midnight"], chess_game._BOARD_CACHE["contrast"])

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
