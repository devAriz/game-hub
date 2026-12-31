"""Rock Paper Scissors (Best of 5) for the Game Hub.

Part 1 contains the plain rules and move predictor (no pygame drawing).
Part 2 contains the Game(BaseGame) class for both vs AI and 2-player modes.
"""

import math
import random
import pygame
import common
import sounds

# ---------------------------------------------------------------------------
# Part 1: Rules and AI (plain Python, no pygame drawing)
# ---------------------------------------------------------------------------

ROCK = "rock"
PAPER = "paper"
SCISSORS = "scissors"
CHOICES = (ROCK, PAPER, SCISSORS)

LABELS = {
    ROCK: "Rock",
    PAPER: "Paper",
    SCISSORS: "Scissors",
}

SHORT_LABELS = {
    ROCK: "R",
    PAPER: "P",
    SCISSORS: "S",
}

# Each move maps to the move it defeats.
BEATS = {
    ROCK: SCISSORS,
    PAPER: ROCK,
    SCISSORS: PAPER,
}

# Each move maps to the move that defeats it.
COUNTER_MOVE = {
    ROCK: PAPER,
    PAPER: SCISSORS,
    SCISSORS: ROCK,
}

# First player to 3 round wins takes the Best-of-5 match.
WINS_NEEDED = 3

# Small chance for the AI to pick randomly so it is not completely robotic.
AI_RANDOM_CHANCE = 0.15


def round_winner(p1_choice, p2_choice):
    """Return 0 if Player 1 wins, 1 if Player 2/Computer wins, or None on a draw."""
    if p1_choice == p2_choice:
        return None
    if BEATS[p1_choice] == p2_choice:
        return 0
    return 1


def outcome_reason(p1_choice, p2_choice):
    """Return a short phrase describing why a round ended the way it did."""
    if p1_choice == p2_choice:
        return f"Both chose {LABELS[p1_choice]}"
    pair = {p1_choice, p2_choice}
    if pair == {ROCK, SCISSORS}:
        return "Rock crushes Scissors"
    if pair == {PAPER, ROCK}:
        return "Paper covers Rock"
    return "Scissors cut Paper"


def predict_player_move(history, rng=None):
    """Predict the player's next move using ONLY past player moves.

    Strategy:
    1. Count what the player usually played right after their last move.
    2. Otherwise, count their overall most common past move.
    3. If there is no history yet, choose at random.
    """
    if rng is None:
        rng = random

    # Rule 1: Look at moves that followed the player's most recent move.
    if len(history) >= 2:
        last_move = history[-1]
        after_last = {ROCK: 0, PAPER: 0, SCISSORS: 0}
        for i in range(len(history) - 1):
            if history[i] == last_move:
                next_move = history[i + 1]
                after_last[next_move] += 1
        best_count = max(after_last.values())
        if best_count > 0:
            top_moves = [move for move in CHOICES if after_last[move] == best_count]
            return rng.choice(top_moves)

    # Rule 2: Fall back to the player's overall most frequent past move.
    if history:
        counts = {ROCK: 0, PAPER: 0, SCISSORS: 0}
        for move in history:
            counts[move] += 1
        best_count = max(counts.values())
        top_moves = [move for move in CHOICES if counts[move] == best_count]
        return rng.choice(top_moves)

    # Rule 3: No past moves yet, so guess at random.
    return rng.choice(CHOICES)


def choose_ai_move(history, rng=None, random_chance=AI_RANDOM_CHANCE):
    """Choose the AI's move from past player moves only.

    Plays the move that beats the prediction, with a small chance of a random move.
    """
    if rng is None:
        rng = random
    predicted = predict_player_move(history, rng=rng)
    if rng.random() < random_chance:
        return rng.choice(CHOICES)
    return COUNTER_MOVE[predicted]


# ---------------------------------------------------------------------------
# Part 2: Shape drawing helpers and Game(BaseGame)
# ---------------------------------------------------------------------------

import effects
import motion
import view

# Two-player keyboard controls.
P1_KEYS = {
    pygame.K_a: ROCK,
    pygame.K_s: PAPER,
    pygame.K_d: SCISSORS,
}
P2_KEYS = {
    pygame.K_j: ROCK,
    pygame.K_k: PAPER,
    pygame.K_l: SCISSORS,
}

# Animation timings (in seconds).
SHAKE_DURATION = 0.75
REVEAL_DURATION = 1.10

# Caches for supersampled hands and the duel stage backdrop (rebuilt per theme/size).
_HAND_CACHE = {}
_STAGE_CACHE = {}
_CACHE_VIEW = None


def _sync_cache_scale():
    """Drop cached pictures when the window size or scale changes so memory stays bounded."""
    global _CACHE_VIEW
    current_view = (view.size, view.scale)
    if _CACHE_VIEW != current_view:
        _HAND_CACHE.clear()
        _STAGE_CACHE.clear()
        _CACHE_VIEW = current_view


def _rps_palette():
    """Return theme-aware colours for the duel stage, hands, and badges."""
    accent = (255, 64, 141)  # Magenta accent from theme.GAME_INFO["rps"]
    if common.CURRENT_THEME == "contrast":
        return {
            "stage_top": (18, 22, 34),
            "stage_bot": (10, 12, 18),
            "stage_line": common.BORDER,
            "hand_hi": (255, 255, 255),
            "hand_base": (236, 240, 248),
            "hand_lo": (176, 184, 202),
            "hand_out": (16, 20, 30),
            "cuff_trim": (255, 232, 128),
            "accent": effects.lighter(accent, 0.16),
            "ready_bg": (14, 52, 44),
        }
    return {
        "stage_top": (22, 29, 48),
        "stage_bot": (12, 16, 28),
        "stage_line": (48, 60, 88),
        "hand_hi": (250, 252, 255),
        "hand_base": (222, 229, 242),
        "hand_lo": (158, 168, 192),
        "hand_out": (22, 28, 44),
        "cuff_trim": (232, 196, 106),
        "accent": accent,
        "ready_bg": (18, 54, 48),
    }


def _studio_gradient(size, hi_col, mid_col, lo_col):
    """Build a fast 2D top-left studio lighting gradient Surface."""
    w = max(2, int(size[0]))
    h = max(2, int(size[1]))
    grid = pygame.Surface((3, 3), pygame.SRCALPHA)
    m_hi = effects.mix(hi_col, mid_col, 0.45)
    m_lo = effects.mix(mid_col, lo_col, 0.52)
    rows = (
        ((*hi_col, 255), (*m_hi, 255), (*mid_col, 255)),
        ((*m_hi, 255), (*mid_col, 255), (*m_lo, 255)),
        ((*mid_col, 255), (*m_lo, 255), (*lo_col, 255)),
    )
    for gy in range(3):
        for gx in range(3):
            grid.set_at((gx, gy), rows[gy][gx])
    return pygame.transform.smoothscale(grid, (w, h))


def _draw_solid_capsule(surface, p1, p2, radius, colour):
    """Draw a smooth solid rounded capsule between p1 and p2."""
    x1, y1 = p1
    x2, y2 = p2
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    r = max(1, int(round(radius)))
    if dist < 1e-4:
        pygame.draw.circle(surface, colour, (int(round(x1)), int(round(y1))), r)
        return
    nx = -dy / dist * radius
    ny = dx / dist * radius
    quad = [
        (x1 + nx, y1 + ny),
        (x2 + nx, y2 + ny),
        (x2 - nx, y2 - ny),
        (x1 - nx, y1 - ny),
    ]
    pygame.draw.polygon(surface, colour, quad)
    pygame.draw.circle(surface, colour, (int(round(x1)), int(round(y1))), r)
    pygame.draw.circle(surface, colour, (int(round(x2)), int(round(y2))), r)


def _draw_shaded_capsule(surface, p1, p2, radius, hi_col, mid_col, lo_col, outline_col, outline_w):
    """Draw a studio-shaded anatomical finger/cuff capsule with crisp outline."""
    # Draw crisp dark outline silhouette slightly enlarged behind the shaded capsule.
    _draw_solid_capsule(surface, p1, p2, radius + outline_w, outline_col)

    x1, y1 = p1
    x2, y2 = p2
    pad = int(math.ceil(radius)) + 4
    min_x = int(math.floor(min(x1, x2))) - pad
    min_y = int(math.floor(min(y1, y2))) - pad
    bw = max(4, int(math.ceil(max(x1, x2))) + pad - min_x)
    bh = max(4, int(math.ceil(max(y1, y2))) + pad - min_y)

    lp1 = (x1 - min_x, y1 - min_y)
    lp2 = (x2 - min_x, y2 - min_y)

    mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
    _draw_solid_capsule(mask, lp1, lp2, radius, (255, 255, 255, 255))

    grad = _studio_gradient((bw, bh), hi_col, mid_col, lo_col)
    # Soft ridge specular along the top-left of the capsule.
    spec = pygame.Surface((bw, bh), pygame.SRCALPHA)
    shift = radius * 0.22
    _draw_solid_capsule(
        spec,
        (lp1[0] - shift, lp1[1] - shift),
        (lp2[0] - shift, lp2[1] - shift),
        max(1.0, radius * 0.34),
        (*hi_col, 115),
    )
    grad.blit(spec, (0, 0))
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surface.blit(grad, (min_x, min_y))


def _draw_shaded_polygon(surface, points, hi_col, mid_col, lo_col, outline_col, outline_w):
    """Draw a studio-shaded contoured palm polygon with crisp outline."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    pad = outline_w + 4
    min_x = int(math.floor(min(xs))) - pad
    min_y = int(math.floor(min(ys))) - pad
    bw = max(4, int(math.ceil(max(xs))) + pad - min_x)
    bh = max(4, int(math.ceil(max(ys))) + pad - min_y)
    local_pts = [(p[0] - min_x, p[1] - min_y) for p in points]

    mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), local_pts)
    grad = _studio_gradient((bw, bh), hi_col, mid_col, lo_col)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    surface.blit(grad, (min_x, min_y))
    pygame.draw.polygon(surface, outline_col, points, width=outline_w)


def _render_hand_surface(choice, cuff_rgb, facing, out_size):
    """Render one 2x supersampled sculpted hand (out_size in pixels) with cuff, shading, and drop shadow."""
    pal = _rps_palette()
    big = out_size * 2
    work = pygame.Surface((big, big), pygame.SRCALPHA)
    cx = big * 0.50
    cy = big * 0.53
    s = big * 0.0112  # Maps canonical hand coordinates (~ -35..+35) onto canvas

    hi, mid, lo = pal["hand_hi"], pal["hand_base"], pal["hand_lo"]
    out = pal["hand_out"]
    ow = max(3, int(round(2.4 * s)))

    cuff_hi = effects.lighter(cuff_rgb, 0.30)
    cuff_lo = effects.darker(cuff_rgb, 0.35)

    def pt(dx, dy):
        return (cx + dx * s, cy + dy * s)

    # 1. Sculpted wrist cuff seated flush against the base of the palm.
    _draw_shaded_capsule(
        work,
        pt(-12, 27),
        pt(12, 27),
        7.5 * s,
        cuff_hi,
        cuff_rgb,
        cuff_lo,
        out,
        ow,
    )
    # Metallic cuff trim strip separating cuff from wrist.
    pygame.draw.line(work, pal["cuff_trim"], pt(-13, 21), pt(13, 21), max(2, int(round(2.0 * s))))

    if choice == ROCK:
        # Compact powerful clenched fist.
        palm_pts = [
            pt(-24, 16),
            pt(-27, -4),
            pt(-21, -20),
            pt(19, -19),
            pt(26, -2),
            pt(21, 20),
            pt(-18, 21),
        ]
        _draw_shaded_polygon(work, palm_pts, mid, effects.darker(mid, 0.06), lo, out, ow)

        # Four distinct curled finger capsules across the top of the fist.
        knuckles = (
            ((-17, -16), (-17, 2), 6.4),
            ((-6, -19), (-6, 3), 6.6),
            ((6, -17), (6, 3), 6.4),
            ((16, -12), (16, 4), 5.7),
        )
        for a, b, rad in knuckles:
            _draw_shaded_capsule(work, pt(*a), pt(*b), rad * s, hi, mid, lo, out, ow)

        # Compact sculpted thumb tucked firmly across the front knuckles.
        _draw_shaded_capsule(
            work,
            pt(-19, 12),
            pt(4, 5),
            6.5 * s,
            hi,
            effects.lighter(mid, 0.06),
            lo,
            out,
            ow,
        )

    elif choice == PAPER:
        # Four graceful extended fingers with natural length gradation.
        fingers = (
            ((-16, -2), (-20, -31), 5.1),   # index
            ((-5, -4), (-5, -36), 5.3),     # middle
            ((6, -3), (9, -32), 5.1),       # ring
            ((16, 2), (22, -22), 4.5),      # pinky
        )
        for a, b, rad in fingers:
            _draw_shaded_capsule(work, pt(*a), pt(*b), rad * s, hi, mid, lo, out, ow)

        # Extended opposing thumb on the left side.
        _draw_shaded_capsule(work, pt(-15, 13), pt(-33, -4), 5.6 * s, hi, mid, lo, out, ow)

        # Sculpted open palm overlapping the finger bases.
        palm_pts = [
            pt(-19, 24),
            pt(-23, 5),
            pt(-19, -5),
            pt(19, -4),
            pt(22, 9),
            pt(16, 24),
        ]
        _draw_shaded_polygon(work, palm_pts, hi, mid, lo, out, ow)
        # Subtle curved palm crease for hand realism.
        pygame.draw.arc(
            work,
            (*effects.darker(lo, 0.30), 150),
            pygame.Rect(int(cx - 14 * s), int(cy + 1 * s), int(28 * s), int(18 * s)),
            0.2,
            2.6,
            max(2, int(round(1.6 * s))),
        )

    else:
        # Scissors: crisp V-spread index and middle fingers.
        _draw_shaded_capsule(work, pt(-7, -2), pt(-21, -34), 5.5 * s, hi, mid, lo, out, ow)
        _draw_shaded_capsule(work, pt(4, -3), pt(17, -34), 5.5 * s, hi, mid, lo, out, ow)

        # Sculpted palm body.
        palm_pts = [
            pt(-18, 24),
            pt(-22, 6),
            pt(-17, -5),
            pt(18, -5),
            pt(23, 9),
            pt(16, 24),
        ]
        _draw_shaded_polygon(work, palm_pts, hi, mid, lo, out, ow)

        # Two curled fingers neatly tucked on the right.
        for fx, fy, rad in ((10, 4, 5.8), (19, 8, 5.2)):
            _draw_shaded_capsule(work, pt(fx, fy - 4), pt(fx, fy + 5), rad * s, mid, effects.darker(mid, 0.06), lo, out, ow)

        # Thumb folded cleanly across the tucked fingers.
        _draw_shaded_capsule(
            work,
            pt(-19, 13),
            pt(5, 7),
            6.0 * s,
            hi,
            effects.lighter(mid, 0.06),
            lo,
            out,
            ow,
        )

    # Orient the hand: "right" faces rival on right, "left" mirrors it to face left.
    if facing == "right":
        work = pygame.transform.rotate(work, -90)
    elif facing == "left":
        work = pygame.transform.flip(pygame.transform.rotate(work, -90), True, False)

    # Bake a soft cast shadow behind the oriented hand before downsampling.
    shadow_src = work.copy()
    shadow_src.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGB_MULT)
    shadow_src.fill((255, 255, 255, 110), special_flags=pygame.BLEND_RGBA_MULT)
    blur_step = max(2, big // 32)
    shadow = pygame.transform.box_blur(shadow_src, blur_step, repeat_edge_pixels=False)

    final_big = pygame.Surface(work.get_size(), pygame.SRCALPHA)
    sh_dx = int(round(big * 0.025))
    sh_dy = int(round(big * 0.042))
    final_big.blit(shadow, (sh_dx, sh_dy))
    final_big.blit(work, (0, 0))
    return pygame.transform.smoothscale(final_big, (out_size, out_size))


def draw_hand(surface, choice, center, scale=1.0, cuff_colour=None, facing="up", angle=0.0, alpha=255):
    """Draw a supersampled, shaded Rock, Paper, or Scissors hand centered at a design point."""
    _sync_cache_scale()
    cuff = common.ACCENT if cuff_colour is None else cuff_colour
    cuff_rgb = (int(cuff[0]), int(cuff[1]), int(cuff[2]))
    design_size = max(24, int(round(112 * scale)))
    target_size = max(view.u(24), int(round(112 * scale * view.scale)))
    # Render into a small bucketed pixel cache size so smooth scale animations never rebuild art.
    # Large enough for the biggest lunge (112 * 1.38), so a hand is only ever reduced.
    # At the original window size it keeps its original 148 pixels.
    large = 148 if view.scale == 1 else 155
    cache_size = view.u(large) if design_size > 108 else view.u(96)

    key = (common.CURRENT_THEME, choice, cuff_rgb, facing, cache_size)
    sprite = _HAND_CACHE.get(key)
    if sprite is None:
        if len(_HAND_CACHE) >= 96:
            del _HAND_CACHE[next(iter(_HAND_CACHE))]
        sprite = _render_hand_surface(choice, cuff_rgb, facing, cache_size)
        _HAND_CACHE[key] = sprite

    zoom = target_size / float(cache_size)
    if abs(angle) > 0.4 or abs(zoom - 1.0) > 0.02:
        rendered = pygame.transform.rotozoom(sprite, angle, zoom)
    else:
        rendered = sprite
    if alpha < 255:
        rendered = rendered.copy()
        rendered.set_alpha(max(0, min(255, int(alpha))))

    surface.blit(rendered, rendered.get_rect(center=view.at(center)))


def _get_stage_surface(size):
    """Build and cache the atmospheric duel stage card at pixel size for the active theme."""
    _sync_cache_scale()
    key = (common.CURRENT_THEME, size, common.P1_COLOUR, common.P2_COLOUR)
    cached = _STAGE_CACHE.get(key)
    if cached is not None:
        return cached

    pal = _rps_palette()
    w, h = size
    radius = view.u(14)
    stage = effects.vertical_gradient((w, h), pal["stage_top"], pal["stage_bot"], radius=radius).copy()

    # Subtle opposing player corner atmosphere (very calm, low alpha).
    if common.CURRENT_THEME != "contrast":
        glow_r = view.u(120)
        glow_x = view.u(95)
        glow_y = h // 2 + view.u(8)
        left_glow = effects.glow(glow_r, common.P1_COLOUR, alpha=28)
        right_glow = effects.glow(glow_r, common.P2_COLOUR, alpha=28)
        stage.blit(left_glow, left_glow.get_rect(center=(glow_x, glow_y)))
        stage.blit(right_glow, right_glow.get_rect(center=(w - glow_x, glow_y)))

    # Quiet arena floor line (center divider drawn per phase so reveal impact stays uncluttered).
    floor_y = h - view.u(32)
    floor_pad = view.u(24)
    pygame.draw.line(stage, (*pal["stage_line"], 120), (floor_pad, floor_y), (w - floor_pad, floor_y), view.u(1))

    border_w = view.u(2 if common.CURRENT_THEME == "contrast" else 1)
    pygame.draw.rect(stage, common.BORDER, (0, 0, w, h), width=border_w, border_radius=radius)
    _STAGE_CACHE[key] = stage
    return stage


class Game(common.BaseGame):
    """Best-of-5 Rock Paper Scissors supporting vs AI and 2-player modes."""

    TITLE = "Rock Paper Scissors"
    HAS_DIFFICULTY = False

    def __init__(self, mode, difficulty=common.EASY):
        # Pre-compute the three clickable card rectangles used in vs AI mode.
        self.choice_cards = {}
        card_w, card_h = 176, 146
        gap = 18
        start_x = common.BOARD_AREA.left + 18
        card_y = 428
        for idx, choice in enumerate(CHOICES):
            x = start_x + idx * (card_w + gap)
            self.choice_cards[choice] = pygame.Rect(x, card_y, card_w, card_h)
        self._card_hovers = {choice: motion.Hover(speed=11) for choice in CHOICES}

        super().__init__(mode, difficulty)

    def new_round(self):
        """Reset the Best-of-5 match state for a fresh game."""
        self.round_scores = [0, 0]
        self.round_number = 1
        self.round_history = []
        self.player_history = []
        self.last_round_winner = None
        self.last_result_text = ""
        self._start_subround()

    def keyboard_targets(self):
        """Return the three choice cards in vs AI mode (2P mode uses A/S/D and J/K/L)."""
        if self.over or self.mode != common.MODE_AI or self.phase != "choosing":
            return []
        return [[self.choice_cards[choice].center for choice in CHOICES]]

    def _prepare_ai_choice(self):
        """Commit the AI's move for the upcoming round from past player moves only."""
        if self.mode == common.MODE_AI:
            self.committed_ai_choice = choose_ai_move(self.player_history)
        else:
            self.committed_ai_choice = None

    def _start_subround(self):
        """Reset per-round selections and pre-commit the AI's move before input."""
        self.phase = "choosing"
        self.anim_timer = 0.0
        self.p1_choice = None
        self.p2_choice = None
        self._prepare_ai_choice()

        if self.mode == common.MODE_AI:
            self.message = "Pick Rock, Paper, or Scissors."
        else:
            self.message = "Both players choose at once."

    def _begin_shake(self):
        """Start the short shake countdown before revealing both hands."""
        self.phase = "shaking"
        self.anim_timer = 0.0
        self.message = "Rock... Paper... Scissors!"

    def _resolve_round(self):
        """Evaluate the locked choices, update scores/history, and show the reveal."""
        winner = round_winner(self.p1_choice, self.p2_choice)
        self.last_round_winner = winner
        self.round_history.append((self.round_number, self.p1_choice, self.p2_choice, winner))
        self.player_history.append(self.p1_choice)

        reason = outcome_reason(self.p1_choice, self.p2_choice)
        if winner is None:
            self.last_result_text = f"{reason}  -  Draw! Replay round."
            self.message = "Draw! Replaying the round."
        else:
            self.round_scores[winner] += 1
            self.last_result_text = f"{reason}  -  {self.names[winner]} scores!"
            self.message = f"{self.names[winner]} won round {self.round_number}."

        self.phase = "reveal"
        self.anim_timer = 0.0

        # End the Best-of-5 match once either side reaches 3 round wins.
        if winner is not None and self.round_scores[winner] >= WINS_NEEDED:
            self.finish(winner)
        elif winner is None:
            sounds.play("draw")
        else:
            sounds.play("capture")

    def handle_board_event(self, event):
        """Handle clickable hand cards (vs AI) or simultaneous keys (2 players)."""
        if self.phase != "choosing":
            return

        if self.mode == common.MODE_AI:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for choice, rect in self.choice_cards.items():
                    if rect.collidepoint(event.pos):
                        sounds.play("click")
                        # Use the AI choice that was ALREADY committed before this click.
                        self.p1_choice = choice
                        self.p2_choice = self.committed_ai_choice
                        self._begin_shake()
                        return
        else:
            if event.type == pygame.KEYDOWN:
                locked_new = False
                if event.key in P1_KEYS and self.p1_choice is None:
                    self.p1_choice = P1_KEYS[event.key]
                    locked_new = True
                elif event.key in P2_KEYS and self.p2_choice is None:
                    self.p2_choice = P2_KEYS[event.key]
                    locked_new = True

                if locked_new:
                    # Same neutral click regardless of which choice was picked.
                    sounds.play("click")
                    if self.p1_choice is not None and self.p2_choice is not None:
                        self._begin_shake()

    def update_game(self, dt):
        """Advance card hovers, shake countdown, and post-round reveal timer."""
        if self.mode == common.MODE_AI:
            mouse_pos = view.mouse()
            for choice, rect in self.choice_cards.items():
                active = self.phase == "choosing" and not self.over and rect.collidepoint(mouse_pos)
                self._card_hovers[choice].update(dt, active)

        if self.phase == "shaking":
            self.anim_timer += dt
            if self.anim_timer >= SHAKE_DURATION:
                self._resolve_round()
        elif self.phase == "reveal" and not self.over:
            self.anim_timer += dt
            if self.anim_timer >= REVEAL_DURATION:
                self.round_number += 1
                self._start_subround()

    # -----------------------------------------------------------------------
    # Drawing methods
    # -----------------------------------------------------------------------

    def active_score_row(self):
        """Mark nobody in 2-player mode, because both players choose at the same time."""
        return None if self.mode == common.MODE_2P else self.current

    def draw_turn_card(self, surface):
        """Draw a clean simultaneous-play turn header in 2P mode matching BaseGame."""
        if self.mode != common.MODE_2P or self.over:
            super().draw_turn_card(surface)
            return

        left = common.PANEL.left + 24
        top = common.PANEL.top + 22

        # Twin overlapping player discs symbolizing simultaneous play.
        tok_r = view.u(11)
        p1_tok = effects.disc(tok_r, common.P1_COLOUR, rings=False)
        p2_tok = effects.disc(tok_r, common.P2_COLOUR, rings=False)
        surface.blit(p1_tok, p1_tok.get_rect(center=view.at((left + 11, top + 20))))
        surface.blit(p2_tok, p2_tok.get_rect(center=view.at((left + 22, top + 30))))

        text_x = left + 44
        common.draw_text(surface, "SIMULTANEOUS", 14, common.MUTED, topleft=(text_x, top + 1), bold=True)
        common.draw_text(surface, "Both Players", 22, common.TEXT, topleft=(text_x, top + 20), bold=True, display=True)
        sub_text = "Keys A/S/D & J/K/L" if self.phase == "choosing" else "Revealing round..."
        common.draw_text(surface, sub_text, 14, common.MUTED, topleft=(left, top + 62))

    def draw_board(self, surface):
        """Draw the score bar, duel stage, result banner, controls, and history."""
        pal = _rps_palette()
        self._draw_score_bar(surface)
        self._draw_arena(surface, pal)
        self._draw_result_banner(surface)
        if self.mode == common.MODE_AI:
            self._draw_choice_cards(surface, pal)
        else:
            self._draw_key_legend(surface)
        self._draw_history_strip(surface)

    def _draw_score_bar(self, surface):
        """Draw the Best-of-5 round score (0-3) with dimensional progress pips."""
        bar = pygame.Rect(common.BOARD_AREA.left + 18, 102, 564, 70)
        bar_px = view.rect(bar)
        bar_radius = view.u(12)
        pygame.draw.rect(surface, common.BG, bar_px, border_radius=bar_radius)
        border_w = view.u(2 if common.CURRENT_THEME == "contrast" else 1)
        pygame.draw.rect(surface, common.BORDER, bar_px, width=border_w, border_radius=bar_radius)

        pip_r = view.u(9)
        pip_w = view.u(2)

        # Left side: Player 1 name, 3 round-win pips, and numeric score.
        common.draw_text(surface, self.names[0], 16, common.P1_COLOUR, topleft=(bar.left + 18, bar.top + 8), bold=True)
        for i in range(WINS_NEEDED):
            dot_center = view.at((bar.left + 30 + i * 28, bar.top + 48))
            if i < self.round_scores[0]:
                pip = effects.disc(pip_r, common.P1_COLOUR, rings=False)
                surface.blit(pip, pip.get_rect(center=dot_center))
            else:
                pygame.draw.aacircle(surface, common.SURFACE_LIGHT, dot_center, pip_r)
                pygame.draw.aacircle(surface, common.BORDER, dot_center, pip_r, width=pip_w)
        common.draw_text(surface, str(self.round_scores[0]), 28, common.P1_COLOUR, center=(bar.left + 150, bar.centery), bold=True, display=True)

        # Center: Best-of-5 label and round number (all >= 14 px).
        common.draw_text(surface, "BEST OF 5", 14, common.MUTED, center=(bar.centerx, bar.top + 20), bold=True)
        common.draw_text(surface, f"Round {self.round_number}", 19, common.TEXT, center=(bar.centerx, bar.top + 46), bold=True, display=True)

        # Right side: Player 2 / Computer name, 3 round-win pips, and numeric score.
        name_w = common.text_width(self.names[1], 16, bold=True)
        common.draw_text(surface, self.names[1], 16, common.P2_COLOUR, topleft=(bar.right - 18 - name_w, bar.top + 8), bold=True)
        for i in range(WINS_NEEDED):
            dot_center = view.at((bar.right - 30 - i * 28, bar.top + 48))
            if i < self.round_scores[1]:
                pip = effects.disc(pip_r, common.P2_COLOUR, rings=False)
                surface.blit(pip, pip.get_rect(center=dot_center))
            else:
                pygame.draw.aacircle(surface, common.SURFACE_LIGHT, dot_center, pip_r)
                pygame.draw.aacircle(surface, common.BORDER, dot_center, pip_r, width=pip_w)
        common.draw_text(surface, str(self.round_scores[1]), 28, common.P2_COLOUR, center=(bar.right - 150, bar.centery), bold=True, display=True)

    def _draw_ready_badge(self, surface, pal, center, is_ready, waiting_label="Choosing..."):
        """Draw a strictly neutral status badge showing only Ready or Choosing..."""
        cx, cy = center
        pill = pygame.Rect(0, 0, 152, 44)
        pill.center = (cx, cy)
        pill_px = view.rect(pill)
        pill_radius = view.u(22)
        border_w = view.u(2)
        if is_ready:
            pygame.draw.rect(surface, pal["ready_bg"], pill_px, border_radius=pill_radius)
            pygame.draw.rect(surface, common.SUCCESS, pill_px, width=border_w, border_radius=pill_radius)
            check_pts = [
                view.at((pill.left + 24, cy)),
                view.at((pill.left + 32, cy + 8)),
                view.at((pill.left + 46, cy - 8)),
            ]
            pygame.draw.lines(surface, common.SUCCESS, False, check_pts, view.u(3))
            common.draw_text(surface, "Ready", 18, common.SUCCESS, center=(cx + 14, cy), bold=True)
        else:
            pygame.draw.rect(surface, common.SURFACE_LIGHT, pill_px, border_radius=pill_radius)
            pygame.draw.rect(surface, common.BORDER, pill_px, width=border_w, border_radius=pill_radius)
            common.draw_text(surface, waiting_label, 16, common.MUTED, center=(cx, cy), bold=True)

    def _draw_impact_burst(self, surface, center, colour, progress):
        """Draw a brief crisp expanding impact burst and diagonal clash streaks."""
        if motion.is_reduced() or progress >= 1.0:
            return
        cx, cy = center
        center_px = view.at(center)
        eased = motion.ease_out(progress)
        fade = max(0.0, 1.0 - progress)

        glow_alpha = int(round((105 * fade) / 20.0)) * 20
        if glow_alpha >= 20:
            glow_rad = max(24, int(round((30 + 34 * eased) / 12.0)) * 12)
            halo = effects.glow(view.u(glow_rad), colour, alpha=glow_alpha)
            surface.blit(halo, halo.get_rect(center=center_px))

        ring_r = view.u(int(14 + 36 * eased))
        ring_col = effects.mix(common.BG, colour, fade)
        pygame.draw.aacircle(surface, ring_col, center_px, ring_r, width=view.u(2))

        # Diagonal clash streaks radiating outward from the impact point.
        inner_r = 12 + 22 * eased
        outer_r = inner_r + 16 * fade
        streak_w = view.u(3)
        for deg in (22, 56, 124, 158, 202, 236, 304, 338):
            ang = math.radians(deg)
            p1 = view.pt((cx + math.cos(ang) * inner_r, cy + math.sin(ang) * inner_r))
            p2 = view.pt((cx + math.cos(ang) * outer_r, cy + math.sin(ang) * outer_r))
            effects.rounded_line(surface, (*colour, int(215 * fade)), p1, p2, streak_w)

    def _draw_arena(self, surface, pal):
        """Draw the unified duel stage with two large hands facing each other."""
        stage = pygame.Rect(common.BOARD_AREA.left + 18, 182, 564, 184)
        stage_px = view.rect(stage)
        surface.blit(_get_stage_surface(stage_px.size), stage_px.topleft)

        # Side nameplates anchored cleanly at top-left and top-right of the stage.
        dot_r = view.u(5)
        p1_dot = effects.disc(dot_r, common.P1_COLOUR, rings=False)
        surface.blit(p1_dot, p1_dot.get_rect(center=view.at((stage.left + 22, stage.top + 20))))
        common.draw_text(surface, self.names[0], 15, common.P1_COLOUR, topleft=(stage.left + 34, stage.top + 10), bold=True)

        p2_w = common.text_width(self.names[1], 15, bold=True)
        p2_dot = effects.disc(dot_r, common.P2_COLOUR, rings=False)
        surface.blit(p2_dot, p2_dot.get_rect(center=view.at((stage.right - 22, stage.top + 20))))
        common.draw_text(surface, self.names[1], 15, common.P2_COLOUR, topleft=(stage.right - 34 - p2_w, stage.top + 10), bold=True)

        left_anchor = (stage.left + 146, stage.centery + 4)
        right_anchor = (stage.right - 146, stage.centery + 4)
        vs_center = (stage.centerx, stage.centery + 2)

        if self.phase == "choosing":
            pygame.draw.line(
                surface,
                pal["stage_line"],
                view.at((stage.centerx, stage.top + 22)),
                view.at((stage.centerx, stage.bottom - 36)),
                view.u(1),
            )
            if self.mode == common.MODE_AI:
                self._draw_ready_badge(surface, pal, left_anchor, False, waiting_label="Pick below")
                self._draw_ready_badge(surface, pal, right_anchor, True)
            else:
                # Strict 2P hiding rule: ONLY Ready vs Choosing..., zero hint of choice.
                self._draw_ready_badge(surface, pal, left_anchor, self.p1_choice is not None)
                self._draw_ready_badge(surface, pal, right_anchor, self.p2_choice is not None)

            vs_px = view.at(vs_center)
            vs_r = view.u(22)
            pygame.draw.aacircle(surface, common.SURFACE_LIGHT, vs_px, vs_r)
            pygame.draw.aacircle(surface, common.BORDER, vs_px, vs_r, width=view.u(2))
            common.draw_text(surface, "VS", 15, common.TEXT, center=vs_center, bold=True, display=True)

        elif self.phase == "shaking":
            pygame.draw.line(
                surface,
                pal["stage_line"],
                view.at((stage.centerx, stage.top + 22)),
                view.at((stage.centerx, stage.bottom - 36)),
                view.u(1),
            )
            # Two large fists facing each other that shake rhythmically on the 3-count.
            progress = min(1.0, self.anim_timer / SHAKE_DURATION)
            if motion.is_reduced():
                bob = 0.0
                tilt = 0.0
            else:
                beat = abs(math.sin(progress * 3.0 * math.pi))
                bob = -beat * 22.0 + 7.0
                tilt = beat * 13.0

            draw_hand(
                surface,
                ROCK,
                (left_anchor[0], left_anchor[1] + bob),
                scale=1.22,
                cuff_colour=common.P1_COLOUR,
                facing="right",
                angle=tilt,
            )
            draw_hand(
                surface,
                ROCK,
                (right_anchor[0], right_anchor[1] + bob),
                scale=1.22,
                cuff_colour=common.P2_COLOUR,
                facing="left",
                angle=-tilt,
            )

            # Subtle central beat emblem during the countdown.
            vs_px = view.at(vs_center)
            vs_r = view.u(20)
            pygame.draw.aacircle(surface, common.SURFACE_LIGHT, vs_px, vs_r)
            pygame.draw.aacircle(surface, pal["accent"], vs_px, vs_r, width=view.u(2))
            common.draw_text(surface, "VS", 14, common.TEXT, center=vs_center, bold=True, display=True)

        else:
            # Reveal phase with impact: winner pushes forward, loser draws back.
            eased = 1.0 if motion.is_reduced() else motion.ease_out(min(1.0, self.anim_timer / 0.26))
            impact_t = min(1.0, self.anim_timer / 0.30)

            l_dx = 0.0
            r_dx = 0.0
            l_scale = 1.24
            r_scale = 1.24
            l_angle = 0.0
            r_angle = 0.0
            l_alpha = 255
            r_alpha = 255

            if self.last_round_winner == 0:
                l_dx = 36.0 * eased
                r_dx = 26.0 * eased
                l_scale = 1.24 + 0.14 * eased
                r_scale = 1.24 - 0.14 * eased
                l_angle = 5.0 * eased
                r_angle = -8.0 * eased
                r_alpha = int(255 - 85 * eased)
                win_glow = effects.glow(view.u(84), common.P1_COLOUR, alpha=int(round((64 * eased) / 16.0)) * 16)
                gx, gy = view.pt((left_anchor[0] + l_dx, left_anchor[1]))
                surface.blit(win_glow, win_glow.get_rect(center=(int(gx), int(gy))))
                self._draw_impact_burst(surface, (stage.centerx + 16, stage.centery), common.P1_COLOUR, impact_t)
            elif self.last_round_winner == 1:
                l_dx = -26.0 * eased
                r_dx = -36.0 * eased
                l_scale = 1.24 - 0.14 * eased
                r_scale = 1.24 + 0.14 * eased
                l_angle = 8.0 * eased
                r_angle = -5.0 * eased
                l_alpha = int(255 - 85 * eased)
                win_glow = effects.glow(view.u(84), common.P2_COLOUR, alpha=int(round((64 * eased) / 16.0)) * 16)
                gx, gy = view.pt((right_anchor[0] + r_dx, right_anchor[1]))
                surface.blit(win_glow, win_glow.get_rect(center=(int(gx), int(gy))))
                self._draw_impact_burst(surface, (stage.centerx - 16, stage.centery), common.P2_COLOUR, impact_t)
            else:
                # Draw: both hands clash briefly and rebound slightly apart.
                recoil = 10.0 * eased
                l_dx = -recoil
                r_dx = recoil
                self._draw_impact_burst(surface, vs_center, common.WARNING, impact_t)

            # Draw losing hand underneath so the winning lunge always commands the foreground.
            if self.last_round_winner == 1:
                draw_hand(surface, self.p1_choice, (left_anchor[0] + l_dx, left_anchor[1] - 4), scale=l_scale, cuff_colour=common.P1_COLOUR, facing="right", angle=l_angle, alpha=l_alpha)
                draw_hand(surface, self.p2_choice, (right_anchor[0] + r_dx, right_anchor[1] - 4), scale=r_scale, cuff_colour=common.P2_COLOUR, facing="left", angle=r_angle, alpha=r_alpha)
            else:
                draw_hand(surface, self.p2_choice, (right_anchor[0] + r_dx, right_anchor[1] - 4), scale=r_scale, cuff_colour=common.P2_COLOUR, facing="left", angle=r_angle, alpha=r_alpha)
                draw_hand(surface, self.p1_choice, (left_anchor[0] + l_dx, left_anchor[1] - 4), scale=l_scale, cuff_colour=common.P1_COLOUR, facing="right", angle=l_angle, alpha=l_alpha)

            # Clear hand labels along the stage floor with a drawn diamond win badge (not colour alone).
            label_y = stage.bottom - 16
            p1_col = common.P1_COLOUR if self.last_round_winner == 0 else common.TEXT
            p2_col = common.P2_COLOUR if self.last_round_winner == 1 else common.TEXT
            r1 = common.draw_text(surface, LABELS[self.p1_choice], 15, p1_col, center=(stage.left + 132, label_y), bold=True)
            r2 = common.draw_text(surface, LABELS[self.p2_choice], 15, p2_col, center=(stage.right - 132, label_y), bold=True)
            if self.last_round_winner == 0:
                dx, dy = r1.right + 12, label_y
                pts = [view.at(p) for p in ((dx, dy - 6), (dx + 6, dy), (dx, dy + 6), (dx - 6, dy))]
                pygame.draw.polygon(surface, common.P1_COLOUR, pts)
            elif self.last_round_winner == 1:
                dx, dy = r2.left - 12, label_y
                pts = [view.at(p) for p in ((dx, dy - 6), (dx + 6, dy), (dx, dy + 6), (dx - 6, dy))]
                pygame.draw.polygon(surface, common.P2_COLOUR, pts)

            # Subtle stage border highlight matching the round outcome.
            stage_border_w = view.u(2)
            stage_radius = view.u(14)
            if self.last_round_winner is not None:
                win_col = common.PLAYER_COLOURS[self.last_round_winner]
                pygame.draw.rect(surface, win_col, stage_px, width=stage_border_w, border_radius=stage_radius)
            else:
                pygame.draw.rect(surface, common.WARNING, stage_px, width=stage_border_w, border_radius=stage_radius)

    def _draw_result_banner(self, surface):
        """Draw the status/result strip right below the duel stage."""
        banner = pygame.Rect(common.BOARD_AREA.left + 18, 374, 564, 42)
        banner_px = view.rect(banner)
        banner_radius = view.u(10)
        pygame.draw.rect(surface, common.BG, banner_px, border_radius=banner_radius)
        border_w = view.u(2 if common.CURRENT_THEME == "contrast" else 1)
        pygame.draw.rect(surface, common.BORDER, banner_px, width=border_w, border_radius=banner_radius)

        if self.phase == "choosing":
            if self.mode == common.MODE_AI:
                text = "Pick a hand below or use Left / Right + Enter"
            else:
                text = "Both players choose secretly at the same time"
            colour = common.MUTED
        elif self.phase == "shaking":
            step = min(2, int((self.anim_timer / SHAKE_DURATION) * 3))
            text = ("Rock...", "Paper...", "Scissors!")[step]
            colour = common.HIGHLIGHT
        else:
            text = self.last_result_text
            if self.last_round_winner is None:
                colour = common.WARNING
            else:
                colour = common.PLAYER_COLOURS[self.last_round_winner]

        common.draw_text(surface, text, 16, colour, center=banner.center, bold=True)

    def _draw_choice_cards(self, surface, pal):
        """Draw the three tactile clickable hand cards used in vs AI mode."""
        mouse_pos = view.mouse()
        card_radius = view.u(14)
        for choice in CHOICES:
            rect = self.choice_cards[choice]
            hovered = self.phase == "choosing" and not self.over and rect.collidepoint(mouse_pos)
            selected = self.phase != "choosing" and self.p1_choice == choice
            hover_t = self._card_hovers[choice].value

            lift = 0 if (motion.is_reduced() or self.phase != "choosing") else int(round(-4.0 * hover_t))
            draw_rect = rect.move(0, lift)

            if selected:
                base_col = common.SURFACE_LIGHT
                border_col = pal["accent"]
                border_w = 2
            elif hovered:
                base_col = effects.mix(common.SURFACE, common.SURFACE_LIGHT, 0.75)
                border_col = common.P1_COLOUR
                border_w = 2
            else:
                base_col = common.BG if self.phase != "choosing" else common.SURFACE
                border_col = common.BORDER
                border_w = 2 if common.CURRENT_THEME == "contrast" else 1

            effects.draw_card(surface, draw_rect, base_col, radius=14, elevation=2 if (hovered or selected) else 1)
            pygame.draw.rect(surface, border_col, view.rect(draw_rect), width=view.u(border_w), border_radius=card_radius)

            cuff = common.P1_COLOUR if (hovered or selected or self.phase == "choosing") else common.MUTED
            hand_alpha = 255 if (self.phase == "choosing" or selected) else 155
            draw_hand(
                surface,
                choice,
                (draw_rect.centerx, draw_rect.top + 58),
                scale=0.84,
                cuff_colour=cuff,
                facing="up",
                alpha=hand_alpha,
            )
            label_col = common.TEXT if (self.phase == "choosing" or selected) else common.MUTED
            common.draw_text(surface, LABELS[choice], 18, label_col, center=(draw_rect.centerx, draw_rect.bottom - 22), bold=True, display=True)

    def _draw_key_legend(self, surface):
        """Draw the static key guide for 2-player mode (never reflects any choice)."""
        left_panel = pygame.Rect(common.BOARD_AREA.left + 18, 428, 272, 146)
        right_panel = pygame.Rect(common.BOARD_AREA.right - 18 - 272, 428, 272, 146)

        specs = [
            (left_panel, "Player 1 Keys", common.P1_COLOUR, [("A", ROCK), ("S", PAPER), ("D", SCISSORS)]),
            (right_panel, "Player 2 Keys", common.P2_COLOUR, [("J", ROCK), ("K", PAPER), ("L", SCISSORS)]),
        ]

        border_w = view.u(2 if common.CURRENT_THEME == "contrast" else 1)
        panel_radius = view.u(14)
        key_radius = view.u(8)
        for panel, title, colour, items in specs:
            effects.draw_card(surface, panel, common.SURFACE, radius=14, elevation=1)
            pygame.draw.rect(surface, common.BORDER, view.rect(panel), width=border_w, border_radius=panel_radius)
            common.draw_text(surface, title, 16, colour, center=(panel.centerx, panel.top + 24), bold=True, display=True)

            col_w = (panel.width - 24) // 3
            for idx, (key_label, choice) in enumerate(items):
                col_cx = panel.left + 12 + idx * col_w + col_w // 2
                key_rect = pygame.Rect(0, 0, 48, 42)
                key_rect.center = (col_cx, panel.top + 74)
                key_px = view.rect(key_rect)
                key_grad = effects.vertical_gradient(
                    key_px.size,
                    effects.lighter(common.SURFACE_LIGHT, 0.12),
                    effects.darker(common.SURFACE_LIGHT, 0.14),
                    radius=key_radius,
                )
                surface.blit(key_grad, key_px.topleft)
                key_border = colour if common.CURRENT_THEME == "contrast" else effects.mix(common.BORDER, colour, 0.65)
                pygame.draw.rect(surface, key_border, key_px, width=border_w, border_radius=key_radius)
                common.draw_text(surface, key_label, 19, common.TEXT, center=key_rect.center, bold=True, display=True)
                common.draw_text(surface, LABELS[choice], 14, common.MUTED, center=(col_cx, panel.top + 118), bold=True)

    def _draw_history_strip(self, surface):
        """Draw the recent round history along the bottom of BOARD_AREA."""
        strip = pygame.Rect(common.BOARD_AREA.left + 18, 586, 564, 92)
        strip_px = view.rect(strip)
        strip_radius = view.u(12)
        pygame.draw.rect(surface, common.BG, strip_px, border_radius=strip_radius)
        border_w = view.u(2 if common.CURRENT_THEME == "contrast" else 1)
        pygame.draw.rect(surface, common.BORDER, strip_px, width=border_w, border_radius=strip_radius)

        common.draw_text(surface, "ROUND HISTORY", 14, common.MUTED, topleft=(strip.left + 14, strip.top + 8), bold=True)
        note = "Draws are replayed"
        note_w = common.text_width(note, 14)
        common.draw_text(surface, note, 14, common.MUTED, topleft=(strip.right - 14 - note_w, strip.top + 8))

        if not self.round_history:
            common.draw_text(surface, "No rounds played yet.", 15, common.MUTED, center=(strip.centerx, strip.top + 56))
            return

        # Show up to the 6 most recent rounds cleanly with >= 14 px typography.
        recent = self.round_history[-6:]
        badge_w = 84
        badge_h = 48
        gap = 7
        start_x = strip.left + 14
        badge_y = strip.top + 34
        badge_radius = view.u(8)
        thin = view.u(1)

        p2_tag = "AI" if self.mode == common.MODE_AI else "P2"
        for idx, (r_num, p1_move, p2_move, winner) in enumerate(recent):
            rect = pygame.Rect(start_x + idx * (badge_w + gap), badge_y, badge_w, badge_h)
            if winner == 0:
                accent = common.P1_COLOUR
                tag = "P1"
            elif winner == 1:
                accent = common.P2_COLOUR
                tag = p2_tag
            else:
                accent = common.WARNING
                tag = "Draw"

            rect_px = view.rect(rect)
            pygame.draw.rect(surface, common.SURFACE, rect_px, border_radius=badge_radius)
            pygame.draw.rect(surface, accent, rect_px, width=thin, border_radius=badge_radius)
            common.draw_text(surface, f"R{r_num} {tag}", 14, accent, center=(rect.centerx, rect.top + 14), bold=True)
            moves_text = f"{SHORT_LABELS[p1_move]} vs {SHORT_LABELS[p2_move]}"
            common.draw_text(surface, moves_text, 14, common.TEXT, center=(rect.centerx, rect.top + 34), bold=True)
