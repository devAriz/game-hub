"""Unit tests for motion.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import ast
import pathlib
import time
import unittest
import pygame
import motion


class TestMotion(unittest.TestCase):
    def setUp(self):
        motion.set_reduced(False)

    def tearDown(self):
        motion.set_reduced(False)

    def test_no_forbidden_imports(self):
        """motion.py must not import common, theme, or any game module."""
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
        source = pathlib.Path(motion.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertTrue(imported.isdisjoint(forbidden), f"Forbidden imports: {imported & forbidden}")

    def test_reduced_flag(self):
        self.assertFalse(motion.is_reduced())
        motion.set_reduced(True)
        self.assertTrue(motion.is_reduced())
        motion.set_reduced(0)
        self.assertFalse(motion.is_reduced())

    def test_easing_curves(self):
        self.assertEqual(motion.ease_out(0.0), 0.0)
        self.assertEqual(motion.ease_out(1.0), 1.0)
        self.assertEqual(motion.ease_out(-0.5), 0.0)
        self.assertEqual(motion.ease_out(1.5), 1.0)
        self.assertGreater(motion.ease_out(0.5), 0.5)

        self.assertEqual(motion.ease_in_out(0.0), 0.0)
        self.assertAlmostEqual(motion.ease_in_out(0.5), 0.5, places=6)
        self.assertEqual(motion.ease_in_out(1.0), 1.0)
        self.assertEqual(motion.ease_in_out(-1.0), 0.0)
        self.assertEqual(motion.ease_in_out(2.0), 1.0)

        # Both curves must be monotonically non-decreasing.
        prev_out = 0.0
        prev_io = 0.0
        for step in range(1, 21):
            t = step / 20.0
            cur_out = motion.ease_out(t)
            cur_io = motion.ease_in_out(t)
            self.assertGreaterEqual(cur_out, prev_out)
            self.assertGreaterEqual(cur_io, prev_io)
            prev_out = cur_out
            prev_io = cur_io

    def test_entrance_order_and_completion(self):
        ent = motion.Entrance(count=4, delay=0.05, duration=0.30)
        self.assertFalse(ent.done)
        self.assertEqual(ent.progress(0), 0.0)
        self.assertEqual(ent.progress(3), 0.0)

        # Mid-way through the stagger, earlier items must be strictly ahead of later ones.
        ent.update(0.12)
        p0, p1, p2, p3 = [ent.progress(i) for i in range(4)]
        self.assertGreater(p0, p1)
        self.assertGreater(p1, p2)
        self.assertGreater(p2, p3)
        self.assertEqual(p3, 0.0)
        self.assertFalse(ent.done)

        # Advance past total duration (3 * 0.05 + 0.30 = 0.45s).
        ent.update(0.40)
        self.assertTrue(ent.done)
        for i in range(4):
            self.assertEqual(ent.progress(i), 1.0)

    def test_entrance_reduced_motion(self):
        motion.set_reduced(True)
        ent = motion.Entrance(count=6, delay=0.08, duration=0.40)
        self.assertTrue(ent.done)
        for i in range(6):
            self.assertEqual(ent.progress(i), 1.0)

    def test_hover_normal_and_reduced(self):
        hover = motion.Hover(speed=10)
        self.assertEqual(hover.value, 0.0)

        hover.update(0.05, True)
        self.assertGreater(hover.value, 0.0)
        self.assertLess(hover.value, 1.0)

        for _ in range(60):
            hover.update(1 / 60, True)
        self.assertEqual(hover.value, 1.0)

        hover.update(0.05, False)
        self.assertLess(hover.value, 1.0)

        # With reduced motion, hover jumps straight to 1 or 0.
        motion.set_reduced(True)
        hover.update(0.001, True)
        self.assertEqual(hover.value, 1.0)
        hover.update(0.001, False)
        self.assertEqual(hover.value, 0.0)

    def test_transition_calls_on_middle_exactly_once(self):
        calls = []
        tr = motion.Transition(duration=0.22)
        self.assertFalse(tr.active)

        tr.start(lambda: calls.append("mid"))
        self.assertTrue(tr.active)
        self.assertEqual(calls, [])

        # Before midpoint: callback must not have fired yet.
        tr.update(0.05)
        self.assertEqual(calls, [])
        self.assertTrue(tr.active)

        # Cross midpoint and draw to verify veil paints cleanly.
        screen = pygame.Surface((320, 180))
        screen.fill((200, 200, 200))
        tr.update(0.06)
        self.assertEqual(len(calls), 1)
        tr.draw(screen)
        self.assertLess(screen.get_at((160, 90)).r, 60)

        # Step through the second half and beyond; callback stays at 1.
        for _ in range(20):
            tr.update(0.02)
        self.assertEqual(len(calls), 1)
        self.assertFalse(tr.active)

        # Single large dt step also invokes on_middle exactly once.
        calls.clear()
        tr.start(lambda: calls.append("jump"))
        tr.update(5.0)
        self.assertEqual(len(calls), 1)
        self.assertFalse(tr.active)

    def test_transition_reduced_motion(self):
        motion.set_reduced(True)
        calls = []
        tr = motion.Transition(duration=0.22)
        tr.start(lambda: calls.append("now"))
        self.assertEqual(calls, ["now"])
        self.assertFalse(tr.active)

        # Toggling reduced motion mid-transition fires on_middle once and ends at once.
        motion.set_reduced(False)
        calls.clear()
        tr.start(lambda: calls.append("mid"))
        self.assertTrue(tr.active)
        motion.set_reduced(True)
        tr.update(0.01)
        self.assertEqual(calls, ["mid"])
        self.assertFalse(tr.active)

    def test_confetti_bounds_lifecycle_and_reduced_motion(self):
        rect = pygame.Rect(40, 90, 600, 600)
        colours = [(0, 217, 255), (255, 64, 141), (137, 87, 255)]
        conf = motion.Confetti(rect, colours)

        self.assertFalse(conf.done)
        self.assertLessEqual(len(conf._pieces), 120)
        self.assertGreater(len(conf._pieces), 20)

        # Confetti draws visible pixels while active.
        screen = pygame.Surface((700, 720))
        screen.fill((8, 11, 20))
        conf.update(0.1)
        conf.draw(screen)
        changed = any(
            screen.get_at((x, y))[:3] != (8, 11, 20)
            for y in range(60, 500, 4)
            for x in range(40, 640, 4)
        )
        self.assertTrue(changed, "Confetti should draw visible pieces while active")

        # Confetti finishes cleanly around 2.5 seconds.
        for _ in range(180):
            conf.update(1 / 60)
        self.assertTrue(conf.done)

        # Reduced motion: confetti does not appear at all.
        motion.set_reduced(True)
        reduced_conf = motion.Confetti(rect, colours)
        self.assertTrue(reduced_conf.done)
        clean = pygame.Surface((700, 720))
        clean.fill((8, 11, 20))
        before = pygame.image.tobytes(clean, "RGB")
        reduced_conf.update(0.1)
        reduced_conf.draw(clean)
        self.assertEqual(pygame.image.tobytes(clean, "RGB"), before)

    def test_pulse_lifecycle_and_reduced_motion(self):
        pulse = motion.Pulse((200, 200), (0, 217, 255))
        self.assertFalse(pulse.done)

        screen = pygame.Surface((400, 400))
        screen.fill((8, 11, 20))
        before = pygame.image.tobytes(screen, "RGB")
        pulse.update(0.15)
        pulse.draw(screen)
        self.assertNotEqual(pygame.image.tobytes(screen, "RGB"), before)

        for _ in range(90):
            pulse.update(1 / 60)
        self.assertTrue(pulse.done)

        motion.set_reduced(True)
        reduced_pulse = motion.Pulse((200, 200), (0, 217, 255))
        self.assertTrue(reduced_pulse.done)
        clean = pygame.Surface((400, 400))
        clean.fill((8, 11, 20))
        clean_before = pygame.image.tobytes(clean, "RGB")
        reduced_pulse.update(0.15)
        reduced_pulse.draw(clean)
        self.assertEqual(pygame.image.tobytes(clean, "RGB"), clean_before)

    def test_ambient_drift_and_reduced_motion(self):
        amb = motion.Ambient((640, 360))
        screen1 = pygame.Surface((640, 360))
        screen1.fill((8, 11, 20))
        blank = pygame.image.tobytes(screen1, "RGB")

        amb.draw(screen1)
        frame1 = pygame.image.tobytes(screen1, "RGB")
        self.assertNotEqual(frame1, blank, "Ambient should draw soft lights when motion is enabled")

        # Advance several seconds and verify lights actually drifted.
        amb.update(4.0)
        screen2 = pygame.Surface((640, 360))
        screen2.fill((8, 11, 20))
        amb.draw(screen2)
        frame2 = pygame.image.tobytes(screen2, "RGB")
        self.assertNotEqual(frame1, frame2, "Ambient lights should drift over time")

        # Reduced motion: ambient does not move and does not appear.
        saved_time = amb._time
        motion.set_reduced(True)
        amb.update(5.0)
        self.assertEqual(amb._time, saved_time)
        screen3 = pygame.Surface((640, 360))
        screen3.fill((8, 11, 20))
        amb.draw(screen3)
        self.assertEqual(pygame.image.tobytes(screen3, "RGB"), blank)

    def test_ambient_and_confetti_draw_timing(self):
        """Ambient must stay under 2 ms/frame and Confetti must stay fast too."""
        screen = pygame.Surface((1280, 720))
        screen.fill((8, 11, 20))

        def best_batch_ms(make_step, batches=5, frames_per_batch=20):
            # Measure several short batches and keep the best to ignore brief OS CPU spikes.
            best = float("inf")
            for _ in range(batches):
                step = make_step()
                step()  # Warm up once before timing.
                start = time.perf_counter()
                for _ in range(frames_per_batch):
                    step()
                batch_ms = (time.perf_counter() - start) * 1000.0 / frames_per_batch
                if batch_ms < best:
                    best = batch_ms
            return best

        amb = motion.Ambient((1280, 720))

        def make_ambient_step():
            def step():
                amb.update(1 / 60)
                amb.draw(screen)
            return step

        ambient_best_ms = best_batch_ms(make_ambient_step)
        self.assertLess(
            ambient_best_ms,
            2.0,
            f"Ambient best batch averaged {ambient_best_ms:.3f} ms/frame (budget < 2.0 ms)",
        )

        def make_confetti_step():
            conf = motion.Confetti(pygame.Rect(40, 90, 600, 600), [(0, 217, 255), (255, 64, 141)])
            def step():
                conf.update(1 / 60)
                conf.draw(screen)
            return step

        confetti_best_ms = best_batch_ms(make_confetti_step)
        self.assertLess(
            confetti_best_ms,
            2.5,
            f"Confetti best batch averaged {confetti_best_ms:.3f} ms/frame (expected fast draw)",
        )


if __name__ == "__main__":
    unittest.main()
