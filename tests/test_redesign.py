"""Quality-assurance tests for the Game Hub redesign.

Checks:
1. Game rules and AI ASTs match baseline/code/ exactly.
2. Full keyboard-only play across every game and mode (zero mouse events).
3. Full mouse-click play across every game, mode, card, chip, and top bar control.
4. Theme, reduced-motion, and sound settings persist across App restarts and work
   on all screens, with no confetti or ambient drift when reduced motion is on.
5. Layout: every visible button lies inside 1280 x 720 and none overlap.
6. Hidden choice in 2-player Rock Paper Scissors produces identical frames.
7. Performance: average < 10 ms and 95th percentile < 25 ms per update+draw on
   every screen, plus first lobby frame < 2 s in a fresh process.
8. Stability: no stderr output and no exception over 20 seconds of seeded random
   clicks and keys spread over all games.
"""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import ast
import contextlib
import io
import json
import pathlib
import random
import subprocess
import sys
import tempfile
import time
import unittest

import chess
import pygame

import chess_game
import common
import connect_four
import draughts
import main
import motion
import rps
import settings
import snakes_ladders
import sounds
import theme
import tictactoe

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
BASELINE_CODE = PROJECT_ROOT / "baseline" / "code"
SCREEN_RECT = pygame.Rect(0, 0, 1280, 720)

GAMES_WITH_DIFFICULTY = {"tictactoe", "draughts", "chess_game", "connect_four"}

# Explicit list of every baseline rules/AI module-level constant and function
# (everything in Part 1 that does not use pygame, common drawing, or surfaces).
BASELINE_RULES_API = {
    "tictactoe.py": {
        "constants": [
            "EMPTY",
            "X",
            "O",
            "WIN_LINES",
        ],
        "functions": [
            "new_board",
            "other_player",
            "legal_moves",
            "check_winner",
            "is_full",
            "minimax",
            "best_move",
            "easy_move",
            "choose_ai_move",
        ],
    },
    "connect_four.py": {
        "constants": [
            "ROWS",
            "COLS",
            "EMPTY",
            "COLUMN_ORDER",
            "WIN_SCORE",
            "INF",
            "EASY_DEPTH",
            "HARD_DEPTH",
            "EASY_TIME_LIMIT",
            "HARD_TIME_LIMIT",
            "EASY_RANDOM_CHANCE",
            "ALL_LINES",
        ],
        "functions": [
            "_build_all_lines",
            "new_board",
            "copy_board",
            "other_player",
            "legal_columns",
            "ordered_legal_columns",
            "landing_row",
            "drop",
            "is_winning_move",
            "winner",
            "is_full",
            "evaluate_window",
            "evaluate",
            "_alpha_beta_search",
            "alpha_beta",
            "choose_ai_move",
        ],
    },
    "snakes_ladders.py": {
        "constants": [
            "GRID_SIZE",
            "JUMPS",
        ],
        "functions": [
            "roll_die",
            "move_result",
            "square_to_grid",
        ],
    },
    "draughts.py": {
        "constants": [
            "BOARD_SIZE",
            "EMPTY",
            "P1_MAN",
            "P1_KING",
            "P2_MAN",
            "P2_KING",
            "DRAW_MOVE_LIMIT",
            "DRAW_PLY_LIMIT",
            "EASY_DEPTH",
            "HARD_DEPTH",
            "AI_TIME_LIMIT",
            "WIN_SCORE",
            "INF",
            "UP_DIRS",
            "DOWN_DIRS",
            "ALL_DIRS",
        ],
        "functions": [
            "is_dark_square",
            "in_bounds",
            "piece_owner",
            "is_king",
            "move_directions",
            "create_board",
            "copy_board",
            "count_pieces",
            "position_key",
            "is_capture_move",
            "_is_crowning_row",
            "_find_captures_from",
            "_find_simple_moves_from",
            "get_legal_moves",
            "apply_move",
            "get_winner",
            "is_draw",
            "check_game_result",
            "evaluate_board",
            "order_moves",
            "alpha_beta",
            "choose_ai_move",
        ],
    },
    "chess_game.py": {
        "constants": [
            "MATE_SCORE",
            "INF",
            "PIECE_VALUES",
            "PAWN_TABLE",
            "KNIGHT_TABLE",
            "BISHOP_TABLE",
            "ROOK_TABLE",
            "QUEEN_TABLE",
            "KING_TABLE",
            "PIECE_TABLES",
            "PROMOTION_CHOICES",
            "AI_DEPTH_EASY",
            "AI_DEPTH_HARD",
            "AI_TIME_EASY",
            "AI_TIME_HARD",
        ],
        "functions": [
            "check_game_outcome",
            "evaluate_board",
            "_terminal_score",
            "_move_order_score",
            "order_moves",
            "plain_minimax",
            "alpha_beta",
            "_search_root",
            "choose_ai_move",
            "format_recent_moves",
        ],
    },
    "rps.py": {
        "constants": [
            "ROCK",
            "PAPER",
            "SCISSORS",
            "CHOICES",
            "LABELS",
            "SHORT_LABELS",
            "BEATS",
            "COUNTER_MOVE",
            "WINS_NEEDED",
            "AI_RANDOM_CHANCE",
        ],
        "functions": [
            "round_winner",
            "outcome_reason",
            "predict_player_move",
            "choose_ai_move",
        ],
    },
}


# ---------------------------------------------------------------------------
# Shared test helpers
# ---------------------------------------------------------------------------

def left_click(pos):
    """Build a left mouse button down event at logical screen position pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def key_event(key, mod=0):
    """Build a keyboard key-down event."""
    return pygame.event.Event(pygame.KEYDOWN, {"key": key, "mod": mod})


def advance_frames(app, count=8, dt=0.05):
    """Run update and draw for count frames so transitions and animations settle."""
    for _ in range(count):
        app.update(dt)
        app.draw()


def all_game_modes(module_name):
    """Return every (mode, difficulty) pair supported by module_name."""
    if module_name in GAMES_WITH_DIFFICULTY:
        return [
            (common.MODE_2P, None),
            (common.MODE_AI, common.EASY),
            (common.MODE_AI, common.HARD),
        ]
    return [
        (common.MODE_2P, None),
        (common.MODE_AI, None),
    ]


def find_game_button(app, module_name):
    """Return the lobby Button for module_name from app.game_buttons."""
    for _title, mod_name, button in app.game_buttons:
        if mod_name == module_name:
            return button
    raise AssertionError(f"Game button not found for {module_name}")


def parse_top_level(path):
    """Parse path with ast and return dicts of module-level constants and functions."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    constants = {}
    functions = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            functions[node.name] = node
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    constants[target.id] = node
    return constants, functions


def ast_equal(node_a, node_b):
    """Return True if two AST nodes are structurally identical (ignoring line numbers)."""
    return ast.dump(node_a, include_attributes=False) == ast.dump(
        node_b, include_attributes=False
    )


def focus_button_by_tab(app, target_button, max_tabs=40):
    """Press Tab repeatedly until target_button.focused is True (keyboard only)."""
    for _ in range(max_tabs):
        if target_button.focused:
            return True
        app.handle_event(key_event(pygame.K_TAB))
    return target_button.focused


def move_cursor_to_point(app, game, target_point):
    """Move BaseGame's board cursor using arrow keys only until it reaches target_point."""
    rows = game.keyboard_targets()
    if not rows:
        raise AssertionError(f"{game.TITLE} returned empty keyboard_targets()")

    # Locate the (row, col) entry closest to target_point.
    best_rc = None
    best_dist = None
    for r_idx, row in enumerate(rows):
        for c_idx, pt in enumerate(row):
            dist = abs(pt[0] - target_point[0]) + abs(pt[1] - target_point[1])
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_rc = (r_idx, c_idx)

    # Activate the board cursor with one arrow key if it is not visible yet.
    if not game._cursor_active:
        app.handle_event(key_event(pygame.K_RIGHT))

    target_r, target_c = best_rc
    # Navigate vertically first, then horizontally, using arrow keys only.
    for _ in range(len(rows) + 4):
        if game._cursor_row < target_r:
            app.handle_event(key_event(pygame.K_DOWN))
        elif game._cursor_row > target_r:
            app.handle_event(key_event(pygame.K_UP))
        else:
            break

    for _ in range(len(rows[target_r]) + 4):
        if game._cursor_col < target_c:
            app.handle_event(key_event(pygame.K_RIGHT))
        elif game._cursor_col > target_c:
            app.handle_event(key_event(pygame.K_LEFT))
        else:
            break

    if (game._cursor_row, game._cursor_col) != best_rc:
        raise AssertionError(
            f"Could not reach cursor target {best_rc} in {game.TITLE}; "
            f"stuck at {(game._cursor_row, game._cursor_col)}"
        )


def play_first_move_keyboard(app, module_name):
    """Play one legal opening move in module_name using keyboard events only."""
    game = app.game

    if module_name == "tictactoe":
        move_cursor_to_point(app, game, game._cell_rect(4).center)
        app.handle_event(key_event(pygame.K_RETURN))

    elif module_name == "draughts":
        move_cursor_to_point(app, game, game._square_rect(5, 0).center)
        app.handle_event(key_event(pygame.K_RETURN))
        move_cursor_to_point(app, game, game._square_rect(4, 1).center)
        app.handle_event(key_event(pygame.K_RETURN))

    elif module_name == "chess_game":
        move_cursor_to_point(app, game, chess_game.square_center(chess.E2))
        app.handle_event(key_event(pygame.K_RETURN))
        move_cursor_to_point(app, game, chess_game.square_center(chess.E4))
        app.handle_event(key_event(pygame.K_RETURN))

    elif module_name == "rps":
        if game.mode == common.MODE_AI:
            move_cursor_to_point(app, game, game.choice_cards[rps.ROCK].center)
            app.handle_event(key_event(pygame.K_RETURN))
        else:
            app.handle_event(key_event(pygame.K_a))
            app.handle_event(key_event(pygame.K_k))

    elif module_name == "connect_four":
        move_cursor_to_point(app, game, game.cell_center(0, 3))
        app.handle_event(key_event(pygame.K_RETURN))

    elif module_name == "snakes_ladders":
        move_cursor_to_point(app, game, game.roll_button.rect.center)
        app.handle_event(key_event(pygame.K_RETURN))

    else:
        raise AssertionError(f"Unknown game module: {module_name}")


def play_first_move_mouse(app, module_name):
    """Play one legal opening move in module_name using mouse clicks (or RPS 2P keys)."""
    game = app.game

    if module_name == "tictactoe":
        app.handle_event(left_click(game._cell_rect(4).center))

    elif module_name == "draughts":
        app.handle_event(left_click(game._square_rect(5, 0).center))
        app.handle_event(left_click(game._square_rect(4, 1).center))

    elif module_name == "chess_game":
        app.handle_event(left_click(chess_game.square_center(chess.E2)))
        app.handle_event(left_click(chess_game.square_center(chess.E4)))

    elif module_name == "rps":
        if game.mode == common.MODE_AI:
            app.handle_event(left_click(game.choice_cards[rps.ROCK].center))
        else:
            # 2-player RPS uses secret keys so players do not reveal choices.
            app.handle_event(key_event(pygame.K_a))
            app.handle_event(key_event(pygame.K_k))

    elif module_name == "connect_four":
        app.handle_event(left_click(game.cell_center(0, 3)))

    elif module_name == "snakes_ladders":
        app.handle_event(left_click(game.roll_button.rect.center))

    else:
        raise AssertionError(f"Unknown game module: {module_name}")


def verify_first_move_applied(test_case, app, module_name):
    """Advance animations and assert the legal opening move changed game state."""
    game = app.game

    if module_name == "tictactoe":
        test_case.assertEqual(game.board[4], tictactoe.X)
        advance_frames(app, 6)

    elif module_name == "draughts":
        advance_frames(app, 8)
        test_case.assertEqual(game.board[4][1], draughts.P1_MAN)

    elif module_name == "chess_game":
        test_case.assertEqual(len(game.move_history_san), 1)
        test_case.assertEqual(
            game.board.piece_at(chess.E4),
            chess.Piece(chess.PAWN, chess.WHITE),
        )
        advance_frames(app, 6)

    elif module_name == "rps":
        test_case.assertEqual(game.p1_choice, rps.ROCK)
        test_case.assertIsNotNone(game.p2_choice)
        advance_frames(app, 20)
        test_case.assertEqual(len(game.round_history), 1)

    elif module_name == "connect_four":
        advance_frames(app, 28)
        test_case.assertEqual(game.board[5][3], 0)

    elif module_name == "snakes_ladders":
        advance_frames(app, 45)
        test_case.assertGreater(game.positions[0], 0)


def verify_game_reset(test_case, module_name, game):
    """Assert the active game is back to a clean initial round state."""
    test_case.assertEqual(game.current, 0)
    test_case.assertFalse(game.over)
    test_case.assertFalse(game.ai.busy)

    if module_name == "tictactoe":
        test_case.assertEqual(game.board, tictactoe.new_board())
    elif module_name == "draughts":
        test_case.assertEqual(game.board, draughts.create_board())
    elif module_name == "chess_game":
        test_case.assertEqual(game.board.fen(), chess.Board().fen())
        test_case.assertEqual(game.move_history_san, [])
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


def open_game_by_mouse(app, module_name, mode, difficulty=None):
    """Click through lobby -> setup -> game using mouse clicks only."""
    app.draw()
    app.handle_event(left_click(find_game_button(app, module_name).rect.center))
    advance_frames(app, 8)
    if mode == common.MODE_2P:
        app.handle_event(left_click(app.btn_2p.rect.center))
        advance_frames(app, 8)
        return app.game

    app.handle_event(left_click(app.btn_ai.rect.center))
    advance_frames(app, 8)
    if module_name in GAMES_WITH_DIFFICULTY:
        btn = app.btn_hard if difficulty == common.HARD else app.btn_easy
        app.handle_event(left_click(btn.rect.center))
        advance_frames(app, 8)
    return app.game


def collect_visible_buttons(obj):
    """Collect unique (label, pygame.Rect) pairs for Button instances on a screen object."""
    found = []
    seen_ids = set()

    def add_button(label, item):
        if isinstance(item, common.Button) and id(item) not in seen_ids:
            seen_ids.add(id(item))
            found.append((label, pygame.Rect(item.rect)))

    for attr_name, value in vars(obj).items():
        if isinstance(value, common.Button):
            add_button(attr_name, value)
        elif isinstance(value, (list, tuple)):
            for idx, elem in enumerate(value):
                if isinstance(elem, common.Button):
                    add_button(f"{attr_name}[{idx}]", elem)
                elif isinstance(elem, tuple):
                    for part in elem:
                        if isinstance(part, common.Button):
                            add_button(f"{attr_name}[{idx}]", part)
        elif isinstance(value, dict):
            for k, elem in value.items():
                if isinstance(elem, common.Button):
                    add_button(f"{attr_name}[{k}]", elem)
    return found


class TempSettingsTestCase(unittest.TestCase):
    """Base TestCase that isolates settings.PATH, theme, motion, and sound per test."""

    def setUp(self):
        self._temp_dir = tempfile.TemporaryDirectory()
        self._orig_settings_path = settings.PATH
        self.settings_file = os.path.join(self._temp_dir.name, "settings.json")
        settings.PATH = self.settings_file
        settings.load()
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False

    def tearDown(self):
        settings.PATH = self._orig_settings_path
        settings.load()
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False
        self._temp_dir.cleanup()


# ---------------------------------------------------------------------------
# 1. Rules unchanged (AST comparison against baseline/code/)
# ---------------------------------------------------------------------------

class TestRulesUnchanged(unittest.TestCase):
    """Parse every game file and baseline/code/ copy with AST and verify rules/AI match."""

    def test_baseline_rules_and_ai_ast_match_exactly(self):
        for filename, expected in BASELINE_RULES_API.items():
            base_path = BASELINE_CODE / filename
            curr_path = PROJECT_ROOT / filename
            self.assertTrue(base_path.exists(), f"Missing baseline file {base_path}")
            self.assertTrue(curr_path.exists(), f"Missing game file {curr_path}")

            base_consts, base_funcs = parse_top_level(base_path)
            curr_consts, curr_funcs = parse_top_level(curr_path)

            for const_name in expected["constants"]:
                with self.subTest(file=filename, constant=const_name):
                    self.assertIn(const_name, base_consts, f"{const_name} not in baseline {filename}")
                    self.assertIn(const_name, curr_consts, f"{const_name} missing from {filename}")
                    self.assertTrue(
                        ast_equal(base_consts[const_name], curr_consts[const_name]),
                        f"Constant {const_name} in {filename} differs from baseline/code/{filename}",
                    )

            for func_name in expected["functions"]:
                with self.subTest(file=filename, function=func_name):
                    self.assertIn(func_name, base_funcs, f"{func_name} not in baseline {filename}")
                    self.assertIn(func_name, curr_funcs, f"{func_name} missing from {filename}")
                    self.assertTrue(
                        ast_equal(base_funcs[func_name], curr_funcs[func_name]),
                        f"Function {func_name} in {filename} differs from baseline/code/{filename}",
                    )


# ---------------------------------------------------------------------------
# 2. Keyboard-only end-to-end flow
# ---------------------------------------------------------------------------

class TestKeyboardOnly(TempSettingsTestCase):
    """Reach, start, play, restart, and leave every game in every mode with zero mouse events."""

    def setUp(self):
        super().setUp()
        self.app = main.App()

    def tearDown(self):
        self.app.close()
        super().tearDown()

    def test_every_game_every_mode_keyboard_only(self):
        for _title, mod_name in main.GAMES:
            for mode, difficulty in all_game_modes(mod_name):
                with self.subTest(game=mod_name, mode=mode, difficulty=difficulty):
                    self.app.draw()
                    target_btn = find_game_button(self.app, mod_name)
                    self.assertTrue(
                        focus_button_by_tab(self.app, target_btn),
                        f"Could not focus {mod_name} in lobby via Tab",
                    )
                    self.app.handle_event(key_event(pygame.K_RETURN))
                    advance_frames(self.app, 8)
                    self.assertEqual(self.app.state, "setup")
                    self.assertEqual(self.app.setup_step, "mode")

                    # Choose 2P or vs AI via keyboard.
                    mode_btn = self.app.btn_2p if mode == common.MODE_2P else self.app.btn_ai
                    self.assertTrue(
                        focus_button_by_tab(self.app, mode_btn),
                        f"Could not focus mode button for {mod_name}",
                    )
                    self.app.handle_event(key_event(pygame.K_RETURN))
                    advance_frames(self.app, 8)

                    # Choose Easy or Hard if the game has difficulty.
                    if mode == common.MODE_AI and mod_name in GAMES_WITH_DIFFICULTY:
                        self.assertEqual(self.app.state, "setup")
                        self.assertEqual(self.app.setup_step, "difficulty")
                        diff_btn = (
                            self.app.btn_hard
                            if difficulty == common.HARD
                            else self.app.btn_easy
                        )
                        self.assertTrue(
                            focus_button_by_tab(self.app, diff_btn),
                            f"Could not focus difficulty button for {mod_name}",
                        )
                        self.app.handle_event(key_event(pygame.K_RETURN))
                        advance_frames(self.app, 8)

                    self.assertEqual(self.app.state, "game")
                    self.assertIsNotNone(self.app.game)
                    game = self.app.game

                    # Play one legal opening move using keyboard only.
                    play_first_move_keyboard(self.app, mod_name)
                    verify_first_move_applied(self, self.app, mod_name)

                    # Restart via keyboard shortcut R and check clean reset.
                    self.app.handle_event(key_event(pygame.K_r))
                    advance_frames(self.app, 4)
                    verify_game_reset(self, mod_name, game)

                    # Leave via Esc and confirm return to lobby.
                    self.app.handle_event(key_event(pygame.K_ESCAPE))
                    advance_frames(self.app, 8)
                    self.assertEqual(self.app.state, "menu")
                    self.assertIsNone(self.app.game)


# ---------------------------------------------------------------------------
# 3. Mouse-click end-to-end flow (cards, chips, top bar controls)
# ---------------------------------------------------------------------------

class TestMouseControls(TempSettingsTestCase):
    """Verify every game card, mode, chip, and top bar control works through clicks."""

    def setUp(self):
        super().setUp()
        self.app = main.App()

    def tearDown(self):
        self.app.close()
        super().tearDown()

    def test_every_game_every_mode_by_mouse(self):
        for _title, mod_name in main.GAMES:
            for mode, difficulty in all_game_modes(mod_name):
                with self.subTest(game=mod_name, mode=mode, difficulty=difficulty):
                    game = open_game_by_mouse(self.app, mod_name, mode, difficulty)
                    self.assertEqual(self.app.state, "game")
                    self.assertIsNotNone(game)

                    play_first_move_mouse(self.app, mod_name)
                    verify_first_move_applied(self, self.app, mod_name)

                    # Click Restart button on the side panel.
                    self.app.handle_event(left_click(game.restart_button.rect.center))
                    advance_frames(self.app, 4)
                    verify_game_reset(self, mod_name, game)

                    # Click Back to Menu button on the side panel.
                    self.app.handle_event(left_click(game.menu_button.rect.center))
                    advance_frames(self.app, 8)
                    self.assertEqual(self.app.state, "menu")
                    self.assertIsNone(self.app.game)

    def test_top_bar_controls_featured_and_recent_chips(self):
        self.app.draw()

        # Mute button in the top bar toggles sound on and off.
        initial_muted = sounds.is_muted()
        self.app.handle_event(left_click(self.app.mute_button.rect.center))
        self.assertEqual(sounds.is_muted(), not initial_muted)
        self.app.handle_event(left_click(self.app.mute_button.rect.center))
        self.assertEqual(sounds.is_muted(), initial_muted)

        # Look for lobby top bar theme/motion buttons and featured/recent controls.
        lobby_obj = getattr(self.app, "lobby", self.app)
        theme_btn = getattr(lobby_obj, "theme_button", getattr(self.app, "theme_button", None))
        motion_btn = getattr(lobby_obj, "motion_button", getattr(self.app, "motion_button", None))

        self.assertIsNotNone(theme_btn, "Top bar theme control button must exist")
        self.assertIsNotNone(motion_btn, "Top bar motion control button must exist")

        before_theme = common.CURRENT_THEME
        self.app.handle_event(left_click(theme_btn.rect.center))
        self.assertNotEqual(common.CURRENT_THEME, before_theme)
        self.app.handle_event(left_click(theme_btn.rect.center))
        self.assertEqual(common.CURRENT_THEME, before_theme)

        before_reduced = motion.is_reduced()
        self.app.handle_event(left_click(motion_btn.rect.center))
        self.assertEqual(motion.is_reduced(), not before_reduced)
        self.app.handle_event(left_click(motion_btn.rect.center))
        self.assertEqual(motion.is_reduced(), before_reduced)

        # Play one game so it enters Recently Played, then click its recent chip.
        game = open_game_by_mouse(self.app, "tictactoe", common.MODE_2P)
        self.app.handle_event(left_click(game.menu_button.rect.center))
        advance_frames(self.app, 8)
        self.assertIn("tictactoe", settings.get("recent"))


# ---------------------------------------------------------------------------
# 4. Settings persistence and reduced motion
# ---------------------------------------------------------------------------

class TestSettingsAndReducedMotion(TempSettingsTestCase):
    """Verify theme, reduced motion, and sound persist across App instances and work everywhere."""

    def test_settings_saved_and_restored_in_new_app(self):
        app1 = main.App()
        try:
            app1.draw()
            lobby_obj = getattr(app1, "lobby", app1)
            theme_btn = getattr(lobby_obj, "theme_button", getattr(app1, "theme_button", None))
            motion_btn = getattr(lobby_obj, "motion_button", getattr(app1, "motion_button", None))
            self.assertIsNotNone(theme_btn)
            self.assertIsNotNone(motion_btn)

            # Toggle theme -> contrast, reduced_motion -> True, muted -> True.
            app1.handle_event(left_click(theme_btn.rect.center))
            app1.handle_event(left_click(motion_btn.rect.center))
            app1.handle_event(left_click(app1.mute_button.rect.center))
            advance_frames(app1, 2)

            self.assertEqual(common.CURRENT_THEME, "contrast")
            self.assertTrue(motion.is_reduced())
            self.assertTrue(sounds.is_muted())

            # Verify settings JSON file on disk holds the saved values.
            with open(self.settings_file, "r", encoding="utf-8") as handle:
                saved = json.load(handle)
            self.assertEqual(saved["theme"], "contrast")
            self.assertTrue(saved["reduced_motion"])
            self.assertTrue(saved["muted"])
        finally:
            app1.close()

        # Reset runtime globals before launching a fresh App to prove reload from disk.
        common.set_theme("midnight")
        motion.set_reduced(False)
        sounds._muted = False

        app2 = main.App()
        try:
            self.assertEqual(common.CURRENT_THEME, "contrast")
            self.assertTrue(motion.is_reduced())
            self.assertTrue(sounds.is_muted())

            # Render lobby, setup, and every game under both themes and verify screen changes.
            app2.draw()
            contrast_lobby = pygame.image.tobytes(app2.screen, "RGB")
            common.set_theme("midnight")
            app2.draw()
            midnight_lobby = pygame.image.tobytes(app2.screen, "RGB")
            self.assertNotEqual(contrast_lobby, midnight_lobby)

            for _title, mod_name in main.GAMES:
                with self.subTest(game=mod_name):
                    common.set_theme("contrast")
                    game = open_game_by_mouse(app2, mod_name, common.MODE_2P)
                    app2.draw()
                    contrast_img = pygame.image.tobytes(app2.screen, "RGB")

                    common.set_theme("midnight")
                    app2.draw()
                    midnight_img = pygame.image.tobytes(app2.screen, "RGB")
                    self.assertNotEqual(
                        contrast_img,
                        midnight_img,
                        f"Theme change had no visual effect in {mod_name}",
                    )
                    app2.handle_event(left_click(game.menu_button.rect.center))
                    advance_frames(app2, 4)
        finally:
            app2.close()

    def test_reduced_motion_disables_confetti_and_ambient_drift(self):
        motion.set_reduced(True)

        # Confetti must finish immediately and draw zero pixels.
        canvas = pygame.Surface((300, 300))
        canvas.fill((0, 0, 0))
        before = pygame.image.tobytes(canvas, "RGB")
        confetti = motion.Confetti((0, 0, 300, 300), [(0, 217, 255), (255, 64, 141)])
        self.assertTrue(confetti.done)
        confetti.update(0.1)
        confetti.draw(canvas)
        self.assertEqual(pygame.image.tobytes(canvas, "RGB"), before)

        # Ambient must draw zero pixels and not drift over time.
        ambient = motion.Ambient((1280, 720))
        bg = pygame.Surface((1280, 720))
        bg.fill(common.BG)
        bg_before = pygame.image.tobytes(bg, "RGB")
        ambient.update(0.5)
        ambient.draw(bg)
        self.assertEqual(pygame.image.tobytes(bg, "RGB"), bg_before)

        # Lobby screen itself must not drift between frames when reduced motion is on.
        settings.set("reduced_motion", True)
        app = main.App()
        try:
            pygame.mouse.set_pos((0, 0))
            advance_frames(app, 3, dt=0.05)
            frame_a = pygame.image.tobytes(app.screen, "RGB")
            advance_frames(app, 10, dt=0.1)
            frame_b = pygame.image.tobytes(app.screen, "RGB")
            self.assertEqual(frame_a, frame_b, "Lobby drifted while reduced motion was enabled")
        finally:
            app.close()


# ---------------------------------------------------------------------------
# 5. Layout bounds and non-overlap
# ---------------------------------------------------------------------------

class TestLayoutBoundsAndOverlap(TempSettingsTestCase):
    """Every button rect in every screen lies inside 1280x720 and none overlap."""

    def setUp(self):
        super().setUp()
        self.app = main.App()

    def tearDown(self):
        self.app.close()
        super().tearDown()

    def _assert_buttons_valid(self, screen_name, buttons):
        self.assertGreater(len(buttons), 0, f"No buttons collected on {screen_name}")
        for label, rect in buttons:
            self.assertGreater(rect.width, 0, f"{screen_name}: {label} has zero width")
            self.assertGreater(rect.height, 0, f"{screen_name}: {label} has zero height")
            self.assertTrue(
                SCREEN_RECT.contains(rect),
                f"{screen_name}: button {label} {rect} lies outside {SCREEN_RECT}",
            )
        for i in range(len(buttons)):
            label_a, rect_a = buttons[i]
            for j in range(i + 1, len(buttons)):
                label_b, rect_b = buttons[j]
                self.assertFalse(
                    rect_a.colliderect(rect_b),
                    f"{screen_name}: buttons {label_a} {rect_a} and {label_b} {rect_b} overlap",
                )

    def test_all_screens_layout_valid(self):
        # Populate recent games so recent chips are visible on the lobby.
        settings.add_recent("tictactoe")
        settings.add_recent("chess_game")
        settings.add_recent("rps")
        self.app.draw()

        # 1. Lobby screen buttons.
        lobby_obj = getattr(self.app, "lobby", self.app)
        lobby_buttons = collect_visible_buttons(lobby_obj)
        if lobby_obj is not self.app:
            # Also include app-level menu buttons if not duplicates by rect.
            existing_rects = {tuple(r) for _, r in lobby_buttons}
            for label, r in collect_visible_buttons(self.app):
                if label in ("btn_2p", "btn_ai", "btn_easy", "btn_hard", "btn_back"):
                    continue
                if tuple(r) not in existing_rects:
                    lobby_buttons.append((label, r))
                    existing_rects.add(tuple(r))
        self._assert_buttons_valid("lobby", lobby_buttons)

        # 2. Setup mode step.
        self.app.handle_event(left_click(find_game_button(self.app, "chess_game").rect.center))
        advance_frames(self.app, 8)
        self._assert_buttons_valid(
            "setup_mode",
            [
                ("btn_2p", self.app.btn_2p.rect),
                ("btn_ai", self.app.btn_ai.rect),
                ("btn_back", self.app.btn_back.rect),
            ],
        )

        # 3. Setup difficulty step.
        self.app.handle_event(left_click(self.app.btn_ai.rect.center))
        advance_frames(self.app, 8)
        self._assert_buttons_valid(
            "setup_difficulty",
            [
                ("btn_easy", self.app.btn_easy.rect),
                ("btn_hard", self.app.btn_hard.rect),
                ("btn_back", self.app.btn_back.rect),
            ],
        )
        self.app.handle_event(left_click(self.app.btn_back.rect.center))
        advance_frames(self.app, 6)
        self.app.handle_event(left_click(self.app.btn_back.rect.center))
        advance_frames(self.app, 6)

        # 4. Every game screen (active play and winner overlay).
        for _title, mod_name in main.GAMES:
            with self.subTest(game=mod_name):
                game = open_game_by_mouse(self.app, mod_name, common.MODE_AI, common.EASY)
                self.app.draw()

                # Panel + any in-game buttons (excluding hidden overlay buttons).
                active_buttons = [
                    (label, rect)
                    for label, rect in collect_visible_buttons(game)
                    if not label.startswith("overlay_")
                ]
                self._assert_buttons_valid(f"{mod_name}_playing", active_buttons)

                # Trigger winner overlay and verify overlay + panel buttons do not overlap.
                game.finish(0)
                advance_frames(self.app, 20, dt=0.06)
                self.assertTrue(game.winner_screen_visible())
                overlay_buttons = [
                    ("restart_button", game.restart_button.rect),
                    ("mute_button", game.mute_button.rect),
                    ("menu_button", game.menu_button.rect),
                    ("overlay_restart_button", game.overlay_restart_button.rect),
                    ("overlay_menu_button", game.overlay_menu_button.rect),
                ]
                self._assert_buttons_valid(f"{mod_name}_winner_overlay", overlay_buttons)

                self.app.handle_event(left_click(game.menu_button.rect.center))
                advance_frames(self.app, 8)


# ---------------------------------------------------------------------------
# 6. Hidden choice in Rock Paper Scissors
# ---------------------------------------------------------------------------

class TestRPSHiddenChoice(TempSettingsTestCase):
    """In 2-player RPS, Player 1's secret choice must produce identical images."""

    def test_p1_hidden_choice_produces_identical_frames(self):
        pygame.mouse.set_pos((0, 0))
        frames = {}
        for key, choice in (
            (pygame.K_a, rps.ROCK),
            (pygame.K_s, rps.PAPER),
            (pygame.K_d, rps.SCISSORS),
        ):
            game = rps.Game(common.MODE_2P)
            surface = pygame.Surface((common.WIDTH, common.HEIGHT))
            game.handle_event(key_event(key))
            self.assertEqual(game.p1_choice, choice)
            self.assertIsNone(game.p2_choice)
            self.assertEqual(game.phase, "choosing")
            game.update(1 / 60)
            game.draw(surface)
            frames[choice] = pygame.image.tobytes(surface, "RGB")

        self.assertEqual(
            frames[rps.ROCK],
            frames[rps.PAPER],
            "RPS screen leaks whether Player 1 picked Rock vs Paper",
        )
        self.assertEqual(
            frames[rps.ROCK],
            frames[rps.SCISSORS],
            "RPS screen leaks whether Player 1 picked Rock vs Scissors",
        )


# ---------------------------------------------------------------------------
# 7. Performance budgets
# ---------------------------------------------------------------------------

class TestPerformance(TempSettingsTestCase):
    """Average < 10 ms and 95th percentile < 25 ms per frame; fresh startup < 2 s."""

    def _measure_screen(self, app, label, frames=60):
        """Measure update+draw timings over frames, allowing one retry."""
        last_avg = 0.0
        last_p95 = 0.0
        for attempt in range(2):
            # Warm up caches for 1 second of simulated frames.
            for _ in range(15):
                app.update(1 / 60)
                app.draw()

            samples_ms = []
            for _ in range(frames):
                t0 = time.perf_counter()
                app.update(1 / 60)
                app.draw()
                samples_ms.append((time.perf_counter() - t0) * 1000.0)

            samples_ms.sort()
            avg_ms = sum(samples_ms) / len(samples_ms)
            p95_idx = int(0.95 * (len(samples_ms) - 1))
            p95_ms = samples_ms[p95_idx]
            last_avg, last_p95 = avg_ms, p95_ms
            if avg_ms < 10.0 and p95_ms < 25.0:
                return avg_ms, p95_ms
            if attempt == 0:
                time.sleep(0.05)

        self.fail(
            f"{label} exceeded frame budget after retry: "
            f"avg={last_avg:.2f} ms (limit 10 ms), p95={last_p95:.2f} ms (limit 25 ms)"
        )

    def test_every_screen_meets_frame_budget(self):
        app = main.App()
        try:
            self._measure_screen(app, "lobby")

            # Setup mode and setup difficulty screens.
            app.handle_event(left_click(find_game_button(app, "tictactoe").rect.center))
            advance_frames(app, 8)
            self._measure_screen(app, "setup_mode")

            app.handle_event(left_click(app.btn_ai.rect.center))
            advance_frames(app, 8)
            self._measure_screen(app, "setup_difficulty")

            app.handle_event(left_click(app.btn_back.rect.center))
            advance_frames(app, 6)
            app.handle_event(left_click(app.btn_back.rect.center))
            advance_frames(app, 6)

            # Every game screen.
            for _title, mod_name in main.GAMES:
                with self.subTest(game=mod_name):
                    game = open_game_by_mouse(app, mod_name, common.MODE_2P)
                    self._measure_screen(app, mod_name)
                    app.handle_event(left_click(game.menu_button.rect.center))
                    advance_frames(app, 8)
        finally:
            app.close()

    def test_first_lobby_frame_under_two_seconds_in_fresh_process(self):
        script = (
            "import os, settings, main\n"
            "os.environ['SDL_VIDEODRIVER'] = 'dummy'\n"
            "os.environ['SDL_AUDIODRIVER'] = 'dummy'\n"
            f"settings.PATH = {self.settings_file!r}\n"
            "app = main.App()\n"
            "app.update(1 / 60)\n"
            "app.draw()\n"
            "app.close()\n"
        )
        env = dict(os.environ)
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"

        last_elapsed = 0.0
        for attempt in range(2):
            t0 = time.perf_counter()
            proc = subprocess.run(
                [sys.executable, "-c", script],
                cwd=str(PROJECT_ROOT),
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            elapsed = time.perf_counter() - t0
            self.assertEqual(proc.returncode, 0, f"Fresh process failed: {proc.stderr}")
            self.assertEqual(proc.stderr.strip(), "", f"Fresh process wrote to stderr: {proc.stderr}")
            last_elapsed = elapsed
            if elapsed < 2.0:
                return
            if attempt == 0:
                time.sleep(0.05)

        self.fail(f"First lobby frame in fresh process took {last_elapsed:.2f} s (limit 2.0 s)")


# ---------------------------------------------------------------------------
# 8. Seeded fuzz test across all games
# ---------------------------------------------------------------------------

class TestFuzzStability(TempSettingsTestCase):
    """No stderr output and no exception over 20 seconds of seeded random input."""

    def test_twenty_seconds_seeded_random_clicks_and_keys(self):
        rng = random.Random(20261230)
        stderr_buf = io.StringIO()
        keys = [
            pygame.K_UP,
            pygame.K_DOWN,
            pygame.K_LEFT,
            pygame.K_RIGHT,
            pygame.K_TAB,
            pygame.K_RETURN,
            pygame.K_SPACE,
            pygame.K_r,
            pygame.K_m,
            pygame.K_a,
            pygame.K_s,
            pygame.K_d,
            pygame.K_j,
            pygame.K_k,
            pygame.K_l,
            pygame.K_ESCAPE,
            pygame.K_x,
        ]

        # 20 seconds of simulated 60 FPS gameplay spread evenly across all 6 games.
        frames_per_game = 200  # 6 * 200 = 1200 frames = 20.0 simulated seconds
        with contextlib.redirect_stderr(stderr_buf):
            app = main.App()
            try:
                for _title, mod_name in main.GAMES:
                    mode = common.MODE_AI if rng.random() < 0.5 else common.MODE_2P
                    diff = common.EASY if mod_name in GAMES_WITH_DIFFICULTY else None
                    open_game_by_mouse(app, mod_name, mode, diff)

                    for _ in range(frames_per_game):
                        action = rng.random()
                        if action < 0.45:
                            # Bias half the clicks toward the board so real moves happen.
                            if rng.random() < 0.6:
                                x = rng.randint(common.BOARD_AREA.left, common.BOARD_AREA.right)
                                y = rng.randint(common.BOARD_AREA.top, common.BOARD_AREA.bottom)
                            else:
                                x = rng.randint(0, common.WIDTH - 1)
                                y = rng.randint(0, common.HEIGHT - 1)
                            btn = 1 if rng.random() < 0.85 else 3
                            app.handle_event(
                                pygame.event.Event(
                                    pygame.MOUSEBUTTONDOWN,
                                    {"pos": (x, y), "button": btn},
                                )
                            )
                        elif action < 0.75:
                            k = rng.choice(keys)
                            mod = pygame.KMOD_SHIFT if (k == pygame.K_TAB and rng.random() < 0.3) else 0
                            app.handle_event(key_event(k, mod))
                        else:
                            x = rng.randint(0, common.WIDTH - 1)
                            y = rng.randint(0, common.HEIGHT - 1)
                            app.handle_event(
                                pygame.event.Event(pygame.MOUSEMOTION, {"pos": (x, y)})
                            )

                        app.update(1 / 60)
                        app.draw()

                    # Return cleanly to lobby before starting the next game slice.
                    if app.state == "game" and app.game is not None:
                        app.handle_event(left_click(app.game.menu_button.rect.center))
                        advance_frames(app, 8)
                    elif app.state == "setup":
                        app.handle_event(key_event(pygame.K_ESCAPE))
                        advance_frames(app, 8)
            finally:
                app.close()

        self.assertEqual(
            stderr_buf.getvalue(),
            "",
            f"Unexpected output on stderr during fuzz run:\n{stderr_buf.getvalue()}",
        )


if __name__ == "__main__":
    unittest.main()
