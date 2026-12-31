"""Snakes and Ladders game: pure rules first, then the pygame Game class."""

import math
import random
import pygame
import common
import sounds

# --- Board layout constants (all inside common.BOARD_AREA) ---

GRID_SIZE = 10
CELL_SIZE = 50
BOARD_PIXEL_SIZE = GRID_SIZE * CELL_SIZE  # 500 x 500 design units
BOARD_LEFT = common.BOARD_AREA.left + (common.BOARD_AREA.width - BOARD_PIXEL_SIZE) // 2  # 90
BOARD_TOP = common.BOARD_AREA.top + 6  # 96

# Control bar along the bottom of BOARD_AREA (y = 606..682), clear of the side panel.
CONTROL_BAR = pygame.Rect(56, 606, 568, 76)
START_BOX = pygame.Rect(68, 614, 126, 60)
DICE_RECT = pygame.Rect(216, 614, 60, 60)
ROLL_BUTTON_RECT = pygame.Rect(294, 620, 152, 48)
STATUS_BOX = pygame.Rect(464, 614, 148, 60)

# Token resting slots inside the Start (position 0) box.
START_SLOTS = ((106, 652), (156, 652))

# Board colours chosen for high contrast with numbers, tokens, snakes, and ladders.
SQUARE_EVEN = (38, 48, 70)
SQUARE_ODD = (48, 60, 86)
SQUARE_START = (34, 68, 82)
SQUARE_FINISH = (86, 68, 28)
NUMBER_BG = (18, 24, 38, 220)

LADDER_OUTLINE = (92, 58, 12)
LADDER_FILL = (242, 192, 56)
LADDER_RUNG = (252, 218, 108)

SNAKE_OUTLINE = (14, 82, 42)
SNAKE_BODY = (34, 197, 94)
SNAKE_SPOT = (134, 239, 172)
SNAKE_TONGUE = (239, 68, 68)

DICE_FILL = (245, 247, 252)
DICE_SHADOW = (14, 18, 28)
DICE_PIP = (24, 30, 46)

# Animation timings (in seconds).
AI_ROLL_DELAY = 0.55
ROLL_DURATION = 0.45
ROLL_TICK = 0.07
STEP_DURATION = 0.14
LADDER_DURATION = 0.48
SNAKE_DURATION = 0.55

# All 8 ladders (start < end) and 8 snakes (start > end) in one dictionary.
# Every start and end square is unique, and none touch square 1 or square 100.
JUMPS = {
    # Ladders (climb up)
    3: 22,
    6: 27,
    11: 32,
    41: 62,
    45: 66,
    52: 71,
    75: 94,
    80: 99,
    # Snakes (slide down)
    36: 16,
    38: 17,
    49: 28,
    58: 37,
    68: 46,
    92: 73,
    96: 64,
    98: 78,
}

# Standard dice pip positions as (x_fraction, y_fraction) inside the die face.
PIP_LAYOUTS = {
    1: [(0.50, 0.50)],
    2: [(0.26, 0.26), (0.74, 0.74)],
    3: [(0.26, 0.26), (0.50, 0.50), (0.74, 0.74)],
    4: [(0.26, 0.26), (0.74, 0.26), (0.26, 0.74), (0.74, 0.74)],
    5: [(0.26, 0.26), (0.74, 0.26), (0.50, 0.50), (0.26, 0.74), (0.74, 0.74)],
    6: [(0.26, 0.24), (0.74, 0.24), (0.26, 0.50), (0.74, 0.50), (0.26, 0.76), (0.74, 0.76)],
}


# =====================================================================
# Part 1: Pure game rules and coordinate helpers (no pygame drawing)
# =====================================================================

def roll_die(rng=None):
    """Return a random die roll from 1 to 6."""
    if rng is None:
        return random.randint(1, 6)
    return rng.randint(1, 6)


def move_result(position, roll):
    """Return (landing_square, final_square) after rolling from position.

    An exact roll is required to reach 100. If position + roll goes past 100,
    the token stays where it is. Otherwise it lands on position + roll and
    then follows any ladder or snake starting on that square.
    """
    target = position + roll
    if target > 100:
        return (position, position)
    final = JUMPS.get(target, target)
    return (target, final)


def square_to_grid(square):
    """Convert square number 1..100 to (row, col) using zigzag numbering.

    Row 9 is the bottom row (1..10 left to right).
    Row 8 goes right to left (11..20), alternating up to row 0 (100..91).
    """
    if square < 1 or square > 100:
        raise ValueError(f"Square must be between 1 and 100, got {square}")
    index = square - 1
    row_from_bottom = index // GRID_SIZE
    offset = index % GRID_SIZE
    if row_from_bottom % 2 == 0:
        col = offset
    else:
        col = (GRID_SIZE - 1) - offset
    row = (GRID_SIZE - 1) - row_from_bottom
    return (row, col)


def square_to_pixel(square):
    """Return the center (x, y) in design units of square 1..100 inside BOARD_AREA."""
    row, col = square_to_grid(square)
    x = BOARD_LEFT + col * CELL_SIZE + CELL_SIZE // 2
    y = BOARD_TOP + row * CELL_SIZE + CELL_SIZE // 2
    return (x, y)


def snake_curve_point(head_pos, tail_pos, t):
    """Return a point (x, y) along a curvy S-shaped snake body for t in 0..1."""
    x1, y1 = head_pos
    x2, y2 = tail_pos
    dx = x2 - x1
    dy = y2 - y1
    length = math.hypot(dx, dy)
    if length == 0:
        return (x1, y1)

    # Perpendicular unit vector creates the side-to-side wave.
    px = -dy / length
    py = dx / length
    amplitude = min(16.0, length * 0.14)
    # Multiply by sin(pi * t) so the wave fades to zero at both head and tail.
    wave = math.sin(t * math.pi * 3.0) * math.sin(t * math.pi) * amplitude
    x = x1 + dx * t + px * wave
    y = y1 + dy * t + py * wave
    return (x, y)


# =====================================================================
# Part 2: Pygame Game class
# =====================================================================

import effects
import motion
import view

# Three organic snake palettes (outline, main body, diamond spot, highlight).
_SNAKE_PALETTES = (
    ((18, 70, 46), (42, 148, 98), (170, 236, 198), (94, 198, 146)),
    ((96, 36, 24), (196, 86, 62), (246, 206, 152), (232, 134, 106)),
    ((20, 62, 72), (44, 132, 146), (172, 226, 230), (92, 182, 194)),
)


def _board_palette():
    """Return theme-aware warm printed board colours read freshly at draw time."""
    if common.CURRENT_THEME == "contrast":
        return {
            "squares": (
                (248, 244, 234),
                (226, 220, 206),
                (242, 236, 220),
                (222, 228, 218),
            ),
            "start": (192, 238, 218),
            "finish": (254, 222, 118),
            "grid": (54, 50, 44),
            "frame": (30, 26, 22),
            "frame_edge": common.BORDER,
            "ink": (8, 11, 20),
            "finish_ink": (74, 42, 0),
            "pill_alpha": 248,
            "wood_dark": (78, 46, 16),
            "wood_mid": (176, 118, 52),
            "wood_light": (236, 188, 112),
            "arrow": (96, 88, 76),
        }
    return {
        "squares": (
            (226, 217, 198),
            (208, 216, 200),
            (224, 207, 193),
            (230, 221, 190),
        ),
        "start": (184, 222, 204),
        "finish": (238, 204, 124),
        "grid": (166, 154, 136),
        "frame": (64, 52, 42),
        "frame_edge": (122, 102, 82),
        "ink": (34, 28, 24),
        "finish_ink": (92, 54, 12),
        "pill_alpha": 236,
        "wood_dark": (92, 56, 24),
        "wood_mid": (186, 128, 66),
        "wood_light": (232, 186, 118),
        "arrow": (134, 122, 106),
    }


def _ladder_endpoints(start_sq, end_sq):
    """Return slightly lower-right-shifted endpoints so ladders avoid square numbers."""
    sx, sy = square_to_pixel(start_sq)
    ex, ey = square_to_pixel(end_sq)
    return (sx + 4, sy + 5), (ex + 4, ey + 5)


def _snake_endpoints(start_sq, end_sq):
    """Return slightly lower-right-shifted endpoints so snakes avoid square numbers."""
    hx, hy = square_to_pixel(start_sq)
    tx, ty = square_to_pixel(end_sq)
    return (hx + 4, hy + 7), (tx + 3, ty + 6)


class Game(common.BaseGame):
    """Snakes and Ladders built on top of BaseGame."""

    TITLE = "Snakes and Ladders"
    HAS_DIFFICULTY = False

    def __init__(self, mode, difficulty=common.EASY, rng=None):
        # Set up rng, cached sprites, and Roll button before BaseGame calls new_round().
        self.rng = rng if rng is not None else random.Random()
        self._board_surface = None
        self._board_theme = None
        self._board_size = None
        self._die_faces = {}
        self._die_theme = None
        self._die_size = None
        self._pawn_cache = {}
        self._pawn_theme = None
        self._pawn_size = None
        self.roll_button = common.Button(
            ROLL_BUTTON_RECT,
            "Roll Dice",
            font_size=17,
            kind="primary",
        )
        super().__init__(mode, difficulty)
        self.roll_button.accent = self.accent

    def new_round(self):
        """Reset both tokens to square 0 and clear all animations."""
        self.positions = [0, 0]
        self.phase = "idle"  # "idle", "rolling", "walking", or "jumping"
        self.dice_value = 1
        self.dice_display = 1
        self.roll_timer = 0.0
        self.roll_tick_timer = 0.0
        self.ai_timer = 0.0

        # Movement and jump animation state.
        self.step_queue = []
        self.step_tween = None
        self.pending_landing = 0
        self.pending_final = 0
        self.jump_tween = None
        self.jump_from_pos = (0, 0)
        self.jump_to_pos = (0, 0)
        self.jump_is_snake = False
        self.active_token_pos = None

        # Squares highlighted on the board for visual clarity.
        self.last_square = None
        self.jump_highlight = None  # (start_square, end_square, is_snake)
        self.message = "Click Roll Dice or the die to begin."

    def _can_human_roll(self):
        """Return True if a human player is allowed to roll right now."""
        return not self.over and self.phase == "idle" and not self.is_ai_turn()

    def _token_rest_pos(self, player):
        """Return the resting design position (x, y) for the given player."""
        square = self.positions[player]
        if square == 0:
            return START_SLOTS[player]
        cx, cy = square_to_pixel(square)
        # If both players share a square, offset them side by side.
        if self.positions[0] == self.positions[1]:
            offset = -10 if player == 0 else 10
            return (cx + offset, cy + 8)
        return (cx, cy + 6)

    def _start_roll(self):
        """Begin the dice-tumble animation for the current player."""
        self.dice_value = roll_die(self.rng)
        self.phase = "rolling"
        self.roll_timer = 0.0
        self.roll_tick_timer = 0.0
        self.jump_highlight = None
        self.message = f"{self.names[self.current]} is rolling..."
        sounds.play("dice")

    def _begin_walk(self, start_square, landing_square, final_square):
        """Start walking square by square from start_square to landing_square."""
        self.step_queue = list(range(start_square + 1, landing_square + 1))
        self.pending_landing = landing_square
        self.pending_final = final_square
        self.phase = "walking"
        self._start_next_step()

    def _start_next_step(self):
        """Create a Tween for the next single-square hop."""
        start_px = self.active_token_pos
        if start_px is None:
            start_px = self._token_rest_pos(self.current)
        next_square = self.step_queue[0]
        cx, cy = square_to_pixel(next_square)
        end_px = (cx, cy + 6)
        self.step_tween = common.Tween(start_px, end_px, STEP_DURATION)
        self.active_token_pos = start_px
        sounds.play("move")

    def _begin_jump(self, start_square, end_square):
        """Start sliding down a snake or climbing up a ladder."""
        self.phase = "jumping"
        self.jump_is_snake = end_square < start_square
        if self.jump_is_snake:
            self.jump_from_pos, self.jump_to_pos = _snake_endpoints(start_square, end_square)
        else:
            self.jump_from_pos, self.jump_to_pos = _ladder_endpoints(start_square, end_square)
        self.jump_highlight = (start_square, end_square, self.jump_is_snake)

        name = self.names[self.current]
        if self.jump_is_snake:
            self.jump_tween = common.Tween(0.0, 1.0, SNAKE_DURATION)
            self.message = f"{name} rolled {self.dice_value}: Snake {start_square} -> {end_square}!"
            sounds.play("capture")
        else:
            self.jump_tween = common.Tween(0.0, 1.0, LADDER_DURATION)
            self.message = f"{name} rolled {self.dice_value}: Ladder {start_square} -> {end_square}!"
            sounds.play("move")

    def _end_turn(self):
        """Finish the current move, check for a win, or switch turns."""
        player = self.current
        pos = self.positions[player]
        self.active_token_pos = None
        self.last_square = pos if pos > 0 else None
        self.phase = "idle"
        self.ai_timer = 0.0

        if pos == 100:
            self.message = f"{self.names[player]} reached 100!"
            self.finish(player)
            return

        self.current = 1 - self.current

    def keyboard_targets(self):
        """Return clickable die and Roll Dice button centres when human can roll."""
        if not self._can_human_roll():
            return []
        return [[DICE_RECT.center, ROLL_BUTTON_RECT.center]]

    def handle_board_event(self, event):
        """Handle clicks on the Roll button or the dice."""
        if not self._can_human_roll():
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        if self.roll_button.clicked(event) or DICE_RECT.collidepoint(event.pos):
            self._start_roll()

    def update_game(self, dt):
        """Advance button hover, AI wait timer, dice tumble, walking hops, and jumps."""
        self.roll_button.update(dt)
        if self.over:
            return

        if self.phase == "idle":
            if self.is_ai_turn():
                self.ai_timer += dt
                if self.ai_timer >= AI_ROLL_DELAY:
                    self.ai_timer = 0.0
                    self._start_roll()
            return

        if self.phase == "rolling":
            self._update_rolling(dt)
        elif self.phase == "walking":
            self._update_walking(dt)
        elif self.phase == "jumping":
            self._update_jumping(dt)

    def _update_rolling(self, dt):
        """Animate the tumbling die, then resolve the roll."""
        self.roll_timer += dt
        self.roll_tick_timer += dt

        if self.roll_tick_timer >= ROLL_TICK:
            self.roll_tick_timer = 0.0
            choices = [face for face in range(1, 7) if face != self.dice_display]
            self.dice_display = self.rng.choice(choices)

        if self.roll_timer < ROLL_DURATION:
            return

        # Show the true die value and apply the rules.
        self.dice_display = self.dice_value
        player = self.current
        pos = self.positions[player]
        landing, final = move_result(pos, self.dice_value)

        if landing == pos:
            needed = 100 - pos
            self.message = f"{self.names[player]} rolled {self.dice_value} - need {needed} to win!"
            self._end_turn()
        else:
            self._begin_walk(pos, landing, final)

    def _update_walking(self, dt):
        """Advance the token one square at a time."""
        self.step_tween.update(dt)
        self.active_token_pos = self.step_tween.value

        if not self.step_tween.done:
            return

        reached = self.step_queue.pop(0)
        self.positions[self.current] = reached
        self.last_square = reached

        if self.step_queue:
            self._start_next_step()
            return

        if self.pending_final != self.pending_landing:
            self._begin_jump(self.pending_landing, self.pending_final)
        else:
            name = self.names[self.current]
            self.message = f"{name} rolled {self.dice_value} -> square {reached}."
            self._end_turn()

    def _update_jumping(self, dt):
        """Slide the token along a snake curve or climb straight up a ladder."""
        self.jump_tween.update(dt)
        t = self.jump_tween.value

        if self.jump_is_snake:
            self.active_token_pos = snake_curve_point(self.jump_from_pos, self.jump_to_pos, t)
        else:
            x1, y1 = self.jump_from_pos
            x2, y2 = self.jump_to_pos
            self.active_token_pos = (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)

        if not self.jump_tween.done:
            return

        self.positions[self.current] = self.pending_final
        self._end_turn()

    # --- Cached warm printed board (squares, ladders, snakes, numbers) ---

    def _ensure_board_cache(self):
        """Pre-render the entire printed 10x10 board once per theme and window size."""
        if (
            self._board_surface is not None
            and self._board_theme == common.CURRENT_THEME
            and self._board_size == view.size
        ):
            return

        pal = _board_palette()
        frame_pad = 6
        frame_px = view.rect((
            BOARD_LEFT - frame_pad,
            BOARD_TOP - frame_pad,
            BOARD_PIXEL_SIZE + frame_pad * 2,
            BOARD_PIXEL_SIZE + frame_pad * 2,
        ))
        grid_px = view.rect((BOARD_LEFT, BOARD_TOP, BOARD_PIXEL_SIZE, BOARD_PIXEL_SIZE))
        fw, fh = frame_px.size
        gw, gh = grid_px.size
        frame_rad = view.u(10)
        board = pygame.Surface((fw, fh), pygame.SRCALPHA)

        # Warm wooden/printed outer border frame.
        pygame.draw.rect(board, pal["frame"], (0, 0, fw, fh), border_radius=frame_rad)
        pygame.draw.rect(board, pal["frame_edge"], (0, 0, fw, fh), width=view.u(2), border_radius=frame_rad)

        # 1. Warm printed grid of 100 softly varied squares.
        grid = pygame.Surface((gw, gh), pygame.SRCALPHA)
        self._paint_printed_squares(grid, pal)

        # 2. Supersampled 2x artwork layer for wooden ladders and patterned snakes.
        art_scale = 2 * view.scale
        art_big = pygame.Surface((gw * 2, gh * 2), pygame.SRCALPHA)
        self._paint_all_ladders(art_big, pal, scale=art_scale)
        self._paint_all_snakes(art_big, scale=art_scale)
        art = pygame.transform.smoothscale(art_big, (gw, gh))
        grid.blit(art, (0, 0))

        # 3. Crisp numbers on top of snakes and ladders so numbers are never hidden.
        self._paint_square_numbers(grid, pal)

        # Thin classic double-rule inner print line.
        pygame.draw.rect(grid, pal["grid"], (0, 0, gw, gh), width=view.u(1))
        board.blit(grid, (grid_px.left - frame_px.left, grid_px.top - frame_px.top))

        self._board_surface = board
        self._board_theme = common.CURRENT_THEME
        self._board_size = view.size

    def _paint_printed_squares(self, grid, pal):
        """Fill the 100 squares with warm softly varied parchment tones and subtle motifs."""
        tones = pal["squares"]
        grid_px = view.rect((BOARD_LEFT, BOARD_TOP, BOARD_PIXEL_SIZE, BOARD_PIXEL_SIZE))
        thin = view.u(1)
        arrow_w = view.u(2)
        arrow_dx, arrow_dy = view.u(4), view.u(3)
        arrow_off_x, arrow_off_y = view.u(12), view.u(10)
        for square in range(1, 101):
            row, col = square_to_grid(square)
            sq_design = (BOARD_LEFT + col * CELL_SIZE, BOARD_TOP + row * CELL_SIZE, CELL_SIZE, CELL_SIZE)
            rect = view.rect(sq_design).move(-grid_px.left, -grid_px.top)
            if square == 1:
                fill = pal["start"]
            elif square == 100:
                fill = pal["finish"]
            else:
                # Woven 4-tone pattern keeps adjacent cells distinct yet calm.
                tone_idx = ((row * 3) + col) % len(tones)
                fill = tones[tone_idx]
            pygame.draw.rect(grid, fill, rect)
            # Subtle top-left paper highlight inside each square.
            pygame.draw.line(grid, effects.lighter(fill, 0.14), rect.topleft, (rect.right - 1, rect.top), thin)
            pygame.draw.rect(grid, pal["grid"], rect, width=thin)

            # Printed star watermark inside square 100 and tiny arrow at row turns.
            if square == 100:
                self._paint_finish_star(grid, rect.center, pal["finish_ink"])
            elif square % 10 == 0 and square < 100:
                cx, cy = rect.centerx + arrow_off_x, rect.top + arrow_off_y
                pts = ((cx - arrow_dx, cy + arrow_dy), (cx, cy - arrow_dy), (cx + arrow_dx, cy + arrow_dy))
                pygame.draw.lines(grid, pal["arrow"], False, pts, arrow_w)

    def _paint_finish_star(self, surface, center, colour):
        """Paint a subtle five-point star watermark on square 100 (center in pixels)."""
        cx, cy = center[0] + view.u(4), center[1] + view.u(5)
        outer_r = 13.0 * view.scale
        inner_r = 5.5 * view.scale
        pts = []
        for i in range(10):
            angle = -math.pi / 2.0 + i * (math.pi / 5.0)
            rad = outer_r if i % 2 == 0 else inner_r
            pts.append((cx + math.cos(angle) * rad, cy + math.sin(angle) * rad))
        half = view.u(20)
        tint = pygame.Surface((half * 2, half * 2), pygame.SRCALPHA)
        local_pts = [(p[0] - cx + half, p[1] - cy + half) for p in pts]
        pygame.draw.polygon(tint, (*colour, 52), local_pts)
        surface.blit(tint, (int(cx - half), int(cy - half)))

    def _paint_all_ladders(self, surface, pal, scale=2):
        """Draw all wooden ladders with soft shadows on the supersampled art layer."""
        for start_sq, end_sq in sorted(JUMPS.items()):
            if end_sq <= start_sq:
                continue
            p1, p2 = _ladder_endpoints(start_sq, end_sq)
            local_a = ((p1[0] - BOARD_LEFT) * scale, (p1[1] - BOARD_TOP) * scale)
            local_b = ((p2[0] - BOARD_LEFT) * scale, (p2[1] - BOARD_TOP) * scale)
            self._paint_one_ladder(surface, local_a, local_b, pal, scale)

    def _paint_one_ladder(self, surface, start_pos, end_pos, pal, scale):
        """Draw one shaded wooden ladder with drop shadow, oak rails, and rungs."""
        x1, y1 = start_pos
        x2, y2 = end_pos
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 1:
            return

        ux, uy = dx / length, dy / length
        px, py = -uy, ux
        half_w = 7.5 * scale
        trim = 7.0 * scale

        sx, sy = x1 + ux * trim, y1 + uy * trim
        ex, ey = x2 - ux * trim, y2 - uy * trim

        rail_a = ((sx + px * half_w, sy + py * half_w), (ex + px * half_w, ey + py * half_w))
        rail_b = ((sx - px * half_w, sy - py * half_w), (ex - px * half_w, ey - py * half_w))

        inner_len = max(1.0, length - 2 * trim)
        rung_count = max(3, int(inner_len // (17 * scale)))
        rungs = []
        for i in range(1, rung_count):
            frac = i / rung_count
            rx = sx + (ex - sx) * frac
            ry = sy + (ey - sy) * frac
            rungs.append(((rx + px * half_w, ry + py * half_w), (rx - px * half_w, ry - py * half_w)))

        # Soft angled drop shadow shifted bottom-right (light is top-left).
        sh_x, sh_y = 3.0 * scale, 4.0 * scale
        shadow_col = (20, 14, 8, 72)
        for a, b in rungs:
            effects.rounded_line(surface, shadow_col, (a[0] + sh_x, a[1] + sh_y), (b[0] + sh_x, b[1] + sh_y), max(1, int(round(4 * scale))))
        for a, b in (rail_a, rail_b):
            effects.rounded_line(surface, shadow_col, (a[0] + sh_x, a[1] + sh_y), (b[0] + sh_x, b[1] + sh_y), max(1, int(round(5 * scale))))

        # Wooden rungs (dark walnut edge, warm oak body, top highlight).
        for a, b in rungs:
            effects.rounded_line(surface, pal["wood_dark"], a, b, max(1, int(round(4.5 * scale))))
            effects.rounded_line(surface, pal["wood_mid"], a, b, max(1, int(round(2.8 * scale))))
            effects.rounded_line(
                surface,
                pal["wood_light"],
                (a[0] - 0.5 * scale, a[1] - 0.8 * scale),
                (b[0] - 0.5 * scale, b[1] - 0.8 * scale),
                max(1, int(round(1.2 * scale))),
            )

        # Wooden side rails with top-left wood catch-light.
        for a, b in (rail_a, rail_b):
            effects.rounded_line(surface, pal["wood_dark"], a, b, max(1, int(round(5.5 * scale))))
            effects.rounded_line(surface, pal["wood_mid"], a, b, max(1, int(round(3.6 * scale))))
            effects.rounded_line(
                surface,
                pal["wood_light"],
                (a[0] - 0.8 * scale, a[1] - 0.8 * scale),
                (b[0] - 0.8 * scale, b[1] - 0.8 * scale),
                max(1, int(round(1.3 * scale))),
            )

    def _paint_all_snakes(self, surface, scale=2):
        """Draw all characterful snakes with smooth tapered patterned bodies."""
        snakes = [(s, e) for s, e in sorted(JUMPS.items()) if e < s]
        for idx, (start_sq, end_sq) in enumerate(snakes):
            palette = _SNAKE_PALETTES[idx % len(_SNAKE_PALETTES)]
            head, tail = _snake_endpoints(start_sq, end_sq)
            local_head = ((head[0] - BOARD_LEFT) * scale, (head[1] - BOARD_TOP) * scale)
            local_tail = ((tail[0] - BOARD_LEFT) * scale, (tail[1] - BOARD_TOP) * scale)
            self._paint_one_snake(surface, local_head, local_tail, palette, scale)

    def _paint_one_snake(self, surface, head_pos, tail_pos, palette, scale):
        """Paint one smooth tapered snake with drop shadow, dorsal diamonds, and eyes."""
        outline_col, body_col, spot_col, shine_col = palette
        # Evaluate the S-curve in 2x design units so wave amplitude scales with the window.
        base_scale = scale / 2.0
        base_head = (head_pos[0] / base_scale, head_pos[1] / base_scale)
        base_tail = (tail_pos[0] / base_scale, tail_pos[1] / base_scale)
        segments = int(round(84 * max(1.0, view.scale)))
        points = []
        for i in range(segments + 1):
            bx, by = snake_curve_point(base_head, base_tail, i / segments)
            points.append((bx * base_scale, by * base_scale))

        def body_radius(t):
            # Full neck tapering cleanly to a fine pointed tail.
            return max(1.6 * scale, (6.8 - 5.2 * (t ** 0.85)) * scale)

        # 1. Soft drop shadow beneath the winding body.
        sh_x, sh_y = 2.6 * scale, 3.6 * scale
        for i in range(segments, -1, -1):
            r = max(1, int(round(body_radius(i / segments) + 1.5 * scale)))
            px = int(round(points[i][0] + sh_x))
            py = int(round(points[i][1] + sh_y))
            pygame.draw.circle(surface, (16, 12, 8, 52), (px, py), r)

        # 2. Dark outline silhouette from tail to head.
        for i in range(segments, -1, -1):
            r = max(1, int(round(body_radius(i / segments) + 1.6 * scale)))
            pt = (int(round(points[i][0])), int(round(points[i][1])))
            pygame.draw.circle(surface, outline_col, pt, r)

        # 3. Smooth main body fill + subtle top-left lit dorsal sheen.
        for i in range(segments, -1, -1):
            r = max(1, int(round(body_radius(i / segments))))
            pt = (int(round(points[i][0])), int(round(points[i][1])))
            pygame.draw.circle(surface, body_col, pt, r)
            if r >= 3 * scale:
                hi_pt = (int(round(points[i][0] - 0.9 * scale)), int(round(points[i][1] - 0.9 * scale)))
                pygame.draw.circle(surface, shine_col, hi_pt, max(1, int(round(r * 0.48))))

        # 4. Repeating diamond scale markings along the back.
        for k in range(7, 84 - 6, 7):
            i = round(k * segments / 84)
            t = i / segments
            r = body_radius(t) * 0.56
            if r < 1.8 * scale:
                continue
            cx, cy = points[i]
            nx, ny = points[max(0, i - 1)]
            dx, dy = nx - cx, ny - cy
            dlen = math.hypot(dx, dy) or 1.0
            fx, fy = dx / dlen, dy / dlen
            px, py = -fy, fx
            diamond = (
                (cx + fx * r * 1.35, cy + fy * r * 1.35),
                (cx + px * r * 0.85, cy + py * r * 0.85),
                (cx - fx * r * 1.35, cy - fy * r * 1.35),
                (cx - px * r * 0.85, cy - py * r * 0.85),
            )
            pygame.draw.polygon(surface, spot_col, diamond)

        # 5. Sculpted almond-shaped snake head with eyes and delicate forked tongue.
        hx, hy = points[0]
        neck_idx = max(1, round(4 * segments / 84))
        nx, ny = points[neck_idx]
        fdx, fdy = hx - nx, hy - ny
        flen = math.hypot(fdx, fdy) or 1.0
        fx, fy = fdx / flen, fdy / flen
        px, py = -fy, fx

        # Forked tongue extending gently from the snout.
        mouth = (hx + fx * 8 * scale, hy + fy * 8 * scale)
        fork = (hx + fx * 12 * scale, hy + fy * 12 * scale)
        tip_l = (fork[0] + fx * 3.2 * scale + px * 2.6 * scale, fork[1] + fy * 3.2 * scale + py * 2.6 * scale)
        tip_r = (fork[0] + fx * 3.2 * scale - px * 2.6 * scale, fork[1] + fy * 3.2 * scale - py * 2.6 * scale)
        pygame.draw.line(surface, (216, 54, 62), mouth, fork, max(1, int(1.4 * scale)))
        pygame.draw.line(surface, (216, 54, 62), fork, tip_l, max(1, int(1.2 * scale)))
        pygame.draw.line(surface, (216, 54, 62), fork, tip_r, max(1, int(1.2 * scale)))

        # Head polygon: rounded snout + wider cheeks for real character.
        head_pts = (
            (hx + fx * 10.5 * scale, hy + fy * 10.5 * scale),
            (hx + fx * 4.0 * scale + px * 7.2 * scale, hy + fy * 4.0 * scale + py * 7.2 * scale),
            (hx - fx * 4.5 * scale + px * 6.8 * scale, hy - fy * 4.5 * scale + py * 6.8 * scale),
            (hx - fx * 8.0 * scale, hy - fy * 8.0 * scale),
            (hx - fx * 4.5 * scale - px * 6.8 * scale, hy - fy * 4.5 * scale - py * 6.8 * scale),
            (hx + fx * 4.0 * scale - px * 7.2 * scale, hy + fy * 4.0 * scale - py * 7.2 * scale),
        )
        pygame.draw.polygon(surface, outline_col, head_pts)
        inner_pts = [(hx + (pt[0] - hx) * 0.84, hy + (pt[1] - hy) * 0.84) for pt in head_pts]
        pygame.draw.polygon(surface, body_col, inner_pts)
        # Crown highlight on the upper-left side of the head.
        pygame.draw.circle(
            surface,
            shine_col,
            (int(round(hx - 1.5 * scale)), int(round(hy - 1.5 * scale))),
            max(1, int(round(3.8 * scale))),
        )

        # Expressive eyes with pupils and catchlights.
        for side in (-1, 1):
            ex = hx + fx * 2.5 * scale + px * 4.2 * scale * side
            ey = hy + fy * 2.5 * scale + py * 4.2 * scale * side
            pygame.draw.circle(surface, outline_col, (int(round(ex)), int(round(ey))), max(1, int(round(3.1 * scale))))
            pygame.draw.circle(surface, (252, 250, 240), (int(round(ex)), int(round(ey))), max(1, int(round(2.4 * scale))))
            pup = (int(round(ex + fx * 0.8 * scale)), int(round(ey + fy * 0.8 * scale)))
            pygame.draw.circle(surface, (18, 20, 24), pup, max(1, int(round(1.3 * scale))))

    def _paint_square_numbers(self, grid, pal):
        """Draw crisp square numbers on warm corner badges over all snakes and ladders."""
        font = common.get_font(14, bold=True)
        tones = pal["squares"]
        pad_w = view.u(5)
        pad_h = view.u(1)
        pill_rad = view.u(4)
        thin = view.u(1)
        for square in range(1, 101):
            row, col = square_to_grid(square)
            x = col * CELL_SIZE + 3
            y = row * CELL_SIZE + 2
            label = str(square)
            tw, th = font.size(label)

            if square == 1:
                base_tone = pal["start"]
            elif square == 100:
                base_tone = pal["finish"]
            else:
                base_tone = tones[((row * 3) + col) % len(tones)]

            # Tidy printed corner cartouche keeps every number 100% unobstructed.
            pill_w = tw + pad_w
            pill_h = max(1, th - pad_h)
            pill_col = (*effects.lighter(base_tone, 0.28), pal["pill_alpha"])
            pill_rim = (*effects.darker(base_tone, 0.20), 150)
            pill = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
            pygame.draw.rect(pill, pill_col, (0, 0, pill_w, pill_h), border_radius=pill_rad)
            pygame.draw.rect(pill, pill_rim, (0, 0, pill_w, pill_h), width=thin, border_radius=pill_rad)
            grid.blit(pill, view.at((x - 1, y)))

            text_col = pal["finish_ink"] if square == 100 else pal["ink"]
            common.draw_text(grid, label, 14, text_col, topleft=(x + 1, y - 1), bold=True)

    # --- Cached die and pawn sprites ---

    def _get_die_face(self, value):
        """Return a cached 2x supersampled sculpted ivory die face (1..6)."""
        if self._die_theme != common.CURRENT_THEME or self._die_size != view.size:
            self._die_faces.clear()
            self._die_theme = common.CURRENT_THEME
            self._die_size = view.size

        cached = self._die_faces.get(value)
        if cached is not None:
            return cached

        size = view.u(DICE_RECT.width)
        scale = 2 * view.scale
        big = size * 2
        surf = pygame.Surface((big, big), pygame.SRCALPHA)
        rad = int(round(12 * scale))

        # Warm ivory vertical gradient lit from top-left.
        top_col = (255, 254, 250) if common.CURRENT_THEME == "contrast" else (250, 246, 238)
        bot_col = (224, 218, 206) if common.CURRENT_THEME == "contrast" else (216, 208, 194)
        body = effects.vertical_gradient((big, big), top_col, bot_col, radius=rad)
        surf.blit(body, (0, 0))

        # Subtle sculpted inner bevel: bright top-left rim, warm shaded outer edge.
        inset = int(round(2 * scale))
        w_inner = max(1, int(round(scale)))
        w_outer = max(1, int(round(scale * 2)))
        pygame.draw.rect(
            surf,
            (255, 255, 255, 190),
            (inset, inset, max(1, big - 2 * inset), max(1, big - 2 * inset)),
            width=w_inner,
            border_radius=max(0, rad - view.u(2)),
        )
        pygame.draw.rect(surf, (132, 122, 108, 210), (0, 0, big, big), width=w_outer, border_radius=rad)

        # Recessed circular pips (1-pip gets a subtle classic ruby tint).
        pip_col = (186, 44, 58) if value == 1 else (24, 28, 38)
        pip_r = max(1, int(round((5.6 if value == 1 else 4.8) * scale)))
        shift = max(1, int(round(scale)))
        for fx, fy in PIP_LAYOUTS[value]:
            px = int(round(big * fx))
            py = int(round(big * fy))
            # Tiny bottom-right catchlight inside the recessed dimple.
            pygame.draw.circle(surf, (255, 255, 255, 210), (px + shift, py + shift), pip_r)
            pygame.draw.circle(surf, pip_col, (px, py), pip_r)
            pygame.draw.circle(surf, effects.darker(pip_col, 0.45), (px - shift // 2, py - shift // 2), max(view.u(2), pip_r // 2))

        face = pygame.transform.smoothscale(surf, (size, size))
        self._die_faces[value] = face
        return face

    def _get_pawn_sprite(self, player, compact=False):
        """Return a cached 2x supersampled tabletop pawn sprite for player 0 or 1."""
        if self._pawn_theme != common.CURRENT_THEME or self._pawn_size != view.size:
            self._pawn_cache.clear()
            self._pawn_theme = common.CURRENT_THEME
            self._pawn_size = view.size

        key = (player, compact)
        cached = self._pawn_cache.get(key)
        if cached is not None:
            return cached

        w_design, h_design = (23, 27) if compact else (26, 30)
        w, h = view.u(w_design), view.u(h_design)
        scale = 2 * view.scale
        bw, bh = w * 2, h * 2
        s_int = max(1, int(round(scale)))
        s2_int = max(1, int(round(2 * scale)))
        surf = pygame.Surface((bw, bh), pygame.SRCALPHA)

        colour = common.PLAYER_COLOURS[player]
        dark = effects.darker(colour, 0.50)
        mid_dark = effects.darker(colour, 0.24)
        light = effects.lighter(colour, 0.44)
        cx = bw // 2

        # 1. Weighted circular base ellipse.
        base_rect = pygame.Rect(
            cx - int(9.5 * scale),
            bh - int(9.5 * scale),
            max(1, int(19 * scale)),
            max(1, int(7.5 * scale)),
        )
        pygame.draw.ellipse(surf, dark, base_rect.inflate(s2_int, s2_int))
        pygame.draw.ellipse(surf, mid_dark, base_rect)
        pygame.draw.ellipse(surf, colour, base_rect.move(0, -s_int))

        # 2. Tapered sculpted pawn torso.
        torso = (
            (cx - int(7.6 * scale), bh - int(7 * scale)),
            (cx - int(3.8 * scale), int(11.5 * scale)),
            (cx + int(3.8 * scale), int(11.5 * scale)),
            (cx + int(7.6 * scale), bh - int(7 * scale)),
        )
        pygame.draw.polygon(surf, dark, torso)
        inner_torso = (
            (cx - int(6.4 * scale), bh - int(7.4 * scale)),
            (cx - int(3.0 * scale), int(12.0 * scale)),
            (cx + int(3.0 * scale), int(12.0 * scale)),
            (cx + int(6.4 * scale), bh - int(7.4 * scale)),
        )
        pygame.draw.polygon(surf, colour, inner_torso)

        # Left-side specular reflection along the tapered body.
        hi_torso = (
            (cx - int(4.6 * scale), bh - int(8.2 * scale)),
            (cx - int(2.2 * scale), int(13.0 * scale)),
            (cx - int(0.4 * scale), int(13.0 * scale)),
            (cx - int(1.6 * scale), bh - int(8.2 * scale)),
        )
        pygame.draw.polygon(surf, light, hi_torso)

        # 3. Turned collar ring under the head.
        collar = pygame.Rect(
            cx - int(4.8 * scale),
            int(10.5 * scale),
            max(1, int(9.6 * scale)),
            max(1, int(3.2 * scale)),
        )
        pygame.draw.ellipse(surf, dark, collar.inflate(s_int, s_int))
        pygame.draw.ellipse(surf, light, collar)

        # 4. Glossy spherical pawn head (lit from top-left).
        head_r = max(1, int(round((4.8 if compact else 5.5) * scale)))
        head_y = int(round(6.8 * scale))
        pygame.draw.circle(surf, dark, (cx, head_y), head_r + s_int)
        pygame.draw.circle(surf, colour, (cx, head_y), head_r)
        pygame.draw.circle(surf, light, (cx - int(1.5 * scale), head_y - int(1.6 * scale)), max(view.u(2), head_r // 2))
        pygame.draw.circle(surf, (255, 255, 255), (cx - int(1.8 * scale), head_y - int(2.0 * scale)), max(view.u(1), head_r // 4))

        # 5. Crisp pale medallion with bold player number for instant non-colour clarity.
        badge_y = bh - int(10.2 * scale)
        badge_r = max(1, int(round((4.2 if compact else 4.8) * scale)))
        pygame.draw.circle(surf, dark, (cx, badge_y), badge_r + s_int)
        pygame.draw.circle(surf, (250, 248, 244), (cx, badge_y), badge_r)
        badge_font = common.get_font(14 if compact else 16, bold=True)
        label = badge_font.render(str(player + 1), True, (12, 16, 26))
        surf.blit(label, label.get_rect(center=(cx, badge_y)))

        sprite = pygame.transform.smoothscale(surf, (w, h))
        self._pawn_cache[key] = sprite
        return sprite

    # --- Per-frame board drawing ---

    def draw_board(self, surface):
        """Draw the printed game board, live square highlights, controls, and pawns."""
        self._ensure_board_cache()

        # Soft table drop shadow and cached warm printed board.
        frame_px = view.rect((BOARD_LEFT - 6, BOARD_TOP - 6, BOARD_PIXEL_SIZE + 12, BOARD_PIXEL_SIZE + 12))
        blur = view.u(12)
        board_shadow = effects.soft_shadow(frame_px.size, view.u(10), blur=blur, alpha=110)
        surface.blit(board_shadow, (frame_px.left - blur, frame_px.top - blur + view.u(4)))
        surface.blit(self._board_surface, frame_px.topleft)

        self._draw_active_highlights(surface)
        self._draw_margin_labels(surface)
        self._draw_control_bar(surface)
        self._draw_tokens(surface)

    def _draw_active_highlights(self, surface):
        """Draw subtle non-neon shape markers for the last square and active jump."""
        if self.jump_highlight is not None:
            start_sq, end_sq, is_snake = self.jump_highlight
            colour = common.DANGER if is_snake else common.SUCCESS
            for sq in (start_sq, end_sq):
                row, col = square_to_grid(sq)
                rect = view.rect((BOARD_LEFT + col * CELL_SIZE + 2, BOARD_TOP + row * CELL_SIZE + 2, CELL_SIZE - 4, CELL_SIZE - 4))
                pygame.draw.rect(surface, colour, rect, width=view.u(3), border_radius=view.u(6))

        if self.last_square is not None:
            row, col = square_to_grid(self.last_square)
            rect = view.rect((BOARD_LEFT + col * CELL_SIZE + 3, BOARD_TOP + row * CELL_SIZE + 3, CELL_SIZE - 6, CELL_SIZE - 6))
            col_ring = common.PLAYER_COLOURS[self.current] if self.phase != "idle" else common.ACCENT
            # Corner brackets mark the most recently visited square by shape.
            arm = view.u(9)
            corners = (
                ((rect.left, rect.top + arm), rect.topleft, (rect.left + arm, rect.top)),
                ((rect.right - arm, rect.top), rect.topright, (rect.right, rect.top + arm)),
                ((rect.left, rect.bottom - arm), rect.bottomleft, (rect.left + arm, rect.bottom)),
                ((rect.right - arm, rect.bottom), rect.bottomright, (rect.right, rect.bottom - arm)),
            )
            for pts in corners:
                pygame.draw.lines(surface, (18, 22, 32), False, pts, view.u(4))
                pygame.draw.lines(surface, col_ring, False, pts, view.u(2))

    def _draw_margin_labels(self, surface):
        """Draw clean WIN and GO printed margin markers beside squares 100 and 1."""
        thin = view.u(1)
        badge_rad = view.u(8)
        # WIN badge beside square 100 (top-left).
        win_badge = pygame.Rect(42, BOARD_TOP + 11, 40, 28)
        effects.draw_card(surface, win_badge, common.SURFACE_LIGHT, radius=8, elevation=0.6)
        pygame.draw.rect(surface, common.HIGHLIGHT, view.rect(win_badge), width=thin, border_radius=badge_rad)
        common.draw_text(surface, "WIN", 14, common.HIGHLIGHT, center=win_badge.center, bold=True)

        # GO badge beside square 1 (bottom-left).
        go_y = BOARD_TOP + 9 * CELL_SIZE + 11
        go_badge = pygame.Rect(42, go_y, 40, 28)
        effects.draw_card(surface, go_badge, common.SURFACE_LIGHT, radius=8, elevation=0.6)
        pygame.draw.rect(surface, self.accent, view.rect(go_badge), width=thin, border_radius=badge_rad)
        common.draw_text(surface, "GO", 14, self.accent, center=go_badge.center, bold=True)

    def _draw_control_bar(self, surface):
        """Draw the Start bay, tumbling die, Roll Dice button, and square readout."""
        effects.draw_card(surface, CONTROL_BAR, common.SURFACE_LIGHT, radius=12, elevation=1)
        if common.CURRENT_THEME == "contrast":
            pygame.draw.rect(surface, common.BORDER, view.rect(CONTROL_BAR), width=view.u(2), border_radius=view.u(12))

        thin = view.u(1)
        tray_rad = view.u(10)

        # 1. Start (position 0) recessed tray.
        start_px = view.rect(START_BOX)
        pygame.draw.rect(surface, common.BG, start_px, border_radius=tray_rad)
        pygame.draw.rect(surface, common.BORDER, start_px, width=thin, border_radius=tray_rad)
        common.draw_text(surface, "START", 14, common.MUTED, center=(START_BOX.centerx, START_BOX.top + 12), bold=True)
        for sx, sy in START_SLOTS:
            slot_px = view.rect((sx - 12, sy + 6, 24, 10))
            pygame.draw.ellipse(surface, common.SURFACE_LIGHT, slot_px)
            pygame.draw.ellipse(surface, common.BORDER, slot_px, width=thin)

        # 2. Tumbling rounded die.
        self._draw_dice(surface)

        # 3. Roll Dice button styled via common.Button kinds.
        self.roll_button.accent = self.accent
        self.roll_button.colour = None
        if self._can_human_roll():
            self.roll_button.text = "Roll Dice"
            self.roll_button.kind = "primary"
            self.roll_button.text_colour = None
        elif self.phase == "rolling":
            self.roll_button.text = "Rolling..."
            self.roll_button.kind = "secondary"
            self.roll_button.text_colour = common.MUTED
        elif self.phase in ("walking", "jumping"):
            self.roll_button.text = "Moving..."
            self.roll_button.kind = "secondary"
            self.roll_button.text_colour = common.MUTED
        elif self.is_ai_turn():
            self.roll_button.text = "AI Turn..."
            self.roll_button.kind = "secondary"
            self.roll_button.text_colour = common.MUTED
        else:
            self.roll_button.text = "Roll Dice"
            self.roll_button.kind = "secondary"
            self.roll_button.text_colour = common.MUTED
        self.roll_button.draw(surface)

        # 4. Compact position readout for both players.
        status_px = view.rect(STATUS_BOX)
        pygame.draw.rect(surface, common.BG, status_px, border_radius=tray_rad)
        pygame.draw.rect(surface, common.BORDER, status_px, width=thin, border_radius=tray_rad)
        short_names = ["P1", "CPU" if self.mode == common.MODE_AI else "P2"]
        dot_r = view.u(6)
        for player in (0, 1):
            row_y = STATUS_BOX.top + 16 + player * 27
            dot_x = STATUS_BOX.left + 18
            dot = effects.disc(dot_r, common.PLAYER_COLOURS[player], rings=False)
            surface.blit(dot, dot.get_rect(center=view.at((dot_x, row_y))))
            common.draw_text(surface, short_names[player], 14, common.TEXT, topleft=(dot_x + 12, row_y - 9), bold=True)
            sq_label = f"Sq {self.positions[player]}"
            common.draw_text(surface, sq_label, 14, common.PLAYER_COLOURS[player], topleft=(STATUS_BOX.left + 80, row_y - 9), bold=True)

    def _draw_dice(self, surface):
        """Draw the sculpted ivory die with tumble rotation and lift while rolling."""
        face = self._get_die_face(self.dice_display)
        cx, cy = DICE_RECT.center
        angle = 0.0
        lift = 0.0

        # Quiet recessed pad beneath the die so it feels seated on the control bar.
        pad = view.rect(DICE_RECT.inflate(8, 8))
        pad_rad = view.u(13)
        pygame.draw.rect(surface, common.BG, pad, border_radius=pad_rad)
        pad_rim = effects.mix(common.BORDER, self.accent, 0.45) if self._can_human_roll() else common.BORDER
        pygame.draw.rect(surface, pad_rim, pad, width=view.u(1), border_radius=pad_rad)

        if self.phase == "rolling" and not motion.is_reduced():
            progress = min(1.0, self.roll_timer / max(0.01, ROLL_DURATION))
            damp = 1.0 - progress * 0.65
            angle = math.sin(self.roll_timer * 34.0) * 24.0 * damp
            lift = abs(math.sin(progress * math.pi * 2.0)) * 9.0 * damp

        # Soft ground shadow scales gently as the die lifts during a tumble.
        shadow_scale = max(0.75, 1.0 - lift * 0.02)
        sh_w = view.u(DICE_RECT.width * shadow_scale)
        sh_h = view.u(DICE_RECT.height * shadow_scale)
        shadow = effects.soft_shadow((sh_w, sh_h), view.u(11), blur=view.u(8), alpha=110)
        surface.blit(shadow, shadow.get_rect(center=view.at((cx + 2, cy + 4))))

        die_center = view.at((cx, cy - lift))
        if abs(angle) > 0.5:
            rotated = pygame.transform.rotozoom(face, angle, 1.0)
            surface.blit(rotated, rotated.get_rect(center=die_center))
        else:
            surface.blit(face, face.get_rect(center=die_center))

    def _current_hop_height(self):
        """Return vertical hop lift in design units for the currently moving pawn."""
        if motion.is_reduced():
            return 0.0
        if self.phase == "walking" and self.step_tween is not None and self.step_tween.duration > 0:
            u = min(1.0, self.step_tween.elapsed / self.step_tween.duration)
            return math.sin(u * math.pi) * 15.0
        if self.phase == "jumping" and not self.jump_is_snake and self.jump_tween is not None and self.jump_tween.duration > 0:
            # Gentle climbing bounce along the ladder rungs.
            u = min(1.0, self.jump_tween.elapsed / self.jump_tween.duration)
            return abs(math.sin(u * math.pi * 4.0)) * 5.0
        return 0.0

    def _draw_tokens(self, surface):
        """Draw both player pawns with grounded shadows and hopping lift."""
        order = [0, 1]
        if self.active_token_pos is not None and self.current == 0:
            order = [1, 0]

        for player in order:
            is_moving = (self.active_token_pos is not None and player == self.current)
            if is_moving:
                pos = self.active_token_pos
                compact = False
                hop_h = self._current_hop_height()
                solo_on_board = False
            else:
                pos = self._token_rest_pos(player)
                shared = self.positions[0] == self.positions[1] and self.positions[player] > 0
                compact = shared
                hop_h = 0.0
                solo_on_board = (self.positions[player] > 0) and not shared

            is_active = (player == self.current and not self.over)
            # Nudge solo resting pawns slightly lower-right so top-left square numbers stay clear.
            draw_pos = (pos[0] + 4, pos[1] + 2) if solo_on_board else pos
            self._draw_one_pawn(surface, player, draw_pos, compact, hop_h, is_active)

    def _draw_one_pawn(self, surface, player, pos, compact, hop_h, is_active):
        """Draw one pawn-shaped token with its grounded shadow and active turn ring."""
        gx = int(round(pos[0]))
        gy = int(round(pos[1])) + 12  # Ground contact point under the pawn base.

        # Active player ground ring (shape + colour cue on the board).
        if is_active and hop_h < 2.0:
            ring_w = 22 if compact else 25
            ring_h = 9 if compact else 10
            ring_rect = pygame.Rect(gx - ring_w // 2, gy - ring_h // 2, ring_w, ring_h)
            pygame.draw.ellipse(surface, (16, 20, 28), view.rect(ring_rect.inflate(4, 3)), width=view.u(3))
            pygame.draw.ellipse(surface, common.HIGHLIGHT, view.rect(ring_rect), width=view.u(2))

        # Grounded oval shadow shrinks slightly as the pawn hops upward.
        sh_scale = max(0.55, 1.0 - hop_h * 0.025)
        sh_w = max(view.u(8), view.u((18 if compact else 22) * sh_scale))
        sh_h = max(view.u(4), view.u(7 * sh_scale))
        pad = view.u(2)
        sh_surf = pygame.Surface((sh_w + pad * 2, sh_h + pad * 2), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_surf, (0, 0, 0, int(round(110 * sh_scale))), (pad, pad, sh_w, sh_h))
        surface.blit(sh_surf, sh_surf.get_rect(center=view.at((pos[0] + 2, pos[1] + 13))))

        # Blit the sculpted 2x supersampled pawn lifted by hop_h.
        sprite = self._get_pawn_sprite(player, compact=compact)
        sprite_rect = sprite.get_rect(midbottom=view.at((pos[0], pos[1] + 14 - hop_h)))
        surface.blit(sprite, sprite_rect)
