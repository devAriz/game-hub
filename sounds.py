"""Simple sound effects built in Python using math and array.

No external audio files are needed. If the computer has no sound device,
sound turns itself off quietly instead of crashing the program.
"""

import array
import math
import pygame

# All sound names used across the Game Hub.
SOUND_NAMES = ("click", "move", "capture", "dice", "win", "lose", "draw")

_sounds = {}
_ready = False
_muted = False


def _wave_sample(phase, kind):
    """Return one wave sample in [-1.0, 1.0] for the given phase in radians."""
    if kind == "triangle":
        # Smooth triangle wave using arcsin(sin(x)).
        return (2.0 / math.pi) * math.asin(math.sin(phase))
    if kind == "soft_square":
        # Slightly rounded square wave for a punchier retro sound.
        return math.tanh(2.5 * math.sin(phase))
    return math.sin(phase)


def _apply_fade(samples, sample_rate, fade_sec=0.006):
    """Fade the start and end of a sample list to avoid loud clicks."""
    count = len(samples)
    if count == 0:
        return samples
    fade_len = min(int(sample_rate * fade_sec), count // 3)
    for i in range(fade_len):
        scale = i / fade_len
        samples[i] *= scale
        samples[count - 1 - i] *= scale
    return samples


def _make_tone(start_freq, end_freq, duration, sample_rate, volume=0.35, kind="sine", decay=0.0):
    """Build mono floating-point samples for a single tone or pitch slide."""
    total = max(1, int(sample_rate * duration))
    samples = []
    phase = 0.0
    for i in range(total):
        progress = i / total
        freq = start_freq + (end_freq - start_freq) * progress
        phase += 2.0 * math.pi * freq / sample_rate
        amp = volume * math.exp(-decay * progress)
        samples.append(_wave_sample(phase, kind) * amp)
    return _apply_fade(samples, sample_rate)


def _make_silence(duration, sample_rate):
    """Build a short gap of silence."""
    return [0.0] * max(1, int(sample_rate * duration))


def _samples_to_sound(samples, channels):
    """Convert mono [-1.0, 1.0] floats into a 16-bit pygame Sound matching channels."""
    buf = array.array("h")
    for sample in samples:
        clamped = max(-1.0, min(1.0, sample))
        value = int(clamped * 32767)
        for _ in range(channels):
            buf.append(value)
    return pygame.mixer.Sound(buffer=buf)


def _build_all_sounds(sample_rate, channels):
    """Create all seven game sound effects."""
    # 1. click: short crisp high tap for buttons.
    click_samples = _make_tone(920, 760, 0.045, sample_rate, volume=0.32, kind="sine", decay=3.5)

    # 2. move: soft low wooden thump for placing or moving a piece.
    move_samples = _make_tone(330, 180, 0.085, sample_rate, volume=0.38, kind="triangle", decay=2.5)

    # 3. capture: sharper punchy drop when a piece is taken.
    capture_samples = (
        _make_tone(540, 220, 0.07, sample_rate, volume=0.36, kind="soft_square", decay=1.8)
        + _make_tone(240, 130, 0.08, sample_rate, volume=0.34, kind="triangle", decay=2.5)
    )

    # 4. dice: rapid wooden rattle with four varied taps.
    dice_samples = []
    for freq in (520, 740, 460, 680):
        dice_samples += _make_tone(freq, freq * 0.85, 0.032, sample_rate, volume=0.30, kind="triangle", decay=3.0)
        dice_samples += _make_silence(0.016, sample_rate)

    # 5. win: cheerful rising major arpeggio (C5 - E5 - G5 - C6).
    win_samples = (
        _make_tone(523.25, 523.25, 0.085, sample_rate, volume=0.34, kind="triangle", decay=0.8)
        + _make_tone(659.25, 659.25, 0.085, sample_rate, volume=0.34, kind="triangle", decay=0.8)
        + _make_tone(783.99, 783.99, 0.085, sample_rate, volume=0.36, kind="triangle", decay=0.8)
        + _make_tone(1046.50, 1046.50, 0.22, sample_rate, volume=0.38, kind="sine", decay=1.6)
    )

    # 6. lose: gentle falling tones (E4 - Eb4 - D4 - B3).
    lose_samples = (
        _make_tone(329.63, 329.63, 0.11, sample_rate, volume=0.32, kind="sine", decay=0.9)
        + _make_tone(311.13, 311.13, 0.11, sample_rate, volume=0.30, kind="sine", decay=0.9)
        + _make_tone(293.66, 293.66, 0.11, sample_rate, volume=0.28, kind="sine", decay=0.9)
        + _make_tone(246.94, 235.0, 0.24, sample_rate, volume=0.28, kind="sine", decay=1.6)
    )

    # 7. draw: calm two-note neutral chime (G4 then E4).
    draw_samples = (
        _make_tone(392.00, 392.00, 0.11, sample_rate, volume=0.30, kind="sine", decay=1.2)
        + _make_silence(0.02, sample_rate)
        + _make_tone(329.63, 329.63, 0.18, sample_rate, volume=0.28, kind="sine", decay=1.5)
    )

    raw_map = {
        "click": click_samples,
        "move": move_samples,
        "capture": capture_samples,
        "dice": dice_samples,
        "win": win_samples,
        "lose": lose_samples,
        "draw": draw_samples,
    }
    return {name: _samples_to_sound(samples, channels) for name, samples in raw_map.items()}


def init():
    """Open the pygame mixer and build all sound effects.

    If no audio device is available, sound stays off and no error is raised.
    """
    global _sounds, _ready
    _sounds = {}
    _ready = False
    try:
        if pygame.mixer.get_init() is None:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
        mixer_info = pygame.mixer.get_init()
        if mixer_info is None:
            return
        sample_rate, _fmt, channels = mixer_info
        _sounds = _build_all_sounds(sample_rate, max(1, channels))
        _ready = True
    except (pygame.error, RuntimeError, OSError, ValueError):
        _sounds = {}
        _ready = False


def play(name):
    """Play a named sound effect. Safe to call even before init() or when muted."""
    if _muted or not _ready:
        return
    sound = _sounds.get(name)
    if sound is not None:
        try:
            sound.play()
        except pygame.error:
            pass


def toggle_mute():
    """Switch mute on or off and return the new muted state (True = muted)."""
    global _muted
    _muted = not _muted
    return _muted


def is_muted():
    """Return True if sound is currently muted."""
    return _muted
