"""Connect Four game: rules, alpha-beta AI, and pygame Game class.

Part 1 contains plain Python functions for the 6x7 rules and AI (no pygame
drawing, so they can be tested without a window).
Part 2 contains the Game(BaseGame) class that handles clicks, falling discs,
hover previews, and drawing inside common.BOARD_AREA.
"""

import math
import random
import pygame
import common
import sounds

# --- Part 1: Rules and AI (no pygame drawing) ---

ROWS = 6
COLS = 7
EMPTY = None

# Try centre columns first because centre control creates more 4-in-a-row lines
# and helps alpha-beta pruning cut off branches earlier.
COLUMN_ORDER = (3, 2, 4, 1, 5, 0, 6)

WIN_SCORE = 1_000_000
INF = 10_000_000

EASY_DEPTH = 2
HARD_DEPTH = 7
EASY_TIME_LIMIT = 1.0
HARD_TIME_LIMIT = 2.0
EASY_RANDOM_CHANCE = 0.25


def _build_all_lines():
    """Return all 69 four-cell lines on a 6x7 board (horizontal, vertical, diagonal)."""
    lines = []
    # Horizontal lines (6 rows x 4 starting columns = 24).
    for r in range(ROWS):
        for c in range(COLS - 3):
            lines.append(((r, c), (r, c + 1), (r, c + 2), (r, c + 3)))
    # Vertical lines (3 starting rows x 7 columns = 21).
    for r in range(ROWS - 3):
        for c in range(COLS):
            lines.append(((r, c), (r + 1, c), (r + 2, c), (r + 3, c)))
    # Down-right diagonal lines (3 starting rows x 4 starting columns = 12).
    for r in range(ROWS - 3):
        for c in range(COLS - 3):
            lines.append(((r, c), (r + 1, c + 1), (r + 2, c + 2), (r + 3, c + 3)))
    # Up-right diagonal lines (3 starting rows x 4 starting columns = 12).
    for r in range(3, ROWS):
        for c in range(COLS - 3):
            lines.append(((r, c), (r - 1, c + 1), (r - 2, c + 2), (r - 3, c + 3)))
    return tuple(lines)


ALL_LINES = _build_all_lines()


def new_board():
    """Create an empty 6x7 board. Row 0 is the top, row 5 is the bottom."""
    return [[EMPTY for _ in range(COLS)] for _ in range(ROWS)]


def copy_board(board):
    """Return a fresh copy of the 6x7 board."""
    return [row[:] for row in board]


def other_player(player):
    """Return the opponent's player number (0 -> 1, 1 -> 0)."""
    return 1 - player


def legal_columns(board):
    """Return all column indices (0..6) that still have space at the top."""
    return [c for c in range(COLS) if board[0][c] is EMPTY]


def ordered_legal_columns(board):
    """Return legal columns ordered from the centre outward."""
    return [c for c in COLUMN_ORDER if board[0][c] is EMPTY]


def landing_row(board, col):
    """Return the lowest empty row index in col, or None if col is full or invalid."""
    if col < 0 or col >= COLS:
        return None
    for r in range(ROWS - 1, -1, -1):
        if board[r][col] is EMPTY:
            return r
    return None


def drop(board, col, player):
    """Return (new_board, row) after dropping player's disc in col, or None if illegal.

    Does not modify the input board.
    """
    row = landing_row(board, col)
    if row is None:
        return None
    updated = copy_board(board)
    updated[row][col] = player
    return updated, row


def is_winning_move(board, row, col, player):
    """Return True if the disc at (row, col) completes four in a row for player."""
    directions = ((0, 1), (1, 0), (1, 1), (1, -1))
    for dr, dc in directions:
        count = 1
        # Count matching discs forward along this direction.
        r, c = row + dr, col + dc
        while 0 <= r < ROWS and 0 <= c < COLS and board[r][c] == player:
            count += 1
            r += dr
            c += dc
        # Count matching discs backward along the same line.
        r, c = row - dr, col - dc
        while 0 <= r < ROWS and 0 <= c < COLS and board[r][c] == player:
            count += 1
            r -= dr
            c -= dc
        if count >= 4:
            return True
    return False


def winner(board):
    """Check all 69 four-cell lines and return (player, four_cells) or (None, [])."""
    for line in ALL_LINES:
        (r0, c0), (r1, c1), (r2, c2), (r3, c3) = line
        first = board[r0][c0]
        if (
            first is not EMPTY
            and first == board[r1][c1]
            and first == board[r2][c2]
            and first == board[r3][c3]
        ):
            return first, list(line)
    return None, []


def is_full(board):
    """Return True when every column is full and no legal moves remain."""
    return all(board[0][c] is not EMPTY for c in range(COLS))


def evaluate_window(cells, player, opponent):
    """Score a single four-cell window from player's point of view."""
    mine = cells.count(player)
    theirs = cells.count(opponent)
    if mine > 0 and theirs > 0:
        # Both players occupy this window, so neither can make four here.
        return 0
    if mine == 4:
        return 10_000
    if theirs == 4:
        return -10_000
    if mine == 3:
        return 12
    if mine == 2:
        return 3
    if theirs == 3:
        return -14
    if theirs == 2:
        return -3
    return 0


def evaluate(board, player):
    """Estimate how good board is for player using centre control and 4-cell windows."""
    opponent = other_player(player)
    score = 0

    # Reward discs in the centre column because they join the most winning lines.
    centre_col = COLS // 2
    for r in range(ROWS):
        cell = board[r][centre_col]
        if cell == player:
            score += 4
        elif cell == opponent:
            score -= 4

    # Score every possible window of four cells.
    for (r0, c0), (r1, c1), (r2, c2), (r3, c3) in ALL_LINES:
        window = (board[r0][c0], board[r1][c1], board[r2][c2], board[r3][c3])
        score += evaluate_window(window, player, opponent)

    return score


def _alpha_beta_search(board, depth, alpha, beta, maximizing, ai_player, stop, cols_override=None):
    """Recursive alpha-beta helper that makes and undoes moves on board safely."""
    if stop is not None and stop():
        raise common.SearchStopped()

    cols = cols_override if cols_override is not None else ordered_legal_columns(board)
    if not cols:
        return 0, None
    if depth == 0:
        return evaluate(board, ai_player), None

    if maximizing:
        best_score = -INF
        best_col = cols[0]
        for col in cols:
            row = landing_row(board, col)
            board[row][col] = ai_player
            try:
                if is_winning_move(board, row, col, ai_player):
                    # Add remaining depth so faster wins always beat slower wins.
                    score = WIN_SCORE + (depth - 1)
                else:
                    score, _ = _alpha_beta_search(
                        board, depth - 1, alpha, beta, False, ai_player, stop
                    )
            finally:
                board[row][col] = EMPTY

            if score > best_score:
                best_score = score
                best_col = col
            if best_score > alpha:
                alpha = best_score
            if alpha >= beta:
                break
        return best_score, best_col

    opponent = other_player(ai_player)
    best_score = INF
    best_col = cols[0]
    for col in cols:
        row = landing_row(board, col)
        board[row][col] = opponent
        try:
            if is_winning_move(board, row, col, opponent):
                # Subtract remaining depth so the AI delays forced losses.
                score = -WIN_SCORE - (depth - 1)
            else:
                score, _ = _alpha_beta_search(
                    board, depth - 1, alpha, beta, True, ai_player, stop
                )
        finally:
            board[row][col] = EMPTY

        if score < best_score:
            best_score = score
            best_col = col
        if best_score < beta:
            beta = best_score
        if alpha >= beta:
            break
    return best_score, best_col


def alpha_beta(board, depth, alpha, beta, maximizing, ai_player, stop=None):
    """Return (score, best_col) using minimax with alpha-beta pruning.

    Works on a copy so the caller's board is never modified.
    """
    if stop is not None and stop():
        raise common.SearchStopped()

    win_player, _ = winner(board)
    if win_player == ai_player:
        return WIN_SCORE + depth, None
    if win_player is not None:
        return -WIN_SCORE - depth, None

    work_board = copy_board(board)
    return _alpha_beta_search(work_board, depth, alpha, beta, maximizing, ai_player, stop)


def choose_ai_move(board, ai_player, difficulty=common.HARD, stop=None):
    """Pick a legal column using iterative deepening alpha-beta on a board copy.

    Easy searches to depth 2 with some randomness.
    Hard searches up to depth 7 and always returns the best move from the last
    completed depth if time runs out.
    """
    work_board = copy_board(board)
    cols = ordered_legal_columns(work_board)
    if not cols:
        return None

    # Legal fallback move closest to the centre in case search stops immediately.
    best_col = cols[0]
    max_depth = HARD_DEPTH if difficulty == common.HARD else EASY_DEPTH

    try:
        for depth in range(1, max_depth + 1):
            # Try the previous depth's best move first to sharpen alpha-beta pruning.
            search_cols = [best_col] + [c for c in cols if c != best_col]
            score, col = _alpha_beta_search(
                work_board, depth, -INF, INF, True, ai_player, stop, cols_override=search_cols
            )
            if col is not None:
                best_col = col
            if score >= WIN_SCORE:
                break
    except common.SearchStopped:
        pass

    if difficulty == common.EASY and len(cols) > 1 and random.random() < EASY_RANDOM_CHANCE:
        return random.choice(cols)

    return best_col


# --- Part 2: Pygame UI and Game Class ---

import effects
import motion
import view

CELL_SIZE = 78
DISC_RADIUS = 31
GRID_LEFT = common.BOARD_AREA.left + 27   # 67
GRID_TOP = common.BOARD_AREA.top + 106    # 196
BOARD_RECT = pygame.Rect(
    GRID_LEFT - 12,
    GRID_TOP - 12,
    COLS * CELL_SIZE + 24,
    ROWS * CELL_SIZE + 24,
)
GHOST_Y = common.BOARD_AREA.top + 44      # 134

# Falling disc physics constants (design units and seconds).
GRAVITY = 3800.0
BOUNCE_FACTOR = 0.24
MIN_BOUNCE_SPEED = 140.0
REDUCED_DROP_SPEED = 1650.0
WIN_LIFT_DURATION = 0.30


class Game(common.BaseGame):
    """Connect Four game inside the Game Hub framework."""

    TITLE = "Connect Four"
    HAS_DIFFICULTY = True

    def __init__(self, mode, difficulty=common.EASY):
        # Cached moulded board layers, overlays, and ghost discs (rebuilt on theme or size change).
        self._board_theme = None
        self._board_size = None
        self.board_back = None
        self.board_front = None
        self._ghost_cache = {}
        self._dim_veil = None
        self._guide_surf = None
        super().__init__(mode, difficulty)

    def _ensure_surfaces(self):
        """Build or rebuild the moulded board front, recessed back, overlays, and ghost cache."""
        if (
            self._board_theme == common.CURRENT_THEME
            and self._board_size == view.size
            and self.board_front is not None
        ):
            return
        self._board_theme = common.CURRENT_THEME
        self._board_size = view.size
        self._ghost_cache.clear()
        board_px = view.rect(BOARD_RECT)
        self.board_back = self._build_board_back()
        self.board_front = self._build_board_front()
        self._dim_veil = pygame.Surface(board_px.size, pygame.SRCALPHA)
        self._guide_surf = pygame.Surface(
            (view.u(CELL_SIZE - 8), view.u(BOARD_RECT.height - 8)),
            pygame.SRCALPHA,
        )

    def _board_palette(self):
        """Return theme-appropriate colours for the moulded Connect Four chassis."""
        if common.CURRENT_THEME == "contrast":
            face = (24, 42, 86)
            return {
                "face_top": effects.lighter(face, 0.10),
                "face_bot": effects.darker(face, 0.16),
                "rim": common.BORDER,
                "bevel_light": effects.lighter(face, 0.42),
                "bevel_dark": (4, 8, 18),
                "cavity": common.BG,
                "cavity_shade": (0, 0, 0),
                "foot": (18, 30, 62),
            }
        # Midnight: deep indigo-cobalt moulded plastic harmonised with #4F7DFF accent.
        face = effects.mix(common.SURFACE_LIGHT, (52, 88, 178), 0.56)
        return {
            "face_top": effects.lighter(face, 0.08),
            "face_bot": effects.darker(face, 0.24),
            "rim": effects.lighter(face, 0.20),
            "bevel_light": effects.lighter(face, 0.30),
            "bevel_dark": effects.darker(face, 0.62),
            "cavity": effects.darker(common.BG, 0.25),
            "cavity_shade": (2, 4, 10),
            "foot": effects.darker(face, 0.38),
        }

    def _build_board_back(self):
        """Pre-render the dark hollow backing visible through empty board holes."""
        pal = self._board_palette()
        board_px = view.rect(BOARD_RECT)
        back = pygame.Surface(board_px.size, pygame.SRCALPHA)
        body = effects.vertical_gradient(
            board_px.size,
            effects.lighter(pal["cavity"], 0.04),
            pal["cavity"],
            radius=view.u(16),
        )
        back.blit(body, (0, 0))

        # Subtle hollow depressions behind every slot give empty cells depth.
        outer_r = view.u(DISC_RADIUS + 1)
        inner_r = view.u(DISC_RADIUS - 3)
        inner_off = view.u(2)
        inner = effects.lighter(pal["cavity"], 0.07)
        for r in range(ROWS):
            for c in range(COLS):
                cx, cy = view.at(self.cell_center(r, c))
                lx = cx - board_px.left
                ly = cy - board_px.top
                pygame.draw.circle(back, pal["cavity_shade"], (lx, ly), outer_r)
                pygame.draw.circle(back, inner, (lx + inner_off, ly + inner_off), inner_r)
        return back

    def _build_board_front(self):
        """Pre-render the 2x supersampled moulded board face with deep bevelled holes."""
        pal = self._board_palette()
        board_px = view.rect(BOARD_RECT)
        scale = 2 * view.scale
        big_w = board_px.width * 2
        big_h = board_px.height * 2
        rad = view.u(16) * 2

        front = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
        grad = effects.vertical_gradient((big_w, big_h), pal["face_top"], pal["face_bot"], radius=rad)
        front.blit(grad, (0, 0))

        # Subtle vertical ribbing between columns adds tactile moulded detail.
        rib_pad = int(round(14 * scale))
        rib_off = view.u(1)
        rib_w = view.u(2)
        for col in range(1, COLS):
            rx = (view.at((GRID_LEFT + col * CELL_SIZE, 0))[0] - board_px.left) * 2
            pygame.draw.line(front, (*pal["bevel_dark"], 45), (rx - rib_off, rib_pad), (rx - rib_off, big_h - rib_pad), rib_w)
            pygame.draw.line(front, (*pal["bevel_light"], 30), (rx + rib_off, rib_pad), (rx + rib_off, big_h - rib_pad), rib_w)

        # Subtle top slot notches show where discs enter each of the 7 columns.
        notch_half = int(round(18 * scale))
        notch_y = int(round(2 * scale))
        notch_w = max(1, int(round(36 * scale)))
        notch_h = max(1, int(round(4 * scale)))
        notch_rad = max(1, int(round(2 * scale)))
        for col in range(COLS):
            cx = (view.at(self.cell_center(0, col))[0] - board_px.left) * 2
            notch = pygame.Rect(cx - notch_half, notch_y, notch_w, notch_h)
            pygame.draw.rect(front, (*pal["bevel_dark"], 130), notch, border_radius=notch_rad)

        # Carve 42 counterbored holes: upper-left inner wall shaded, lower-right lit.
        hole_r = view.u(DISC_RADIUS) * 2
        collar_r = hole_r + int(round(5 * scale))
        bevel_r = hole_r + int(round(3 * scale))
        bevel_off = int(round(2 * scale))
        shadow_off = int(round(3 * scale))
        shade_pad = view.u(4)
        for r in range(ROWS):
            for c in range(COLS):
                cx, cy = view.at(self.cell_center(r, c))
                lx = (cx - board_px.left) * 2
                ly = (cy - board_px.top) * 2

                # Smooth multi-step counterbore collar + opposing light/shadow bevels.
                pygame.draw.circle(front, (*pal["bevel_dark"], 110), (lx, ly), collar_r)
                pygame.draw.circle(front, effects.mix(pal["face_top"], pal["bevel_light"], 0.45), (lx + bevel_off, ly + bevel_off), bevel_r)
                pygame.draw.circle(front, pal["bevel_dark"], (lx - bevel_off, ly - bevel_off), bevel_r)
                # Punch the clean transparent cutout so discs show from behind.
                pygame.draw.circle(front, (0, 0, 0, 0), (lx, ly), hole_r)

                # Cast a soft inner overhang shadow onto the top-left of discs seated behind.
                mid = hole_r + shade_pad
                shade = pygame.Surface((mid * 2, mid * 2), pygame.SRCALPHA)
                pygame.draw.circle(shade, (0, 0, 0, 82), (mid, mid), hole_r)
                pygame.draw.circle(shade, (0, 0, 0, 0), (mid + shadow_off, mid + shadow_off), hole_r)
                front.blit(shade, (lx - mid, ly - mid))

        # Crisp top-left bevel rim around the moulded shell.
        border_w = max(1, int(round((2 if common.CURRENT_THEME == "contrast" else 1) * scale)))
        pygame.draw.rect(front, pal["rim"], (0, 0, big_w, big_h), width=border_w, border_radius=rad)
        return pygame.transform.smoothscale(front, board_px.size)

    def _get_ghost_disc(self, player):
        """Return a cached semi-transparent dimensional disc for the hover preview."""
        colour = common.PLAYER_COLOURS[player]
        key = (player, colour)
        cached = self._ghost_cache.get(key)
        if cached is not None:
            return cached
        ghost = effects.disc(view.u(DISC_RADIUS - 2), colour, rings=True).copy()
        ghost.set_alpha(170)
        self._ghost_cache[key] = ghost
        return ghost

    def cell_center(self, row, col):
        """Return the (x, y) design-space centre of cell (row, col)."""
        x = GRID_LEFT + col * CELL_SIZE + CELL_SIZE // 2
        y = GRID_TOP + row * CELL_SIZE + CELL_SIZE // 2
        return (x, y)

    def column_at_pos(self, pos):
        """Return the column index (0..6) under design point pos, or None."""
        x, y = pos
        if not (common.BOARD_AREA.top <= y <= BOARD_RECT.bottom):
            return None
        if not (GRID_LEFT <= x < GRID_LEFT + COLS * CELL_SIZE):
            return None
        return int((x - GRID_LEFT) // CELL_SIZE)

    def new_round(self):
        """Reset the board and animation state for a new round."""
        self.board = new_board()
        self.falling = None
        self.win_cells = []
        self.win_lift = 0.0
        self.last_move = None
        self.hover_col = None
        self.pulse_time = 0.0
        self.message = "Click a column to drop a disc."

    def _can_human_act(self):
        """Return True when the human player is allowed to click a column."""
        return not self.over and self.falling is None and not self.is_ai_turn() and not self.ai.busy

    def _active_column(self):
        """Return the column highlighted by the keyboard cursor or mouse pointer."""
        if self._cursor_active:
            point = self._current_cursor_point(self._valid_targets())
            if point is not None:
                return self.column_at_pos(point)
        return self.hover_col

    def _start_drop(self, col, row, player):
        """Begin animating a falling disc into (row, col)."""
        cx, target_y = self.cell_center(row, col)
        self.falling = {
            "col": col,
            "row": row,
            "player": player,
            "x": cx,
            "y": float(GHOST_Y),
            "target_y": float(target_y),
            "vy": 0.0,
            "bounced": False,
        }

    def _finish_drop(self):
        """Place the landed disc on the board and check for win, draw, or next turn."""
        col = self.falling["col"]
        row = self.falling["row"]
        player = self.falling["player"]
        self.board[row][col] = player
        self.last_move = (row, col)
        self.falling = None

        # Always check winner before full board so a win on the last disc counts.
        win_player, cells = winner(self.board)
        if win_player is not None:
            self.win_cells = cells
            self.win_lift = 1.0 if motion.is_reduced() else 0.0
            self.message = ""
            self.finish(win_player)
            return

        if is_full(self.board):
            self.message = "All columns are full."
            self.finish(None)
            return

        self.current = other_player(self.current)
        if self.is_ai_turn():
            self.message = "Computer is choosing a column..."
        else:
            self.message = "Click a column to drop a disc."

    def _update_falling(self, dt):
        """Advance the falling disc with gravity and one small bounce (direct if reduced)."""
        disc = self.falling
        if motion.is_reduced():
            disc["vy"] = REDUCED_DROP_SPEED
            disc["y"] += disc["vy"] * dt
            if disc["y"] >= disc["target_y"]:
                disc["y"] = disc["target_y"]
                sounds.play("move")
                self._finish_drop()
            return

        disc["vy"] += GRAVITY * dt
        disc["y"] += disc["vy"] * dt

        if disc["y"] >= disc["target_y"]:
            disc["y"] = disc["target_y"]
            if not disc["bounced"]:
                sounds.play("move")
                rebound = disc["vy"] * BOUNCE_FACTOR
                if rebound >= MIN_BOUNCE_SPEED:
                    disc["vy"] = -rebound
                    disc["bounced"] = True
                else:
                    self._finish_drop()
            else:
                self._finish_drop()

    def keyboard_targets(self):
        """Return one row of (x, y) drop points above all currently open columns."""
        if self.over:
            return []
        cols = legal_columns(self.board)
        if not cols:
            return []
        return [[(self.cell_center(0, col)[0], GHOST_Y) for col in cols]]

    def handle_board_event(self, event):
        """Handle column hover and click events inside the board area."""
        if event.type == pygame.MOUSEMOTION:
            self.hover_col = self.column_at_pos(event.pos)
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if not self._can_human_act():
                return
            col = self.column_at_pos(event.pos)
            if col is None:
                return
            self.hover_col = col
            row = landing_row(self.board, col)
            if row is None:
                self.message = "That column is full. Try another."
                return
            self.message = ""
            self._start_drop(col, row, self.current)

    def update_game(self, dt):
        """Update pulse timer, win lift, falling disc animation, and background AI."""
        self.pulse_time += dt

        if self.over:
            if self.win_cells and self.win_lift < 1.0:
                if motion.is_reduced():
                    self.win_lift = 1.0
                else:
                    self.win_lift = min(1.0, self.win_lift + dt / WIN_LIFT_DURATION)
            return

        if self.falling is not None:
            self._update_falling(dt)
            return

        if self.is_ai_turn():
            if not self.ai.busy:
                limit = HARD_TIME_LIMIT if self.difficulty == common.HARD else EASY_TIME_LIMIT
                self.ai.start(
                    choose_ai_move,
                    copy_board(self.board),
                    self.current,
                    self.difficulty,
                    time_limit=limit,
                )
            else:
                col = self.ai.poll()
                if col is not None:
                    row = landing_row(self.board, col)
                    if row is None:
                        legal = ordered_legal_columns(self.board)
                        if not legal:
                            self.finish(None)
                            return
                        col = legal[0]
                        row = landing_row(self.board, col)
                    self._start_drop(col, row, self.current)

    def _draw_disc(self, surface, center, player, radius=None):
        """Blit a shaded, dimensional game disc from effects.py centered at a design point."""
        rad = view.u((DISC_RADIUS + 2) if radius is None else radius)
        colour = common.PLAYER_COLOURS[player]
        img = effects.disc(rad, colour, rings=True)
        surface.blit(img, img.get_rect(center=view.at(center)))

    def _draw_stand_base(self, surface):
        """Draw soft table shadow and a subtle moulded base lip beneath the board."""
        pal = self._board_palette()
        board_px = view.rect(BOARD_RECT)
        shadow_blur = view.u(14)
        shadow = effects.soft_shadow(board_px.size, view.u(16), blur=shadow_blur, alpha=115)
        surface.blit(shadow, (board_px.left - shadow_blur + view.u(2), board_px.top - shadow_blur + view.u(6)))

        # Subtle moulded base rail resting inside the bottom margin of BOARD_AREA.
        foot_rect = pygame.Rect(BOARD_RECT.left + 18, BOARD_RECT.bottom - 2, BOARD_RECT.width - 36, 9)
        pygame.draw.rect(surface, pal["foot"], view.rect(foot_rect), border_radius=view.u(5))
        pygame.draw.line(
            surface,
            pal["rim"],
            view.at((foot_rect.left + 8, foot_rect.top + 1)),
            view.at((foot_rect.right - 8, foot_rect.top + 1)),
            view.u(1),
        )

    def _draw_ghost_and_landing(self, surface, active_col):
        """Draw quiet column markers, the hovering ghost disc, and the landing target."""
        if not self._can_human_act():
            return

        show_hover = active_col is not None and landing_row(self.board, active_col) is not None

        # Subtle small diamond ticks above open columns so legal moves stay clear.
        marker_col = effects.mix(common.BORDER, common.MUTED, 0.55)
        for col in legal_columns(self.board):
            if show_hover and col == active_col:
                continue
            cx = self.cell_center(0, col)[0]
            cy = BOARD_RECT.top - 14
            diamond = [view.at(p) for p in ((cx, cy - 4), (cx + 4, cy), (cx, cy + 4), (cx - 4, cy))]
            pygame.draw.polygon(surface, marker_col, diamond)

        if not show_hover:
            return

        land_row = landing_row(self.board, active_col)
        colour = common.PLAYER_COLOURS[self.current]
        cx = self.cell_center(0, active_col)[0]

        # Hovering ghost disc with gentle bob (static under reduced motion).
        bob = 0.0 if motion.is_reduced() else math.sin(self.pulse_time * 4.2) * 2.5
        ghost = self._get_ghost_disc(self.current)
        surface.blit(ghost, ghost.get_rect(center=view.at((cx, GHOST_Y + bob))))

        # Clean downward chevron beneath the ghost disc.
        tip_y = GHOST_Y + DISC_RADIUS + 8 + bob * 0.5
        chevron = [view.at(p) for p in ((cx - 8, tip_y - 6), (cx, tip_y), (cx + 8, tip_y - 6))]
        pygame.draw.lines(surface, colour, False, chevron, view.u(3))

        # Landing hint: quiet tinted well plus notched circular target (shape + colour).
        lx, ly = self.cell_center(land_row, active_col)
        land_px = view.at((lx, ly))
        halo = effects.glow(view.u(DISC_RADIUS), colour, alpha=55)
        surface.blit(halo, halo.get_rect(center=land_px))
        pygame.draw.aacircle(surface, effects.lighter(colour, 0.25), land_px, view.u(DISC_RADIUS - 5), width=view.u(2))
        pygame.draw.aacircle(surface, common.TEXT, land_px, view.u(5))

        # Four short ticks around the landing ring distinguish it by shape alone.
        tick_w = view.u(2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            inner_pt = view.at((lx + dx * (DISC_RADIUS - 11), ly + dy * (DISC_RADIUS - 11)))
            outer_pt = view.at((lx + dx * (DISC_RADIUS - 5), ly + dy * (DISC_RADIUS - 5)))
            pygame.draw.line(surface, common.TEXT, inner_pt, outer_pt, tick_w)

    def _draw_last_move_marker(self, surface):
        """Draw a quiet geometric centre ring on the most recently dropped disc."""
        if self.last_move is None or self.win_cells:
            return
        lr, lc = self.last_move
        center = view.at(self.cell_center(lr, lc))
        pygame.draw.aacircle(surface, common.WHITE, center, view.u(8), width=view.u(2))
        pygame.draw.aacircle(surface, common.BG, center, view.u(3))

    def _draw_winning_four(self, surface):
        """Lift the four winning discs in front of the moulded board with ring markers."""
        if not self.win_cells:
            return

        lift = motion.ease_out(self.win_lift)
        board_px = view.rect(BOARD_RECT)

        # Calmly dim the rest of the rounded board so the winning four stand out.
        self._dim_veil.fill((0, 0, 0, 0))
        pygame.draw.rect(
            self._dim_veil,
            (0, 0, 0, int(round(78 * lift))),
            (0, 0, board_px.width, board_px.height),
            border_radius=view.u(16),
        )
        surface.blit(self._dim_veil, board_px.topleft)

        # Subtle connecting beam behind the lifted four discs.
        start_pt = self.cell_center(*self.win_cells[0])
        end_pt = self.cell_center(*self.win_cells[-1])
        lift_y = -5.0 * lift
        beam_a = view.pt((start_pt[0], start_pt[1] + lift_y))
        beam_b = view.pt((end_pt[0], end_pt[1] + lift_y))
        effects.rounded_line(surface, (*common.HIGHLIGHT, int(115 * lift)), beam_a, beam_b, view.u(8))

        # Subtle breathing on the ring marker (kept compact so neighbours never touch).
        wave = 0.0 if motion.is_reduced() else (0.5 + 0.5 * math.sin(self.pulse_time * 5.0))
        ring_r = view.u(DISC_RADIUS + 3 + 1.5 * wave)
        disc_r_px = view.u(DISC_RADIUS)
        ring_w = view.u(3)
        thin = view.u(1)
        tick_w = view.u(2)
        tick_inner = ring_r - view.u(2)
        tick_outer = ring_r + view.u(3)

        for row, col in self.win_cells:
            cx, cy = self.cell_center(row, col)
            player = self.board[row][col]
            if player is EMPTY:
                continue
            lifted = (cx, cy + lift_y)
            lifted_px = view.at(lifted)

            # Soft floating shadow and warm halo directly behind the lifted disc.
            shadow = effects.glow(view.u(DISC_RADIUS + 13), (0, 0, 0), alpha=int(130 * lift))
            surface.blit(shadow, shadow.get_rect(center=view.at((cx + 3, cy + 5))))
            aura = effects.glow(view.u(DISC_RADIUS + 12), common.HIGHLIGHT, alpha=int(72 * lift))
            surface.blit(aura, aura.get_rect(center=lifted_px))

            # Lifted dimensional disc drawn IN FRONT of board_front.
            self._draw_disc(surface, lifted, player, radius=DISC_RADIUS + 2)

            # Crisp machined ring marker with diagonal ticks (clean separation between neighbours).
            pygame.draw.aacircle(surface, common.HIGHLIGHT, lifted_px, ring_r, width=ring_w)
            pygame.draw.aacircle(surface, common.WHITE, lifted_px, disc_r_px, width=thin)
            diag = 0.7071
            for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                p1 = (lifted_px[0] + sx * diag * tick_inner, lifted_px[1] + sy * diag * tick_inner)
                p2 = (lifted_px[0] + sx * diag * tick_outer, lifted_px[1] + sy * diag * tick_outer)
                pygame.draw.line(surface, common.HIGHLIGHT, p1, p2, tick_w)

    def draw_board(self, surface):
        """Draw the moulded board, falling/settled discs behind it, hints, and winners."""
        self._ensure_surfaces()
        active_col = self._active_column()
        board_px = view.rect(BOARD_RECT)

        # 1. Ground shadow, stand base, and dark recessed backplate.
        self._draw_stand_base(surface)
        surface.blit(self.board_back, board_px.topleft)

        # 2. Subtle vertical light guide behind the hovered legal column.
        if self._can_human_act() and active_col is not None:
            if landing_row(self.board, active_col) is not None:
                self._guide_surf.fill((*common.PLAYER_COLOURS[self.current], 24))
                guide_pos = view.at((GRID_LEFT + active_col * CELL_SIZE + 4, BOARD_RECT.top + 4))
                surface.blit(self._guide_surf, guide_pos)

        # 3. Settled discs and the falling disc (drawn BEHIND the moulded front).
        win_set = set(self.win_cells) if self.win_cells else set()
        for r in range(ROWS):
            for c in range(COLS):
                cell = self.board[r][c]
                if cell is not EMPTY and (r, c) not in win_set:
                    self._draw_disc(surface, self.cell_center(r, c), cell)
                elif cell is not EMPTY and self.win_lift < 0.05:
                    self._draw_disc(surface, self.cell_center(r, c), cell)

        if self.falling is not None:
            self._draw_disc(
                surface,
                (self.falling["x"], self.falling["y"]),
                self.falling["player"],
            )

        # 4. Moulded board front with bevelled circular holes over the discs.
        surface.blit(self.board_front, board_px.topleft)

        # 5. Quiet centre marker on the most recently dropped disc.
        self._draw_last_move_marker(surface)

        # 6. Hover ghost disc, open column markers, and landing target reticle.
        self._draw_ghost_and_landing(surface, active_col)

        # 7. Lifted winning four discs with ring markers.
        self._draw_winning_four(surface)
