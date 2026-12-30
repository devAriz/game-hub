"""Unit tests for rps.py (Rock Paper Scissors, Best of 5)."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import inspect
import random
import unittest
import pygame
import common
import rps
import sounds


def _left_click(pos):
    """Build a synthetic left mouse button down event at pos."""
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": pos, "button": 1})


def _key_down(key):
    """Build a synthetic key press event."""
    return pygame.event.Event(pygame.KEYDOWN, {"key": key})


def _advance(game, seconds, step=0.05):
    """Advance game.update(dt) in small steps totaling at least seconds."""
    elapsed = 0.0
    while elapsed < seconds:
        dt = min(step, seconds - elapsed)
        game.update(dt)
        elapsed += dt


class TestRpsRulesAndAI(unittest.TestCase):
    def test_all_nine_outcomes(self):
        expected = {
            (rps.ROCK, rps.ROCK): None,
            (rps.ROCK, rps.PAPER): 1,
            (rps.ROCK, rps.SCISSORS): 0,
            (rps.PAPER, rps.ROCK): 0,
            (rps.PAPER, rps.PAPER): None,
            (rps.PAPER, rps.SCISSORS): 1,
            (rps.SCISSORS, rps.ROCK): 1,
            (rps.SCISSORS, rps.PAPER): 0,
            (rps.SCISSORS, rps.SCISSORS): None,
        }
        for (p1, p2), winner in expected.items():
            self.assertEqual(rps.round_winner(p1, p2), winner, msg=f"{p1} vs {p2}")
            reason = rps.outcome_reason(p1, p2)
            self.assertIsInstance(reason, str)
            self.assertTrue(len(reason) > 0)

    def test_predict_function_takes_only_history(self):
        params = list(inspect.signature(rps.predict_player_move).parameters.values())
        required = [p.name for p in params if p.default is inspect.Parameter.empty]
        self.assertEqual(required, ["history"])

        # Empty history falls back to a valid random choice.
        rng = random.Random(7)
        self.assertIn(rps.predict_player_move([], rng=rng), rps.CHOICES)

        # Fallback to overall most common when last move has no follower yet.
        history = [rps.ROCK, rps.ROCK, rps.PAPER]
        self.assertEqual(rps.predict_player_move(history, rng=rng), rps.ROCK)

        # Transition count after last move beats overall count.
        cycle = [rps.ROCK, rps.PAPER, rps.SCISSORS, rps.ROCK]
        self.assertEqual(rps.predict_player_move(cycle, rng=rng), rps.PAPER)
        cycle.append(rps.PAPER)
        self.assertEqual(rps.predict_player_move(cycle, rng=rng), rps.SCISSORS)
        cycle.append(rps.SCISSORS)
        self.assertEqual(rps.predict_player_move(cycle, rng=rng), rps.ROCK)

    def test_ai_beats_always_rock_player(self):
        rng = random.Random(42)
        history = []
        ai_wins = 0
        player_wins = 0
        ai_choices = set()

        for _ in range(200):
            ai_move = rps.choose_ai_move(history, rng=rng)
            ai_choices.add(ai_move)
            player_move = rps.ROCK
            winner = rps.round_winner(player_move, ai_move)
            if winner == 1:
                ai_wins += 1
            elif winner == 0:
                player_wins += 1
            history.append(player_move)

        # AI should overwhelmingly beat an always-rock player and still vary a little.
        self.assertGreater(ai_wins, 150)
        self.assertGreater(ai_wins, player_wins * 5)
        self.assertGreater(len(ai_choices), 1)

    def test_ai_beats_cycling_player(self):
        rng = random.Random(99)
        cycle = (rps.ROCK, rps.PAPER, rps.SCISSORS)
        history = []
        ai_wins = 0
        player_wins = 0

        for idx in range(200):
            ai_move = rps.choose_ai_move(history, rng=rng)
            player_move = cycle[idx % 3]
            winner = rps.round_winner(player_move, ai_move)
            if winner == 1:
                ai_wins += 1
            elif winner == 0:
                player_wins += 1
            history.append(player_move)

        # After seeing the cycle once, the AI predicts the next move and wins most rounds.
        self.assertGreater(ai_wins, 140)
        self.assertGreater(ai_wins, player_wins * 5)


class TestRpsGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((common.WIDTH, common.HEIGHT))
        sounds.init()

    def setUp(self):
        self.surface = pygame.Surface((common.WIDTH, common.HEIGHT))

    def _play_2p_round(self, game, p1_key, p2_key):
        """Send both keys, animate shake, and advance into reveal."""
        game.handle_event(_key_down(p1_key))
        game.handle_event(_key_down(p2_key))
        self.assertEqual(game.phase, "shaking")
        _advance(game, rps.SHAKE_DURATION + 0.05)
        self.assertEqual(game.phase, "reveal")

    def _finish_reveal(self, game):
        """Advance past the reveal pause into the next round."""
        _advance(game, rps.REVEAL_DURATION + 0.05)

    def test_metadata(self):
        self.assertEqual(rps.Game.TITLE, "Rock Paper Scissors")
        self.assertFalse(rps.Game.HAS_DIFFICULTY)

    def test_ai_commits_before_click_and_is_unchanged_by_click(self):
        game = rps.Game(common.MODE_AI, common.EASY)
        try:
            for choice in rps.CHOICES:
                # AI must already have committed its move before the player clicks.
                self.assertEqual(game.phase, "choosing")
                pre_committed = game.committed_ai_choice
                self.assertIn(pre_committed, rps.CHOICES)

                # Click the chosen card using synthetic event.pos.
                card_center = game.choice_cards[choice].center
                game.handle_event(_left_click(card_center))

                # The stored AI choice must remain unchanged by the player's click.
                self.assertEqual(game.committed_ai_choice, pre_committed)
                self.assertEqual(game.p2_choice, pre_committed)
                self.assertEqual(game.p1_choice, choice)
                self.assertEqual(game.phase, "shaking")

                # Extra card clicks during shaking and reveal must be ignored.
                other_choice = rps.COUNTER_MOVE[choice]
                game.handle_event(_left_click(game.choice_cards[other_choice].center))
                self.assertEqual(game.p1_choice, choice)
                self.assertEqual(game.p2_choice, pre_committed)

                _advance(game, rps.SHAKE_DURATION + 0.05)
                self.assertEqual(game.phase, "reveal")
                game.handle_event(_left_click(game.choice_cards[other_choice].center))
                self.assertEqual(game.p1_choice, choice)

                if game.over:
                    game.restart()
                else:
                    self._finish_reveal(game)
        finally:
            game.close()

    def test_best_of_five_draws_replayed_and_2p_full_lifecycle(self):
        game = rps.Game(common.MODE_2P, common.EASY)
        try:
            # Neutral simultaneous messaging in 2-player mode.
            self.assertNotIn("Player 1's turn", game.message)
            self.assertNotIn("Player 2's turn", game.message)
            game.draw(self.surface)

            # Three consecutive draws must be replayed without ending or scoring.
            for p1_k, p2_k in ((pygame.K_a, pygame.K_j), (pygame.K_s, pygame.K_k), (pygame.K_d, pygame.K_l)):
                self._play_2p_round(game, p1_k, p2_k)
                self.assertEqual(game.round_scores, [0, 0])
                self.assertIsNone(game.last_round_winner)
                self.assertFalse(game.over)
                game.draw(self.surface)
                self._finish_reveal(game)

            self.assertEqual(len(game.round_history), 3)
            self.assertEqual(game.round_number, 4)

            # Reach 2-2: match must still not be over.
            rounds_to_two_two = [
                (pygame.K_a, pygame.K_l, [1, 0]),  # Rock beats Scissors (P1)
                (pygame.K_a, pygame.K_k, [1, 1]),  # Paper beats Rock (P2)
                (pygame.K_s, pygame.K_j, [2, 1]),  # Paper beats Rock (P1)
                (pygame.K_s, pygame.K_l, [2, 2]),  # Scissors beats Paper (P2)
            ]
            for p1_k, p2_k, expected_score in rounds_to_two_two:
                self._play_2p_round(game, p1_k, p2_k)
                self.assertEqual(game.round_scores, expected_score)
                self.assertFalse(game.over)
                game.draw(self.surface)
                self._finish_reveal(game)

            # Deciding 3rd win for Player 1 ends the match.
            self._play_2p_round(game, pygame.K_d, pygame.K_k)  # Scissors beats Paper (P1)
            self.assertEqual(game.round_scores, [3, 2])
            self.assertTrue(game.over)
            self.assertEqual(game.winner, 0)
            self.assertEqual(game.scores, [1, 0, 0])
            self.assertEqual(len(game.round_history), 8)

            # Advance past winner overlay delay and draw the winner screen.
            _advance(game, common.BaseGame.WINNER_DELAY + 0.1)
            self.assertTrue(game.winner_screen_visible())
            game.draw(self.surface)

            # Restart via clicking the overlay Restart button: scores persist, match resets.
            game.handle_event(_left_click(game.overlay_restart_button.rect.center))
            self.assertFalse(game.over)
            self.assertEqual(game.scores, [1, 0, 0])
            self.assertEqual(game.round_scores, [0, 0])
            self.assertEqual(game.round_history, [])
            self.assertEqual(game.phase, "choosing")

            # Also verify Player 2 can win 3-0.
            for _ in range(3):
                self._play_2p_round(game, pygame.K_a, pygame.K_k)  # Paper beats Rock (P2)
                if not game.over:
                    self._finish_reveal(game)
            self.assertTrue(game.over)
            self.assertEqual(game.winner, 1)
            self.assertEqual(game.scores, [1, 1, 0])
        finally:
            game.close()

    def test_hidden_choices_identical_images_in_2p_mode(self):
        # Player 1 picking A, S, or D first must produce pixel-identical screens.
        p1_images = []
        for key in (pygame.K_a, pygame.K_s, pygame.K_d):
            game = rps.Game(common.MODE_2P, common.EASY)
            try:
                game.handle_event(_key_down(key))
                self.assertEqual(game.phase, "choosing")
                surf = pygame.Surface((common.WIDTH, common.HEIGHT))
                game.draw(surf)
                p1_images.append(pygame.image.tobytes(surf, "RGB"))
            finally:
                game.close()

        self.assertEqual(p1_images[0], p1_images[1])
        self.assertEqual(p1_images[1], p1_images[2])

        # Player 2 picking J, K, or L first must also produce pixel-identical screens.
        p2_images = []
        for key in (pygame.K_j, pygame.K_k, pygame.K_l):
            game = rps.Game(common.MODE_2P, common.EASY)
            try:
                game.handle_event(_key_down(key))
                self.assertEqual(game.phase, "choosing")
                surf = pygame.Surface((common.WIDTH, common.HEIGHT))
                game.draw(surf)
                p2_images.append(pygame.image.tobytes(surf, "RGB"))
            finally:
                game.close()

        self.assertEqual(p2_images[0], p2_images[1])
        self.assertEqual(p2_images[1], p2_images[2])

    def test_2p_choice_cannot_change_and_extra_keys_ignored(self):
        game = rps.Game(common.MODE_2P, common.EASY)
        try:
            # Unrelated keys do nothing.
            game.handle_event(_key_down(pygame.K_SPACE))
            game.handle_event(_key_down(pygame.K_x))
            self.assertIsNone(game.p1_choice)
            self.assertIsNone(game.p2_choice)

            # Player 1 locks Rock; later S and D presses must be ignored.
            game.handle_event(_key_down(pygame.K_a))
            game.handle_event(_key_down(pygame.K_s))
            game.handle_event(_key_down(pygame.K_d))
            self.assertEqual(game.p1_choice, rps.ROCK)
            self.assertEqual(game.phase, "choosing")

            # Player 2 locks Scissors -> starts shaking; extra keys during shake ignored.
            game.handle_event(_key_down(pygame.K_l))
            self.assertEqual(game.p2_choice, rps.SCISSORS)
            self.assertEqual(game.phase, "shaking")

            game.handle_event(_key_down(pygame.K_j))
            game.handle_event(_key_down(pygame.K_k))
            game.handle_event(_key_down(pygame.K_s))
            self.assertEqual(game.p1_choice, rps.ROCK)
            self.assertEqual(game.p2_choice, rps.SCISSORS)

            # Extra keys during reveal must also be ignored and not pre-lock next round.
            _advance(game, rps.SHAKE_DURATION + 0.05)
            self.assertEqual(game.phase, "reveal")
            game.handle_event(_key_down(pygame.K_s))
            game.handle_event(_key_down(pygame.K_j))
            self.assertEqual(game.p1_choice, rps.ROCK)
            self.assertEqual(game.p2_choice, rps.SCISSORS)

            self._finish_reveal(game)
            self.assertEqual(game.phase, "choosing")
            self.assertIsNone(game.p1_choice)
            self.assertIsNone(game.p2_choice)
        finally:
            game.close()

    def test_vs_ai_full_match_to_winner_screen_restart_and_close(self):
        game = rps.Game(common.MODE_AI, common.EASY)
        try:
            game.draw(self.surface)
            rounds_played = 0
            # Play rounds via real card clicks until someone reaches 3 wins.
            while not game.over and rounds_played < 50:
                choice = rps.CHOICES[rounds_played % 3]
                card_pos = game.choice_cards[choice].center
                game.handle_event(_left_click(card_pos))
                self.assertEqual(game.phase, "shaking")
                game.update(0.25)
                game.draw(self.surface)
                _advance(game, rps.SHAKE_DURATION)
                self.assertEqual(game.phase, "reveal")
                game.draw(self.surface)
                if not game.over:
                    self._finish_reveal(game)
                rounds_played += 1

            self.assertTrue(game.over)
            self.assertIn(game.winner, (0, 1))
            self.assertEqual(game.round_scores[game.winner], rps.WINS_NEEDED)
            self.assertEqual(sum(game.scores), 1)

            # Wait for winner screen, draw it, then restart via side panel button.
            _advance(game, common.BaseGame.WINNER_DELAY + 0.1)
            self.assertTrue(game.winner_screen_visible())
            game.draw(self.surface)

            prev_scores = list(game.scores)
            game.handle_event(_left_click(game.restart_button.rect.center))
            self.assertFalse(game.over)
            self.assertEqual(game.scores, prev_scores)
            self.assertEqual(game.round_scores, [0, 0])
            self.assertEqual(game.round_history, [])
            self.assertIn(game.committed_ai_choice, rps.CHOICES)
            game.draw(self.surface)
        finally:
            game.close()

    def test_full_keyboard_move_themes_and_reduced_motion(self):
        import tempfile
        import motion
        import settings

        prev_path = settings.PATH
        prev_theme = common.CURRENT_THEME
        prev_reduced = motion.is_reduced()
        with tempfile.TemporaryDirectory() as tmp:
            settings.PATH = os.path.join(tmp, "settings.json")
            game = rps.Game(common.MODE_AI, common.EASY)
            try:
                targets = game.keyboard_targets()
                self.assertEqual(len(targets), 1)
                self.assertEqual(len(targets[0]), 3)

                # First arrow activates cursor on Rock (col 0); Right moves to Paper (col 1); Enter selects.
                game.handle_event(_key_down(pygame.K_RIGHT))
                game.handle_event(_key_down(pygame.K_RIGHT))
                game.handle_event(_key_down(pygame.K_RETURN))
                self.assertEqual(game.p1_choice, rps.PAPER)
                self.assertEqual(game.phase, "shaking")

                # Draw shaking and reveal in both themes and under reduced motion.
                for theme_name in ("midnight", "contrast"):
                    common.set_theme(theme_name)
                    game.draw(self.surface)
                _advance(game, rps.SHAKE_DURATION + 0.05)
                self.assertEqual(game.phase, "reveal")
                for theme_name in ("midnight", "contrast"):
                    common.set_theme(theme_name)
                    game.draw(self.surface)

                motion.set_reduced(True)
                game.update(0.016)
                game.draw(self.surface)

                # Verify 2P hidden-choice pixel identity holds in High Contrast theme too.
                common.set_theme("contrast")
                motion.set_reduced(False)
                images = []
                for key in (pygame.K_a, pygame.K_s, pygame.K_d):
                    g2 = rps.Game(common.MODE_2P, common.EASY)
                    try:
                        g2.handle_event(_key_down(key))
                        s2 = pygame.Surface((common.WIDTH, common.HEIGHT))
                        g2.draw(s2)
                        images.append(pygame.image.tobytes(s2, "RGB"))
                    finally:
                        g2.close()
                self.assertEqual(images[0], images[1])
                self.assertEqual(images[1], images[2])
            finally:
                game.close()
                common.set_theme(prev_theme)
                motion.set_reduced(prev_reduced)
                settings.PATH = prev_path


if __name__ == "__main__":
    unittest.main()
