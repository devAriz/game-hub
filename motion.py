"""Motion, easing, transitions, and lightweight visual celebrations for Game Hub.

Respects the global reduced-motion setting: when reduced motion is enabled,
progress values jump to 1 at once, transitions call ``on_middle`` immediately,
and confetti, pulses, and ambient lights do not move or appear.
"""

import math
import random
import pygame
import effects
import view

# Global reduced-motion flag shared across all motion helpers.
_reduced = False

# Default fallback colours if a caller passes an empty palette to Confetti.
_DEFAULT_CONFETTI_COLOURS = (
    (0, 217, 255),
    (137, 87, 255),
    (255, 64, 141),
    (232, 196, 106),
    (61, 220, 151),
)

# Subtle dark midnight veil colour for screen transitions.
_TRANSITION_BG = (8, 11, 20)


def set_reduced(value):
    """Enable or disable reduced-motion mode globally."""
    global _reduced
    _reduced = bool(value)


def is_reduced():
    """Return True when reduced-motion mode is active."""
    return _reduced


def _clamp01(t):
    """Clamp ``t`` into the unit interval [0.0, 1.0]."""
    return max(0.0, min(1.0, float(t)))


def ease_out(t):
    """Smooth cubic ease-out curve mapping 0..1 to 0..1."""
    u = _clamp01(t)
    inv = 1.0 - u
    return 1.0 - inv * inv * inv


def ease_in_out(t):
    """Smooth cubic ease-in-out curve mapping 0..1 to 0..1."""
    u = _clamp01(t)
    if u < 0.5:
        return 4.0 * u * u * u
    return 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


class Entrance:
    """Staggered entrance progress tracker for ``count`` UI elements."""

    def __init__(self, count, delay=0.05, duration=0.35):
        self.count = max(0, int(count))
        self.delay = max(0.0, float(delay))
        self.duration = max(0.0, float(duration))
        self.elapsed = 0.0

    def update(self, dt):
        """Advance the entrance clock by ``dt`` seconds."""
        self.elapsed += max(0.0, float(dt))

    def progress(self, index):
        """Return eased 0..1 progress for item ``index``."""
        if _reduced:
            return 1.0
        idx = max(0, int(index))
        start = idx * self.delay
        if self.duration <= 0.0:
            return 1.0 if self.elapsed >= start else 0.0
        return ease_out((self.elapsed - start) / self.duration)

    @property
    def done(self):
        """Return True once every item has reached progress 1.0."""
        if _reduced or self.count == 0:
            return True
        total_time = (self.count - 1) * self.delay + self.duration
        return self.elapsed >= total_time


class Hover:
    """Smoothly interpolated 0..1 hover state for interactive controls."""

    def __init__(self, speed=10):
        self.speed = max(0.0, float(speed))
        self.value = 0.0

    def update(self, dt, active):
        """Move ``value`` toward 1.0 when ``active`` is True, else toward 0.0."""
        target = 1.0 if active else 0.0
        if _reduced:
            self.value = target
            return self.value

        step = 1.0 - math.exp(-self.speed * max(0.0, float(dt)))
        self.value += (target - self.value) * step
        if abs(target - self.value) < 0.001:
            self.value = target
        self.value = _clamp01(self.value)
        return self.value


class Transition:
    """Short fade-out / fade-in screen transition calling ``on_middle`` once."""

    def __init__(self, duration=0.22):
        self.duration = max(0.01, float(duration))
        self.active = False
        self._elapsed = 0.0
        self._on_middle = None
        self._switched = False
        self._veil = None

    def start(self, on_middle):
        """Begin a transition, calling ``on_middle`` at the midpoint (or at once)."""
        if _reduced:
            self.active = False
            self._elapsed = 0.0
            self._switched = True
            self._on_middle = None
            if on_middle is not None:
                on_middle()
            return

        self.active = True
        self._elapsed = 0.0
        self._on_middle = on_middle
        self._switched = False

    def _fire_middle(self):
        """Invoke the stored midpoint callback at most once."""
        if self._switched:
            return
        self._switched = True
        callback = self._on_middle
        self._on_middle = None
        if callback is not None:
            callback()

    def update(self, dt):
        """Advance the fade; trigger ``on_middle`` exactly once at the midpoint."""
        if not self.active:
            return

        if _reduced:
            self._fire_middle()
            self.active = False
            return

        self._elapsed += max(0.0, float(dt))
        if self._elapsed >= self.duration * 0.5:
            self._fire_middle()

        if self._elapsed >= self.duration:
            self.active = False
            self._elapsed = self.duration

    def draw(self, surface):
        """Draw the fade veil over ``surface`` while the transition is active."""
        if not self.active or _reduced:
            return

        half = self.duration * 0.5
        if self._elapsed <= half:
            strength = ease_in_out(self._elapsed / half)
        else:
            strength = 1.0 - ease_in_out((self._elapsed - half) / half)

        alpha = int(round(255 * _clamp01(strength)))
        if alpha <= 0:
            return

        size = surface.get_size()
        if self._veil is None or self._veil.get_size() != size:
            self._veil = pygame.Surface(size)
            self._veil.fill(_TRANSITION_BG)
        self._veil.set_alpha(alpha)
        surface.blit(self._veil, (0, 0))


class _ConfettiPiece:
    """One small rotating paper piece with position, velocity, and tumble state."""

    __slots__ = (
        "x",
        "y",
        "vx",
        "vy",
        "gravity",
        "drag",
        "angle",
        "spin",
        "flip",
        "flip_speed",
        "flutter_phase",
        "flutter_amp",
        "half_w",
        "half_h",
        "colour",
        "back_colour",
        "life",
    )

    def __init__(
        self,
        x,
        y,
        vx,
        vy,
        gravity,
        drag,
        angle,
        spin,
        flip,
        flip_speed,
        flutter_phase,
        flutter_amp,
        half_w,
        half_h,
        colour,
        back_colour,
        life,
    ):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.gravity = gravity
        self.drag = drag
        self.angle = angle
        self.spin = spin
        self.flip = flip
        self.flip_speed = flip_speed
        self.flutter_phase = flutter_phase
        self.flutter_amp = flutter_amp
        self.half_w = half_w
        self.half_h = half_h
        self.colour = colour
        self.back_colour = back_colour
        self.life = life


class Confetti:
    """Tasteful burst of small rotating paper pieces with gravity and drag."""

    MAX_PIECES = 120
    DEFAULT_COUNT = 84
    DURATION = 2.5

    def __init__(self, rect, colours):
        self.rect = pygame.Rect(rect)
        self.elapsed = 0.0
        self._pieces = []

        if _reduced:
            self.done = True
            return

        palette = [tuple(c[:3]) for c in colours] if colours else list(_DEFAULT_CONFETTI_COLOURS)
        # Add slightly lifted tints so pieces glint softly like matte paper and foil.
        expanded = []
        for col in palette:
            expanded.append(col)
            expanded.append(effects.lighter(col, 0.28))

        rng = random.Random()
        count = min(self.DEFAULT_COUNT, self.MAX_PIECES)
        origin_x = self.rect.centerx
        origin_y = self.rect.top + self.rect.height * 0.30
        spread_x = max(24.0, self.rect.width * 0.34)

        for _ in range(count):
            base_col = rng.choice(expanded)
            back_col = effects.darker(base_col, 0.28)
            speed = rng.uniform(130.0, 340.0)
            # Launch mostly upward and outward in a graceful fountain arc.
            angle_launch = rng.uniform(-math.pi * 0.85, -math.pi * 0.15)
            w = rng.uniform(6.0, 11.0)
            h = rng.uniform(3.8, 6.2)
            self._pieces.append(
                _ConfettiPiece(
                    origin_x + rng.uniform(-spread_x, spread_x),
                    origin_y + rng.uniform(-22.0, 26.0),
                    math.cos(angle_launch) * speed + rng.uniform(-45.0, 45.0),
                    math.sin(angle_launch) * speed - rng.uniform(20.0, 80.0),
                    rng.uniform(340.0, 470.0),
                    rng.uniform(1.5, 2.3),
                    rng.uniform(0.0, math.tau),
                    rng.uniform(-6.5, 6.5),
                    rng.uniform(0.0, math.tau),
                    rng.uniform(5.0, 10.5),
                    rng.uniform(0.0, math.tau),
                    rng.uniform(14.0, 34.0),
                    w * 0.5,
                    h * 0.5,
                    base_col,
                    back_col,
                    rng.uniform(1.9, self.DURATION),
                )
            )

        self.done = False

    def update(self, dt):
        """Advance all confetti pieces under gravity, drag, and rotation."""
        if self.done:
            return
        if _reduced:
            self._pieces.clear()
            self.done = True
            return

        step = max(0.0, float(dt))
        self.elapsed += step
        if self.elapsed >= self.DURATION:
            self._pieces.clear()
            self.done = True
            return

        elapsed = self.elapsed
        floor_y = self.rect.bottom + 30
        exp = math.exp
        sin = math.sin
        alive = []

        for p in self._pieces:
            if elapsed >= p.life or p.y > floor_y:
                continue
            damp = exp(-p.drag * step)
            p.vx *= damp
            p.vy = p.vy * damp + p.gravity * step
            flutter = sin(p.flutter_phase + elapsed * 4.5) * p.flutter_amp
            p.x += (p.vx + flutter) * step
            p.y += p.vy * step
            p.angle += p.spin * step
            p.flip += p.flip_speed * step
            alive.append(p)

        self._pieces = alive
        if not self._pieces:
            self.done = True

    def draw(self, surface):
        """Draw active rotating paper pieces onto ``surface``."""
        if self.done or _reduced or not self._pieces:
            return

        elapsed = self.elapsed
        fade_window = 0.45
        cos = math.cos
        sin = math.sin
        draw_polygon = pygame.draw.polygon
        zoom = view.scale

        for p in self._pieces:
            remaining = p.life - elapsed
            if remaining <= 0.0:
                continue

            # Shrink gracefully near the end of life and squash height for 3D tumble.
            scale = zoom * (remaining / fade_window if remaining < fade_window else 1.0)
            flip_cos = cos(p.flip)
            hw = p.half_w * scale
            hh = max(1.0, p.half_h * abs(flip_cos) * scale)
            colour = p.colour if flip_cos >= 0.0 else p.back_colour

            ca = cos(p.angle)
            sa = sin(p.angle)
            dx_w = hw * ca
            dy_w = hw * sa
            dx_h = -hh * sa
            dy_h = hh * ca

            px = p.x * zoom
            py = p.y * zoom
            draw_polygon(
                surface,
                colour,
                (
                    (px - dx_w - dx_h, py - dy_w - dy_h),
                    (px + dx_w - dx_h, py + dy_w - dy_h),
                    (px + dx_w + dx_h, py + dy_w + dy_h),
                    (px - dx_w + dx_h, py - dy_w + dy_h),
                ),
            )


class Pulse:
    """Calm expanding luminous ring used for draws and subtle confirmations."""

    DURATION = 1.05
    MAX_RADIUS = 135

    def __init__(self, center, colour):
        self.center = (int(round(center[0])), int(round(center[1])))
        self.colour = tuple(colour[:3])
        self.elapsed = 0.0
        self.done = bool(_reduced)

        self._canvas = None

    def update(self, dt):
        """Advance the pulse animation by ``dt`` seconds."""
        if self.done:
            return
        if _reduced:
            self.done = True
            return
        self.elapsed += max(0.0, float(dt))
        if self.elapsed >= self.DURATION:
            self.done = True

    def draw(self, surface):
        """Draw the softly fading concentric pulse rings onto ``surface``."""
        if self.done or _reduced:
            return

        t = _clamp01(self.elapsed / self.DURATION)
        eased = ease_out(t)
        fade = (1.0 - t) * (1.0 - t)
        center = view.at(self.center)

        # Soft central glow that settles quickly.
        glow_alpha = int(round(58 * fade))
        if glow_alpha > 1:
            glow_rad = max(12, int(round(36 + 52 * eased)))
            halo = effects.glow(view.u(glow_rad), self.colour, alpha=glow_alpha)
            surface.blit(halo, halo.get_rect(center=center))

        # Primary and trailing echo rings drawn anti-aliased on the reusable canvas.
        mid = view.u(self.MAX_RADIUS + 16)
        if self._canvas is None or self._canvas.get_width() != mid * 2:
            self._canvas = pygame.Surface((mid * 2, mid * 2), pygame.SRCALPHA)
        self._canvas.fill((0, 0, 0, 0))

        primary_r = max(4, int(round(18 + (self.MAX_RADIUS - 18) * eased)))
        primary_alpha = int(round(170 * fade))
        if primary_alpha > 1:
            ring_col = (*effects.lighter(self.colour, 0.25), primary_alpha)
            pygame.draw.aacircle(self._canvas, ring_col, (mid, mid), view.u(primary_r), width=view.u(3))

        if t > 0.14:
            t2 = _clamp01((t - 0.14) / 0.86)
            echo_r = max(4, int(round(14 + (self.MAX_RADIUS * 0.78) * ease_out(t2))))
            echo_alpha = int(round(105 * (1.0 - t2) * (1.0 - t2)))
            if echo_alpha > 1:
                echo_col = (*self.colour, echo_alpha)
                pygame.draw.aacircle(self._canvas, echo_col, (mid, mid), view.u(echo_r), width=view.u(2))

        surface.blit(self._canvas, self._canvas.get_rect(center=center))


class Ambient:
    """Three or four huge, very faint pre-rendered lights drifting slowly over the whole window."""

    def __init__(self, size):
        self._time = 0.0
        self.resize(size)

    def resize(self, size):
        """Draw the lights again for a new window size without restarting their drift."""
        self.width = max(1, int(size[0]))
        self.height = max(1, int(size[1]))
        self._orbs = []

        # Three calm, huge low-alpha midnight lights drifting slowly around the canvas.
        specs = (
            # (radius, colour, alpha, anchor_x, anchor_y, drift_x, drift_y, freq_x, freq_y, phase)
            (270, (137, 87, 255), 24, 0.18, 0.24, 0.07, 0.06, 0.11, 0.08, 0.0),
            (250, (0, 217, 255), 18, 0.84, 0.22, 0.06, 0.07, 0.09, 0.12, 1.8),
            (235, (79, 125, 255), 20, 0.56, 0.84, 0.08, 0.05, 0.07, 0.10, 3.4),
        )

        # Pre-render each light once onto a black RGB surface for fast additive blits.
        for radius, colour, alpha, ax, ay, dx, dy, fx, fy, phase in specs:
            radius = view.u(radius)
            glow_img = effects.glow(radius, colour, alpha=alpha)
            rgb_orb = pygame.Surface(glow_img.get_size())
            rgb_orb.fill((0, 0, 0))
            rgb_orb.blit(glow_img, (0, 0))
            self._orbs.append(
                {
                    "surface": rgb_orb,
                    "half": radius,
                    "ax": ax * self.width,
                    "ay": ay * self.height,
                    "dx": dx * self.width,
                    "dy": dy * self.height,
                    "fx": fx,
                    "fy": fy,
                    "phase": phase,
                }
            )

    def update(self, dt):
        """Advance the slow ambient drift unless reduced motion is active."""
        if _reduced:
            return
        self._time += max(0.0, float(dt))

    def draw(self, surface):
        """Draw the drifting ambient lights using fast additive blending."""
        if _reduced:
            return

        t = self._time
        for orb in self._orbs:
            cx = orb["ax"] + math.sin(t * orb["fx"] + orb["phase"]) * orb["dx"]
            cy = orb["ay"] + math.cos(t * orb["fy"] + orb["phase"] * 0.7) * orb["dy"]
            half = orb["half"]
            surface.blit(
                orb["surface"],
                (int(cx - half), int(cy - half)),
                special_flags=pygame.BLEND_RGB_ADD,
            )
