"""The one scale used for everything on screen.

Game code always thinks in a 1280 x 720 "design" space. This module turns design
numbers into real screen pixels just before drawing, and turns mouse positions
back again. Nothing is ever drawn small and stretched, so every line and letter
stays sharp at any window size, and a game never notices that the window changed.
"""

import math
import pygame

WIDTH, HEIGHT = 1280, 720

size = (WIDTH, HEIGHT)                      # real window size in pixels
scale = 1.0                                 # min(width / 1280, height / 720)
frame = pygame.Rect(0, 0, WIDTH, HEIGHT)    # where the design space sits in the window


def set_size(new_size):
    """Work out the scale for a new window size."""
    global size, scale, frame
    size = (int(new_size[0]), int(new_size[1]))
    scale = min(size[0] / WIDTH, size[1] / HEIGHT)
    w, h = min(size[0], round(WIDTH * scale)), min(size[1], round(HEIGHT * scale))
    frame = pygame.Rect((size[0] - w) // 2, (size[1] - h) // 2, w, h)


def u(n):
    """Turn one design length into whole pixels (a visible length never becomes 0)."""
    pixels = round(n * scale)
    return max(1, pixels) if n > 0 else pixels


def pt(point):
    """Turn a design point into a pixel point on the game surface."""
    return point[0] * scale, point[1] * scale


def at(point):
    """Turn a design point into a whole pixel, for placing pictures, text and thin lines."""
    return round(point[0] * scale), round(point[1] * scale)


def rect(r):
    """Turn a design rectangle into pixels. Edges are rounded, so neighbours always touch."""
    r = pygame.FRect(r)
    left, top = round(r.left * scale), round(r.top * scale)
    return pygame.Rect(left, top, max(1, round(r.right * scale) - left), max(1, round(r.bottom * scale) - top))


def to_design(pos):
    """Turn a window pixel (such as the mouse position) into a whole design point."""
    return math.floor((pos[0] - frame.left) / scale), math.floor((pos[1] - frame.top) / scale)


def rect_to_design(r):
    """Turn a window pixel rectangle into a design rectangle for click tests."""
    return pygame.FRect((r.left - frame.left) / scale, (r.top - frame.top) / scale, r.width / scale, r.height / scale)


def mouse():
    """Return the mouse position in design space."""
    return to_design(pygame.mouse.get_pos())
