"""Unit tests for effects.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import ast
import pathlib
import subprocess
import sys
import unittest
import pygame
import effects


def _luminance(colour):
    """Return perceived brightness of an RGB/RGBA colour."""
    return 0.299 * colour[0] + 0.587 * colour[1] + 0.114 * colour[2]


def _quadrant_brightness(surface, radius):
    """Return (top_left_mean, bottom_right_mean) brightness inside a circular piece."""
    cx = surface.get_width() // 2
    cy = surface.get_height() // 2
    inner_r = radius * 0.85

    tl_sum = 0.0
    tl_count = 0
    br_sum = 0.0
    br_count = 0

    for dy in range(-int(inner_r), int(inner_r) + 1):
        for dx in range(-int(inner_r), int(inner_r) + 1):
            if dx * dx + dy * dy > inner_r * inner_r:
                continue
            px = surface.get_at((cx + dx, cy + dy))
            if px.a < 200:
                continue
            lum = _luminance(px)
            if dx < 0 and dy < 0:
                tl_sum += lum
                tl_count += 1
            elif dx > 0 and dy > 0:
                br_sum += lum
                br_count += 1

    return tl_sum / max(1, tl_count), br_sum / max(1, br_count)


class TestEffects(unittest.TestCase):
    def setUp(self):
        effects.clear_cache()

    def test_no_forbidden_imports(self):
        """effects.py must not import common, theme, or any game module."""
        forbidden = {
            "common",
            "theme",
            "tictactoe",
            "draughts",
            "chess_game",
            "rps",
            "connect_four",
            "snakes_ladders",
            "main",
            "lobby",
            "art",
        }
        source = pathlib.Path(effects.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported.isdisjoint(forbidden), f"Forbidden imports: {imported & forbidden}")

    def test_works_without_display_mode(self):
        """Every helper must work before pygame.display.set_mode() is called.

        Runs in a fresh subprocess so earlier tests that opened a display do
        not interfere with the check.
        """
        project_dir = str(pathlib.Path(effects.__file__).resolve().parent)
        script = (
            "import os\n"
            "os.environ['SDL_VIDEODRIVER'] = 'dummy'\n"
            "os.environ['SDL_AUDIODRIVER'] = 'dummy'\n"
            "import pygame, effects\n"
            "assert pygame.display.get_surface() is None\n"
            "canvas = pygame.Surface((220, 140), pygame.SRCALPHA)\n"
            "assert isinstance(effects.vertical_gradient((80, 40), (10, 20, 30), (40, 50, 60), radius=8), pygame.Surface)\n"
            "assert isinstance(effects.soft_shadow((80, 40), 8, blur=10, alpha=100), pygame.Surface)\n"
            "effects.draw_card(canvas, pygame.Rect(20, 20, 140, 80), (21, 28, 46), radius=16, elevation=1)\n"
            "assert isinstance(effects.disc(28, (0, 217, 255), rings=True), pygame.Surface)\n"
            "assert isinstance(effects.ball(24, (255, 64, 141)), pygame.Surface)\n"
            "assert isinstance(effects.glow(36, (137, 87, 255), alpha=90), pygame.Surface)\n"
            "effects.rounded_line(canvas, (61, 220, 151), (10, 10), (120, 90), 8)\n"
        )
        env = os.environ.copy()
        env["SDL_VIDEODRIVER"] = "dummy"
        env["SDL_AUDIODRIVER"] = "dummy"
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=project_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Subprocess check failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
        )

    def test_colour_helpers(self):
        self.assertEqual(effects.mix((0, 0, 0), (200, 100, 50), 0.0), (0, 0, 0))
        self.assertEqual(effects.mix((0, 0, 0), (200, 100, 50), 1.0), (200, 100, 50))
        self.assertEqual(effects.mix((0, 0, 0), (200, 100, 50), 0.5), (100, 50, 25))
        # Out-of-range factors clamp cleanly.
        self.assertEqual(effects.mix((10, 20, 30), (100, 120, 140), -0.5), (10, 20, 30))
        self.assertEqual(effects.mix((10, 20, 30), (100, 120, 140), 2.5), (100, 120, 140))

        base = (80, 120, 200)
        hi = effects.lighter(base, 0.5)
        lo = effects.darker(base, 0.5)
        self.assertEqual(hi, (168, 188, 228))
        self.assertEqual(lo, (40, 60, 100))
        self.assertEqual(effects.lighter(base, 0.0), base)
        self.assertEqual(effects.lighter(base, 1.0), (255, 255, 255))
        self.assertEqual(effects.darker(base, 0.0), base)
        self.assertEqual(effects.darker(base, 1.0), (0, 0, 0))

    def test_vertical_gradient_size_and_alpha(self):
        rect_grad = effects.vertical_gradient((100, 60), (20, 40, 80), (120, 160, 200), radius=0)
        self.assertEqual(rect_grad.get_size(), (100, 60))
        self.assertEqual(rect_grad.get_at((50, 0)), pygame.Color(20, 40, 80, 255))
        self.assertEqual(rect_grad.get_at((50, 59)), pygame.Color(120, 160, 200, 255))

        round_grad = effects.vertical_gradient((100, 60), (20, 40, 80), (120, 160, 200), radius=16)
        self.assertEqual(round_grad.get_size(), (100, 60))
        self.assertEqual(round_grad.get_at((0, 0)).a, 0)
        self.assertEqual(round_grad.get_at((99, 59)).a, 0)
        self.assertEqual(round_grad.get_at((50, 30)).a, 255)

    def test_soft_shadow_size_and_alpha(self):
        shadow = effects.soft_shadow((100, 50), radius=12, blur=16, alpha=120)
        self.assertEqual(shadow.get_size(), (132, 82))
        # Outer corners must be fully transparent (no clipping), center dark and semi-transparent.
        self.assertEqual(shadow.get_at((0, 0)).a, 0)
        self.assertEqual(shadow.get_at((131, 81)).a, 0)
        center_px = shadow.get_at((66, 41))
        self.assertEqual((center_px.r, center_px.g, center_px.b), (0, 0, 0))
        self.assertGreater(center_px.a, 80)
        self.assertLessEqual(center_px.a, 125)

        crisp = effects.soft_shadow((60, 40), radius=8, blur=0, alpha=100)
        self.assertEqual(crisp.get_size(), (60, 40))
        self.assertEqual(crisp.get_at((30, 20)).a, 100)
        self.assertEqual(crisp.get_at((0, 0)).a, 0)

    def test_disc_ball_glow_sizes_and_alpha(self):
        d = effects.disc(32, (0, 217, 255), rings=True)
        self.assertEqual(d.get_width(), d.get_height())
        self.assertGreaterEqual(d.get_width(), 64)
        self.assertEqual(d.get_at((0, 0)).a, 0)
        self.assertEqual(d.get_at((d.get_width() // 2, d.get_height() // 2)).a, 255)

        b = effects.ball(28, (255, 64, 141))
        self.assertEqual(b.get_width(), b.get_height())
        self.assertGreaterEqual(b.get_width(), 56)
        self.assertEqual(b.get_at((0, 0)).a, 0)
        self.assertEqual(b.get_at((b.get_width() // 2, b.get_height() // 2)).a, 255)

        g = effects.glow(40, (61, 220, 151), alpha=90)
        self.assertEqual(g.get_size(), (80, 80))
        self.assertEqual(g.get_at((0, 0)).a, 0)
        center_a = g.get_at((40, 40)).a
        self.assertGreater(center_a, 70)
        self.assertLessEqual(center_a, 90)
        # Glow fades monotonically from center toward edge.
        mid_a = g.get_at((60, 40)).a
        self.assertLess(mid_a, center_a)
        self.assertGreater(mid_a, 0)

    def test_caching_and_size_limit(self):
        s1 = effects.disc(26, (79, 125, 255), rings=True)
        s2 = effects.disc(26, [79, 125, 255], rings=True)
        s3 = effects.disc(26, (79, 125, 255), rings=False)
        self.assertIs(s1, s2)
        self.assertIsNot(s1, s3)

        b1 = effects.ball(22, (232, 196, 106))
        b2 = effects.ball(22, (232, 196, 106))
        self.assertIs(b1, b2)

        g1 = effects.glow(30, (0, 217, 255), alpha=80)
        g2 = effects.glow(30, (0, 217, 255), alpha=80)
        self.assertIs(g1, g2)

        # Fill beyond MAX_CACHE_SIZE and confirm the cache stays bounded.
        effects.clear_cache()
        total_calls = effects.MAX_CACHE_SIZE + 25
        for i in range(total_calls):
            effects.glow(6, (i % 256, (i * 3) % 256, 120), alpha=60)
        self.assertLessEqual(len(effects._CACHE), effects.MAX_CACHE_SIZE)

    def test_light_comes_from_top_left(self):
        """Top-left interior pixels must be brighter than bottom-right pixels."""
        accents = (
            (0, 217, 255),
            (255, 107, 74),
            (232, 196, 106),
            (255, 64, 141),
            (79, 125, 255),
            (61, 220, 151),
        )
        for colour in accents:
            for rings in (True, False):
                d = effects.disc(34, colour, rings=rings)
                tl, br = _quadrant_brightness(d, 34)
                self.assertGreater(
                    tl,
                    br + 12.0,
                    f"disc rings={rings} colour={colour}: top-left {tl:.1f} not clearly brighter than bottom-right {br:.1f}",
                )

            b = effects.ball(34, colour)
            tl, br = _quadrant_brightness(b, 34)
            self.assertGreater(
                tl,
                br + 20.0,
                f"ball colour={colour}: top-left {tl:.1f} not clearly brighter than bottom-right {br:.1f}",
            )

    def test_draw_card_lighting_and_shadow(self):
        bg = (8, 11, 20)
        canvas = pygame.Surface((260, 180))
        canvas.fill(bg)
        rect = pygame.Rect(40, 30, 180, 110)
        effects.draw_card(canvas, rect, (21, 28, 46), radius=16, elevation=2)

        # Top interior edge is brighter than bottom interior edge (top highlight + gradient).
        top_lum = _luminance(canvas.get_at((rect.centerx, rect.top + 2)))
        bot_lum = _luminance(canvas.get_at((rect.centerx, rect.bottom - 3)))
        self.assertGreater(top_lum, bot_lum)

        # Shadow underneath card is darker than the midnight background.
        below_lum = _luminance(canvas.get_at((rect.centerx, rect.bottom + 4)))
        self.assertLess(below_lum, _luminance(bg))

    def test_rounded_line_draws_cleanly(self):
        canvas = pygame.Surface((160, 160), pygame.SRCALPHA)
        effects.rounded_line(canvas, (0, 217, 255), (20, 20), (140, 100), 12)
        # Midpoint and both endpoints must be solidly filled.
        self.assertGreater(canvas.get_at((80, 60)).a, 240)
        self.assertGreater(canvas.get_at((20, 20)).a, 240)
        self.assertGreater(canvas.get_at((140, 100)).a, 240)
        # Far outside must remain untouched.
        self.assertEqual(canvas.get_at((10, 150)).a, 0)

        # Zero-length segment draws a round dot; zero width is a safe no-op.
        dot_canvas = pygame.Surface((60, 60), pygame.SRCALPHA)
        effects.rounded_line(dot_canvas, (255, 64, 141), (30, 30), (30, 30), 10)
        self.assertGreater(dot_canvas.get_at((30, 30)).a, 240)
        effects.rounded_line(dot_canvas, (255, 64, 141), (10, 10), (50, 50), 0)


if __name__ == "__main__":
    unittest.main()
