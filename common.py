"""Shared constants, themes, UI helpers, focus navigation, AI worker, and BaseGame."""

import functools
import math
import os
import threading
import time
import pygame
import effects
import motion
import sounds
import theme
import view

# Layout in design units (1280 x 720). view.py turns them into real pixels when drawing.
WIDTH, HEIGHT = view.WIDTH, view.HEIGHT
FPS = 60
BOARD_AREA = pygame.Rect(40, 90, 600, 600)
PANEL = pygame.Rect(670, 90, 290, 600)
INFO = pygame.Rect(980, 90, 260, 600)

# Game modes and AI difficulty constants.
MODE_2P = "2p"
MODE_AI = "ai"
EASY = "easy"
HARD = "hard"

# Active theme name and palette constants (updated in-place by set_theme).
CURRENT_THEME = "midnight"
BG = (8, 11, 20)
SURFACE = (21, 28, 46)
SURFACE_LIGHT = (31, 41, 64)
BORDER = (43, 55, 84)
TEXT = (241, 245, 249)
MUTED = (154, 168, 192)
P1_COLOUR = (0, 217, 255)
P2_COLOUR = (255, 64, 141)
PLAYER_COLOURS = (P1_COLOUR, P2_COLOUR)
ACCENT = (137, 87, 255)
ACCENT_HOVER = (162, 122, 255)
SUCCESS = (61, 220, 151)
WARNING = (251, 191, 36)
DANGER = (248, 113, 113)
WHITE = (255, 255, 255)
BLACK = (8, 11, 20)
BOARD_LIGHT = (216, 224, 236)
BOARD_DARK = (48, 60, 86)
HIGHLIGHT = (250, 204, 21)
LEGAL_MOVE = (61, 220, 151)
OVERLAY = (4, 6, 12, 195)

# Caches for resolved font file paths and pygame Font objects.
_font_cache = {}
_font_scale = 1.0  # the window scale the cached fonts were made for
_font_path_cache = {}

# Font filenames we reject when falling back to match_font (Light, Thin, Narrow, Italic).
_UNWANTED_FONT_FILES = {
    "segoeuil.ttf",
    "segoeuisl.ttf",
    "seguili.ttf",
    "seguisli.ttf",
    "arialn.ttf",
    "arialnb.ttf",
    "arialni.ttf",
    "arialnbi.ttf",
}
_UNWANTED_FONT_TOKENS = ("light", "thin", "narrow", "condensed", "italic", "oblique")

# Phrases that identify mid-turn instructions so BaseGame hides them after a round ends.
_INSTRUCTION_PHRASES = (
    "click ",
    "select ",
    "pick ",
    "choose",
    "to move",
    "your turn",
    "try another",
    "must jump",
    "continue jumping",
    "is rolling",
    "plays ",
    "make your move",
)


def set_theme(name):
    """Copy the named colour palette from theme.PALETTES into module constants."""
    global CURRENT_THEME
    if name not in theme.PALETTES:
        raise ValueError(f"Unknown theme: {name}")
    palette = theme.PALETTES[name]
    globals().update(palette)
    CURRENT_THEME = name
    return CURRENT_THEME


# Load the default Midnight palette at import time.
set_theme("midnight")


def look_key():
    """Return a value that changes with the theme or the window size.

    Cached pictures remember this key and are rebuilt only when it is different.
    """
    return CURRENT_THEME, view.size


def _windows_fonts_dir():
    """Return the Windows Fonts directory path when it exists, or None."""
    windir = os.environ.get("WINDIR") or r"C:\Windows"
    fonts_dir = os.path.join(windir, "Fonts")
    return fonts_dir if os.path.isdir(fonts_dir) else None


def _is_unwanted_font_file(path):
    """Return True if a matched font filename is a Light, Narrow, or Italic variant."""
    base = os.path.basename(path).lower()
    if base in _UNWANTED_FONT_FILES:
        return True
    stem = os.path.splitext(base)[0]
    return any(token in stem for token in _UNWANTED_FONT_TOKENS)


def _resolve_font_path(bold=False, display=False):
    """Find a clean native TTF file for (bold, display) with zero synthetic bold.

    Checks exact filenames in the Windows Fonts folder first so Segoe UI Regular,
    Semibold, and Bold load directly instead of resolving to Segoe UI Light or
    applying SDL_ttf faux bold. Falls back to match_font on other operating systems.
    """
    key = (bool(bold), bool(display))
    if key in _font_path_cache:
        return _font_path_cache[key]

    if display:
        preferred_files = theme.DISPLAY_BOLD_FONT_FILES if bold else theme.DISPLAY_FONT_FILES
        family_stack = theme.DISPLAY_FONTS
    else:
        preferred_files = theme.UI_BOLD_FONT_FILES if bold else theme.UI_FONT_FILES
        family_stack = theme.UI_FONTS

    resolved = None
    fonts_dir = _windows_fonts_dir()
    if fonts_dir is not None:
        for filename in preferred_files:
            candidate = os.path.join(fonts_dir, filename)
            if os.path.isfile(candidate):
                resolved = candidate
                break

    if resolved is None:
        # Cross-platform fallback via pygame.font.match_font, filtering out unwanted weights.
        names = [part.strip() for part in family_stack.split(",") if part.strip()]
        fallback_regular = None
        for name in names:
            matched = pygame.font.match_font(name, bold=bold)
            if not matched or not os.path.isfile(matched) or _is_unwanted_font_file(matched):
                continue
            if bold:
                # Prefer a family with a true native bold file distinct from its regular file.
                regular_match = pygame.font.match_font(name, bold=False)
                if regular_match and os.path.normcase(matched) != os.path.normcase(regular_match):
                    resolved = matched
                    break
                if fallback_regular is None:
                    fallback_regular = matched
            else:
                resolved = matched
                break
        if resolved is None:
            resolved = fallback_regular

    _font_path_cache[key] = resolved
    return resolved


def get_font(size, bold=False, display=False):
    """Return a cached native font for a design size, at its real pixel size, without faux bold."""
    global _font_scale
    if not pygame.font.get_init():
        pygame.font.init()
    if _font_scale != view.scale:       # new window size: the old letters no longer fit
        _font_cache.clear()
        _font_scale = view.scale
    key = (size, bold, display)
    font = _font_cache.get(key)
    if font is None:
        path = _resolve_font_path(bold=bold, display=display)
        # Always construct pygame.font.Font directly so SDL_ttf never applies faux bold.
        font = pygame.font.Font(path, view.u(size))
        _font_cache[key] = font
    return font


def text_width(text, size, bold=False, display=False):
    """Return the width of a line of text in design units."""
    return math.ceil(get_font(size, bold, display).size(str(text))[0] / view.scale)


@functools.lru_cache(maxsize=256)
def _text_image(text, size, colour, bold, display, scale):
    """Return a rendered line of text. The scale only makes a new window size draw new letters."""
    return get_font(size, bold=bold, display=display).render(text, True, colour)


def draw_text(surface, text, size, colour, center=None, topleft=None, bold=False, display=False):
    """Draw a single line of text at a design position and return its design rectangle."""
    image = _text_image(str(text), size, tuple(colour), bold, display, view.scale)
    rect = image.get_rect()
    if center is not None:
        rect.center = view.at(center)
    elif topleft is not None:
        rect.topleft = view.at(topleft)
    surface.blit(image, rect)
    return pygame.Rect(*(round(n / view.scale) for n in rect))


def _wrap_text(text, size, max_width, bold=False, display=False):
    """Split a string into lines that fit within max_width design units."""
    words = str(text).split()
    if not words:
        return []
    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = current + " " + word
        if text_width(candidate, size, bold, display) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _is_instruction_message(text):
    """Return True if text reads like an in-turn instruction rather than a round result."""
    lowered = str(text).strip().lower()
    if not lowered:
        return False
    return any(phrase in lowered for phrase in _INSTRUCTION_PHRASES)


def _focus_ring_colour(accent):
    """Return a high-visibility colour for keyboard focus rings."""
    if CURRENT_THEME == "contrast":
        return WHITE
    base = accent if accent is not None else P1_COLOUR
    return effects.mix(base, WHITE, 0.35)


class Button:
    """A tactile rounded button supporting primary, secondary, and ghost styles."""

    def __init__(
        self,
        rect,
        text,
        colour=None,
        text_colour=None,
        font_size=20,
        accent=None,
        kind="secondary",
    ):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.colour = colour
        self.text_colour = text_colour
        self.font_size = font_size
        self.accent = accent
        self.kind = kind
        self.focused = False
        self.pressed = False
        self._hover = motion.Hover(speed=10)
        self._hover_updated = False

    def update(self, dt, mouse_pos=None):
        """Advance the smooth hover easing by dt seconds."""
        if mouse_pos is None:
            mouse_pos = view.mouse()
        hovered = self.rect.collidepoint(mouse_pos)
        self._hover.update(dt, hovered)
        self._hover_updated = True

    def _hover_level(self, hovered):
        """Return a quantized hover factor in [0, 1] so cached surfaces stay bounded."""
        raw = self._hover.value if self._hover_updated else (1.0 if hovered else 0.0)
        return round(raw * 8) / 8.0

    def draw(self, surface):
        """Draw the button in its normal, hover, pressed, and/or focused state."""
        hovered = self.rect.collidepoint(view.mouse())
        hover_t = self._hover_level(hovered)
        pressed = self.pressed or (hovered and pygame.mouse.get_pressed(3)[0])
        design_rect = self.rect.move(0, 1) if pressed else self.rect
        draw_rect = view.rect(design_rect)
        radius = view.u(theme.RADIUS_BUTTON)
        thin = view.u(1)
        accent_col = self.accent if self.accent is not None else ACCENT

        # Legacy callers may pass an explicit fill colour; treat that like a solid button.
        if self.colour is not None or self.kind == "primary":
            base = self.colour if self.colour is not None else accent_col
            if pressed:
                fill = effects.darker(base, 0.14)
            else:
                fill = effects.mix(base, effects.lighter(base, 0.14), hover_t)

            shadow_alpha = 65 if pressed else 95
            shadow = effects.soft_shadow(draw_rect.size, radius, blur=view.u(10), alpha=shadow_alpha)
            surface.blit(shadow, shadow.get_rect(center=(draw_rect.centerx, draw_rect.centery + view.u(2))))

            grad = effects.vertical_gradient(
                draw_rect.size,
                effects.lighter(fill, 0.08),
                effects.darker(fill, 0.10),
                radius=radius,
            )
            surface.blit(grad, draw_rect.topleft)

            border_col = effects.lighter(fill, 0.24 if hovered else 0.12)
            pygame.draw.rect(surface, border_col, draw_rect, width=thin, border_radius=radius)
            label_col = self.text_colour if self.text_colour is not None else theme.readable_text_on(fill)

        elif self.kind == "ghost":
            if pressed:
                fill = effects.darker(SURFACE_LIGHT, 0.12)
                pygame.draw.rect(surface, fill, draw_rect, border_radius=radius)
                pygame.draw.rect(surface, BORDER, draw_rect, width=thin, border_radius=radius)
            elif hover_t > 0.0:
                fill = effects.mix(SURFACE, SURFACE_LIGHT, hover_t)
                pygame.draw.rect(surface, fill, draw_rect, border_radius=radius)
                border_col = effects.mix(SURFACE, BORDER, hover_t)
                pygame.draw.rect(surface, border_col, draw_rect, width=thin, border_radius=radius)
            elif CURRENT_THEME == "contrast":
                pygame.draw.rect(surface, BORDER, draw_rect, width=thin, border_radius=radius)

            default_text = effects.mix(MUTED, TEXT, hover_t) if CURRENT_THEME != "contrast" else TEXT
            label_col = self.text_colour if self.text_colour is not None else default_text

        else:
            # Secondary button: shaded surface with a subtle border that warms on hover.
            if pressed:
                fill = effects.darker(SURFACE_LIGHT, 0.14)
            else:
                fill = effects.mix(SURFACE_LIGHT, effects.lighter(SURFACE_LIGHT, 0.12), hover_t)

            grad = effects.vertical_gradient(
                draw_rect.size,
                effects.lighter(fill, 0.05),
                effects.darker(fill, 0.08),
                radius=radius,
            )
            surface.blit(grad, draw_rect.topleft)

            border_col = effects.mix(BORDER, accent_col, 0.5 * hover_t)
            border_w = view.u(2 if CURRENT_THEME == "contrast" else 1)
            pygame.draw.rect(surface, border_col, draw_rect, width=border_w, border_radius=radius)
            label_col = self.text_colour if self.text_colour is not None else TEXT

        # Clearly visible 3 px focus ring with a clean 2 px breathing gap.
        if self.focused:
            ring_rect = view.rect(design_rect.inflate(10, 10))
            pygame.draw.rect(
                surface,
                _focus_ring_colour(accent_col),
                ring_rect,
                width=view.u(3),
                border_radius=view.u(theme.RADIUS_BUTTON + 5),
            )

        draw_text(surface, self.text, self.font_size, label_col, center=design_rect.center, bold=True)

    def clicked(self, event):
        """Return True if event is a left mouse click inside this button."""
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )


class FocusGroup:
    """Manages keyboard focus across a group of Button objects.

    Tab / Shift+Tab cycles through buttons; arrow keys jump to the nearest
    button in that direction; Enter or Space activates the focused button.
    The focus ring appears only after keyboard use and hides on mouse clicks.
    """

    def __init__(self, buttons):
        self.buttons = list(buttons)
        self.index = None
        self.keyboard_active = False
        self._sync_focus()

    @property
    def current(self):
        """Return the currently focused Button, or None when hidden."""
        if not self.keyboard_active or self.index is None:
            return None
        if 0 <= self.index < len(self.buttons):
            return self.buttons[self.index]
        return None

    def set_buttons(self, buttons):
        """Replace the managed button list and clear any old focus flags."""
        self.clear()
        self.buttons = list(buttons)
        self.index = None

    def focus(self, index=0):
        """Show the focus ring on the button at index."""
        if not self.buttons:
            self.clear()
            return
        self.index = index % len(self.buttons)
        self.keyboard_active = True
        self._sync_focus()

    def clear(self):
        """Hide the focus ring from all buttons in this group."""
        self.keyboard_active = False
        self._sync_focus()

    def _sync_focus(self):
        """Copy the active focus state onto each Button.focused flag."""
        for idx, button in enumerate(self.buttons):
            button.focused = self.keyboard_active and idx == self.index

    def _move_direction(self, dx_dir, dy_dir):
        """Move focus to the nearest button lying in direction (dx_dir, dy_dir)."""
        if not self.buttons:
            return
        if not self.keyboard_active or self.index is None:
            self.focus(0)
            return

        cx, cy = self.buttons[self.index].rect.center
        best_idx = None
        best_score = None

        for idx, candidate in enumerate(self.buttons):
            if idx == self.index:
                continue
            bx, by = candidate.rect.center
            vx = bx - cx
            vy = by - cy
            along = vx * dx_dir + vy * dy_dir
            if along <= 0:
                continue
            perp = abs(vx * dy_dir - vy * dx_dir)
            # Prefer buttons aligned with the movement axis over distant diagonals.
            score = (along + perp * 2.5, math.hypot(vx, vy))
            if best_score is None or score < best_score:
                best_score = score
                best_idx = idx

        if best_idx is not None:
            self.index = best_idx
            self._sync_focus()

    def handle_event(self, event):
        """Handle keyboard/mouse events; return the activated Button or None."""
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.clear()
            return None

        if event.type != pygame.KEYDOWN or not self.buttons:
            return None

        key = event.key
        if key == pygame.K_TAB:
            shift = bool(getattr(event, "mod", 0) & pygame.KMOD_SHIFT)
            if not self.keyboard_active or self.index is None:
                self.index = len(self.buttons) - 1 if shift else 0
            else:
                step = -1 if shift else 1
                self.index = (self.index + step) % len(self.buttons)
            self.keyboard_active = True
            self._sync_focus()
            return None

        directions = {
            pygame.K_RIGHT: (1, 0),
            pygame.K_LEFT: (-1, 0),
            pygame.K_DOWN: (0, 1),
            pygame.K_UP: (0, -1),
        }
        if key in directions:
            dx_dir, dy_dir = directions[key]
            self._move_direction(dx_dir, dy_dir)
            return None

        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return self.current

        return None


class Tween:
    """Smoothly animates a number or an (x, y) point from start to end."""

    def __init__(self, start, end, duration):
        self.start = start
        self.end = end
        self.duration = float(duration)
        self.elapsed = 0.0

    def update(self, dt):
        """Advance the animation by dt seconds."""
        if self.duration <= 0:
            self.elapsed = 0.0
            return
        self.elapsed = min(self.duration, self.elapsed + max(0.0, dt))

    @property
    def done(self):
        """Return True once the animation has reached end."""
        return self.duration <= 0 or self.elapsed >= self.duration

    @property
    def value(self):
        """Return the current eased value (number or (x, y) tuple)."""
        if self.duration <= 0:
            return self.end
        raw_t = min(1.0, self.elapsed / self.duration)
        # Cubic ease-out: starts brisk and settles smoothly at the target.
        t = 1.0 - (1.0 - raw_t) ** 3
        if isinstance(self.start, (tuple, list)):
            x = self.start[0] + (self.end[0] - self.start[0]) * t
            y = self.start[1] + (self.end[1] - self.start[1]) * t
            return (x, y)
        return self.start + (self.end - self.start) * t


class SearchStopped(Exception):
    """Raised inside an AI search when it is cancelled or out of time."""


class _AIJob:
    """State for one background AI search so cancelled jobs stay isolated."""

    def __init__(self, deadline):
        self.deadline = deadline
        self.cancelled = False
        self.done = False
        self.result = None
        self.error = None


class AIWorker:
    """Runs one AI search in a background daemon thread."""

    def __init__(self):
        self._lock = threading.Lock()
        self._job = None

    @property
    def busy(self):
        """True from start() until poll() delivers the result or cancel() is called."""
        with self._lock:
            return self._job is not None

    def start(self, search, *args, time_limit=1.0):
        """Start search(*args, stop) in a background thread."""
        deadline = time.monotonic() + time_limit
        job = _AIJob(deadline)

        with self._lock:
            if self._job is not None:
                self._job.cancelled = True
            self._job = job

        def stop():
            return job.cancelled or time.monotonic() >= job.deadline

        def worker():
            try:
                move = search(*args, stop)
            except Exception as exc:
                with self._lock:
                    if not job.cancelled:
                        job.error = exc
                        job.done = True
                return
            with self._lock:
                if not job.cancelled:
                    job.result = move
                    job.done = True

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

    def poll(self):
        """Return the finished move once, None if still working, or re-raise any error."""
        with self._lock:
            job = self._job
            if job is None or not job.done:
                return None
            # Clear the active job before returning so busy becomes False.
            self._job = None
            error = job.error
            result = job.result

        if error is not None:
            raise error
        return result

    def cancel(self):
        """Cancel the current search immediately without waiting for its thread."""
        with self._lock:
            if self._job is not None:
                self._job.cancelled = True
                self._job = None


class BaseGame:
    """Parent class shared by all six games in the Game Hub."""

    TITLE = "Game"
    HAS_DIFFICULTY = True
    WINNER_DELAY = 0.8  # Seconds to pause before showing the winner overlay

    def __init__(self, mode, difficulty=EASY):
        self.mode = mode
        self.difficulty = difficulty
        self.current = 0
        if mode == MODE_AI:
            self.names = ["Player 1", "Computer"]
        else:
            self.names = ["Player 1", "Player 2"]
        self.scores = [0, 0, 0]  # [Player 1 wins, Player 2 / Computer wins, Draws]
        self.message = ""
        self.ai = AIWorker()
        self.want_menu = False
        self.over = False
        self.winner = None
        self._over_timer = 0.0
        self._anim_time = 0.0

        # Game accent and How-to-play metadata from theme.py.
        self.info = theme.game_info(self.__class__.__module__)
        self.accent = self.info["accent"]

        # Celebration / loss dim state and reusable cached surfaces.
        self._celebration = None
        self._loss_dim = 0.0
        self._veil_surface = None
        self._veil_colour = None
        self._static_backdrop = None
        self._backdrop_key = None
        self._winner_card_cache = None
        self._winner_card_key = None

        # Side panel buttons (always active).
        btn_x = PANEL.left + 24
        btn_w = PANEL.width - 48
        self.restart_button = Button(
            (btn_x, PANEL.top + 412, btn_w, 46),
            "Restart",
            accent=self.accent,
            kind="primary",
            font_size=17,
        )
        self.mute_button = Button(
            (btn_x, PANEL.top + 472, btn_w, 46),
            "Sound: ON",
            accent=self.accent,
            kind="secondary",
            font_size=17,
        )
        self.menu_button = Button(
            (btn_x, PANEL.top + 532, btn_w, 46),
            "Back to Menu",
            accent=self.accent,
            kind="ghost",
            font_size=17,
        )

        # Winner overlay buttons (positioned over BOARD_AREA).
        card = self._winner_card_rect()
        self.overlay_restart_button = Button(
            (card.left + 24, card.bottom - 68, 174, 44),
            "Restart",
            accent=self.accent,
            kind="primary",
            font_size=17,
        )
        self.overlay_menu_button = Button(
            (card.right - 198, card.bottom - 68, 174, 44),
            "Back to Menu",
            accent=self.accent,
            kind="secondary",
            font_size=17,
        )

        # Keyboard focus groups and board cursor state.
        self._panel_focus = FocusGroup([self.restart_button, self.mute_button, self.menu_button])
        self._overlay_focus = FocusGroup([self.overlay_restart_button, self.overlay_menu_button])
        self._focus_zone = None
        self._cursor_active = False
        self._cursor_row = 0
        self._cursor_col = 0

        self.new_round()
        self._prepare_end_screen()

    def _winner_card_rect(self):
        """Return the rectangle of the centered winner popup card."""
        card = pygame.Rect(0, 0, 420, 224)
        card.center = BOARD_AREA.center
        return card

    # --- Methods each game subclass implements ---

    def new_round(self):
        """Reset board state for a fresh round."""
        raise NotImplementedError

    def handle_board_event(self, event):
        """Handle mouse or keyboard input for the board area."""
        raise NotImplementedError

    def update_game(self, dt):
        """Advance animations and AI logic by dt seconds."""
        raise NotImplementedError

    def draw_board(self, surface):
        """Draw the game board inside BOARD_AREA."""
        raise NotImplementedError

    def keyboard_targets(self):
        """Return rows of clickable (x, y) board points for keyboard cursor play."""
        return []

    # --- Shared game lifecycle methods ---

    def is_ai_turn(self):
        """Return True when it is the Computer's turn in vs AI mode."""
        return self.mode == MODE_AI and self.current == 1 and not self.over

    def _is_ai_win(self):
        """Return True when the round ended in a Computer victory."""
        return self.over and self.mode == MODE_AI and self.winner == 1

    def celebrate(self):
        """Trigger the end-of-round visual effect (confetti, pulse, or gentle dim)."""
        if self.winner is None:
            self._celebration = motion.Pulse(BOARD_AREA.center, self.accent)
            self._loss_dim = 0.0
        elif self._is_ai_win():
            # Computer wins must stay calm and subdued, never celebratory.
            self._celebration = None
            self._loss_dim = 1.0 if motion.is_reduced() else 0.0
        else:
            colours = [self.accent, PLAYER_COLOURS[self.winner], HIGHLIGHT, WHITE]
            self._celebration = motion.Confetti(BOARD_AREA, colours)
            self._loss_dim = 0.0

    def finish(self, winner):
        """End the round once: winner is 0, 1, or None for a draw."""
        if self.over:
            return
        self.over = True
        self.winner = winner
        self._over_timer = 0.0
        self._cursor_active = False
        self.ai.cancel()

        # Clear leftover play instructions (keep real round-end outcome messages).
        if _is_instruction_message(self.message):
            self.message = ""

        if winner == 0:
            self.scores[0] += 1
        elif winner == 1:
            self.scores[1] += 1
        else:
            self.scores[2] += 1

        if winner is None:
            sounds.play("draw")
        elif self.mode == MODE_AI and winner == 1:
            sounds.play("lose")
        else:
            sounds.play("win")

        self.celebrate()

    def restart(self):
        """Cancel any AI search, keep scores, reset to Player 1, and start a new round."""
        self.ai.cancel()
        self.current = 0
        self.over = False
        self.winner = None
        self._over_timer = 0.0
        self._celebration = None
        self._loss_dim = 0.0
        self.message = ""
        self._panel_focus.clear()
        self._overlay_focus.clear()
        self._focus_zone = None
        self._cursor_active = False
        self.new_round()

    def close(self):
        """Clean up background resources when leaving the game."""
        self.ai.cancel()

    def winner_screen_visible(self):
        """Return True once the post-move pause has passed and the winner panel is shown."""
        return self.over and self._over_timer >= self.WINNER_DELAY

    def result_text(self):
        """Return the headline text shown on the winner screen."""
        if self.winner is None:
            return "Draw!"
        return f"{self.names[self.winner]} wins!"

    # --- Keyboard cursor helpers ---

    def _valid_targets(self):
        """Return non-empty rows of (x, y) points from keyboard_targets()."""
        raw = self.keyboard_targets()
        if not raw:
            return []
        return [list(row) for row in raw if row]

    def _current_cursor_point(self, rows):
        """Clamp cursor indices into rows and return the active (x, y) point."""
        if not rows:
            return None
        self._cursor_row = max(0, min(self._cursor_row, len(rows) - 1))
        row = rows[self._cursor_row]
        self._cursor_col = max(0, min(self._cursor_col, len(row) - 1))
        return row[self._cursor_col]

    def _move_board_cursor(self, key, rows):
        """Move the board cursor according to an arrow key."""
        if not self._cursor_active:
            self._cursor_active = True
            self._current_cursor_point(rows)
            return

        point = self._current_cursor_point(rows)
        if point is None:
            return
        cur_x = point[0]

        if key == pygame.K_LEFT:
            self._cursor_col = max(0, self._cursor_col - 1)
        elif key == pygame.K_RIGHT:
            self._cursor_col = min(len(rows[self._cursor_row]) - 1, self._cursor_col + 1)
        elif key == pygame.K_UP and self._cursor_row > 0:
            self._cursor_row -= 1
            new_row = rows[self._cursor_row]
            self._cursor_col = min(range(len(new_row)), key=lambda i: abs(new_row[i][0] - cur_x))
        elif key == pygame.K_DOWN and self._cursor_row < len(rows) - 1:
            self._cursor_row += 1
            new_row = rows[self._cursor_row]
            self._cursor_col = min(range(len(new_row)), key=lambda i: abs(new_row[i][0] - cur_x))

    def _activate_button(self, button):
        """Run the action associated with a panel or overlay button."""
        if button is self.restart_button or button is self.overlay_restart_button:
            sounds.play("click")
            self.restart()
            return True
        if button is self.mute_button:
            sounds.toggle_mute()
            sounds.play("click")
            return True
        if button is self.menu_button or button is self.overlay_menu_button:
            sounds.play("click")
            self.want_menu = True
            return True
        return False

    def _handle_key_event(self, event):
        """Handle global shortcuts, panel/overlay focus, and board cursor keys."""
        key = event.key

        # Global in-game shortcuts (A/S/D/J/K/L remain untouched for RPS).
        if key == pygame.K_r:
            sounds.play("click")
            self.restart()
            return
        if key == pygame.K_m:
            sounds.toggle_mute()
            sounds.play("click")
            return
        if key == pygame.K_ESCAPE:
            sounds.play("click")
            self.want_menu = True
            return

        # When the winner card is visible, navigate its two buttons.
        if self.winner_screen_visible():
            self._panel_focus.clear()
            self._cursor_active = False
            activated = self._overlay_focus.handle_event(event)
            if activated is not None:
                self._activate_button(activated)
            return

        # When the round is over (before the card appears), ignore board clicks.
        if self.over:
            activated = self._panel_focus.handle_event(event)
            if activated is not None:
                self._activate_button(activated)
            return

        rows = self._valid_targets()

        # Tab switches between the board cursor and the side panel buttons.
        if key == pygame.K_TAB:
            if rows:
                if self._focus_zone == "panel":
                    self._focus_zone = "board"
                    self._panel_focus.clear()
                    self._cursor_active = True
                    self._current_cursor_point(rows)
                else:
                    self._focus_zone = "panel"
                    self._cursor_active = False
                    self._panel_focus.focus(0)
            else:
                self._focus_zone = "panel"
                self._panel_focus.handle_event(event)
            return

        # Arrow keys move either the panel focus or the board cursor.
        if key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
            if self._focus_zone == "panel":
                self._panel_focus.handle_event(event)
                return
            if rows:
                self._focus_zone = "board"
                self._panel_focus.clear()
                self._move_board_cursor(key, rows)
                return

        # Enter / Space activates the focused button or clicks the board target.
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if self._focus_zone == "panel":
                activated = self._panel_focus.handle_event(event)
                if activated is not None:
                    self._activate_button(activated)
                return
            if self._cursor_active and rows:
                point = self._current_cursor_point(rows)
                if point is not None:
                    click = pygame.event.Event(
                        pygame.MOUSEBUTTONDOWN,
                        {"pos": (int(point[0]), int(point[1])), "button": 1},
                    )
                    self.handle_board_event(click)
                return

        # Pass remaining keys (such as A/S/D/J/K/L in RPS) to the game board.
        self.handle_board_event(event)

    def handle_event(self, event):
        """Handle panel buttons, winner buttons, keyboard controls, and board input."""
        if event.type == pygame.KEYDOWN:
            self._handle_key_event(event)
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            # Mouse input hides keyboard focus rings and the board cursor.
            self._panel_focus.clear()
            self._overlay_focus.clear()
            self._cursor_active = False
            self._focus_zone = None

            # Side panel buttons stay responsive at all times.
            for button in (self.restart_button, self.mute_button, self.menu_button):
                if button.clicked(event):
                    self._activate_button(button)
                    return

            # Winner overlay buttons appear after the short pause.
            if self.winner_screen_visible():
                for button in (self.overlay_restart_button, self.overlay_menu_button):
                    if button.clicked(event):
                        self._activate_button(button)
                        return

        if not self.over:
            self.handle_board_event(event)

    def update(self, dt):
        """Advance timers, celebration effects, button hover states, and game logic."""
        dt = max(0.0, dt)
        self._anim_time += dt

        if self.over:
            self._over_timer += dt
            if self._is_ai_win():
                if motion.is_reduced():
                    self._loss_dim = 1.0
                else:
                    self._loss_dim = min(1.0, self._loss_dim + dt / 0.65)

        if self._celebration is not None and not self._celebration.done:
            self._celebration.update(dt)

        mouse_pos = view.mouse()
        for button in (self.restart_button, self.mute_button, self.menu_button):
            button.update(dt, mouse_pos)
        if self.winner_screen_visible():
            self.overlay_restart_button.update(dt, mouse_pos)
            self.overlay_menu_button.update(dt, mouse_pos)

        self.update_game(dt)

    # --- Drawing ---

    def _ensure_backdrop(self):
        """Build or refresh the cached static backdrop when the theme or window size changes."""
        key = (look_key(), self.TITLE, self.mode, self.difficulty, self.HAS_DIFFICULTY, self.accent)
        if self._static_backdrop is not None and self._backdrop_key == key:
            return

        backdrop = pygame.Surface(view.frame.size)
        backdrop.fill(BG)
        self._draw_header(backdrop)
        self._draw_board_frame(backdrop)
        self._draw_panel_chrome(backdrop)
        self._draw_info_column(backdrop)

        self._static_backdrop = backdrop
        self._backdrop_key = key

    def draw(self, surface):
        """Draw background, header, board, cursor, status panel, info column, and overlay."""
        self._ensure_backdrop()
        surface.blit(self._static_backdrop, (0, 0))
        self.draw_board(surface)
        self._draw_board_cursor(surface)
        self._draw_panel_content(surface)

        if self.winner_screen_visible():
            self._draw_winner_overlay(surface)
        elif self.over:
            self._draw_end_effects(surface)

    def _draw_card_outline_if_contrast(self, surface, rect, radius=theme.RADIUS_CARD):
        """Add a crisp high-visibility border around cards in High Contrast mode."""
        if CURRENT_THEME == "contrast":
            pygame.draw.rect(surface, BORDER, view.rect(rect), width=view.u(2), border_radius=view.u(radius))

    def _draw_header(self, surface):
        """Draw the game title in the display font and the mode badge across the top."""
        draw_text(
            surface,
            self.TITLE,
            34,
            self.accent,
            topleft=(BOARD_AREA.left, 22),
            bold=True,
            display=True,
        )

        if self.mode == MODE_2P:
            badge_text = "2 Players"
        elif self.HAS_DIFFICULTY:
            diff_label = "Hard" if self.difficulty == HARD else "Easy"
            badge_text = f"vs AI  ·  {diff_label}"
        else:
            badge_text = "vs AI"

        badge_w = max(128, text_width(badge_text, 15, bold=True) + 44)
        badge_rect = pygame.Rect(INFO.right - badge_w, 27, badge_w, 36)
        badge_px = view.rect(badge_rect)
        pygame.draw.rect(surface, SURFACE, badge_px, border_radius=view.u(18))
        border_w = view.u(2 if CURRENT_THEME == "contrast" else 1)
        pygame.draw.rect(surface, BORDER, badge_px, width=border_w, border_radius=view.u(18))

        # Shaded accent dot inside the mode badge.
        dot_surf = effects.disc(view.u(5), self.accent, rings=False)
        surface.blit(dot_surf, dot_surf.get_rect(center=view.at((badge_rect.left + 18, badge_rect.centery))))
        draw_text(
            surface,
            badge_text,
            15,
            TEXT,
            center=(badge_rect.centerx + 7, badge_rect.centery),
            bold=True,
        )

    def _draw_board_frame(self, surface):
        """Draw an elevated dark tabletop card behind BOARD_AREA."""
        frame = BOARD_AREA.inflate(12, 12)
        effects.draw_card(surface, frame, SURFACE, radius=theme.RADIUS_CARD, elevation=2)
        self._draw_card_outline_if_contrast(surface, frame)

    def _draw_board_cursor(self, surface):
        """Draw a clear corner-bracket cursor over the active keyboard board target."""
        if not self._cursor_active or self.over:
            return
        rows = self._valid_targets()
        point = self._current_cursor_point(rows)
        if point is None:
            return

        cx, cy = int(point[0]), int(point[1])
        half = 24
        arm = 11
        ring_col = _focus_ring_colour(self.accent)

        # Draw dark backing first so brackets stay readable on both light and dark squares.
        corners = [
            ((cx - half, cy - half + arm), (cx - half, cy - half), (cx - half + arm, cy - half)),
            ((cx + half - arm, cy - half), (cx + half, cy - half), (cx + half, cy - half + arm)),
            ((cx - half, cy + half - arm), (cx - half, cy + half), (cx - half + arm, cy + half)),
            ((cx + half - arm, cy + half), (cx + half, cy + half), (cx + half, cy + half - arm)),
        ]
        for pts in corners:
            pts = [view.at(p) for p in pts]
            pygame.draw.lines(surface, BG, False, pts, view.u(6))
            pygame.draw.lines(surface, ring_col, False, pts, view.u(3))

    def _draw_thinking_dots(self, surface, left_x, center_y):
        """Draw three smooth pulsing indicator dots beside the Thinking label."""
        for idx in range(3):
            if motion.is_reduced():
                pulse = 0.75
            else:
                phase = self._anim_time * 5.0 - idx * 0.85
                pulse = 0.5 + 0.5 * math.sin(phase)
            col = effects.mix(MUTED, WARNING, pulse)
            y_shift = 0 if motion.is_reduced() else int(round(-2.5 * pulse))
            dot_pos = (left_x + idx * 12, center_y + y_shift)
            pygame.draw.aacircle(surface, col, view.at(dot_pos), view.u(4))

    def draw_turn_card(self, surface):
        """Draw the turn indicator section at the top of the status panel.

        Kept as a separate method so games like Rock Paper Scissors can override it.
        """
        left = PANEL.left + 24
        top = PANEL.top + 22

        if self.over:
            token_colour = MUTED if self.winner is None else PLAYER_COLOURS[self.winner]
            header_label = "ROUND OVER"
            main_label = self.result_text()
            title_colour = TEXT if self._is_ai_win() or self.winner is None else PLAYER_COLOURS[self.winner]
        else:
            token_colour = PLAYER_COLOURS[self.current]
            header_label = "CURRENT TURN"
            main_label = self.names[self.current]
            title_colour = TEXT

        # Drawn dimensional player token centered visually beside the two-line heading.
        token_center = (left + 16, top + 27)
        token_surf = effects.disc(view.u(15), token_colour, rings=True)
        surface.blit(token_surf, token_surf.get_rect(center=view.at(token_center)))

        text_x = left + 44
        draw_text(surface, header_label, 14, MUTED, topleft=(text_x, top + 1), bold=True)
        title_size = 20 if len(main_label) > 12 else 22
        draw_text(surface, main_label, title_size, title_colour, topleft=(text_x, top + 20), bold=True, display=True)

        status_y = top + 68
        if self.ai.busy and not self.over:
            label_rect = draw_text(surface, "Thinking...", 15, WARNING, topleft=(left, status_y), bold=True)
            self._draw_thinking_dots(surface, label_rect.right + 14, label_rect.centery + 1)
        elif self.over:
            draw_text(surface, "Press R for a new round", 14, MUTED, topleft=(left, status_y))
        else:
            hint = "Your turn to move" if not self.is_ai_turn() else "Computer is up next"
            draw_text(surface, hint, 14, MUTED, topleft=(left, status_y))

    def _draw_panel_chrome(self, surface):
        """Draw the static card shell and dividers of the status panel."""
        effects.draw_card(surface, PANEL, SURFACE, radius=theme.RADIUS_CARD, elevation=1)
        self._draw_card_outline_if_contrast(surface, PANEL)

        inner_x = PANEL.left + 24
        inner_r = PANEL.right - 24
        for div_offset in (132, 204, 392):
            y = PANEL.top + div_offset
            pygame.draw.line(surface, BORDER, view.at((inner_x, y)), view.at((inner_r, y)), view.u(1))
        draw_text(surface, "SCOREBOARD", 14, MUTED, topleft=(inner_x, PANEL.top + 220), bold=True)

    def active_score_row(self):
        """Return the player marked in the scoreboard, or None if both play at once."""
        return self.current

    def _prepare_end_screen(self):
        """Build the winner card and result discs early so the winning frame does not stutter."""
        self._get_winner_card_surface(self._winner_card_rect().size)
        for colour in (P1_COLOUR, P2_COLOUR, MUTED):
            effects.disc(view.u(15), colour, rings=True)

    def _draw_panel_content(self, surface):
        """Draw dynamic side panel elements: turn indicator, message, scores, and buttons."""
        inner_x = PANEL.left + 24
        inner_w = PANEL.width - 48

        # 1. Turn indicator section.
        self.draw_turn_card(surface)

        # 2. Optional status message, centered vertically between dividers (132..204).
        band_mid_y = PANEL.top + 168
        msg_text = self.message
        if self.over and _is_instruction_message(msg_text):
            msg_text = ""

        if msg_text:
            lines = _wrap_text(msg_text, 15, inner_w)[:2]
            line_step = 22
            block_h = len(lines) * line_step - 2
            start_y = band_mid_y - block_h // 2
            for idx, line in enumerate(lines):
                draw_text(surface, line, 15, TEXT, topleft=(inner_x, start_y + idx * line_step))
        else:
            fallback = "Round complete." if self.over else "Make your move."
            draw_text(surface, fallback, 14, MUTED, topleft=(inner_x, band_mid_y - 10))

        # 3. Scoreboard rows (clean rows without nested boxes).
        score_top = PANEL.top + 220
        rows = [
            (0, self.names[0], self.scores[0], P1_COLOUR),
            (1, self.names[1], self.scores[1], P2_COLOUR),
            (None, "Draws", self.scores[2], MUTED),
        ]
        for idx, (player_idx, label, value, dot_colour) in enumerate(rows):
            row_y = score_top + 34 + idx * 42
            is_active = (not self.over) and player_idx is not None and player_idx == self.active_score_row()

            if is_active:
                pill = pygame.Rect(PANEL.left + 13, row_y + 4, 4, 20)
                pygame.draw.rect(surface, dot_colour, view.rect(pill), border_radius=view.u(2))

            token = effects.disc(view.u(7), dot_colour, rings=False)
            surface.blit(token, token.get_rect(center=view.at((inner_x + 9, row_y + 14))))

            name_col = TEXT if player_idx is not None else MUTED
            draw_text(surface, label, 16, name_col, topleft=(inner_x + 26, row_y + 2), bold=is_active)

            val_str = str(value)
            val_w = text_width(val_str, 20, bold=True, display=True)
            draw_text(
                surface,
                val_str,
                20,
                dot_colour,
                topleft=(PANEL.right - 24 - val_w, row_y),
                bold=True,
                display=True,
            )

        # 4. Side panel buttons.
        self.mute_button.text = "Sound: OFF" if sounds.is_muted() else "Sound: ON"
        self.restart_button.draw(surface)
        self.mute_button.draw(surface)
        self.menu_button.draw(surface)

    def _draw_info_column(self, surface):
        """Draw the INFO column: numbered How to play steps, then keyboard help."""
        effects.draw_card(surface, INFO, SURFACE, radius=theme.RADIUS_CARD, elevation=1)
        self._draw_card_outline_if_contrast(surface, INFO)

        inner_x = INFO.left + 24
        inner_w = INFO.width - 48
        y = INFO.top + 24

        # Section 1: How to play.
        accent_bar = pygame.Rect(inner_x, y, 28, 3)
        pygame.draw.rect(surface, self.accent, view.rect(accent_bar), border_radius=view.u(2))
        y += 12
        draw_text(surface, "HOW TO PLAY", 14, MUTED, topleft=(inner_x, y), bold=True)
        y += 28

        # Divider between rules and keyboard guide.
        div_y = INFO.top + 348
        step_text_w = inner_w - 24
        max_steps_y = div_y - 10
        for step_num, instruction in enumerate(self.info["how_to"], start=1):
            lines = _wrap_text(instruction, 14, step_text_w)
            text_h = len(lines) * 19
            if y + text_h > max_steps_y:
                break
            draw_text(surface, f"{step_num}.", 14, self.accent, topleft=(inner_x, y), bold=True)
            for line_idx, line in enumerate(lines):
                draw_text(surface, line, 14, TEXT, topleft=(inner_x + 24, y + line_idx * 19))
            y += text_h + 11

        pygame.draw.line(surface, BORDER, view.at((inner_x, div_y)), view.at((INFO.right - 24, div_y)), view.u(1))

        # Section 2: Keyboard help.
        key_y = div_y + 18
        draw_text(surface, "KEYBOARD", 14, MUTED, topleft=(inner_x, key_y), bold=True)
        key_y += 28

        shortcuts = [
            ("Arrows", "Move cursor"),
            ("Enter", "Select / click"),
            ("Tab", "Switch panel"),
            ("R", "Restart round"),
            ("M", "Toggle sound"),
            ("Esc", "Back to menu"),
        ]
        for key_label, action_label in shortcuts:
            pill_w = max(34, text_width(key_label, 14, bold=True) + 18)
            pill = pygame.Rect(inner_x, key_y, pill_w, 26)
            pygame.draw.rect(surface, SURFACE_LIGHT, view.rect(pill), border_radius=view.u(6))
            pygame.draw.rect(surface, BORDER, view.rect(pill), width=view.u(1), border_radius=view.u(6))
            draw_text(surface, key_label, 14, TEXT, center=pill.center, bold=True)

            desc_w = text_width(action_label, 14)
            draw_text(
                surface,
                action_label,
                14,
                MUTED,
                topleft=(INFO.right - 24 - desc_w, key_y + 3),
            )
            key_y += 32

    def _blit_veil(self, surface, rgba):
        """Fill and blit the reusable BOARD_AREA veil only refilling when colour or size changes."""
        area = view.rect(BOARD_AREA)
        if self._veil_surface is None or self._veil_surface.get_size() != area.size:
            self._veil_surface = pygame.Surface(area.size, pygame.SRCALPHA)
            self._veil_colour = None
        if self._veil_colour != rgba:
            self._veil_surface.fill(rgba)
            self._veil_colour = rgba
        surface.blit(self._veil_surface, area)

    def _get_winner_card_surface(self, card_size):
        """Return a cached Surface containing the shaded winner card and its drop shadow."""
        if self._winner_card_cache is not None and self._winner_card_key == look_key():
            return self._winner_card_cache

        pad = 36
        canvas = pygame.Surface(view.rect((0, 0, card_size[0] + pad * 2, card_size[1] + pad * 2)).size, pygame.SRCALPHA)
        local_rect = pygame.Rect(pad, pad, card_size[0], card_size[1])
        effects.draw_card(canvas, local_rect, SURFACE, radius=theme.RADIUS_CARD, elevation=2)
        self._draw_card_outline_if_contrast(canvas, local_rect)
        self._winner_card_cache = canvas
        self._winner_card_key = look_key()
        return canvas

    def _draw_end_effects(self, surface):
        """Draw progressive loss dim or active celebration inside BOARD_AREA."""
        if self._is_ai_win():
            alpha = int(130 * self._loss_dim)
            if alpha > 0:
                self._blit_veil(surface, (BG[0], BG[1], BG[2], alpha))

        if self._celebration is not None and not self._celebration.done:
            prev_clip = surface.get_clip()
            surface.set_clip(view.rect(BOARD_AREA))
            self._celebration.draw(surface)
            surface.set_clip(prev_clip)

    def _draw_winner_overlay(self, surface):
        """Draw the translucent veil and centered result card on top of BOARD_AREA."""
        is_loss = self._is_ai_win()
        if is_loss:
            # Subdued dark veil for a Computer victory.
            self._blit_veil(surface, (BG[0], BG[1], BG[2], 140))
        else:
            self._blit_veil(surface, OVERLAY)

        # Let confetti or draw pulse stay visible around the result card.
        if self._celebration is not None and not self._celebration.done:
            prev_clip = surface.get_clip()
            surface.set_clip(view.rect(BOARD_AREA))
            self._celebration.draw(surface)
            surface.set_clip(prev_clip)

        card = self._winner_card_rect()
        card_surf = self._get_winner_card_surface(card.size)
        surface.blit(card_surf, card_surf.get_rect(center=view.at(card.center)))

        if self.winner is None:
            top_bar_colour = MUTED
            title_colour = TEXT
            subtitle = "EVEN MATCH"
        elif is_loss:
            # Subdued palette so Computer wins never look like a celebration.
            top_bar_colour = BORDER
            title_colour = TEXT
            subtitle = "ROUND OVER"
        else:
            top_bar_colour = PLAYER_COLOURS[self.winner]
            title_colour = PLAYER_COLOURS[self.winner]
            subtitle = "VICTORY"

        # Thin accent bar along the top edge of the card.
        bar = pygame.Rect(card.left + 24, card.top + 16, card.width - 48, 3 if is_loss else 4)
        pygame.draw.rect(surface, top_bar_colour, view.rect(bar), border_radius=view.u(2))

        draw_text(
            surface,
            subtitle,
            14,
            MUTED,
            center=(card.centerx, card.top + 42),
            bold=True,
        )
        draw_text(
            surface,
            self.result_text(),
            32,
            title_colour,
            center=(card.centerx, card.top + 78),
            bold=True,
            display=True,
        )

        summary = f"{self.names[0]}  {self.scores[0]}  -  {self.scores[1]}  {self.names[1]}"
        draw_text(surface, summary, 16, MUTED, center=(card.centerx, card.top + 122))

        # Keep Computer-win buttons calm (secondary/ghost) instead of festive accent fill.
        self.overlay_restart_button.kind = "secondary" if is_loss else "primary"
        self.overlay_menu_button.kind = "ghost" if is_loss else "secondary"
        self.overlay_restart_button.draw(surface)
        self.overlay_menu_button.draw(surface)
