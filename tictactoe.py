"""Tic Tac Toe game for the Game Hub.

This file has two clear parts:
1. Pure game rules and minimax AI (no pygame drawing, easy to test on its own).
2. The Game(BaseGame) class that handles clicks, hover highlights, and animations.

Board numbering (stored as a list of 9 strings):
    0 | 1 | 2
    ---------
    3 | 4 | 5
    ---------
    6 | 7 | 8
"""

import math
import random
import pygame
import common
import sounds


# =============================================================================
# PART 1: GAME RULES AND AI (pure functions, no drawing)
# =============================================================================

EMPTY = ""
X = "X"  # Player 1
O = "O"  # Player 2 or Computer

# All 8 ways to get three in a row: 3 rows, 3 columns, and 2 diagonals.
WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # Rows
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # Columns
    (0, 4, 8), (2, 4, 6),             # Diagonals
)


def new_board():
    """Return an empty 3x3 board as a list of 9 empty strings."""
    return [EMPTY] * 9


def other_player(mark):
    """Return the opponent's mark ('O' for 'X', and 'X' for 'O')."""
    if mark == X:
        return O
    return X


def legal_moves(board):
    """Return a list of square numbers (0 to 8) that are still empty."""
    moves = []
    for index in range(9):
        if board[index] == EMPTY:
            moves.append(index)
    return moves


def check_winner(board):
    """Check whether either player has three marks in a line.

    Returns:
        (winner_mark, winning_line) if someone has won,
        (None, None) if nobody has won yet.
    """
    for line in WIN_LINES:
        a, b, c = line
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return board[a], line
    return None, None


def is_full(board):
    """Return True when every square on the board has been filled."""
    return EMPTY not in board


def minimax(board, is_maximising, ai_mark, depth=0, alpha=-100, beta=100, stop=None):
    """Evaluate a board position recursively from ai_mark's point of view.

    How scoring works:
    - AI win:   10 - depth  (smaller depth means a faster win, so higher score)
    - AI loss:  depth - 10  (larger depth means a slower loss, so less negative)
    - Draw:     0

    Alpha-beta pruning skips branches that cannot beat a move already found,
    giving the exact same result as plain minimax while running much faster.
    """
    if stop is not None and stop():
        raise common.SearchStopped()

    # Base cases: stop recursion as soon as the game is won or drawn.
    winner, _ = check_winner(board)
    if winner == ai_mark:
        return 10 - depth
    if winner is not None:
        return depth - 10
    if is_full(board):
        return 0

    human_mark = other_player(ai_mark)

    if is_maximising:
        # AI's turn: try every empty square and keep the highest score.
        best_score = -100
        for move in legal_moves(board):
            board[move] = ai_mark
            score = minimax(board, False, ai_mark, depth + 1, alpha, beta, stop)
            board[move] = EMPTY

            if score > best_score:
                best_score = score
            if best_score > alpha:
                alpha = best_score
            if beta <= alpha:
                break  # Opponent already has a better option earlier in the tree.
        return best_score

    # Opponent's turn: assume the opponent picks the lowest score for the AI.
    best_score = 100
    for move in legal_moves(board):
        board[move] = human_mark
        score = minimax(board, True, ai_mark, depth + 1, alpha, beta, stop)
        board[move] = EMPTY

        if score < best_score:
            best_score = score
        if best_score < beta:
            beta = best_score
        if beta <= alpha:
            break  # AI already has a better option earlier in the tree.
    return best_score


def best_move(board, ai_mark, stop=None):
    """Return the strongest legal square for ai_mark using full minimax.

    Always works on a copy of the board so the caller's board is never modified.
    """
    moves = legal_moves(board)
    if not moves:
        return None

    work_board = list(board)
    chosen_move = moves[0]  # Safe legal fallback if the search is stopped early.
    best_score = -100

    try:
        for move in moves:
            work_board[move] = ai_mark
            # After ai_mark places a mark, it is the opponent's turn to minimise.
            score = minimax(
                work_board,
                is_maximising=False,
                ai_mark=ai_mark,
                depth=1,
                alpha=best_score,
                beta=100,
                stop=stop,
            )
            work_board[move] = EMPTY

            if score > best_score:
                best_score = score
                chosen_move = move
    except common.SearchStopped:
        return chosen_move

    return chosen_move


def easy_move(board, ai_mark, stop=None):
    """Return a random legal move about half the time, or the minimax move otherwise."""
    moves = legal_moves(board)
    if not moves:
        return None
    if random.random() < 0.5:
        return random.choice(moves)
    return best_move(board, ai_mark, stop=stop)


def choose_ai_move(board, ai_mark, difficulty, stop=None):
    """Choose the computer's move according to the selected difficulty."""
    if difficulty == common.HARD:
        return best_move(board, ai_mark, stop=stop)
    return easy_move(board, ai_mark, stop=stop)


# =============================================================================
# PART 2: PYGAME INTERFACE AND ANIMATIONS
# =============================================================================

import effects
import motion
import view

# Layout measurements inside common.BOARD_AREA (600 x 600).
BOARD_PADDING = 24
CELL_SIZE = (common.BOARD_AREA.width - 2 * BOARD_PADDING) // 3  # 184 design units
GRID_LEFT = common.BOARD_AREA.left + BOARD_PADDING
GRID_TOP = common.BOARD_AREA.top + BOARD_PADDING

# Animation and AI pacing durations (in seconds).
MARK_ANIM_DURATION = 0.24
WIN_LINE_DELAY = 0.16
WIN_LINE_DURATION = 0.36
AI_PAUSE_DURATION = 0.45

# Mark geometry inside each 184 x 184 cell.
MARK_STROKE = 20
MARK_INSET = 46


class Game(common.BaseGame):
    """Interactive Tic Tac Toe built on top of BaseGame."""

    TITLE = "Tic Tac Toe"
    HAS_DIFFICULTY = True

    def __init__(self, mode, difficulty=common.EASY):
        # Cached carved slab and finished mark sprites (rebuilt on theme or size change).
        self._slab_surface = None
        self._slab_theme = None
        self._slab_size = None
        self._mark_cache = {}
        self._mark_theme = None
        self._mark_size = None
        super().__init__(mode, difficulty)

    def new_round(self):
        """Reset the board, hover state, animations, and AI timer for a new round."""
        self.board = new_board()
        self.hover_cell = None
        self.last_move = None

        # Each played cell gets a Tween from 0.0 to 1.0 to animate drawing X or O.
        self.mark_tweens = {}

        # Winning line state: set once a player gets three in a row.
        self.win_line = None
        self.win_delay = 0.0
        self.win_tween = None

        # Short pause before showing the AI's move so turns feel natural.
        self.ai_pause = 0.0
        self._update_turn_message()

    def _current_mark(self):
        """Return 'X' for Player 1 (current == 0) or 'O' for Player 2 / Computer."""
        return X if self.current == 0 else O

    def _update_turn_message(self):
        """Set a short helpful hint in the side panel for the active player."""
        if self.mode == common.MODE_AI:
            if self.current == 0:
                self.message = "You play X. Click any empty square."
            else:
                self.message = "Computer plays O."
        else:
            mark = self._current_mark()
            self.message = f"{self.names[self.current]} plays {mark}. Click an empty square."

    def _cell_rect(self, index):
        """Return the pygame.Rect on screen for cell index 0..8."""
        row = index // 3
        col = index % 3
        x = GRID_LEFT + col * CELL_SIZE
        y = GRID_TOP + row * CELL_SIZE
        return pygame.Rect(x, y, CELL_SIZE, CELL_SIZE)

    def _cell_at_pos(self, pos):
        """Convert a design (x, y) position to a cell index 0..8, or None if outside."""
        x, y = pos
        col = (x - GRID_LEFT) // CELL_SIZE
        row = (y - GRID_TOP) // CELL_SIZE
        if 0 <= row < 3 and 0 <= col < 3:
            return row * 3 + col
        return None

    def _is_animating(self):
        """Return True while any mark or the winning line is still animating."""
        for tween in self.mark_tweens.values():
            if not tween.done:
                return True
        if self.win_tween is not None and not self.win_tween.done:
            return True
        return False

    def _start_ai_turn(self):
        """Launch the background AI worker on a copy of the board with a short pause."""
        self.ai_pause = AI_PAUSE_DURATION
        board_copy = list(self.board)
        self.ai.start(choose_ai_move, board_copy, O, self.difficulty, time_limit=2.0)

    def _place_mark(self, cell):
        """Place the current player's mark in cell, start animations, and check win/draw."""
        mark = self._current_mark()
        self.board[cell] = mark
        self.last_move = cell
        anim_time = 0.0 if motion.is_reduced() else MARK_ANIM_DURATION
        self.mark_tweens[cell] = common.Tween(0.0, 1.0, anim_time)
        sounds.play("move")

        # Check for a winner first so a win on the 9th square counts as a win, not a draw.
        winner_mark, line = check_winner(self.board)
        if winner_mark is not None:
            self.win_line = line
            self.win_delay = 0.0 if motion.is_reduced() else WIN_LINE_DELAY
            win_time = 0.0 if motion.is_reduced() else WIN_LINE_DURATION
            self.win_tween = common.Tween(0.0, 1.0, win_time)
            self.message = "Three in a row!"
            winner_index = 0 if winner_mark == X else 1
            self.finish(winner_index)
            return

        if is_full(self.board):
            self.message = "All squares filled - draw!"
            self.finish(None)
            return

        # Switch to the other player.
        self.current = 1 - self.current
        self._update_turn_message()

        # If it is now the Computer's turn, start the background search right away.
        if self.is_ai_turn():
            self._start_ai_turn()

    # --- BaseGame hooks ---

    def keyboard_targets(self):
        """Return rows of clickable (x, y) centres for all currently empty squares."""
        if self.over:
            return []
        rows = []
        for row in range(3):
            points = []
            for col in range(3):
                index = row * 3 + col
                if self.board[index] == EMPTY:
                    points.append(self._cell_rect(index).center)
            if points:
                rows.append(points)
        return rows

    def handle_board_event(self, event):
        """Track hover highlights and handle left clicks on empty squares."""
        if event.type == pygame.MOUSEMOTION:
            self.hover_cell = self._cell_at_pos(event.pos)
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        # Ignore board clicks while a mark is animating or the AI is thinking.
        if self.is_ai_turn() or self.ai.busy or self._is_animating():
            return

        cell = self._cell_at_pos(event.pos)
        if cell is not None and self.board[cell] == EMPTY:
            self._place_mark(cell)

    def update_game(self, dt):
        """Advance mark and winning-line animations, and apply the AI's move when ready."""
        for tween in self.mark_tweens.values():
            tween.update(dt)

        if self.win_tween is not None:
            if self.win_delay > 0.0:
                self.win_delay = max(0.0, self.win_delay - dt)
            else:
                self.win_tween.update(dt)

        if self.is_ai_turn():
            # Start the AI worker if it is not already running.
            if not self.ai.busy:
                self._start_ai_turn()

            # Wait for the short natural pause and the player's mark animation to finish.
            if self.ai_pause > 0.0:
                self.ai_pause = max(0.0, self.ai_pause - dt)

            if self.ai_pause <= 0.0 and not self._is_animating():
                move = self.ai.poll()
                if move is not None and self.board[move] == EMPTY:
                    self._place_mark(move)

    def draw_board(self, surface):
        """Draw the carved stone slab, cell feedback, animated marks, and win light."""
        self._ensure_slab()
        surface.blit(self._slab_surface, view.rect(common.BOARD_AREA).topleft)

        can_act = (
            not self.over
            and not self.is_ai_turn()
            and not self.ai.busy
            and not self._is_animating()
        )
        focus_cell = self._active_preview_cell() if can_act else None
        win_cells = set(self.win_line) if self.win_line is not None else set()

        # Draw per-cell state overlays: hover preview, last-move dot, winning well frame.
        for index in range(9):
            rect = self._cell_rect(index)
            well = rect.inflate(-18, -18)
            if index in win_cells:
                self._draw_win_well(surface, well)
            elif index == focus_cell and self.board[index] == EMPTY:
                self._draw_hover_well(surface, rect, well)
            elif index == self.last_move and not win_cells:
                self._draw_last_move_dot(surface, well, self.board[index])

        # Draw all placed X and O marks; dim non-winning marks once someone wins.
        for index in range(9):
            mark = self.board[index]
            if mark == EMPTY:
                continue
            rect = self._cell_rect(index)
            dimmed = bool(win_cells) and (index not in win_cells)
            self._draw_placed_mark(surface, index, mark, rect, dimmed)

        # Draw the luminous winning stroke on top of the three winning marks.
        if self.win_line is not None and self.win_tween is not None and self.win_delay <= 0.0:
            self._draw_win_line(surface, self.win_line, self.win_tween.value)

    # --- Cached carved slab ---

    def _ensure_slab(self):
        """Build the carved slate board once per theme and window size so every frame stays fast."""
        if (
            self._slab_surface is not None
            and self._slab_theme == common.CURRENT_THEME
            and self._slab_size == view.size
        ):
            return

        board_px = view.rect(common.BOARD_AREA)
        slab = pygame.Surface(board_px.size, pygame.SRCALPHA)
        high_contrast = common.CURRENT_THEME == "contrast"

        # Carved stone slab resting inside the tabletop card with a clean margin.
        slab_rect = view.rect(common.BOARD_AREA.inflate(-20, -20)).move(-board_px.left, -board_px.top)
        slab_base = common.SURFACE if high_contrast else effects.mix(common.SURFACE, common.SURFACE_LIGHT, 0.36)
        slab_top = effects.lighter(slab_base, 0.08)
        slab_bot = effects.darker(slab_base, 0.14)
        radius = view.u(14)

        # Subtle ground shadow under the stone slab so it sits naturally on the table.
        shadow_blur = view.u(8)
        shadow = effects.soft_shadow(slab_rect.size, radius, blur=shadow_blur, alpha=95)
        slab.blit(shadow, (slab_rect.left - shadow_blur + view.u(1), slab_rect.top - shadow_blur + view.u(3)))

        body = effects.vertical_gradient(slab_rect.size, slab_top, slab_bot, radius=radius)
        slab.blit(body, slab_rect.topleft)

        # Delicate top-left bevel catch-light without creating a double white box.
        bevel_col = effects.lighter(slab_base, 0.24) if high_contrast else effects.lighter(slab_base, 0.16)
        pygame.draw.rect(slab, bevel_col, slab_rect, width=view.u(1), border_radius=radius)

        # Carve nine shallow recessed cells into the slab (aligned to each cell's pixel rect).
        for index in range(9):
            well_design = self._cell_rect(index).inflate(-18, -18)
            well = view.rect(well_design).move(-board_px.left, -board_px.top)
            self._carve_well(slab, well, slab_base, high_contrast)

        self._slab_surface = slab
        self._slab_theme = common.CURRENT_THEME
        self._slab_size = view.size

    def _carve_well(self, surface, well, slab_base, high_contrast):
        """Draw one shallow recessed stone well (pixel rect) with top-left inner shadow."""
        # Top of a recessed well sits in shadow; bottom catches ambient light.
        if high_contrast:
            well_top = common.BG
            well_bot = effects.lighter(common.BG, 0.06)
        else:
            well_top = effects.darker(slab_base, 0.36)
            well_bot = effects.darker(slab_base, 0.16)

        thin = view.u(1)
        radius = view.u(14)

        # Subtle raised lip catch-light on the lower-right outer rim of the well.
        lip_col = common.BORDER if high_contrast else effects.lighter(slab_base, 0.14)
        pygame.draw.rect(surface, lip_col, well.move(thin, thin), border_radius=view.u(15))

        # Recessed floor gradient.
        floor = effects.vertical_gradient(well.size, well_top, well_bot, radius=radius)
        surface.blit(floor, well.topleft)

        # Soft inner shadow along the upper-left wall of the recess.
        inner_shade = pygame.Surface(well.size, pygame.SRCALPHA)
        pygame.draw.rect(
            inner_shade,
            (0, 0, 0, 90 if not high_contrast else 120),
            (0, 0, well.width, well.height),
            width=view.u(4),
            border_radius=radius,
        )
        # Mask out the bottom-right side so shadow sits only on top and left.
        cut_shift = view.u(3)
        cut = pygame.Surface(well.size, pygame.SRCALPHA)
        pygame.draw.rect(
            cut,
            (255, 255, 255, 255),
            (0, 0, max(1, well.width - cut_shift), max(1, well.height - cut_shift)),
            border_radius=view.u(12),
        )
        inner_shade.blit(cut, (cut_shift, cut_shift), special_flags=pygame.BLEND_RGBA_SUB)
        surface.blit(inner_shade, well.topleft)

        # Quiet hairline rim to keep wells crisp in High Contrast mode.
        rim_col = common.BORDER if high_contrast else effects.darker(slab_base, 0.45)
        pygame.draw.rect(surface, rim_col, well, width=thin, border_radius=radius)

    # --- Cell overlays (hover, last move, win frame) ---

    def _active_preview_cell(self):
        """Return the cell under the keyboard cursor or mouse pointer."""
        if self._cursor_active:
            point = self._current_cursor_point(self._valid_targets())
            if point is not None:
                return self._cell_at_pos(point)
        return self.hover_cell

    def _draw_hover_well(self, surface, cell_rect, well):
        """Highlight an empty hovered well with a quiet tint, corner ticks, and ghost mark."""
        colour = common.PLAYER_COLOURS[self.current]
        well_px = view.rect(well)
        cell_px = view.rect(cell_rect)
        radius = view.u(14)

        # Soft tinted wash inside the shallow well.
        wash = pygame.Surface(well_px.size, pygame.SRCALPHA)
        pygame.draw.rect(wash, (*colour, 22), (0, 0, well_px.width, well_px.height), border_radius=radius)
        pygame.draw.rect(wash, (*colour, 95), (0, 0, well_px.width, well_px.height), width=view.u(1), border_radius=radius)
        surface.blit(wash, well_px.topleft)

        # Small corner dots give a non-colour shape cue that the cell is playable.
        dot_r = view.u(3)
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            px = well.centerx + dx * (well.width // 2 - 14)
            py = well.centery + dy * (well.height // 2 - 14)
            pygame.draw.aacircle(surface, (*colour, 140), view.at((px, py)), dot_r)

        # Faint ghost of the mark that will be placed here.
        sprite = self._get_mark_sprite(self._current_mark(), dimmed=False, size=cell_px.size).copy()
        sprite.set_alpha(68)
        surface.blit(sprite, cell_px.topleft)

    def _draw_last_move_dot(self, surface, well, mark):
        """Show a subtle shape marker (corner ring + dot) on the most recent move."""
        colour = common.P1_COLOUR if mark == X else common.P2_COLOUR
        center = view.at((well.right - 16, well.bottom - 16))
        pygame.draw.aacircle(surface, effects.lighter(colour, 0.25), center, view.u(4))
        pygame.draw.aacircle(surface, common.MUTED, center, view.u(7), width=view.u(1))

    def _draw_win_well(self, surface, well):
        """Give each winning cell a calm warm halo and subtle shaped corner brackets."""
        win_col = common.P1_COLOUR if self.winner == 0 else common.P2_COLOUR
        well_px = view.rect(well)
        wash = pygame.Surface(well_px.size, pygame.SRCALPHA)
        pygame.draw.rect(wash, (*win_col, 24), (0, 0, well_px.width, well_px.height), border_radius=view.u(14))
        # Subtle corner marks distinguish winning cells by shape as well as colour.
        inset = view.u(12)
        arm = view.u(13)
        line_w = view.u(2)
        col = (*effects.lighter(win_col, 0.35), 185)
        w, h = well_px.size
        corners = (
            ((inset, inset + arm), (inset, inset), (inset + arm, inset)),
            ((w - inset - arm, inset), (w - inset, inset), (w - inset, inset + arm)),
            ((inset, h - inset - arm), (inset, h - inset), (inset + arm, h - inset)),
            ((w - inset - arm, h - inset), (w - inset, h - inset), (w - inset, h - inset - arm)),
        )
        for pts in corners:
            pygame.draw.lines(wash, col, False, pts, line_w)
        surface.blit(wash, well_px.topleft)

    # --- Dimensional supersampled X and O drawing ---

    def _get_mark_sprite(self, mark, dimmed=False, size=None):
        """Return a cached, 2x supersampled dimensional X or O sprite for one cell."""
        if self._mark_theme != common.CURRENT_THEME or self._mark_size != view.size:
            self._mark_cache.clear()
            self._mark_theme = common.CURRENT_THEME
            self._mark_size = view.size

        if size is None:
            cell_px = view.u(CELL_SIZE)
            size = (cell_px, cell_px)

        key = (mark, dimmed, size)
        cached = self._mark_cache.get(key)
        if cached is not None:
            return cached

        base_colour = common.P1_COLOUR if mark == X else common.P2_COLOUR
        colour = effects.mix(base_colour, common.SURFACE, 0.54) if dimmed else base_colour

        # Render at 2x resolution and smoothscale down for silky anti-aliased edges.
        w, h = size
        big_w, big_h = w * 2, h * 2
        big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
        big_rect = pygame.Rect(0, 0, big_w, big_h)
        self._paint_mark(big, big_rect, mark, colour, progress=1.0, scale=2 * view.scale, dimmed=dimmed)

        sprite = pygame.transform.smoothscale(big, (w, h))
        if dimmed:
            sprite.set_alpha(145)
        self._mark_cache[key] = sprite
        return sprite

    def _draw_placed_mark(self, surface, index, mark, rect, dimmed):
        """Draw either the cached settled mark or its live stroke-by-stroke animation."""
        cell_px = view.rect(rect)
        tween = self.mark_tweens.get(index)
        if tween is None or tween.done:
            sprite = self._get_mark_sprite(mark, dimmed=dimmed, size=cell_px.size)
            surface.blit(sprite, cell_px.topleft)
            return

        # Stroke runs across the first 84% of the tween; final 16% gently settles.
        raw_t = min(1.0, tween.elapsed / tween.duration) if tween.duration > 0 else 1.0
        stroke_phase = 0.84
        if raw_t < stroke_phase:
            stroke_t = motion.ease_in_out(raw_t / stroke_phase)
            settle_scale = 1.0
        else:
            stroke_t = 1.0
            u = (raw_t - stroke_phase) / (1.0 - stroke_phase)
            settle_scale = 1.0 if motion.is_reduced() else (1.0 + 0.045 * math.sin(u * math.pi))

        colour = common.P1_COLOUR if mark == X else common.P2_COLOUR
        if stroke_t >= 0.999 and abs(settle_scale - 1.0) > 0.002:
            base = self._get_mark_sprite(mark, dimmed=dimmed, size=cell_px.size)
            scaled_w = max(1, int(round(cell_px.width * settle_scale)))
            scaled_h = max(1, int(round(cell_px.height * settle_scale)))
            scaled = pygame.transform.smoothscale(base, (scaled_w, scaled_h))
            surface.blit(scaled, scaled.get_rect(center=cell_px.center))
            return

        # Live stroke-by-stroke rendering onto the cell.
        self._paint_mark(surface, cell_px, mark, colour, progress=stroke_t, scale=view.scale, dimmed=dimmed)

    def _paint_mark(self, surface, rect, mark, colour, progress, scale=1, dimmed=False):
        """Paint a shaded, dimensional X or O onto a pixel rect with top-left studio lighting."""
        if progress <= 0.0:
            return

        stroke = max(1, int(round(MARK_STROKE * scale)))
        inset = MARK_INSET * scale
        shadow_col = (0, 0, 0, 75 if dimmed else 125)
        under_col = effects.darker(colour, 0.38)
        body_col = effects.darker(colour, 0.06)
        satin_col = (*effects.lighter(colour, 0.32), 85 if dimmed else 135)
        glint_col = (*effects.lighter(colour, 0.65), 65 if dimmed else 145)
        paint_fn = self._paint_x_layer if mark == X else self._paint_o_layer

        # 1. Grounded drop shadow and lower-right bevel underside.
        paint_fn(surface, rect, shadow_col, progress, stroke, offset=(3 * scale, 5 * scale), inset=inset)
        paint_fn(surface, rect, under_col, progress, stroke, offset=(1 * scale, 2 * scale), inset=inset)
        # 2. Main moulded body.
        paint_fn(surface, rect, body_col, progress, stroke, offset=(0, 0), inset=inset)

        # 3. Directional top-left satin sheen and specular ridge (stronger toward top-left).
        shine = pygame.Surface(rect.size, pygame.SRCALPHA)
        local_rect = pygame.Rect(0, 0, rect.width, rect.height)
        paint_fn(shine, local_rect, satin_col, progress, max(1, int(stroke * 0.56)), offset=(-1 * scale, -1 * scale), inset=inset)
        paint_fn(shine, local_rect, glint_col, progress, max(1, int(stroke * 0.22)), offset=(-2 * scale, -2 * scale), inset=(MARK_INSET + 1) * scale)
        # Fade highlight from top to bottom so light reads clearly from top-left.
        fade = effects.vertical_gradient(rect.size, (255, 255, 255), (90, 90, 90))
        shine.blit(fade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surface.blit(shine, rect.topleft)

    def _paint_x_layer(self, surface, rect, colour, progress, stroke, offset, inset):
        """Draw one shaded stroke pass of X; progress 0..1 animates both diagonals."""
        cx = rect.centerx + offset[0]
        cy = rect.centery + offset[1]
        half = min(rect.width, rect.height) // 2 - inset

        # First stroke: top-left to bottom-right (progress 0.0 -> 0.5).
        first_t = min(1.0, progress / 0.5)
        start1 = (cx - half, cy - half)
        end1 = (start1[0] + 2 * half * first_t, start1[1] + 2 * half * first_t)
        effects.rounded_line(surface, colour, start1, end1, stroke)

        # Second stroke: top-right to bottom-left (progress 0.5 -> 1.0).
        if progress > 0.5:
            second_t = min(1.0, (progress - 0.5) / 0.5)
            start2 = (cx + half, cy - half)
            end2 = (start2[0] - 2 * half * second_t, start2[1] + 2 * half * second_t)
            effects.rounded_line(surface, colour, start2, end2, stroke)

    def _paint_o_layer(self, surface, rect, colour, progress, stroke, offset, inset):
        """Draw one shaded pass of O; progress 0..1 sweeps clockwise from the top."""
        cx = rect.centerx + offset[0]
        cy = rect.centery + offset[1]
        radius = min(rect.width, rect.height) // 2 - inset
        stroke_px = max(1, int(round(stroke)))
        half_stroke = max(1, stroke_px // 2)

        if progress >= 0.999:
            pygame.draw.circle(
                surface,
                colour,
                (int(round(cx)), int(round(cy))),
                max(1, int(round(radius + half_stroke))),
                width=stroke_px,
            )
            return

        # Stamp closely spaced circles along the sweep arc for a smooth rounded end.
        steps = max(2, int(72 * max(1.0, view.scale) * progress))
        start_angle = -math.pi / 2.0
        sweep = math.tau * progress
        for i in range(steps + 1):
            angle = start_angle + sweep * (i / steps)
            px = int(round(cx + math.cos(angle) * radius))
            py = int(round(cy + math.sin(angle) * radius))
            pygame.draw.circle(surface, colour, (px, py), half_stroke)

    def _draw_win_line(self, surface, line, progress):
        """Draw a luminous stroke of light sweeping across the three winning marks."""
        if progress <= 0.0:
            return
        start_center = self._cell_rect(line[0]).center
        end_center = self._cell_rect(line[2]).center

        dx = end_center[0] - start_center[0]
        dy = end_center[1] - start_center[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return

        extend = 34.0
        ux, uy = dx / length, dy / length
        start = (start_center[0] - ux * extend, start_center[1] - uy * extend)
        full_end = (end_center[0] + ux * extend, end_center[1] + uy * extend)
        current_end = (
            start[0] + (full_end[0] - start[0]) * progress,
            start[1] + (full_end[1] - start[1]) * progress,
        )

        win_col = common.P1_COLOUR if self.winner == 0 else common.P2_COLOUR
        core_col = effects.lighter(win_col, 0.88)
        mid_col = effects.lighter(win_col, 0.38)
        start_px = view.pt(start)
        end_px = view.pt(current_end)

        # Layered light beam: wide soft aura, glowing mid beam, bright incandescent core.
        effects.rounded_line(surface, (*win_col, 48), start_px, end_px, view.u(30))
        effects.rounded_line(surface, (*mid_col, 140), start_px, end_px, view.u(15))
        effects.rounded_line(surface, core_col, start_px, end_px, view.u(6))

        # Soft radial blooms at the start and leading tip of the light stroke.
        end_glow = effects.glow(view.u(28), core_col, alpha=115)
        surface.blit(end_glow, end_glow.get_rect(center=(int(end_px[0]), int(end_px[1]))))
        start_glow = effects.glow(view.u(22), win_col, alpha=80)
        surface.blit(start_glow, start_glow.get_rect(center=(int(start_px[0]), int(start_px[1]))))
