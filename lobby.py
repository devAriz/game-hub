"""Lobby and game setup screens for Game Hub.

Draws the top navigation bar, featured game showcase, recently played chips,
the 3 x 2 interactive game library with hover motion, and the two-column
setup screen. All interactive elements support mouse clicks and FocusGroup
keyboard navigation.
"""

import math
import pygame
import art
import common
import effects
import motion
import sounds
import theme
import view

# True difficulty support per game module (matches Game.HAS_DIFFICULTY).
HAS_DIFFICULTY_MAP = {
    "tictactoe": True,
    "draughts": True,
    "chess_game": True,
    "rps": False,
    "connect_four": True,
    "snakes_ladders": False,
}

# Short readable titles for compact Recently Played chips.
SHORT_TITLES = {
    "tictactoe": "Tic Tac Toe",
    "draughts": "Draughts",
    "chess_game": "Chess",
    "rps": "Rock Paper Scissors",
    "connect_four": "Connect Four",
    "snakes_ladders": "Snakes & Ladders",
}

# Cached static surfaces (logo mark, tinted card backgrounds, mini hover sprites).
_UI_CACHE = {}


def clear_ui_cache():
    """Clear cached lobby UI surfaces (for example after a theme switch)."""
    _UI_CACHE.clear()


def _focus_ring_colour(accent=None):
    """Return a high-visibility focus ring colour matching common.py."""
    if common.CURRENT_THEME == "contrast":
        return common.WHITE
    base = accent if accent is not None else common.P1_COLOUR
    return effects.mix(base, common.WHITE, 0.35)


def _draw_focus_ring(surface, rect, radius, accent=None):
    """Draw a clear 3 px keyboard focus ring around a design rect with a breathing gap."""
    ring_rect = view.rect(rect.inflate(10, 10))
    pygame.draw.rect(
        surface,
        _focus_ring_colour(accent),
        ring_rect,
        width=view.u(3),
        border_radius=view.u(radius + 5),
    )


def _get_logo_mark(size=36):
    """Build and cache a sculpted geometric Game Hub logo mark, size pixels wide."""
    key = ("logo", size, common.CURRENT_THEME)
    cached = _UI_CACHE.get(key)
    if cached is not None:
        return cached

    hi = size * 2
    surf = pygame.Surface((hi, hi), pygame.SRCALPHA)
    cx, cy = hi / 2.0, hi / 2.0
    r = hi * 0.44

    # Hexagonal gemstone silhouette lit from the top left.
    pts = []
    for i in range(6):
        ang = math.radians(-90 + i * 60)
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))

    violet = common.ACCENT
    cyan = common.P1_COLOUR
    magenta = common.P2_COLOUR

    # Three distinct top-left-lit facets forming an isometric cube inside the hex.
    top_facet = [pts[0], pts[1], (cx, cy), pts[5]]
    left_facet = [pts[5], (cx, cy), pts[3], pts[4]]
    right_facet = [(cx, cy), pts[1], pts[2], pts[3]]

    pygame.draw.polygon(surf, effects.lighter(cyan, 0.14), top_facet)
    pygame.draw.polygon(surf, effects.mix(violet, cyan, 0.25), left_facet)
    pygame.draw.polygon(surf, effects.darker(violet, 0.32), right_facet)

    # Crisp specular ridge lines and central jewel pip.
    w_edge = max(2, hi // 26)
    pygame.draw.polygon(surf, effects.lighter(cyan, 0.48), pts, width=w_edge)
    pygame.draw.line(surf, effects.lighter(cyan, 0.55), pts[5], (cx, cy), w_edge)
    pygame.draw.line(surf, effects.lighter(cyan, 0.42), (cx, cy), pts[1], w_edge)
    pygame.draw.line(surf, effects.darker(violet, 0.50), (cx, cy), pts[3], w_edge)
    pygame.draw.circle(surf, effects.lighter(magenta, 0.30), (int(cx), int(cy)), max(3, hi // 10))
    pygame.draw.circle(surf, common.WHITE, (int(cx - hi * 0.02), int(cy - hi * 0.02)), max(1, hi // 22))

    final = pygame.transform.smoothscale(surf, (size, size))
    _UI_CACHE[key] = final
    return final


def _draw_control_icon(surface, kind, center, colour):
    """Draw a compact vector icon (theme, motion, sound_on, sound_off) at a design center."""
    cx, cy = int(center[0]), int(center[1])
    line_w = view.u(2)

    if kind == "theme":
        # Half-filled contrast disc representing theme toggle.
        pygame.draw.aacircle(surface, colour, view.at((cx, cy)), view.u(7), width=line_w)
        half = [
            (cx, cy - 6),
            (cx + 4, cy - 5),
            (cx + 6, cy),
            (cx + 4, cy + 5),
            (cx, cy + 6),
        ]
        pygame.draw.polygon(surface, colour, [view.at(p) for p in half])

    elif kind == "motion_on":
        # Flowing twin arcs suggesting smooth motion.
        pygame.draw.arc(surface, colour, view.rect((cx - 8, cy - 6, 12, 12)), 0.4, 2.7, line_w)
        pygame.draw.arc(surface, colour, view.rect((cx - 3, cy - 6, 12, 12)), 3.5, 5.8, line_w)
        pygame.draw.circle(surface, colour, view.at((cx + 6, cy - 3)), view.u(2))

    elif kind == "motion_off":
        # Calm pause bars indicating reduced motion.
        pygame.draw.rect(surface, colour, view.rect((cx - 5, cy - 6, 3, 12)), border_radius=view.u(1))
        pygame.draw.rect(surface, colour, view.rect((cx + 2, cy - 6, 3, 12)), border_radius=view.u(1))

    elif kind in ("sound_on", "sound_off"):
        # Speaker cone on left.
        cone = [
            (cx - 8, cy - 3),
            (cx - 4, cy - 3),
            (cx, cy - 7),
            (cx, cy + 7),
            (cx - 4, cy + 3),
            (cx - 8, cy + 3),
        ]
        pygame.draw.polygon(surface, colour, [view.at(p) for p in cone])
        if kind == "sound_on":
            pygame.draw.arc(surface, colour, view.rect((cx - 2, cy - 5, 8, 10)), -0.9, 0.9, line_w)
            pygame.draw.arc(surface, colour, view.rect((cx, cy - 8, 11, 16)), -0.85, 0.85, line_w)
        else:
            pygame.draw.line(surface, colour, view.at((cx + 3, cy - 4)), view.at((cx + 9, cy + 4)), line_w)
            pygame.draw.line(surface, colour, view.at((cx + 9, cy - 4)), view.at((cx + 3, cy + 4)), line_w)


def draw_topbar_button(surface, button, icon_kind, mouse_pos, accent=None):
    """Draw a compact icon-and-label control button in the top bar."""
    rect = button.rect
    hovered = rect.collidepoint(mouse_pos)
    radius = theme.RADIUS_BUTTON
    accent_col = accent if accent is not None else common.ACCENT

    if common.CURRENT_THEME == "contrast":
        fill = common.SURFACE_LIGHT if hovered else common.SURFACE
        border = common.WHITE if hovered else common.BORDER
        border_w = 2
    else:
        fill = effects.lighter(common.SURFACE_LIGHT, 0.08) if hovered else common.SURFACE
        border = effects.mix(common.BORDER, accent_col, 0.55) if hovered else common.BORDER
        border_w = 1

    pygame.draw.rect(surface, fill, view.rect(rect), border_radius=view.u(radius))
    pygame.draw.rect(surface, border, view.rect(rect), width=view.u(border_w), border_radius=view.u(radius))

    icon_col = accent_col if hovered else common.TEXT
    text_col = common.TEXT
    _draw_control_icon(surface, icon_kind, (rect.left + 20, rect.centery), icon_col)

    font = common.get_font(15, bold=True)
    img = font.render(button.text, True, text_col)
    text_rect = img.get_rect(midleft=view.at((rect.left + 36, rect.centery)))
    surface.blit(img, text_rect)

    if button.focused:
        _draw_focus_ring(surface, rect, radius, accent_col)


def draw_top_bar(surface, theme_btn, motion_btn, mute_btn, mouse_pos):
    """Draw the Game Hub top navigation bar with logo mark, wordmark, and controls."""
    # Quiet subtle top bar separation line.
    bar_bottom = 78
    pygame.draw.line(surface, common.BORDER, view.at((32, bar_bottom)), view.at((common.WIDTH - 32, bar_bottom)), view.u(1))

    # Left: drawn logo mark + display wordmark + subtle collection label.
    logo = _get_logo_mark(view.u(38))
    surface.blit(logo, logo.get_rect(midleft=view.at((32, 40))))
    word_rect = common.draw_text(
        surface,
        "Game Hub",
        28,
        common.TEXT,
        topleft=(82, 22),
        bold=True,
        display=True,
    )
    # Small calm divider dot and subtitle.
    dot_x = word_rect.right + 16
    pygame.draw.circle(surface, common.BORDER, view.at((dot_x, 40)), view.u(3))
    common.draw_text(
        surface,
        "Six Classic Tabletop Games",
        14,
        common.MUTED,
        topleft=(dot_x + 14, 31),
    )

    # Right: compact icon-and-label controls for theme, motion, and sound.
    draw_topbar_button(surface, theme_btn, "theme", mouse_pos, accent=common.ACCENT)
    motion_icon = "motion_off" if motion.is_reduced() else "motion_on"
    draw_topbar_button(surface, motion_btn, motion_icon, mouse_pos, accent=common.P1_COLOUR)
    sound_icon = "sound_off" if sounds.is_muted() else "sound_on"
    draw_topbar_button(surface, mute_btn, sound_icon, mouse_pos, accent=common.SUCCESS)


def _cached_tinted_card(size, accent, radius, highlight_level=0):
    """Build and cache a rounded card body tinted subtly with a game's accent (size in pixels)."""
    key = ("tinted_card", size, accent, radius, highlight_level, common.CURRENT_THEME)
    cached = _UI_CACHE.get(key)
    if cached is not None:
        return cached

    w, h = size
    if common.CURRENT_THEME == "contrast":
        top_col = effects.mix(common.SURFACE_LIGHT, accent, 0.14 if highlight_level else 0.08)
        bot_col = common.SURFACE
        border_col = effects.lighter(accent, 0.25) if highlight_level else common.BORDER
        border_w = 2
    else:
        tint_top = 0.21 if highlight_level else 0.14
        tint_bot = 0.08 if highlight_level else 0.04
        top_col = effects.mix(common.SURFACE_LIGHT, accent, tint_top)
        bot_col = effects.mix(common.SURFACE, accent, tint_bot)
        border_col = effects.mix(common.BORDER, accent, 0.65 if highlight_level else 0.26)
        border_w = 2 if highlight_level else 1

    card = effects.vertical_gradient((w, h), top_col, bot_col, radius=radius).copy()

    # Soft accent glow tucked behind the artwork zone inside the card.
    glow_rad = int(min(w, h) * 0.56)
    glow_alpha = 52 if highlight_level else 34
    if common.CURRENT_THEME == "contrast":
        glow_alpha = 26 if highlight_level else 16
    spot = effects.glow(glow_rad, accent, alpha=glow_alpha)
    card.blit(spot, spot.get_rect(center=(int(w * 0.56), int(h * 0.30))))

    # Crisp rim border + delicate top catchlight inset safely inside the corners.
    thin = view.u(1)
    pygame.draw.rect(card, border_col, (0, 0, w, h), width=view.u(border_w), border_radius=radius)
    hi_col = (*effects.mix(common.WHITE, accent, 0.55), 52 if highlight_level else 34)
    inset = min(w // 3, radius + view.u(8))
    hi_line = pygame.Surface((w - 2 * inset + 1, thin), pygame.SRCALPHA)
    hi_line.fill(hi_col)
    card.blit(hi_line, (inset, thin))

    _UI_CACHE[key] = card
    return card


def _draw_play_pill(surface, rect, accent, active):
    """Draw a crisp Play action pill with a drawn play triangle."""
    radius = rect.height // 2
    if active:
        fill = accent
        text_col = theme.readable_text_on(fill)
        border_col = effects.lighter(accent, 0.32)
    elif common.CURRENT_THEME == "contrast":
        fill = common.SURFACE_LIGHT
        text_col = common.WHITE
        border_col = accent
    else:
        fill = effects.mix(common.SURFACE_LIGHT, accent, 0.22)
        text_col = common.TEXT
        border_col = effects.mix(common.BORDER, accent, 0.48)

    pygame.draw.rect(surface, fill, view.rect(rect), border_radius=view.u(radius))
    pygame.draw.rect(surface, border_col, view.rect(rect), width=view.u(1), border_radius=view.u(radius))

    font = common.get_font(14, bold=True)
    label = font.render("Play", True, text_col)
    label_rect = label.get_rect(midleft=view.at((rect.left + 14, rect.centery)))
    surface.blit(label, label_rect)

    # Small right-pointing play triangle beside the text.
    tx = label_rect.right + view.u(7)
    ty = label_rect.centery
    arrow_w, arrow_h = view.u(6), view.u(4)
    tri = [(tx, ty - arrow_h), (tx + arrow_w, ty), (tx, ty + arrow_h)]
    pygame.draw.polygon(surface, text_col, tri)


def _get_glint_sprite(radius, colour):
    """Return a reusable local copy of effects.glow so set_alpha never thrashes cache."""
    key = ("glint_sprite", radius, colour)
    sprite = _UI_CACHE.get(key)
    if sprite is None:
        sprite = effects.glow(radius, colour, alpha=190).copy()
        _UI_CACHE[key] = sprite
    return sprite


def _draw_hover_game_accent(surface, module_name, art_center, art_size, hover_t, anim_t):
    """Draw one small game-specific movement on hover (disabled in reduced motion).

    art_center and art_size are in real pixels, and every part is a fraction of them.
    """
    if hover_t <= 0.05 or motion.is_reduced():
        return

    cx, cy = art_center
    s = art_size

    if module_name == "connect_four":
        # A contrasting magenta disc drops smoothly into column 2 on hover.
        cycle = (anim_t * 1.10) % 1.0
        drop_eased = cycle * cycle
        disc_r = max(5, int(round(s * 0.055)))
        key = ("hover_c4_disc", disc_r, common.P2_COLOUR)
        disc_sprite = _UI_CACHE.get(key)
        if disc_sprite is None:
            disc_sprite = effects.disc(disc_r, common.P2_COLOUR, rings=True).copy()
            _UI_CACHE[key] = disc_sprite
        dx = cx - s * 0.14
        start_y = cy - s * 0.44
        end_y = cy - s * 0.15
        dy = start_y + (end_y - start_y) * drop_eased
        fade = 1.0 - max(0.0, (cycle - 0.80) / 0.20)
        alpha = int(round(240 * hover_t * fade))
        if alpha > 8:
            disc_sprite.set_alpha(alpha)
            surface.blit(disc_sprite, disc_sprite.get_rect(center=(int(dx), int(dy))))

    elif module_name == "snakes_ladders":
        # A small sculpted die bounces and turns gently beside the mini board.
        hop = abs(math.sin(anim_t * 3.4)) * s * 0.055 * hover_t
        angle = math.sin(anim_t * 3.4) * 16.0 * hover_t
        die_side = max(14, int(round(s * 0.14)))
        key = ("mini_die", die_side)
        base_die = _UI_CACHE.get(key)
        if base_die is None:
            base_die = pygame.Surface((die_side, die_side), pygame.SRCALPHA)
            pygame.draw.rect(base_die, (244, 248, 255), (0, 0, die_side, die_side), border_radius=max(3, die_side // 4))
            pygame.draw.rect(base_die, (170, 184, 210), (0, 0, die_side, die_side), width=view.u(1), border_radius=max(3, die_side // 4))
            pip_r = max(1, die_side // 10)
            for px_f, py_f in ((0.28, 0.28), (0.72, 0.28), (0.50, 0.50), (0.28, 0.72), (0.72, 0.72)):
                pygame.draw.circle(base_die, (24, 34, 58), (int(die_side * px_f), int(die_side * py_f)), pip_r)
            _UI_CACHE[key] = base_die
        rotated = pygame.transform.rotozoom(base_die, angle, 1.0)
        rotated.set_alpha(int(round(235 * hover_t)))
        surface.blit(rotated, rotated.get_rect(center=(int(cx + s * 0.30), int(cy + s * 0.18 - hop))))

    elif module_name == "tictactoe":
        # Subtle sparkling specular glint drifting across the floating cyan X.
        phase = (anim_t * 1.35) % 1.0
        gx = cx - s * 0.24 + phase * s * 0.22
        gy = cy - s * 0.26 + phase * s * 0.18
        alpha = int(round(220 * hover_t * math.sin(phase * math.pi)))
        if alpha > 8:
            star = _get_glint_sprite(max(8, int(s * 0.085)), (210, 250, 255))
            star.set_alpha(alpha)
            surface.blit(star, star.get_rect(center=(int(gx), int(gy))))

    elif module_name == "draughts":
        # Warm golden specular sheen gliding across the leaning king's crown.
        phase = (anim_t * 1.1) % 1.0
        gx = cx + s * 0.04 + phase * s * 0.24
        gy = cy - s * 0.04 + math.sin(phase * math.pi) * s * 0.04
        alpha = int(round(215 * hover_t * math.sin(phase * math.pi)))
        if alpha > 8:
            glint = _get_glint_sprite(max(8, int(s * 0.085)), (255, 232, 140))
            glint.set_alpha(alpha)
            surface.blit(glint, glint.get_rect(center=(int(gx), int(gy))))

    elif module_name == "chess_game":
        # Stately warm gold highlight travelling up the sculpted knight's crest.
        phase = (anim_t * 0.95) % 1.0
        gx = cx + s * 0.02 + math.sin(phase * math.pi) * s * 0.08
        gy = cy + s * 0.12 - phase * s * 0.44
        alpha = int(round(210 * hover_t * math.sin(phase * math.pi)))
        if alpha > 8:
            glint = _get_glint_sprite(max(9, int(s * 0.095)), (255, 240, 175))
            glint.set_alpha(alpha)
            surface.blit(glint, glint.get_rect(center=(int(gx), int(gy))))


_fit_cache = {}


def _fit_art(module_name, max_height, max_size):
    """Return (size, dx, dy) in design units so the visible art fits max_height and is centred.

    The pictures have transparent margins, so we measure the visible part first.
    """
    key = (module_name, max_height, max_size)
    if key not in _fit_cache:
        visible = art.draw_art(module_name, 156).get_bounding_rect(60)
        size = min(max_size, int(156 * max_height / visible.height))
        ratio = size / 156
        dx = round((78 - visible.centerx) * ratio)
        dy = round((78 - visible.centery) * ratio)
        _fit_cache[key] = (size, dx, dy)
    return _fit_cache[key]


def _game_hover_offset(module_name, hover_t, anim_t):
    """Return a subtle (dx, dy) artwork motion offset for game-specific hover feel."""
    if hover_t <= 0.01 or motion.is_reduced():
        return (0.0, 0.0)
    if module_name == "tictactoe":
        return (0.0, -math.sin(anim_t * 3.6) * 4.5 * hover_t)
    if module_name == "draughts":
        return (math.sin(anim_t * 3.2) * 3.0 * hover_t, -2.5 * hover_t)
    if module_name == "chess_game":
        return (0.0, -5.0 * hover_t - math.sin(anim_t * 2.4) * 2.0 * hover_t)
    if module_name == "rps":
        # Playful 1-2-3 beat bounce evoking the rock-paper-scissors hand shake.
        beat = abs(math.sin(anim_t * 4.6))
        return (0.0, -beat * 6.0 * hover_t)
    if module_name == "connect_four":
        return (0.0, -3.5 * hover_t)
    if module_name == "snakes_ladders":
        return (0.0, -3.0 * hover_t)
    return (0.0, -3.0 * hover_t)


class LobbyView:
    """Manages the layout, animation, keyboard focus, and rendering of the lobby."""

    def __init__(self, games, topbar_buttons):
        self.games = list(games)
        self.title_by_mod = {mod: title for title, mod in self.games}
        self.topbar_buttons = list(topbar_buttons)

        # Layout metrics for 1280 x 720 (no scrolling required).
        self.left_x = 32
        self.left_w = 456
        self.top_y = 104
        self.bottom_y = 688

        # Right 3 x 2 grid geometry (exact 728 px width from x=520 to x=1248).
        self.game_buttons = []
        self.card_hovers = {}
        card_w, card_h = 228, 278
        gap_x, gap_y = 22, 28
        grid_x = 520
        for idx, (title, mod_name) in enumerate(self.games):
            row = idx // 3
            col = idx % 3
            rect = pygame.Rect(
                grid_x + col * (card_w + gap_x),
                self.top_y + row * (card_h + gap_y),
                card_w,
                card_h,
            )
            btn = common.Button(rect, title)
            self.game_buttons.append((title, mod_name, btn))
            self.card_hovers[mod_name] = motion.Hover(speed=11)

        # Featured showcase state and Play button.
        self.featured_mod = "tictactoe"
        self.featured_is_recent = False
        self.featured_rect = pygame.Rect(self.left_x, self.top_y, self.left_w, self.bottom_y - self.top_y)
        self.featured_play_btn = common.Button(
            (self.left_x + 28, self.featured_rect.bottom - 72, self.left_w - 56, 48),
            "Play",
            kind="primary",
            font_size=18,
        )
        self.featured_hover = motion.Hover(speed=10)

        # Recently played chips (rebuilt dynamically from settings).
        self.recent_mods = []
        self.recent_buttons = []  # list of (mod_name, Button)

        # Staggered entrance under 0.6 s total (6 * 0.045 + 0.30 = 0.57 s).
        self.entrance = motion.Entrance(count=7, delay=0.045, duration=0.30)
        self._anim_time = 0.0

        # Keyboard FocusGroup covering featured Play, cards, recent chips, and top bar.
        self.focus_group = common.FocusGroup([])
        self.refresh_recent([])

    def restart_entrance(self):
        """Reset the staggered entrance animation when returning to the lobby."""
        self.entrance = motion.Entrance(count=7, delay=0.045, duration=0.30)

    def refresh_recent(self, recent_list):
        """Update featured game and recently played chips from settings.get('recent')."""
        valid = [m for m in (recent_list or []) if m in self.title_by_mod][:3]
        # The newest game is the featured card, so only the older ones become chips.
        self.recent_mods = valid[1:]

        if valid:
            self.featured_mod = valid[0]
            self.featured_is_recent = True
            feat_h = 492 if self.recent_mods else self.bottom_y - self.top_y
        else:
            self.featured_mod = "tictactoe"
            self.featured_is_recent = False
            feat_h = self.bottom_y - self.top_y

        self.featured_rect = pygame.Rect(self.left_x, self.top_y, self.left_w, feat_h)
        info = theme.game_info(self.featured_mod)
        self.featured_play_btn.rect = pygame.Rect(
            self.left_x + 28,
            self.featured_rect.bottom - 70,
            self.left_w - 56,
            46,
        )
        self.featured_play_btn.accent = info["accent"]
        self.featured_play_btn.text = "Play again" if self.featured_is_recent else "Play now"

        # Build compact interactive chips below the featured card when recent is non-empty.
        self.recent_buttons = []
        if self.recent_mods:
            chip_y = self.featured_rect.bottom + 42
            chip_h = 42
            gap = 10
            chip_x = self.left_x
            for mod in self.recent_mods:
                label = self.title_by_mod[mod]
                chip_w = common.text_width(label, 14, bold=True) + 48
                rect = pygame.Rect(chip_x, chip_y, chip_w, chip_h)
                chip_x += chip_w + gap
                self.recent_buttons.append((mod, common.Button(rect, label, font_size=14)))

        self._rebuild_focus_group()

    def _rebuild_focus_group(self):
        """Keep FocusGroup buttons synchronized with all visible lobby controls."""
        ordered = [self.featured_play_btn]
        ordered.extend(btn for _t, _m, btn in self.game_buttons)
        ordered.extend(btn for _m, btn in self.recent_buttons)
        ordered.extend(self.topbar_buttons)
        self.focus_group.set_buttons(ordered)

    def update(self, dt, mouse_pos):
        """Advance entrance stagger, card hover easing, and hover animation timer."""
        self.entrance.update(dt)
        if not motion.is_reduced():
            self._anim_time += dt

        self.featured_hover.update(dt, self.featured_rect.collidepoint(mouse_pos))
        self.featured_play_btn.update(dt, mouse_pos)
        for _title, mod_name, btn in self.game_buttons:
            self.card_hovers[mod_name].update(dt, btn.rect.collidepoint(mouse_pos))

    def handle_event(self, event):
        """Process clicks and keyboard navigation; return ('open', mod) or ('topbar', btn) or None."""
        # Keyboard focus navigation via FocusGroup.
        activated = self.focus_group.handle_event(event)
        if activated is not None:
            if activated is self.featured_play_btn:
                return ("open", self.featured_mod)
            for _title, mod_name, btn in self.game_buttons:
                if activated is btn:
                    return ("open", mod_name)
            for mod_name, btn in self.recent_buttons:
                if activated is btn:
                    return ("open", mod_name)
            if activated in self.topbar_buttons:
                return ("topbar", activated)

        # Mouse clicks work immediately from frame 0 (even during staggered entrance).
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for btn in self.topbar_buttons:
                if btn.rect.collidepoint(event.pos):
                    return ("topbar", btn)

            if self.featured_rect.collidepoint(event.pos):
                return ("open", self.featured_mod)

            for _title, mod_name, btn in self.game_buttons:
                if btn.rect.collidepoint(event.pos):
                    return ("open", mod_name)

            for mod_name, btn in self.recent_buttons:
                if btn.rect.collidepoint(event.pos):
                    return ("open", mod_name)

        return None

    def _draw_featured(self, surface, mouse_pos):
        """Draw the left-side Featured / Last played hero showcase card."""
        mod = self.featured_mod
        title = self.title_by_mod.get(mod, "Tic Tac Toe")
        info = theme.game_info(mod)
        accent = info["accent"]

        ent_p = self.entrance.progress(0)
        ent_dy = int(round((1.0 - ent_p) * 22))
        hover_t = self.featured_hover.value
        lift_y = -int(round(4 * hover_t)) if not motion.is_reduced() else 0

        rect = self.featured_rect.move(0, ent_dy + lift_y)

        # Soft drop shadow using 2 fixed cached blur levels so hover stays cache-friendly.
        lifted = hover_t > 0.35
        sh_blur = 22 if lifted else 16
        sh_alpha = 145 if lifted else 115
        area = view.rect(rect)
        radius = view.u(theme.RADIUS_CARD)
        shadow = effects.soft_shadow(area.size, radius, blur=view.u(sh_blur), alpha=sh_alpha)
        shadow_pos = view.at((rect.x - sh_blur + 2, rect.y - sh_blur + 7 + int(round(5 * hover_t))))
        effects.blit_shadow(surface, shadow, shadow_pos, area, radius)

        # Tinted hero card surface.
        card_img = _cached_tinted_card(area.size, accent, radius, highlight_level=1 if hover_t > 0.3 else 0)
        surface.blit(card_img, area)

        # Top row inside featured card: status badge + category label.
        badge_text = "Last played" if self.featured_is_recent else "Featured"
        bw = common.text_width(badge_text, 14, bold=True) + 24
        badge_rect = pygame.Rect(rect.left + 24, rect.top + 22, bw, 28)
        badge_fill = effects.mix(common.SURFACE_LIGHT, accent, 0.28)
        if common.CURRENT_THEME == "contrast":
            badge_fill = accent
            badge_text_col = theme.readable_text_on(badge_fill)
        else:
            badge_text_col = common.TEXT
        badge_px = view.rect(badge_rect)
        pygame.draw.rect(surface, badge_fill, badge_px, border_radius=view.u(14))
        pygame.draw.rect(surface, effects.mix(common.BORDER, accent, 0.65), badge_px, width=view.u(1), border_radius=view.u(14))
        common.draw_text(surface, badge_text, 14, badge_text_col, center=badge_rect.center, bold=True)

        cat_img = common.get_font(14).render(info["category"], True, common.MUTED)
        surface.blit(cat_img, cat_img.get_rect(midright=view.at((rect.right - 24, badge_rect.centery))))

        # Big sculptural artwork with gentle parallax tilt + game hover accent.
        # Fit the visible art between the badge row and the title.
        art_top, art_bottom = rect.top + 62, self.featured_play_btn.rect.top + ent_dy + lift_y - 132
        art_size, off_x, off_y = _fit_art(mod, art_bottom - art_top, 340)
        art_px = view.u(art_size)
        art_img = art.draw_art(mod, art_px)
        art_cx = rect.centerx + off_x
        art_cy = (art_top + art_bottom) // 2 + off_y

        px, py = 0.0, 0.0
        if hover_t > 0.01 and not motion.is_reduced():
            nx = max(-1.0, min(1.0, (mouse_pos[0] - rect.centerx) / (rect.width * 0.5)))
            ny = max(-1.0, min(1.0, (mouse_pos[1] - rect.centery) / (rect.height * 0.5)))
            px = nx * 8.0 * hover_t
            py = ny * 6.0 * hover_t
        gx, gy = _game_hover_offset(mod, hover_t, self._anim_time)

        art_center = view.at((art_cx + px + gx, art_cy + py + gy))
        surface.blit(art_img, art_img.get_rect(center=art_center))
        _draw_hover_game_accent(surface, mod, art_center, art_px, hover_t, self._anim_time)

        # Lower metadata block: title, tagline, true mode facts, primary Play button.
        play_rect = self.featured_play_btn.rect.move(0, ent_dy + lift_y)
        text_x = rect.left + 28
        mode_line = "2 Players or vs AI  ·  Easy / Hard" if HAS_DIFFICULTY_MAP.get(mod, False) else "2 Players or vs AI"

        common.draw_text(
            surface,
            title,
            32,
            common.TEXT,
            topleft=(text_x, play_rect.top - 122),
            bold=True,
            display=True,
        )
        common.draw_text(
            surface,
            info["tagline"],
            16,
            common.MUTED,
            topleft=(text_x, play_rect.top - 74),
        )
        common.draw_text(
            surface,
            mode_line,
            14,
            effects.mix(common.MUTED, common.TEXT, 0.35),
            topleft=(text_x, play_rect.top - 44),
        )

        # Temporarily shift button rect for smooth entrance/lift visual without changing hit rect.
        orig_rect = self.featured_play_btn.rect
        self.featured_play_btn.rect = play_rect
        self.featured_play_btn.draw(surface)
        self.featured_play_btn.rect = orig_rect

    def _draw_recent_chips(self, surface, mouse_pos):
        """Draw the Recently Played chips below the featured card (hidden when empty)."""
        if not self.recent_buttons:
            return

        label_y = self.featured_rect.bottom + 14
        common.draw_text(surface, "RECENTLY PLAYED", 14, common.MUTED, topleft=(self.left_x + 2, label_y), bold=True)

        for mod, btn in self.recent_buttons:
            rect = btn.rect
            hovered = rect.collidepoint(mouse_pos)
            accent = theme.game_info(mod)["accent"]
            radius = 12

            if common.CURRENT_THEME == "contrast":
                fill = common.SURFACE_LIGHT if hovered else common.SURFACE
                border = common.WHITE if hovered else common.BORDER
                bw = 2
            else:
                fill = effects.mix(common.SURFACE_LIGHT, accent, 0.22 if hovered else 0.08)
                border = effects.mix(common.BORDER, accent, 0.72 if hovered else 0.30)
                bw = 1

            pygame.draw.rect(surface, fill, view.rect(rect), border_radius=view.u(radius))
            pygame.draw.rect(surface, border, view.rect(rect), width=view.u(bw), border_radius=view.u(radius))

            # Small coloured accent dot + readable title.
            dot_x = rect.left + 14
            pygame.draw.circle(surface, accent, view.at((dot_x, rect.centery)), view.u(4))
            font = common.get_font(14, bold=hovered)
            text = btn.text
            max_w = rect.width - 30
            if common.text_width(text, 14, bold=hovered) > max_w:
                while len(text) > 4 and common.text_width(text + "...", 14, bold=hovered) > max_w:
                    text = text[:-1]
                text = text.rstrip() + "..."
            img = font.render(text, True, common.TEXT)
            surface.blit(img, img.get_rect(midleft=view.at((dot_x + 10, rect.centery))))

            if btn.focused:
                _draw_focus_ring(surface, rect, radius, accent)

    def _draw_game_card(self, surface, idx, title, mod_name, button, mouse_pos):
        """Draw one interactive game card with edge-breaking art and hover motion."""
        info = theme.game_info(mod_name)
        accent = info["accent"]
        hover_t = self.card_hovers[mod_name].value
        ent_p = self.entrance.progress(idx + 1)

        ent_dy = int(round((1.0 - ent_p) * 24))
        lift_y = -int(round(7 * hover_t)) if not motion.is_reduced() else 0
        rect = button.rect.move(0, ent_dy + lift_y)

        # Card shadow grows and shifts down-right using 2 cached blur levels.
        lifted = hover_t > 0.35
        sh_blur = 22 if lifted else 14
        sh_alpha = 150 if lifted else 105
        sh_dy = 5 + int(round(7 * hover_t))
        sh_dx = 2 + int(round(2 * hover_t))
        area = view.rect(rect)
        radius = view.u(theme.RADIUS_CARD)
        shadow = effects.soft_shadow(area.size, radius, blur=view.u(sh_blur), alpha=sh_alpha)
        shadow_pos = view.at((rect.x - sh_blur + sh_dx, rect.y - sh_blur + sh_dy))
        effects.blit_shadow(surface, shadow, shadow_pos, area, radius)

        # Tinted shaded card background.
        card_img = _cached_tinted_card(area.size, accent, radius, highlight_level=1 if lifted else 0)
        surface.blit(card_img, area)

        # Subtle category label tucked at top-left inside the card.
        common.draw_text(
            surface,
            info["category"],
            14,
            effects.mix(common.MUTED, accent, 0.30) if common.CURRENT_THEME != "contrast" else common.MUTED,
            topleft=(rect.left + 16, rect.top + 14),
        )

        # Artwork kept clear of the card edge, the category label, and the title.
        art_size, off_x, off_y = _fit_art(mod_name, 108, 156)
        art_px = view.u(art_size)
        art_img = art.draw_art(mod_name, art_px)
        base_cx = rect.centerx + off_x
        base_cy = rect.top + 102 + off_y

        px, py = 0.0, 0.0
        if hover_t > 0.01 and not motion.is_reduced():
            nx = max(-1.0, min(1.0, (mouse_pos[0] - rect.centerx) / (rect.width * 0.5)))
            ny = max(-1.0, min(1.0, (mouse_pos[1] - rect.centery) / (rect.height * 0.5)))
            px = nx * 7.5 * hover_t
            py = ny * 5.0 * hover_t
        gx, gy = _game_hover_offset(mod_name, hover_t, self._anim_time)

        art_center = view.at((base_cx + px + gx, base_cy + py + gy))
        surface.blit(art_img, art_img.get_rect(center=art_center))
        _draw_hover_game_accent(surface, mod_name, art_center, art_px, hover_t, self._anim_time)

        # Title (fit cleanly inside card width with display font).
        title_size = 19 if len(title) <= 14 else 17
        common.draw_text(
            surface,
            title,
            title_size,
            common.TEXT,
            topleft=(rect.left + 16, rect.top + 164),
            bold=True,
            display=True,
        )

        # True supported modes line.
        common.draw_text(
            surface,
            "2 Players or vs AI",
            14,
            common.MUTED,
            topleft=(rect.left + 16, rect.top + 194),
        )

        # Bottom action row: optional Easy/Hard fact pill + visible Play action.
        row_cy = rect.bottom - 28
        if HAS_DIFFICULTY_MAP.get(mod_name, False):
            diff_rect = pygame.Rect(rect.left + 16, row_cy - 14, 92, 28)
            pill_bg = common.SURFACE_LIGHT if common.CURRENT_THEME == "contrast" else effects.mix(common.SURFACE, common.SURFACE_LIGHT, 0.7)
            pygame.draw.rect(surface, pill_bg, view.rect(diff_rect), border_radius=view.u(8))
            pygame.draw.rect(surface, common.BORDER, view.rect(diff_rect), width=view.u(1), border_radius=view.u(8))
            common.draw_text(surface, "Easy / Hard", 14, common.MUTED if common.CURRENT_THEME != "contrast" else common.TEXT, center=diff_rect.center)

        play_rect = pygame.Rect(rect.right - 84, row_cy - 15, 68, 30)
        _draw_play_pill(surface, play_rect, accent, active=(hover_t > 0.35 or button.focused))

        if button.focused:
            _draw_focus_ring(surface, rect, theme.RADIUS_CARD, accent)

    def draw(self, surface, mouse_pos, status_message=""):
        """Draw the entire lobby (featured card, recent chips, and 3 x 2 game library)."""
        self._draw_featured(surface, mouse_pos)
        self._draw_recent_chips(surface, mouse_pos)

        # Draw bottom row first? No, top row first so row 0's edge-breaking art stays clean,
        # and row 1 is 28 px below row 0 so row 1's 11 px breakout never touches row 0!
        for idx, (title, mod_name, button) in enumerate(self.game_buttons):
            self._draw_game_card(surface, idx, title, mod_name, button, mouse_pos)

        if status_message:
            toast = pygame.Rect(0, 0, 420, 36)
            toast.center = (common.WIDTH // 2, common.HEIGHT - 20)
            pygame.draw.rect(surface, common.SURFACE_LIGHT, view.rect(toast), border_radius=view.u(10))
            pygame.draw.rect(surface, common.WARNING, view.rect(toast), width=view.u(1), border_radius=view.u(10))
            common.draw_text(surface, status_message, 15, common.WARNING, center=toast.center, bold=True)


# ---------------------------------------------------------------------------
# Setup Screen: art on one side, clear choices with explanations on the other
# ---------------------------------------------------------------------------


class SetupView:
    """Two-column game setup screen supporting mode and difficulty selection."""

    def __init__(self, btn_2p, btn_ai, btn_easy, btn_hard, btn_back, topbar_buttons):
        self.btn_2p = btn_2p
        self.btn_ai = btn_ai
        self.btn_easy = btn_easy
        self.btn_hard = btn_hard
        self.btn_back = btn_back
        self.topbar_buttons = list(topbar_buttons)

        # Main centered showcase card.
        self.panel_rect = pygame.Rect(140, 112, 1000, 552)
        self.stage_rect = pygame.Rect(164, 136, 428, 504)
        self.right_x = 626
        self.choice_w = 482

        # Position the shared App setup buttons cleanly on the right column.
        self.btn_2p.rect = pygame.Rect(self.right_x, 272, self.choice_w, 104)
        self.btn_ai.rect = pygame.Rect(self.right_x, 396, self.choice_w, 104)
        self.btn_easy.rect = pygame.Rect(self.right_x, 272, self.choice_w, 104)
        self.btn_hard.rect = pygame.Rect(self.right_x, 396, self.choice_w, 104)
        self.btn_back.rect = pygame.Rect(self.right_x, 540, 156, 48)
        self.btn_back.kind = "secondary"
        self.btn_back.colour = None
        self.btn_back.text_colour = None
        self.btn_back.font_size = 17

        self._anim_time = 0.0
        self._hovers = {
            "2p": motion.Hover(speed=11),
            "ai": motion.Hover(speed=11),
            "easy": motion.Hover(speed=11),
            "hard": motion.Hover(speed=11),
        }
        self.focus_group = common.FocusGroup([])
        self.sync_step("mode")

    def sync_step(self, step):
        """Update FocusGroup buttons to match the active setup step ('mode' or 'difficulty')."""
        if step == "mode":
            active_btns = [self.btn_2p, self.btn_ai, self.btn_back]
        else:
            active_btns = [self.btn_easy, self.btn_hard, self.btn_back]
        active_btns.extend(self.topbar_buttons)
        self.focus_group.set_buttons(active_btns)

    def update(self, dt, mouse_pos, setup_step):
        """Advance smooth hover states and subtle showcase float."""
        if not motion.is_reduced():
            self._anim_time += dt
        if setup_step == "mode":
            self._hovers["2p"].update(dt, self.btn_2p.rect.collidepoint(mouse_pos))
            self._hovers["ai"].update(dt, self.btn_ai.rect.collidepoint(mouse_pos))
        else:
            self._hovers["easy"].update(dt, self.btn_easy.rect.collidepoint(mouse_pos))
            self._hovers["hard"].update(dt, self.btn_hard.rect.collidepoint(mouse_pos))
        self.btn_back.update(dt, mouse_pos)

    def handle_event(self, event, setup_step):
        """Handle Esc, FocusGroup keyboard activation, and setup button clicks."""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return ("back", None)

        activated = self.focus_group.handle_event(event)
        if activated is not None:
            if activated in self.topbar_buttons:
                return ("topbar", activated)
            if activated is self.btn_back:
                return ("back", None)
            if setup_step == "mode":
                if activated is self.btn_2p:
                    return ("2p", None)
                if activated is self.btn_ai:
                    return ("ai", None)
            else:
                if activated is self.btn_easy:
                    return ("easy", None)
                if activated is self.btn_hard:
                    return ("hard", None)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for btn in self.topbar_buttons:
                if btn.rect.collidepoint(event.pos):
                    return ("topbar", btn)
            if self.btn_back.clicked(event):
                return ("back", None)
            if setup_step == "mode":
                if self.btn_2p.clicked(event):
                    return ("2p", None)
                if self.btn_ai.clicked(event):
                    return ("ai", None)
            else:
                if self.btn_easy.clicked(event):
                    return ("easy", None)
                if self.btn_hard.clicked(event):
                    return ("hard", None)

        return None

    def _draw_choice_card(self, surface, button, title, subtitle, accent, hover_t, badge_text):
        """Draw a tactile setup choice card with a clear one-line explanation."""
        rect = button.rect
        lift_y = -int(round(3 * hover_t)) if not motion.is_reduced() else 0
        draw_rect = rect.move(0, lift_y)
        area = view.rect(draw_rect)
        radius = 14

        if hover_t > 0.15:
            sh_blur = 14
            shadow = effects.soft_shadow(area.size, view.u(radius), blur=view.u(sh_blur), alpha=110)
            surface.blit(shadow, view.at((draw_rect.x - sh_blur + 1, draw_rect.y - sh_blur + 5)))

        if common.CURRENT_THEME == "contrast":
            fill = common.SURFACE_LIGHT if hover_t > 0.25 else common.SURFACE
            border = common.WHITE if hover_t > 0.25 else common.BORDER
            bw = 2
        else:
            fill = effects.mix(common.SURFACE_LIGHT, accent, 0.16 * hover_t + 0.04)
            border = effects.mix(common.BORDER, accent, 0.75 * hover_t + 0.20)
            bw = 2 if hover_t > 0.25 else 1

        pygame.draw.rect(surface, fill, area, border_radius=view.u(radius))
        pygame.draw.rect(surface, border, area, width=view.u(bw), border_radius=view.u(radius))

        # Left vertical colour indicator bar.
        bar = pygame.Rect(draw_rect.left + 14, draw_rect.top + 18, 5, draw_rect.height - 36)
        pygame.draw.rect(surface, accent, view.rect(bar), border_radius=view.u(3))

        # Title + one-line explanation.
        tx = draw_rect.left + 34
        common.draw_text(surface, title, 22, common.TEXT, topleft=(tx, draw_rect.top + 20), bold=True, display=True)
        common.draw_text(surface, subtitle, 15, common.MUTED, topleft=(tx, draw_rect.top + 56))

        # Compact right badge / arrow cue.
        badge_w = common.text_width(badge_text, 14, bold=True) + 22
        b_rect = pygame.Rect(draw_rect.right - badge_w - 18, draw_rect.top + 22, badge_w, 28)
        if hover_t > 0.35 or button.focused:
            b_fill = accent
            b_col = theme.readable_text_on(b_fill)
        else:
            b_fill = common.SURFACE if common.CURRENT_THEME != "contrast" else common.SURFACE_LIGHT
            b_col = common.TEXT
        pygame.draw.rect(surface, b_fill, view.rect(b_rect), border_radius=view.u(14))
        pygame.draw.rect(surface, effects.mix(common.BORDER, accent, 0.5), view.rect(b_rect), width=view.u(1), border_radius=view.u(14))
        common.draw_text(surface, badge_text, 14, b_col, center=b_rect.center, bold=True)

        if button.focused:
            _draw_focus_ring(surface, draw_rect, radius, accent)

    def draw(self, surface, title, module_name, setup_step, has_difficulty, mouse_pos):
        """Draw the two-column setup screen: sculpted art on left, choices on right."""
        info = theme.game_info(module_name)
        accent = info["accent"]

        # Main elevated container card.
        effects.draw_card(surface, self.panel_rect, common.SURFACE, radius=theme.RADIUS_CARD, elevation=1.4)

        # Left showcase stage tinted with the game's accent.
        stage_px = view.rect(self.stage_rect)
        stage_bg = _cached_tinted_card(stage_px.size, accent, view.u(14), highlight_level=0)
        surface.blit(stage_bg, stage_px)

        # Category badge at top-left of showcase.
        cat_text = info["category"]
        cat_w = common.text_width(cat_text, 14, bold=True) + 22
        cat_rect = pygame.Rect(self.stage_rect.left + 22, self.stage_rect.top + 22, cat_w, 28)
        cat_px = view.rect(cat_rect)
        pygame.draw.rect(surface, effects.mix(common.SURFACE_LIGHT, accent, 0.25), cat_px, border_radius=view.u(14))
        pygame.draw.rect(surface, effects.mix(common.BORDER, accent, 0.55), cat_px, width=view.u(1), border_radius=view.u(14))
        common.draw_text(surface, cat_text, 14, common.TEXT, center=cat_rect.center, bold=True)

        # Large sculpted artwork floating gently on the showcase stage.
        art_img = art.draw_art(module_name, view.u(276))
        float_y = 0.0 if motion.is_reduced() else math.sin(self._anim_time * 2.2) * 4.0
        art_center = view.at((self.stage_rect.centerx, self.stage_rect.top + 224 + float_y))
        surface.blit(art_img, art_img.get_rect(center=art_center))

        # Game title & tagline at the bottom of the showcase stage.
        common.draw_text(
            surface,
            title,
            34 if len(title) <= 14 else 28,
            common.TEXT,
            topleft=(self.stage_rect.left + 24, self.stage_rect.bottom - 102),
            bold=True,
            display=True,
        )
        common.draw_text(
            surface,
            info["tagline"],
            16,
            common.MUTED,
            topleft=(self.stage_rect.left + 24, self.stage_rect.bottom - 52),
        )

        # Right side: step eyebrow, clear heading, and two explanatory choice cards.
        if setup_step == "mode":
            step_label = "STEP 1 OF 2  ·  GAME MODE" if has_difficulty else "STEP 1 OF 1  ·  GAME MODE"
            heading = "Choose how to play"
            sub = "Pick a local rival or take on the built-in AI."
        else:
            step_label = "STEP 2 OF 2  ·  AI DIFFICULTY"
            heading = "Choose AI difficulty"
            sub = "Pick how challenging you want the computer to be."

        common.draw_text(
            surface,
            step_label,
            14,
            effects.mix(accent, common.TEXT, 0.35),
            topleft=(self.right_x, 152),
            bold=True,
        )
        common.draw_text(surface, heading, 30, common.TEXT, topleft=(self.right_x, 180), bold=True, display=True)
        common.draw_text(surface, sub, 16, common.MUTED, topleft=(self.right_x, 224))

        if setup_step == "mode":
            ai_desc = (
                "Play against the computer on Easy or Hard."
                if has_difficulty
                else "Challenge the built-in computer opponent."
            )
            self._draw_choice_card(
                surface,
                self.btn_2p,
                "2 Players",
                "Play locally on one computer, taking turns.",
                common.P1_COLOUR,
                self._hovers["2p"].value,
                "Local",
            )
            self._draw_choice_card(
                surface,
                self.btn_ai,
                "vs AI",
                ai_desc,
                common.P2_COLOUR,
                self._hovers["ai"].value,
                "Next" if has_difficulty else "Play",
            )
        else:
            self._draw_choice_card(
                surface,
                self.btn_easy,
                "Easy",
                "Relaxed play that leaves openings to practise.",
                common.SUCCESS,
                self._hovers["easy"].value,
                "Casual",
            )
            self._draw_choice_card(
                surface,
                self.btn_hard,
                "Hard",
                "Strong strategic opponent that punishes mistakes.",
                common.ACCENT,
                self._hovers["hard"].value,
                "Challenge",
            )

        # Back button + keyboard hint.
        self.btn_back.accent = accent
        self.btn_back.draw(surface)
        common.draw_text(
            surface,
            "Press Esc to go back  ·  Tab / Arrows to move",
            14,
            common.MUTED,
            topleft=(self.btn_back.rect.right + 20, self.btn_back.rect.centery - 9),
        )
