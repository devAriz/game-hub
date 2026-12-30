"""Unit tests for sounds.py."""

import os

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import array
import unittest
from unittest import mock
import pygame
import sounds


class TestSounds(unittest.TestCase):
    def setUp(self):
        # Reset module state before each test so tests do not interfere.
        sounds._sounds = {}
        sounds._ready = False
        sounds._muted = False

    def tearDown(self):
        sounds._muted = False

    def test_play_before_init_is_safe(self):
        # Calling play() before init() must not raise any error.
        sounds.play("click")
        sounds.play("win")
        sounds.play("unknown_sound")

    def test_init_builds_seven_distinct_sounds_with_dummy_driver(self):
        sounds.init()
        self.assertTrue(sounds._ready)
        self.assertEqual(set(sounds._sounds.keys()), set(sounds.SOUND_NAMES))
        self.assertEqual(len(sounds._sounds), 7)

        info = pygame.mixer.get_init()
        self.assertIsNotNone(info)
        _rate, _fmt, channels = info

        raw_buffers = set()
        for name in sounds.SOUND_NAMES:
            snd = sounds._sounds[name]
            raw = snd.get_raw()
            self.assertGreater(len(raw), 0)
            # Each frame is 2 bytes (16-bit) per channel.
            self.assertEqual(len(raw) % (2 * channels), 0)
            raw_buffers.add(raw)

            # Check start and end samples are faded near zero to prevent clicks.
            samples = array.array("h")
            samples.frombytes(raw)
            self.assertLess(abs(samples[0]), 500)
            self.assertLess(abs(samples[-1]), 500)

        # All seven sounds must be clearly different waveforms.
        self.assertEqual(len(raw_buffers), 7)

    def test_play_all_sounds_and_unknown_name(self):
        sounds.init()
        for name in sounds.SOUND_NAMES:
            sounds.play(name)
        sounds.play("not_a_real_sound")

    def test_toggle_mute_and_is_muted(self):
        self.assertFalse(sounds.is_muted())
        self.assertTrue(sounds.toggle_mute())
        self.assertTrue(sounds.is_muted())
        self.assertFalse(sounds.toggle_mute())
        self.assertFalse(sounds.is_muted())

    def test_muted_prevents_sound_playback(self):
        sounds.init()
        fake_sound = mock.Mock()
        sounds._sounds["click"] = fake_sound

        sounds.toggle_mute()
        sounds.play("click")
        fake_sound.play.assert_not_called()

        sounds.toggle_mute()
        sounds.play("click")
        fake_sound.play.assert_called_once()

    def test_mixer_init_failure_turns_sound_off_quietly(self):
        with mock.patch("pygame.mixer.get_init", return_value=None):
            with mock.patch("pygame.mixer.init", side_effect=pygame.error("No audio device")):
                sounds.init()

        self.assertFalse(sounds._ready)
        self.assertEqual(sounds._sounds, {})
        # Playing after a failed init must remain completely safe.
        sounds.play("click")
        sounds.play("win")

    def test_stereo_channel_matching(self):
        # Verify _samples_to_sound duplicates each mono sample for stereo mixers.
        sounds.init()
        mono = [0.25, -0.5, 0.75]
        snd_1ch = sounds._samples_to_sound(mono, 1)
        snd_2ch = sounds._samples_to_sound(mono, 2)
        self.assertEqual(len(snd_2ch.get_raw()), 2 * len(snd_1ch.get_raw()))

        samples_2ch = array.array("h")
        samples_2ch.frombytes(snd_2ch.get_raw())
        self.assertEqual(samples_2ch[0], samples_2ch[1])
        self.assertEqual(samples_2ch[2], samples_2ch[3])
        self.assertEqual(samples_2ch[4], samples_2ch[5])


if __name__ == "__main__":
    unittest.main()
