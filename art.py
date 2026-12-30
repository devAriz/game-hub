"""Original procedural game artwork for the Game Hub lobby and setup screens.

Every game has a distinct, studio-lit composition rendered at 2x supersampling
and cached on a transparent Surface. All drawing uses pygame primitives and
the helpers in effects.py with no external image files.
"""

import math
import pygame
import effects
import theme

# Cache of finished transparent Surfaces keyed by (module_name, width, height).
_ART_CACHE = {}

# Maximum cached artwork entries so memory stays small across different sizes.
MAX_CACHE_SIZE = 64


def clear_cache():
    """Clear all cached artwork surfaces."""
    _ART_CACHE.clear()


def _normalize_size(size):
    """Turn an integer or (width, height) pair into a valid (w, h) tuple."""
    if isinstance(size, (tuple, list)):
        return max(16, int(size[0])), max(16, int(size[1]))
    side = max(16, int(size))
    return side, side


def _pt(x, y, w, h):
    """Convert normalized (0..1, 0..1) coordinates to canvas pixel coordinates."""
    return (x * w, y * h)


def _ipt(x, y, w, h):
    """Convert normalized coordinates to rounded integer pixel coordinates."""
    return (int(round(x * w)), int(round(y * h)))


def _studio_gradient(size, base_colour, lift=0.34, shadow=0.36):
    """Build a fast 2D top-left-lit studio lighting gradient Surface."""
    w = max(2, int(size[0]))
    h = max(2, int(size[1]))
    grid = pygame.Surface((3, 3), pygame.SRCALPHA)
    c_hi = (*effects.lighter(base_colour, lift), 255)
    c_mid_hi = (*effects.lighter(base_colour, lift * 0.42), 255)
    c_mid = (*base_colour[:3], 255)
    c_mid_lo = (*effects.darker(base_colour, shadow * 0.48), 255)
    c_lo = (*effects.darker(base_colour, shadow), 255)

    rows = (
        (c_hi, c_mid_hi, c_mid),
        (c_mid_hi, c_mid, c_mid_lo),
        (c_mid, c_mid_lo, c_lo),
    )
    for gy in range(3):
        for gx in range(3):
            grid.set_at((gx, gy), rows[gy][gx])
    return pygame.transform.smoothscale(grid, (w, h))


def _fill_shaded_polygon(target, points, base_colour, lift=0.34, shadow=0.36):
    """Fill a polygon with a top-left-lit 2D gradient."""
    if len(points) < 3:
        return
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x = int(math.floor(min(xs))) - 1
    min_y = int(math.floor(min(ys))) - 1
    max_x = int(math.ceil(max(xs))) + 2
    max_y = int(math.ceil(max(ys))) + 2
    bw = max(2, max_x - min_x)
    bh = max(2, max_y - min_y)

    mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
    local_pts = [(p[0] - min_x, p[1] - min_y) for p in points]
    pygame.draw.polygon(mask, (255, 255, 255, 255), local_pts)

    grad = _studio_gradient((bw, bh), base_colour, lift=lift, shadow=shadow)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    target.blit(grad, (min_x, min_y))


def _blit_blurred_shadow(target, draw_fn, offset=(0, 0), blur=8, alpha=115):
    """Render a smooth soft drop shadow using a fast quarter-resolution blur."""
    w, h = target.get_size()
    sw = max(16, w // 4)
    sh = max(16, h // 4)
    buf = pygame.Surface((sw, sh), pygame.SRCALPHA)
    draw_fn(buf, sw, sh, (0, 0, 0, alpha))

    step = max(1, int(round(blur * 0.28)))
    for _ in range(2):
        buf = pygame.transform.box_blur(buf, step, repeat_edge_pixels=False)
    shadow = pygame.transform.smoothscale(buf, (w, h))
    target.blit(shadow, (int(round(offset[0])), int(round(offset[1]))))


def _draw_capsule(surface, p1, p2, radius, colour):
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


def _draw_tapered_capsule(surface, p1, p2, r1, r2, colour):
    """Draw a smoothly tapered rounded segment from radius r1 at p1 to r2 at p2."""
    x1, y1 = p1
    x2, y2 = p2
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 1e-4:
        pygame.draw.circle(surface, colour, (int(round(x1)), int(round(y1))), max(1, int(round(max(r1, r2)))))
        return

    nx = -dy / dist
    ny = dx / dist
    quad = [
        (x1 + nx * r1, y1 + ny * r1),
        (x2 + nx * r2, y2 + ny * r2),
        (x2 - nx * r2, y2 - ny * r2),
        (x1 - nx * r1, y1 - ny * r1),
    ]
    pygame.draw.polygon(surface, colour, quad)
    pygame.draw.circle(surface, colour, (int(round(x1)), int(round(y1))), max(1, int(round(r1))))
    pygame.draw.circle(surface, colour, (int(round(x2)), int(round(y2))), max(1, int(round(r2))))


def _draw_shaded_capsule(surface, p1, p2, r1, base_colour, r2=None, highlight=0.36):
    """Draw a dimensional shaded (optionally tapered) capsule lit from top-left."""
    if r2 is None:
        r2 = r1
    max_r = max(r1, r2)
    x1, y1 = p1
    x2, y2 = p2
    pad = int(math.ceil(max_r)) + 4
    min_x = int(math.floor(min(x1, x2))) - pad
    min_y = int(math.floor(min(y1, y2))) - pad
    max_x = int(math.ceil(max(x1, x2))) + pad
    max_y = int(math.ceil(max(y1, y2))) + pad
    bw = max(4, max_x - min_x)
    bh = max(4, max_y - min_y)

    lp1 = (x1 - min_x, y1 - min_y)
    lp2 = (x2 - min_x, y2 - min_y)

    mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
    _draw_tapered_capsule(mask, lp1, lp2, r1, r2, (255, 255, 255, 255))

    grad = _studio_gradient((bw, bh), base_colour, lift=highlight, shadow=0.38)
    # Soft ridge highlight offset gently toward the top-left key light.
    shift_x = -max_r * 0.24
    shift_y = -max_r * 0.26
    spec_layer = pygame.Surface((bw, bh), pygame.SRCALPHA)
    spec_col = (*effects.lighter(base_colour, 0.56), 115)
    _draw_tapered_capsule(
        spec_layer,
        (lp1[0] + shift_x, lp1[1] + shift_y),
        (lp2[0] + shift_x, lp2[1] + shift_y),
        max(1.0, r1 * 0.34),
        max(1.0, r2 * 0.32),
        spec_col,
    )
    grad.blit(spec_layer, (0, 0))

    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    surface.blit(grad, (min_x, min_y))


def _sample_bezier(p0, p1, p2, p3, steps=18):
    """Return points along a cubic Bezier curve from p0 to p3."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = (
            (mt ** 3) * p0[0]
            + 3 * (mt ** 2) * t * p1[0]
            + 3 * mt * (t ** 2) * p2[0]
            + (t ** 3) * p3[0]
        )
        y = (
            (mt ** 3) * p0[1]
            + 3 * (mt ** 2) * t * p1[1]
            + 3 * mt * (t ** 2) * p2[1]
            + (t ** 3) * p3[1]
        )
        pts.append((x, y))
    return pts


def _rounded_polygon_points(vertices, corner_frac=0.16, arc_steps=4):
    """Round each corner of a convex/simple polygon using quadratic blends."""
    count = len(vertices)
    if count < 3:
        return list(vertices)
    out = []
    for i in range(count):
        prev_p = vertices[(i - 1) % count]
        curr_p = vertices[i]
        next_p = vertices[(i + 1) % count]
        p_in = (
            curr_p[0] + (prev_p[0] - curr_p[0]) * corner_frac,
            curr_p[1] + (prev_p[1] - curr_p[1]) * corner_frac,
        )
        p_out = (
            curr_p[0] + (next_p[0] - curr_p[0]) * corner_frac,
            curr_p[1] + (next_p[1] - curr_p[1]) * corner_frac,
        )
        for s in range(arc_steps + 1):
            t = s / arc_steps
            mt = 1.0 - t
            x = mt * mt * p_in[0] + 2 * mt * t * curr_p[0] + t * t * p_out[0]
            y = mt * mt * p_in[1] + 2 * mt * t * curr_p[1] + t * t * p_out[1]
            out.append((x, y))
    return out


def _disc_no_shadow(radius, colour):
    """Return a shaded circular disc with rings and transparent edges (no floor shadow)."""
    full = effects.disc(radius, colour, rings=True)
    fw, fh = full.get_size()
    cx, cy = fw // 2, fh // 2
    diam = radius * 2
    cropped = pygame.Surface((diam, diam), pygame.SRCALPHA)
    cropped.blit(full, (0, 0), (cx - radius, cy - radius, diam, diam))
    mask = pygame.Surface((diam, diam), pygame.SRCALPHA)
    pygame.draw.circle(mask, (255, 255, 255, 255), (radius, radius), max(1, radius - 1))
    cropped.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return cropped


# ---------------------------------------------------------------------------
# 1. TIC TAC TOE: thick, dimensional X and O floating at different heights
# ---------------------------------------------------------------------------


def _draw_thick_x(canvas, cx, cy, arm_len, thickness, depth_vec, colour, angle_deg=-6.0):
    """Draw a sculpted 3D X with extruded side thickness and top-left lighting."""
    dx, dy = depth_vec
    rad = math.radians(45.0 + angle_deg)
    rad2 = math.radians(-45.0 + angle_deg)

    arms = (
        (
            (cx - math.cos(rad) * arm_len, cy - math.sin(rad) * arm_len),
            (cx + math.cos(rad) * arm_len, cy + math.sin(rad) * arm_len),
        ),
        (
            (cx - math.cos(rad2) * arm_len, cy - math.sin(rad2) * arm_len),
            (cx + math.cos(rad2) * arm_len, cy + math.sin(rad2) * arm_len),
        ),
    )

    # Extrude shaded depth layers from back-right toward front-left.
    steps = 18
    dark_back = effects.darker(colour, 0.56)
    dark_mid = effects.darker(colour, 0.24)
    for i in range(steps, 0, -1):
        t = i / steps
        ox = dx * t
        oy = dy * t
        layer_col = effects.mix(dark_mid, dark_back, t)
        for p1, p2 in arms:
            _draw_capsule(canvas, (p1[0] + ox, p1[1] + oy), (p2[0] + ox, p2[1] + oy), thickness, layer_col)

    # Build a crisp union mask for the front face so crossing bars blend cleanly.
    pad = int(arm_len + thickness + 12)
    bx = int(round(cx - pad))
    by = int(round(cy - pad))
    size = pad * 2
    mask = pygame.Surface((size, size), pygame.SRCALPHA)
    for p1, p2 in arms:
        _draw_capsule(mask, (p1[0] - bx, p1[1] - by), (p2[0] - bx, p2[1] - by), thickness, (255, 255, 255, 255))

    face = _studio_gradient((size, size), colour, lift=0.44, shadow=0.22)

    # Inner bevel highlight offset slightly toward the top-left key light.
    bevel = pygame.Surface((size, size), pygame.SRCALPHA)
    hi_col = (*effects.lighter(colour, 0.74), 148)
    for p1, p2 in arms:
        lp1 = (p1[0] - bx - thickness * 0.22, p1[1] - by - thickness * 0.24)
        lp2 = (p2[0] - bx - thickness * 0.22, p2[1] - by - thickness * 0.24)
        _draw_capsule(bevel, lp1, lp2, max(1.0, thickness * 0.40), hi_col)
    face.blit(bevel, (0, 0))

    # Central satin glint where both bars meet.
    glint = effects.glow(max(4, int(thickness * 1.35)), effects.lighter(colour, 0.85), alpha=125)
    face.blit(glint, glint.get_rect(center=(pad - int(thickness * 0.18), pad - int(thickness * 0.18))))

    face.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    canvas.blit(face, (bx, by))


def _draw_thick_o(canvas, cx, cy, outer_r, inner_r, depth_vec, colour):
    """Draw a sculpted 3D torus ring O with extruded side and inner rim shading."""
    dx, dy = depth_vec
    steps = 18
    dark_back = effects.darker(colour, 0.56)
    dark_mid = effects.darker(colour, 0.24)

    # Build one reusable solid ring mask so extruded layers have zero seam artifacts.
    pad = int(math.ceil(outer_r)) + 8
    size = pad * 2
    ring_mask = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(ring_mask, (255, 255, 255, 255), (pad, pad), int(round(outer_r)))
    pygame.draw.circle(ring_mask, (0, 0, 0, 0), (pad, pad), int(round(inner_r)))

    layer = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(steps, 0, -1):
        t = i / steps
        ox = dx * t
        oy = dy * t
        layer_col = effects.mix(dark_mid, dark_back, t)
        layer.fill((*layer_col, 255))
        layer.blit(ring_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        canvas.blit(layer, (int(round(cx - pad + ox)), int(round(cy - pad + oy))))

    face = _studio_gradient((size, size), colour, lift=0.46, shadow=0.24)

    # Soft bright specular arc along the upper-left ridge of the ring.
    spec = pygame.Surface((size, size), pygame.SRCALPHA)
    mid_r = (outer_r + inner_r) * 0.5
    tube_r = (outer_r - inner_r) * 0.5
    arc_pts = []
    for i in range(21):
        ang = math.radians(150 + i * 7.5)
        ax = pad + math.cos(ang) * (mid_r - tube_r * 0.12)
        ay = pad + math.sin(ang) * (mid_r - tube_r * 0.12)
        arc_pts.append((ax, ay))
    hi_col = (*effects.lighter(colour, 0.78), 165)
    for i in range(len(arc_pts) - 1):
        _draw_capsule(spec, arc_pts[i], arc_pts[i + 1], max(1.0, tube_r * 0.30), hi_col)
    face.blit(spec, (0, 0))

    # Subtle lower-right inner-rim catchlight showing real thickness.
    inner_arc = []
    for i in range(15):
        ang = math.radians(20 + i * 5.0)
        ax = pad + math.cos(ang) * (inner_r + tube_r * 0.16)
        ay = pad + math.sin(ang) * (inner_r + tube_r * 0.16)
        inner_arc.append((ax, ay))
    rim_col = (*effects.lighter(colour, 0.55), 115)
    for i in range(len(inner_arc) - 1):
        _draw_capsule(face, inner_arc[i], inner_arc[i + 1], max(1.0, tube_r * 0.15), rim_col)

    face.blit(ring_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    canvas.blit(face, (int(round(cx - pad)), int(round(cy - pad))))


def _art_tictactoe(canvas):
    """Draw Tic Tac Toe: thick, dimensional X and O floating at different heights."""
    w, h = canvas.get_size()
    cyan = theme.GAME_INFO["tictactoe"]["accent"]
    magenta = (255, 64, 141)

    # Tilted dark glass-slate 3x3 plinth lying flat at the lowest depth plane.
    board_top = [
        _pt(0.46, 0.22, w, h),
        _pt(0.90, 0.44, w, h),
        _pt(0.54, 0.84, w, h),
        _pt(0.10, 0.62, w, h),
    ]
    slab_dy = h * 0.046
    board_bot = [(x, y + slab_dy) for x, y in board_top]

    # Plinth drop shadow (drawn on clean transparent canvas, no halo underneath).
    _blit_blurred_shadow(
        canvas,
        lambda s, sw, sh, col: pygame.draw.polygon(
            s,
            col,
            [_pt(0.46, 0.24, sw, sh), _pt(0.90, 0.46, sw, sh), _pt(0.54, 0.86, sw, sh), _pt(0.10, 0.64, sw, sh)],
        ),
        offset=(w * 0.02, h * 0.068),
        blur=max(8, w // 22),
        alpha=135,
    )

    # Plinth extruded front edges (left-bottom and right-bottom faces).
    pygame.draw.polygon(canvas, (22, 31, 52), [board_top[3], board_top[2], board_bot[2], board_bot[3]])
    pygame.draw.polygon(canvas, (13, 19, 34), [board_top[2], board_top[1], board_bot[1], board_bot[2]])
    _fill_shaded_polygon(canvas, board_top, (30, 42, 68), lift=0.26, shadow=0.30)

    def tile_pt(u, v):
        top_x = board_top[0][0] + (board_top[1][0] - board_top[0][0]) * u
        top_y = board_top[0][1] + (board_top[1][1] - board_top[0][1]) * u
        bot_x = board_top[3][0] + (board_top[2][0] - board_top[3][0]) * u
        bot_y = board_top[3][1] + (board_top[2][1] - board_top[3][1]) * u
        return (top_x + (bot_x - top_x) * v, top_y + (bot_y - top_y) * v)

    # Subtle recessed 3x3 cells so the grid reads clearly even at 150 px.
    pad = 0.035
    for r in range(3):
        for c in range(3):
            u0, u1 = c / 3.0 + pad, (c + 1) / 3.0 - pad
            v0, v1 = r / 3.0 + pad, (r + 1) / 3.0 - pad
            cell = [tile_pt(u0, v0), tile_pt(u1, v0), tile_pt(u1, v1), tile_pt(u0, v1)]
            _fill_shaded_polygon(canvas, cell, (22, 31, 52), lift=0.12, shadow=0.22)

    # Crisp perspective 3x3 divider ridges + bright top-left plinth rim.
    line_w = max(2, int(w * 0.011))
    for frac in (1 / 3, 2 / 3):
        _draw_capsule(canvas, tile_pt(frac, 0.02), tile_pt(frac, 0.98), line_w * 0.45, (72, 94, 134))
        _draw_capsule(canvas, tile_pt(0.02, frac), tile_pt(0.98, frac), line_w * 0.45, (72, 94, 134))
    pygame.draw.polygon(canvas, (88, 114, 162), board_top, width=max(2, w // 140))

    # Mid-height O (closer to the plinth, tighter cast shadow).
    o_cx, o_cy = _pt(0.65, 0.56, w, h)
    o_outer = w * 0.215
    o_inner = w * 0.118

    def draw_o_shadow(s, sw, sh, col):
        pygame.draw.circle(
            s,
            col,
            _ipt(0.65, 0.56, sw, sh),
            int(round(sw * 0.215)),
            width=max(2, int(round(sw * 0.097))),
        )

    _blit_blurred_shadow(
        canvas,
        draw_o_shadow,
        offset=(w * 0.042, h * 0.082),
        blur=max(7, w // 26),
        alpha=135,
    )
    _draw_thick_o(canvas, o_cx, o_cy, o_outer, o_inner, (w * 0.036, h * 0.044), magenta)

    # High-floating X (higher above the plinth, wider/further cast shadow).
    x_cx, x_cy = _pt(0.36, 0.34, w, h)
    x_arm = w * 0.205
    x_thick = w * 0.056

    def draw_x_shadow(s, sw, sh, col):
        sx, sy = _pt(0.36, 0.34, sw, sh)
        arm = sw * 0.205
        th = sw * 0.056
        for ang in (39.0, -51.0):
            r = math.radians(ang)
            p1 = (sx - math.cos(r) * arm, sy - math.sin(r) * arm)
            p2 = (sx + math.cos(r) * arm, sy + math.sin(r) * arm)
            _draw_capsule(s, p1, p2, th, col)

    _blit_blurred_shadow(
        canvas,
        draw_x_shadow,
        offset=(w * 0.075, h * 0.148),
        blur=max(10, w // 18),
        alpha=115,
    )
    _draw_thick_x(canvas, x_cx, x_cy, x_arm, x_thick, (w * 0.044, h * 0.054), cyan, angle_deg=-6.0)


# ---------------------------------------------------------------------------
# 2. DRAUGHTS: a stack of ridged pieces and a crowned one leaning on it
# ---------------------------------------------------------------------------


def _draw_ridged_checker(canvas, cx, cy, rx, ry, thickness, colour):
    """Draw one horizontal checker piece in 3/4 view with vertical milled ridges."""
    pad_x = int(math.ceil(rx)) + 6
    pad_y = int(math.ceil(ry + thickness)) + 6
    bw = pad_x * 2
    bh = pad_y * 2
    local_cx = pad_x
    local_cy = int(math.ceil(ry)) + 4

    # Build cylindrical side wall inside a clipped local surface so bottom curves cleanly.
    side = pygame.Surface((bw, bh), pygame.SRCALPHA)
    side_mask = pygame.Surface((bw, bh), pygame.SRCALPHA)
    bot_rect = pygame.Rect(
        int(round(local_cx - rx)),
        int(round(local_cy + thickness - ry)),
        int(round(rx * 2)),
        int(round(ry * 2)),
    )
    top_rect = pygame.Rect(
        int(round(local_cx - rx)),
        int(round(local_cy - ry)),
        int(round(rx * 2)),
        int(round(ry * 2)),
    )
    pygame.draw.ellipse(side_mask, (255, 255, 255, 255), bot_rect)
    pygame.draw.rect(
        side_mask,
        (255, 255, 255, 255),
        (int(round(local_cx - rx)), int(round(local_cy)), int(round(rx * 2)), int(round(thickness))),
    )
    pygame.draw.ellipse(side_mask, (255, 255, 255, 255), top_rect)

    # Horizontal cylindrical shading (bright left-front, deep right edge).
    # Two rows, not one: smoothscale reads the next row and can crash on a 1-pixel image.
    strip = pygame.Surface((5, 2), pygame.SRCALPHA)
    strip.fill((*effects.darker(colour, 0.16), 255), (0, 0, 1, 2))
    strip.fill((*effects.lighter(colour, 0.24), 255), (1, 0, 1, 2))
    strip.fill((*effects.darker(colour, 0.10), 255), (2, 0, 1, 2))
    strip.fill((*effects.darker(colour, 0.42), 255), (3, 0, 1, 2))
    strip.fill((*effects.darker(colour, 0.54), 255), (4, 0, 1, 2))
    cyl = pygame.transform.smoothscale(strip, (bw, bh))
    side.blit(cyl, (0, 0))

    # Milled vertical ridges clipped cleanly by the cylinder mask.
    ridge_count = 18
    w_line = max(1, int(round(rx * 0.044)))
    for idx in range(ridge_count):
        ang = math.radians(8 + idx * (164 / (ridge_count - 1)))
        px = local_cx - math.cos(ang) * (rx * 0.96)
        py_top = local_cy + math.sin(ang) * (ry * 0.92)
        py_bot = py_top + thickness + ry * 0.16
        lit_factor = max(0.0, math.cos(ang) * 0.68 + 0.32)
        ridge_col = effects.mix(effects.darker(colour, 0.58), effects.lighter(colour, 0.42), lit_factor)
        groove_col = effects.darker(colour, 0.68)
        pygame.draw.line(side, groove_col, (px + w_line, py_top), (px + w_line, py_bot), w_line)
        pygame.draw.line(side, ridge_col, (px, py_top), (px, py_bot), w_line)

    side.blit(side_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    canvas.blit(side, (int(round(cx - local_cx)), int(round(cy - local_cy))))

    # Elliptical top face with studio top-left gradient.
    tw = max(4, int(round(rx * 2)) + 4)
    th = max(4, int(round(ry * 2)) + 4)
    top_mask = pygame.Surface((tw, th), pygame.SRCALPHA)
    pygame.draw.ellipse(top_mask, (255, 255, 255, 255), (2, 2, int(round(rx * 2)), int(round(ry * 2))))
    top = _studio_gradient((tw, th), colour, lift=0.42, shadow=0.28)

    tcx, tcy = tw // 2, th // 2
    for scale, dark_a, hi_a in ((0.76, 95, 130), (0.50, 80, 110)):
        grx = int(round(rx * scale))
        gry = int(round(ry * scale))
        g_rect = pygame.Rect(tcx - grx, tcy - gry, grx * 2, gry * 2)
        pygame.draw.ellipse(top, (*effects.darker(colour, 0.55), dark_a), g_rect, width=max(2, int(rx * 0.045)))
        hi_rect = g_rect.move(max(1, int(rx * 0.02)), max(1, int(ry * 0.03)))
        pygame.draw.ellipse(top, (*effects.lighter(colour, 0.58), hi_a), hi_rect, width=max(1, int(rx * 0.024)))

    pygame.draw.ellipse(
        top,
        (*effects.lighter(colour, 0.62), 155),
        (2, 2, int(round(rx * 2)), int(round(ry * 2))),
        width=max(2, int(rx * 0.032)),
    )
    top.blit(top_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    canvas.blit(top, (int(round(cx - tw / 2)), int(round(cy - th / 2))))


def _build_crowned_checker_surface(size, colour, gold):
    """Build a crisp tilted crowned king disc ready to lean onto the stack."""
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    cx = size * 0.50
    cy = size * 0.50
    rad = size * 0.36
    depth_x = size * 0.056
    depth_y = size * 0.040

    # Extruded thick ridged rim behind the face.
    steps = 16
    for i in range(steps, 0, -1):
        t = i / steps
        col = effects.mix(effects.darker(colour, 0.20), effects.darker(colour, 0.56), t)
        pygame.draw.circle(
            surf,
            col,
            (int(round(cx + depth_x * t)), int(round(cy + depth_y * t))),
            int(round(rad)),
        )

    # Milled notch ticks around the visible bottom-right edge thickness.
    for deg in range(-55, 130, 14):
        ang = math.radians(deg)
        p1 = (cx + math.cos(ang) * rad * 0.96, cy + math.sin(ang) * rad * 0.96)
        p2 = (p1[0] + depth_x * 0.92, p1[1] + depth_y * 0.92)
        pygame.draw.line(surf, effects.darker(colour, 0.65), p1, p2, max(2, size // 90))

    # Front machined disc without extra black halo.
    piece = _disc_no_shadow(int(round(rad)), colour)
    surf.blit(piece, piece.get_rect(center=(int(round(cx)), int(round(cy)))))

    # Brushed gold inlay ring around the inner dish.
    pygame.draw.circle(
        surf,
        gold,
        (int(round(cx)), int(round(cy))),
        int(round(rad * 0.72)),
        width=max(2, int(round(size * 0.024))),
    )

    # Sculpted 3-point royal crown embossed in the center.
    cw = rad * 0.94
    ch = rad * 0.70
    crown = [
        (cx - cw * 0.48, cy + ch * 0.36),
        (cx - cw * 0.56, cy - ch * 0.26),
        (cx - cw * 0.22, cy + ch * 0.04),
        (cx, cy - ch * 0.42),
        (cx + cw * 0.22, cy + ch * 0.04),
        (cx + cw * 0.56, cy - ch * 0.26),
        (cx + cw * 0.48, cy + ch * 0.36),
    ]
    sh_pts = [(x + size * 0.014, y + size * 0.018) for x, y in crown]
    pygame.draw.polygon(surf, (*effects.darker(colour, 0.68), 165), sh_pts)

    _fill_shaded_polygon(surf, crown, gold, lift=0.52, shadow=0.30)
    band = pygame.Rect(
        int(round(cx - cw * 0.48)),
        int(round(cy + ch * 0.24)),
        int(round(cw * 0.96)),
        max(3, int(round(ch * 0.16))),
    )
    pygame.draw.rect(surf, effects.lighter(gold, 0.24), band, border_radius=max(2, size // 80))

    jewel_r = max(2, int(round(size * 0.026)))
    for tip in (crown[1], crown[3], crown[5]):
        pygame.draw.circle(surf, effects.lighter(gold, 0.55), (int(round(tip[0])), int(round(tip[1]))), jewel_r)

    return surf


def _art_draughts(canvas):
    """Draw Draughts: a stack of ridged pieces and a crowned one leaning on it."""
    w, h = canvas.get_size()
    coral = theme.GAME_INFO["draughts"]["accent"]
    obsidian = (56, 70, 102)
    crimson = (218, 68, 56)
    gold = (248, 206, 94)

    # Clean grounded cast shadow beneath the stack and leaning king.
    def draw_table_shadow(s, sw, sh, col):
        pygame.draw.ellipse(s, col, (int(sw * 0.11), int(sh * 0.66), int(sw * 0.54), int(sh * 0.20)))
        pygame.draw.ellipse(s, col, (int(sw * 0.44), int(sh * 0.68), int(sw * 0.44), int(sh * 0.18)))

    _blit_blurred_shadow(canvas, draw_table_shadow, offset=(w * 0.025, h * 0.03), blur=max(8, w // 22), alpha=150)

    # Stack of 3 ridged pieces on the left-center.
    rx = w * 0.245
    ry = h * 0.102
    thick = h * 0.088
    stack_specs = (
        (0.35, 0.66, obsidian),
        (0.365, 0.545, coral),
        (0.345, 0.43, obsidian),
    )
    for idx, (sx, sy, col) in enumerate(stack_specs):
        if idx > 0:
            sh_layer = pygame.Surface((w, h), pygame.SRCALPHA)
            sh_rect = pygame.Rect(
                int(round(sx * w - rx * 0.96)),
                int(round(sy * h + thick * 0.68 - ry * 0.85)),
                int(round(rx * 1.94)),
                int(round(ry * 1.72)),
            )
            pygame.draw.ellipse(sh_layer, (0, 0, 0, 95), sh_rect)
            canvas.blit(sh_layer, (0, 0))
        _draw_ridged_checker(canvas, sx * w, sy * h, rx, ry, thick, col)

    # Soft contact shadow cast onto the stack by the leaning king.
    lean_sh = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(lean_sh, (0, 0, 0, 105), (int(w * 0.43), int(h * 0.45), int(w * 0.16), int(h * 0.30)))
    lean_sh = pygame.transform.box_blur(lean_sh, max(3, w // 45), repeat_edge_pixels=False)
    canvas.blit(lean_sh, (0, 0))

    # Crowned king leaning diagonally against the right side of the stack.
    king_size = int(round(w * 0.62))
    king_raw = _build_crowned_checker_surface(king_size, crimson, gold)
    king_persp = pygame.transform.smoothscale(king_raw, (int(round(king_size * 0.92)), king_size))
    king_tilted = pygame.transform.rotozoom(king_persp, -22, 1.0)
    canvas.blit(king_tilted, king_tilted.get_rect(center=_ipt(0.66, 0.56, w, h)))


# ---------------------------------------------------------------------------
# 3. CHESS: a sculpted knight with a smaller piece behind
# ---------------------------------------------------------------------------


def _draw_turned_base(canvas, cx, bottom_y, width, height, colour):
    """Draw a graceful stepped Staunton pedestal lit from the top left."""
    tiers = (
        # (y_frac_from_bottom, half_w_frac, band_h_frac, lift, shadow)
        (0.00, 1.00, 0.38, 0.24, 0.46),
        (0.34, 0.84, 0.26, 0.34, 0.38),
        (0.56, 0.68, 0.22, 0.40, 0.34),
        (0.74, 0.75, 0.20, 0.50, 0.30),
    )
    for y_frac, hw_frac, bh_frac, lift, sh in tiers:
        hw = width * 0.5 * hw_frac
        bh = height * bh_frac
        ty = bottom_y - height * (y_frac + bh_frac)
        ry = max(3.0, hw * 0.20)

        bw = max(4, int(round(hw * 2)) + 4)
        bh_i = max(4, int(round(bh + ry * 2)) + 4)
        # Two rows, not one: smoothscale reads the next row and can crash on a 1-pixel image.
        strip = pygame.Surface((5, 2), pygame.SRCALPHA)
        strip.fill((*effects.darker(colour, 0.14), 255), (0, 0, 1, 2))
        strip.fill((*effects.lighter(colour, lift), 255), (1, 0, 1, 2))
        strip.fill((*colour[:3], 255), (2, 0, 1, 2))
        strip.fill((*effects.darker(colour, sh * 0.75), 255), (3, 0, 1, 2))
        strip.fill((*effects.darker(colour, sh), 255), (4, 0, 1, 2))
        cyl = pygame.transform.smoothscale(strip, (bw, bh_i))

        mask = pygame.Surface((bw, bh_i), pygame.SRCALPHA)
        ox = int(round(cx - bw / 2))
        oy = int(round(ty - ry))
        pygame.draw.ellipse(mask, (255, 255, 255, 255), (2, int(round(bh)), int(round(hw * 2)), int(round(ry * 2))))
        pygame.draw.rect(mask, (255, 255, 255, 255), (2, int(round(ry)), int(round(hw * 2)), int(round(bh))))
        pygame.draw.ellipse(mask, (255, 255, 255, 255), (2, 0, int(round(hw * 2)), int(round(ry * 2))))
        cyl.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        canvas.blit(cyl, (ox, oy))

        top_col = (*effects.lighter(colour, min(0.70, lift + 0.22)), 145)
        pygame.draw.ellipse(
            canvas,
            top_col,
            (int(round(cx - hw)), int(round(ty - ry)), int(round(hw * 2)), int(round(ry * 2))),
            width=max(1, int(width * 0.018)),
        )


def _draw_chess_pawn(canvas, cx, bottom_y, scale_w, colour, accent_gold):
    """Draw a sculpted smaller dark chess pawn positioned behind the knight."""
    body_h = scale_w * 1.46
    top_y = bottom_y - body_h
    left_curve = _sample_bezier(
        (cx - scale_w * 0.18, top_y + body_h * 0.22),
        (cx - scale_w * 0.16, top_y + body_h * 0.52),
        (cx - scale_w * 0.35, bottom_y - body_h * 0.22),
        (cx - scale_w * 0.41, bottom_y - body_h * 0.10),
        steps=14,
    )
    right_curve = _sample_bezier(
        (cx + scale_w * 0.41, bottom_y - body_h * 0.10),
        (cx + scale_w * 0.35, bottom_y - body_h * 0.22),
        (cx + scale_w * 0.16, top_y + body_h * 0.52),
        (cx + scale_w * 0.18, top_y + body_h * 0.22),
        steps=14,
    )
    _fill_shaded_polygon(canvas, left_curve + right_curve, colour, lift=0.40, shadow=0.44)

    _draw_turned_base(canvas, cx, bottom_y, scale_w * 0.90, scale_w * 0.30, colour)

    collar_w = scale_w * 0.52
    collar_h = scale_w * 0.13
    collar_y = top_y + body_h * 0.23
    pygame.draw.ellipse(
        canvas,
        effects.darker(accent_gold, 0.25),
        (int(cx - collar_w * 0.5), int(collar_y - collar_h * 0.4), int(collar_w), int(collar_h)),
    )
    pygame.draw.ellipse(
        canvas,
        effects.lighter(accent_gold, 0.28),
        (int(cx - collar_w * 0.48), int(collar_y - collar_h * 0.52), int(collar_w * 0.96), int(collar_h * 0.78)),
    )

    head_r = max(4, int(round(scale_w * 0.25)))
    head = effects.ball(head_r, colour)
    canvas.blit(head, head.get_rect(center=(int(round(cx)), int(round(top_y + head_r * 0.76)))))


def _art_chess(canvas):
    """Draw Chess: a sculpted golden Staunton knight with a smaller dark pawn behind."""
    w, h = canvas.get_size()
    gold = theme.GAME_INFO["chess_game"]["accent"]
    obsidian = (56, 68, 98)

    # Clean grounding shadows beneath both pieces.
    def draw_chess_shadows(s, sw, sh, col):
        pygame.draw.ellipse(s, col, (int(sw * 0.08), int(sh * 0.69), int(sw * 0.34), int(sh * 0.13)))
        pygame.draw.ellipse(s, col, (int(sw * 0.31), int(sh * 0.77), int(sw * 0.54), int(sh * 0.16)))

    _blit_blurred_shadow(canvas, draw_chess_shadows, offset=(w * 0.03, h * 0.03), blur=max(8, w // 22), alpha=155)

    # Smaller obsidian pawn standing cleanly behind on the left.
    _draw_chess_pawn(canvas, w * 0.23, h * 0.74, w * 0.25, obsidian, gold)

    # Hero foreground sculpted Staunton Knight (warm champagne gold).
    neck_base_l = _pt(0.41, 0.74, w, h)
    jaw_tuck = _pt(0.47, 0.49, w, h)
    chin = _pt(0.35, 0.50, w, h)
    muzzle_bot = _pt(0.29, 0.47, w, h)
    muzzle_tip = _pt(0.28, 0.40, w, h)
    forehead = _pt(0.40, 0.26, w, h)
    ear_base = _pt(0.47, 0.19, w, h)
    ear_tip = _pt(0.53, 0.10, w, h)
    crest_top = _pt(0.60, 0.17, w, h)
    mane_mid = _pt(0.76, 0.34, w, h)
    mane_low = _pt(0.76, 0.57, w, h)
    neck_base_r = _pt(0.71, 0.74, w, h)

    knight_pts = []
    knight_pts += _sample_bezier(neck_base_l, _pt(0.36, 0.65, w, h), _pt(0.40, 0.55, w, h), jaw_tuck, 12)
    knight_pts += _sample_bezier(jaw_tuck, _pt(0.43, 0.52, w, h), _pt(0.37, 0.52, w, h), chin, 8)
    knight_pts += _sample_bezier(chin, muzzle_bot, _pt(0.26, 0.44, w, h), muzzle_tip, 8)
    knight_pts += _sample_bezier(muzzle_tip, _pt(0.32, 0.33, w, h), _pt(0.36, 0.28, w, h), forehead, 10)
    knight_pts += [ear_base, ear_tip]
    knight_pts += _sample_bezier(ear_tip, _pt(0.56, 0.13, w, h), _pt(0.58, 0.15, w, h), crest_top, 6)
    knight_pts += _sample_bezier(crest_top, _pt(0.71, 0.21, w, h), _pt(0.78, 0.29, w, h), mane_mid, 12)
    knight_pts += _sample_bezier(mane_mid, _pt(0.80, 0.45, w, h), _pt(0.78, 0.59, w, h), mane_low, 10)
    knight_pts += _sample_bezier(mane_low, _pt(0.75, 0.65, w, h), _pt(0.73, 0.70, w, h), neck_base_r, 8)

    _fill_shaded_polygon(canvas, knight_pts, gold, lift=0.44, shadow=0.44)

    # Sculpted lit cheek & brow plane catching top-left light.
    cheek_pts = [
        muzzle_tip,
        _pt(0.35, 0.31, w, h),
        forehead,
        ear_base,
        _pt(0.54, 0.22, w, h),
        _pt(0.51, 0.36, w, h),
        _pt(0.38, 0.45, w, h),
    ]
    _fill_shaded_polygon(canvas, cheek_pts, effects.lighter(gold, 0.24), lift=0.52, shadow=0.14)

    # Sculpted shaded right mane crest.
    mane_pts = [
        crest_top,
        _pt(0.70, 0.23, w, h),
        mane_mid,
        mane_low,
        neck_base_r,
        _pt(0.64, 0.72, w, h),
        _pt(0.66, 0.50, w, h),
        _pt(0.62, 0.31, w, h),
        _pt(0.55, 0.21, w, h),
    ]
    _fill_shaded_polygon(canvas, mane_pts, effects.darker(gold, 0.24), lift=0.14, shadow=0.48)

    # Carved diagonal mane ridges catching golden highlights.
    mane_grooves = (
        (_pt(0.59, 0.24, w, h), _pt(0.71, 0.30, w, h)),
        (_pt(0.62, 0.34, w, h), _pt(0.75, 0.41, w, h)),
        (_pt(0.64, 0.44, w, h), _pt(0.76, 0.51, w, h)),
        (_pt(0.65, 0.55, w, h), _pt(0.75, 0.61, w, h)),
    )
    gw = max(2, int(w * 0.011))
    for p1, p2 in mane_grooves:
        _draw_capsule(canvas, (p1[0], p1[1] + gw * 0.8), (p2[0], p2[1] + gw * 0.8), gw * 0.55, effects.darker(gold, 0.54))
        _draw_capsule(canvas, p1, p2, gw * 0.45, effects.lighter(gold, 0.32))

    # Inner ear shadow triangle.
    ear_inner = [_pt(0.49, 0.19, w, h), _pt(0.525, 0.135, w, h), _pt(0.54, 0.20, w, h)]
    pygame.draw.polygon(canvas, effects.darker(gold, 0.42), ear_inner)

    # Sculpted neck muscle highlight.
    neck_hi = _sample_bezier(_pt(0.43, 0.71, w, h), _pt(0.43, 0.60, w, h), _pt(0.49, 0.49, w, h), _pt(0.53, 0.38, w, h), 10)
    for i in range(len(neck_hi) - 1):
        _draw_capsule(canvas, neck_hi[i], neck_hi[i + 1], max(1.5, w * 0.012), (*effects.lighter(gold, 0.50), 115))

    # Sculpted eye, brow notch, and nostril.
    eye_pos = _ipt(0.44, 0.31, w, h)
    pygame.draw.circle(canvas, effects.darker(gold, 0.64), eye_pos, max(3, int(w * 0.020)))
    pygame.draw.circle(
        canvas,
        effects.lighter(gold, 0.75),
        (eye_pos[0] - max(1, w // 140), eye_pos[1] - max(1, w // 140)),
        max(1, int(w * 0.008)),
    )

    nostril = _ipt(0.315, 0.425, w, h)
    pygame.draw.ellipse(
        canvas,
        effects.darker(gold, 0.60),
        (nostril[0] - int(w * 0.016), nostril[1] - int(h * 0.010), int(w * 0.030), int(h * 0.018)),
    )

    # Crisp top-left edge catchlight along forehead and ear.
    rim_pts = [muzzle_tip, _pt(0.35, 0.32, w, h), forehead, ear_base, ear_tip]
    for i in range(len(rim_pts) - 1):
        _draw_capsule(canvas, rim_pts[i], rim_pts[i + 1], max(1.2, w * 0.007), (*effects.lighter(gold, 0.76), 180))

    # Sleeker, classic Staunton proportions for the turned pedestal base.
    _draw_turned_base(canvas, w * 0.56, h * 0.87, w * 0.43, h * 0.145, gold)


# ---------------------------------------------------------------------------
# 4. ROCK PAPER SCISSORS: three stylised hands with real finger shapes
# ---------------------------------------------------------------------------


def _draw_hand_paper(canvas, cx, cy, scale, colour):
    """Draw a sculpted open Paper hand with organic palm and 5 tapered fingers."""
    # Four organically spaced, gently tapered fingers (index, middle, ring, pinky).
    fingers = (
        ((-0.24, -0.02), (-0.30, -0.58), 0.088, 0.072),  # Index
        ((-0.07, -0.06), (-0.08, -0.68), 0.090, 0.074),  # Middle (tallest)
        ((0.10, -0.04), (0.14, -0.61), 0.086, 0.070),    # Ring
        ((0.25, 0.05), (0.34, -0.44), 0.076, 0.062),     # Pinky
    )
    for (bx, by), (tx, ty), r1, r2 in fingers:
        p1 = (cx + bx * scale, cy + by * scale)
        p2 = (cx + tx * scale, cy + ty * scale)
        _draw_tapered_capsule(
            canvas,
            (p1[0] + scale * 0.022, p1[1] + scale * 0.025),
            (p2[0] + scale * 0.022, p2[1] + scale * 0.025),
            r1 * scale,
            r2 * scale,
            (*effects.darker(colour, 0.50), 90),
        )
        _draw_shaded_capsule(canvas, p1, p2, r1 * scale, colour, r2=r2 * scale, highlight=0.28)

    # Organic rounded palm + smoothly tapered wrist (built from Bezier contours).
    palm_outline = []
    palm_outline += _sample_bezier(
        (cx - scale * 0.18, cy + scale * 0.46),
        (cx - scale * 0.28, cy + scale * 0.34),
        (cx - scale * 0.36, cy + scale * 0.14),
        (cx - scale * 0.33, cy - scale * 0.06),
        10,
    )
    palm_outline += _sample_bezier(
        (cx - scale * 0.33, cy - scale * 0.06),
        (cx - scale * 0.12, cy - scale * 0.14),
        (cx + scale * 0.14, cy - scale * 0.12),
        (cx + scale * 0.32, cy + scale * 0.02),
        10,
    )
    palm_outline += _sample_bezier(
        (cx + scale * 0.32, cy + scale * 0.02),
        (cx + scale * 0.36, cy + scale * 0.20),
        (cx + scale * 0.28, cy + scale * 0.36),
        (cx + scale * 0.17, cy + scale * 0.46),
        10,
    )
    palm_outline += _sample_bezier(
        (cx + scale * 0.17, cy + scale * 0.46),
        (cx + scale * 0.06, cy + scale * 0.50),
        (cx - scale * 0.06, cy + scale * 0.50),
        (cx - scale * 0.18, cy + scale * 0.46),
        6,
    )
    _fill_shaded_polygon(canvas, palm_outline, colour, lift=0.24, shadow=0.34)

    # Opposable thumb curving naturally out from the lower-left palm pad.
    t_base = (cx - scale * 0.25, cy + scale * 0.24)
    t_mid = (cx - scale * 0.42, cy + scale * 0.10)
    t_tip = (cx - scale * 0.56, cy - scale * 0.06)
    _draw_shaded_capsule(canvas, t_base, t_mid, scale * 0.106, effects.darker(colour, 0.03), r2=scale * 0.090, highlight=0.22)
    _draw_shaded_capsule(canvas, t_mid, t_tip, scale * 0.088, colour, r2=scale * 0.072, highlight=0.26)

    # Very subtle palm hollow crease for organic form (never harsh).
    crease = _sample_bezier(
        (cx - scale * 0.15, cy + scale * 0.09),
        (cx - scale * 0.01, cy + scale * 0.06),
        (cx + scale * 0.12, cy + scale * 0.10),
        (cx + scale * 0.21, cy + scale * 0.17),
        10,
    )
    crease_layer = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    for i in range(len(crease) - 1):
        _draw_capsule(crease_layer, crease[i], crease[i + 1], max(1.0, scale * 0.012), (*effects.darker(colour, 0.30), 34))
    canvas.blit(crease_layer, (0, 0))


def _draw_hand_rock(canvas, cx, cy, scale, colour):
    """Draw a sculpted clenched Rock fist with rounded palm, 4 knuckles, and thumb."""
    # Smoothly rounded fist volume (no sharp corners).
    fist_poly = _rounded_polygon_points(
        [
            (cx - scale * 0.38, cy - scale * 0.26),
            (cx + scale * 0.36, cy - scale * 0.26),
            (cx + scale * 0.39, cy + scale * 0.26),
            (cx + scale * 0.18, cy + scale * 0.40),
            (cx - scale * 0.22, cy + scale * 0.40),
            (cx - scale * 0.40, cy + scale * 0.22),
        ],
        corner_frac=0.30,
        arc_steps=6,
    )
    _fill_shaded_polygon(canvas, fist_poly, effects.darker(colour, 0.14), lift=0.30, shadow=0.40)

    # Four distinct curled fingers across the top-front, arched slightly like real knuckles.
    curled = (
        (-0.26, -0.25, -0.26, 0.06, 0.112),  # Index
        (-0.08, -0.31, -0.07, 0.08, 0.116),  # Middle (highest)
        (0.11, -0.27, 0.12, 0.08, 0.110),    # Ring
        (0.28, -0.19, 0.29, 0.09, 0.096),    # Pinky
    )
    for x1, y1, x2, y2, r in curled:
        p1 = (cx + x1 * scale, cy + y1 * scale)
        p2 = (cx + x2 * scale, cy + y2 * scale)
        _draw_capsule(
            canvas,
            (p1[0] + scale * 0.032, p1[1] + scale * 0.045),
            (p2[0] + scale * 0.032, p2[1] + scale * 0.045),
            r * scale,
            (*effects.darker(colour, 0.62), 140),
        )
        _draw_shaded_capsule(canvas, p1, p2, r * scale, colour, r2=r * 0.94 * scale, highlight=0.44)

    # Curved opposable thumb wrapping cleanly from the left across the front knuckles.
    th0 = (cx - scale * 0.34, cy + scale * 0.22)
    th1 = (cx - scale * 0.16, cy + scale * 0.14)
    th2 = (cx + scale * 0.12, cy + scale * 0.08)
    th_sh = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    _draw_tapered_capsule(
        th_sh,
        (th0[0] + scale * 0.02, th0[1] + scale * 0.045),
        (th2[0] + scale * 0.02, th2[1] + scale * 0.045),
        scale * 0.118,
        scale * 0.096,
        (*effects.darker(colour, 0.62), 105),
    )
    canvas.blit(th_sh, (0, 0))
    _draw_shaded_capsule(canvas, th0, th1, scale * 0.125, effects.lighter(colour, 0.06), r2=scale * 0.112, highlight=0.44)
    _draw_shaded_capsule(canvas, th1, th2, scale * 0.112, effects.lighter(colour, 0.10), r2=scale * 0.092, highlight=0.48)


def _draw_hand_scissors(canvas, cx, cy, scale, colour):
    """Draw a sculpted Scissors hand with tapered V-fingers and rounded palm."""
    # Two gracefully tapered extended V-fingers (index + middle).
    f_index_base = (cx - scale * 0.17, cy - scale * 0.04)
    f_index_tip = (cx - scale * 0.38, cy - scale * 0.64)
    f_mid_base = (cx + scale * 0.04, cy - scale * 0.07)
    f_mid_tip = (cx + scale * 0.25, cy - scale * 0.66)

    _draw_shaded_capsule(canvas, f_index_base, f_index_tip, scale * 0.098, colour, r2=scale * 0.076, highlight=0.44)
    _draw_shaded_capsule(canvas, f_mid_base, f_mid_tip, scale * 0.098, colour, r2=scale * 0.076, highlight=0.40)

    # Smooth organic palm contour (rounded corners, no boxy angles).
    palm_poly = _rounded_polygon_points(
        [
            (cx - scale * 0.33, cy - scale * 0.06),
            (cx + scale * 0.31, cy - scale * 0.06),
            (cx + scale * 0.38, cy + scale * 0.22),
            (cx + scale * 0.20, cy + scale * 0.43),
            (cx - scale * 0.21, cy + scale * 0.43),
            (cx - scale * 0.36, cy + scale * 0.20),
        ],
        corner_frac=0.32,
        arc_steps=6,
    )
    _fill_shaded_polygon(canvas, palm_poly, colour, lift=0.34, shadow=0.38)

    # Curled ring and pinky fingers tucked cleanly against the right palm.
    for ox, oy, rad in ((0.14, 0.07, 0.102), (0.29, 0.14, 0.088)):
        p1 = (cx + ox * scale, cy + (oy - 0.08) * scale)
        p2 = (cx + ox * scale, cy + (oy + 0.10) * scale)
        _draw_capsule(
            canvas,
            (p1[0] + scale * 0.025, p1[1] + scale * 0.035),
            (p2[0] + scale * 0.025, p2[1] + scale * 0.035),
            rad * scale,
            (*effects.darker(colour, 0.60), 140),
        )
        _draw_shaded_capsule(canvas, p1, p2, rad * scale, effects.darker(colour, 0.08), r2=rad * 0.92 * scale, highlight=0.36)

    # Curved thumb folding naturally over the tucked fingers.
    t0 = (cx - scale * 0.31, cy + scale * 0.20)
    t1 = (cx - scale * 0.10, cy + scale * 0.13)
    t2 = (cx + scale * 0.14, cy + scale * 0.10)
    t_sh = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
    _draw_tapered_capsule(
        t_sh,
        (t0[0] + scale * 0.02, t0[1] + scale * 0.042),
        (t2[0] + scale * 0.02, t2[1] + scale * 0.042),
        scale * 0.104,
        scale * 0.086,
        (*effects.darker(colour, 0.60), 105),
    )
    canvas.blit(t_sh, (0, 0))
    _draw_shaded_capsule(canvas, t0, t1, scale * 0.108, effects.lighter(colour, 0.08), r2=scale * 0.098, highlight=0.45)
    _draw_shaded_capsule(canvas, t1, t2, scale * 0.098, effects.lighter(colour, 0.12), r2=scale * 0.082, highlight=0.48)


def _art_rps(canvas):
    """Draw Rock Paper Scissors: three stylised hands with real finger shapes."""
    w, h = canvas.get_size()
    magenta = theme.GAME_INFO["rps"]["accent"]
    cyan = (0, 217, 255)
    pearl = (232, 238, 250)
    violet = (137, 87, 255)

    # Clean triad drop shadows (drawn before any hands or rings).
    def draw_hand_shadows(s, sw, sh, col):
        pygame.draw.circle(s, col, _ipt(0.50, 0.33, sw, sh), int(sw * 0.20))
        pygame.draw.circle(s, col, _ipt(0.27, 0.69, sw, sh), int(sw * 0.18))
        pygame.draw.circle(s, col, _ipt(0.72, 0.65, sw, sh), int(sw * 0.19))

    _blit_blurred_shadow(canvas, draw_hand_shadows, offset=(w * 0.032, h * 0.048), blur=max(9, w // 20), alpha=135)

    # Delicate circular triad guide ring tying the three hands together.
    ring_layer = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.aacircle(ring_layer, (*violet, 82), _ipt(0.50, 0.55, w, h), int(w * 0.28), width=max(2, w // 85))
    canvas.blit(ring_layer, (0, 0))

    # 1. Paper (top-center, sculpted pearl-ivory open hand).
    _draw_hand_paper(canvas, w * 0.50, h * 0.37, w * 0.36, pearl)

    # 2. Rock (bottom-left, sculpted cyan fist tilted gently inward).
    rock_box = int(round(w * 0.52))
    rock_surf = pygame.Surface((rock_box, rock_box), pygame.SRCALPHA)
    _draw_hand_rock(rock_surf, rock_box * 0.5, rock_box * 0.54, rock_box * 0.68, cyan)
    rock_rot = pygame.transform.rotozoom(rock_surf, -10, 1.0)
    canvas.blit(rock_rot, rock_rot.get_rect(center=_ipt(0.27, 0.69, w, h)))

    # 3. Scissors (bottom-right, sculpted magenta V-hand tilted gracefully).
    scis_box = int(round(w * 0.56))
    scis_surf = pygame.Surface((scis_box, scis_box), pygame.SRCALPHA)
    _draw_hand_scissors(scis_surf, scis_box * 0.5, scis_box * 0.58, scis_box * 0.66, magenta)
    scis_rot = pygame.transform.rotozoom(scis_surf, -9, 1.0)
    canvas.blit(scis_rot, scis_rot.get_rect(center=_ipt(0.72, 0.64, w, h)))


# ---------------------------------------------------------------------------
# 5. CONNECT FOUR: a board seen slightly from the side with discs, one falling
# ---------------------------------------------------------------------------


def _art_connect_four(canvas):
    """Draw Connect Four: a 3/4 perspective board with seated discs and one falling."""
    w, h = canvas.get_size()
    cobalt = theme.GAME_INFO["connect_four"]["accent"]
    cyan = (0, 217, 255)
    magenta = (255, 64, 141)

    # Clean ground shadow under the standing frame.
    def draw_c4_shadow(s, sw, sh, col):
        pygame.draw.ellipse(s, col, (int(sw * 0.10), int(sh * 0.78), int(sw * 0.80), int(sh * 0.14)))

    _blit_blurred_shadow(canvas, draw_c4_shadow, offset=(w * 0.025, h * 0.03), blur=max(8, w // 22), alpha=155)

    # 3/4 perspective board geometry: front face tapers gently toward the right.
    tl = _pt(0.14, 0.32, w, h)
    tr = _pt(0.78, 0.36, w, h)
    br = _pt(0.78, 0.82, w, h)
    bl = _pt(0.14, 0.84, w, h)

    side_dx = w * 0.082
    side_dy = -h * 0.022
    tr_back = (tr[0] + side_dx, tr[1] + side_dy)
    br_back = (br[0] + side_dx, br[1] + side_dy * 0.55)
    tl_back = (tl[0] + side_dx * 0.80, tl[1] + side_dy)

    # Sleek standing side feet anchoring the board to the tabletop.
    left_foot = _rounded_polygon_points(
        [
            _pt(0.08, 0.87, w, h),
            _pt(0.19, 0.86, w, h),
            _pt(0.18, 0.72, w, h),
            _pt(0.11, 0.75, w, h),
        ],
        corner_frac=0.18,
    )
    right_foot = _rounded_polygon_points(
        [
            (br[0] - w * 0.02, br[1] + h * 0.02),
            (br_back[0] + w * 0.04, br_back[1] + h * 0.04),
            (br_back[0] + w * 0.02, br_back[1] - h * 0.10),
            (br[0] - w * 0.02, br[1] - h * 0.09),
        ],
        corner_frac=0.18,
    )
    _fill_shaded_polygon(canvas, left_foot, effects.darker(cobalt, 0.22), lift=0.22, shadow=0.46)
    _fill_shaded_polygon(canvas, right_foot, effects.darker(cobalt, 0.42), lift=0.10, shadow=0.52)

    # Dark interior backing visible through empty slots.
    _fill_shaded_polygon(canvas, [tl, tr, br, bl], (10, 15, 30), lift=0.04, shadow=0.30)

    rows, cols = 4, 5

    def slot_pos(r, c):
        u = (c + 0.5) / cols
        v = (r + 0.5) / rows
        top_x = tl[0] + (tr[0] - tl[0]) * u
        top_y = tl[1] + (tr[1] - tl[1]) * u
        bot_x = bl[0] + (br[0] - bl[0]) * u
        bot_y = bl[1] + (br[1] - bl[1]) * u
        x = top_x + (bot_x - top_x) * v
        y = top_y + (bot_y - top_y) * v
        rx = w * 0.049 * (1.0 - 0.13 * u)
        ry = h * 0.051 * (1.0 - 0.08 * u)
        return x, y, rx, ry

    # Seated discs inside the slots (3-in-a-row cyan diagonal waiting for the 4th!).
    layout = {
        (3, 0): cyan,
        (3, 1): magenta,
        (3, 2): magenta,
        (3, 3): cyan,
        (3, 4): magenta,
        (2, 1): cyan,
        (2, 2): magenta,
        (2, 3): magenta,
        (1, 2): cyan,
    }
    for (r, c), disc_col in layout.items():
        sx, sy, rx, ry = slot_pos(r, c)
        piece = _disc_no_shadow(max(4, int(round(max(rx, ry) * 1.06))), disc_col)
        pw, ph = piece.get_size()
        squashed = pygame.transform.smoothscale(piece, (max(4, int(round(pw * (rx / max(rx, ry))))), ph))
        canvas.blit(squashed, squashed.get_rect(center=(int(round(sx)), int(round(sy)))))

    # Build the front perforated cobalt bezel on a separate layer.
    bezel = pygame.Surface((w, h), pygame.SRCALPHA)
    _fill_shaded_polygon(bezel, [tl, tr, br, bl], cobalt, lift=0.36, shadow=0.32)

    hole_mask = pygame.Surface((w, h), pygame.SRCALPHA)
    hole_mask.fill((255, 255, 255, 255))
    for r in range(rows):
        for c in range(cols):
            sx, sy, rx, ry = slot_pos(r, c)
            pygame.draw.ellipse(
                hole_mask,
                (0, 0, 0, 0),
                (int(round(sx - rx)), int(round(sy - ry)), int(round(rx * 2)), int(round(ry * 2))),
            )
    bezel.blit(hole_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    # Tactile 3D bevel rims around every circular cutout.
    for r in range(rows):
        for c in range(cols):
            sx, sy, rx, ry = slot_pos(r, c)
            rect = pygame.Rect(int(round(sx - rx)), int(round(sy - ry)), int(round(rx * 2)), int(round(ry * 2)))
            pygame.draw.ellipse(bezel, (*effects.lighter(cobalt, 0.45), 155), rect.move(1, 1), width=max(2, w // 140))
            pygame.draw.ellipse(bezel, (*effects.darker(cobalt, 0.58), 205), rect, width=max(2, w // 125))

    # Top ledge and right extruded casing wall.
    _fill_shaded_polygon(canvas, [tl, tr, tr_back, tl_back], effects.lighter(cobalt, 0.16), lift=0.45, shadow=0.18)
    _fill_shaded_polygon(canvas, [tr, tr_back, br_back, br], effects.darker(cobalt, 0.36), lift=0.12, shadow=0.48)

    # Dark slot groove carved along the top rim where discs drop in.
    slot_a = (tl[0] + side_dx * 0.36, tl[1] + side_dy * 0.46)
    slot_b = (tr[0] + side_dx * 0.40, tr[1] + side_dy * 0.46)
    _draw_capsule(canvas, slot_a, slot_b, max(2, w * 0.011), (10, 16, 32))

    # Falling cyan disc dropping neatly into column 3 with crisp vertical motion trails.
    fall_x, _fy, fall_rx, fall_ry = slot_pos(0, 3)
    fall_y = h * 0.24
    # Three sleek vertical speed streaks trailing above the falling disc.
    streak_specs = (
        (-fall_rx * 0.55, h * 0.065, h * 0.135, 110),
        (0.0, h * 0.075, h * 0.165, 155),
        (fall_rx * 0.55, h * 0.065, h * 0.125, 100),
    )
    for ox, y_start, y_end, alpha_s in streak_specs:
        _draw_tapered_capsule(
            canvas,
            (fall_x + ox, fall_y - y_start),
            (fall_x + ox, fall_y - y_end),
            max(1.8, w * 0.008),
            max(0.8, w * 0.002),
            (*effects.lighter(cyan, 0.52), alpha_s),
        )

    falling_disc = _disc_no_shadow(max(6, int(round(fall_ry * 1.32))), cyan)
    fw, fh = falling_disc.get_size()
    falling_persp = pygame.transform.smoothscale(falling_disc, (max(6, int(round(fw * 0.90))), fh))
    canvas.blit(falling_persp, falling_persp.get_rect(center=(int(round(fall_x)), int(round(fall_y)))))

    # Blit perforated front bezel over the seated discs.
    canvas.blit(bezel, (0, 0))

    # Crisp top-left bevel catchlight on the front cobalt frame.
    _draw_capsule(canvas, tl, tr, max(1.5, w * 0.006), (*effects.lighter(cobalt, 0.58), 165))
    _draw_capsule(canvas, tl, bl, max(1.5, w * 0.006), (*effects.lighter(cobalt, 0.44), 130))


# ---------------------------------------------------------------------------
# 6. SNAKES AND LADDERS: a tilted mini board with a ladder, a snake and a die
# ---------------------------------------------------------------------------


def _draw_iso_die(canvas, cx, cy, size, ivory):
    """Draw a sculpted 3-face isometric die with softly rounded faces and recessed pips."""
    r = size * 0.52
    dx = r * 0.866
    dy = r * 0.48
    v_top = (cx, cy - r * 0.96)
    v_tr = (cx + dx, cy - dy)
    v_br = (cx + dx, cy + dy)
    v_bot = (cx, cy + r * 0.96)
    v_bl = (cx - dx, cy + dy)
    v_tl = (cx - dx, cy - dy)
    v_mid = (cx, cy)

    # Outer rounded hexagonal silhouette for smooth machined die corners.
    outer_hex = _rounded_polygon_points([v_top, v_tr, v_br, v_bot, v_bl, v_tl], corner_frac=0.14, arc_steps=4)
    _fill_shaded_polygon(canvas, outer_hex, effects.darker(ivory, 0.16), lift=0.22, shadow=0.32)

    # Three subtly inset rounded faces so the edges read as soft chamfers.
    def inset_quad(quad, amt=0.05):
        mx = sum(p[0] for p in quad) / 4.0
        my = sum(p[1] for p in quad) / 4.0
        shrunk = [(p[0] + (mx - p[0]) * amt, p[1] + (my - p[1]) * amt) for p in quad]
        return _rounded_polygon_points(shrunk, corner_frac=0.14, arc_steps=4)

    _fill_shaded_polygon(canvas, inset_quad([v_top, v_tr, v_mid, v_tl], 0.03), ivory, lift=0.25, shadow=0.10)
    _fill_shaded_polygon(canvas, inset_quad([v_tl, v_mid, v_bot, v_bl], 0.03), effects.darker(ivory, 0.13), lift=0.12, shadow=0.22)
    _fill_shaded_polygon(canvas, inset_quad([v_mid, v_tr, v_br, v_bot], 0.03), effects.darker(ivory, 0.30), lift=0.05, shadow=0.28)

    # Crisp specular ridge along the top-left chamfer seams.
    edge_w = max(1.5, size * 0.020)
    _draw_capsule(canvas, v_tl, v_mid, edge_w, effects.lighter(ivory, 0.45))
    _draw_capsule(canvas, v_mid, v_tr, edge_w * 0.8, effects.lighter(ivory, 0.25))

    pip_col = (24, 34, 58)
    pip_rim = (255, 255, 255, 110)

    def draw_pips(origin, u_vec, v_vec, coords, rx, ry):
        for u, v in coords:
            px = origin[0] + u_vec[0] * u + v_vec[0] * v
            py = origin[1] + u_vec[1] * u + v_vec[1] * v
            w_p = max(2, int(round(rx * 2)))
            h_p = max(2, int(round(ry * 2)))
            # Subtle bottom-right highlight rim gives each pip a carved recessed feel.
            pygame.draw.ellipse(canvas, pip_rim, (int(round(px - rx + 1)), int(round(py - ry + 1)), w_p, h_p))
            pygame.draw.ellipse(canvas, pip_col, (int(round(px - rx)), int(round(py - ry)), w_p, h_p))

    u_top = (v_tr[0] - v_top[0], v_tr[1] - v_top[1])
    v_top_vec = (v_tl[0] - v_top[0], v_tl[1] - v_top[1])
    draw_pips(v_top, u_top, v_top_vec, ((0.27, 0.27), (0.73, 0.27), (0.50, 0.50), (0.27, 0.73), (0.73, 0.73)), r * 0.105, r * 0.064)

    u_left = (v_mid[0] - v_tl[0], v_mid[1] - v_tl[1])
    v_left = (v_bl[0] - v_tl[0], v_bl[1] - v_tl[1])
    draw_pips(v_tl, u_left, v_left, ((0.27, 0.28), (0.50, 0.50), (0.73, 0.72)), r * 0.082, r * 0.102)

    u_right = (v_tr[0] - v_mid[0], v_tr[1] - v_mid[1])
    v_right = (v_bot[0] - v_mid[0], v_bot[1] - v_mid[1])
    draw_pips(v_mid, u_right, v_right, ((0.30, 0.30), (0.70, 0.70)), r * 0.082, r * 0.102)


def _art_snakes_ladders(canvas):
    """Draw Snakes and Ladders: a tilted mini board with a ladder, a snake, and a die."""
    w, h = canvas.get_size()
    emerald = theme.GAME_INFO["snakes_ladders"]["accent"]
    gold = (245, 188, 66)
    ivory = (244, 248, 255)

    p_top = _pt(0.47, 0.13, w, h)
    p_right = _pt(0.89, 0.40, w, h)
    p_bot = _pt(0.45, 0.75, w, h)
    p_left = _pt(0.07, 0.46, w, h)
    slab_h = h * 0.056

    # Clean ground shadow under the tilted slab.
    def draw_board_shadow(s, sw, sh, col):
        pygame.draw.polygon(
            s,
            col,
            [_pt(0.47, 0.15, sw, sh), _pt(0.89, 0.42, sw, sh), _pt(0.45, 0.77, sw, sh), _pt(0.07, 0.48, sw, sh)],
        )

    _blit_blurred_shadow(canvas, draw_board_shadow, offset=(w * 0.025, h * 0.072), blur=max(8, w // 22), alpha=150)

    # Extruded board slab edges.
    pygame.draw.polygon(
        canvas,
        (28, 39, 62),
        [p_left, p_bot, (p_bot[0], p_bot[1] + slab_h), (p_left[0], p_left[1] + slab_h)],
    )
    pygame.draw.polygon(
        canvas,
        (16, 23, 38),
        [p_bot, p_right, (p_right[0], p_right[1] + slab_h), (p_bot[0], p_bot[1] + slab_h)],
    )

    def tile_pt(u, v):
        top_x = p_top[0] + (p_right[0] - p_top[0]) * u
        top_y = p_top[1] + (p_right[1] - p_top[1]) * u
        bot_x = p_left[0] + (p_bot[0] - p_left[0]) * u
        bot_y = p_left[1] + (p_bot[1] - p_left[1]) * u
        return (top_x + (bot_x - top_x) * v, top_y + (bot_y - top_y) * v)

    # Alternating shaded board squares (4 x 4) with warm gold finish square at top.
    for row in range(4):
        for col in range(4):
            u0, u1 = col / 4.0, (col + 1) / 4.0
            v0, v1 = row / 4.0, (row + 1) / 4.0
            quad = [tile_pt(u0, v0), tile_pt(u1, v0), tile_pt(u1, v1), tile_pt(u0, v1)]
            if row == 0 and col == 0:
                tile_col = effects.mix((52, 74, 96), gold, 0.52)
            elif (row + col) % 2 == 0:
                tile_col = (46, 65, 90)
            else:
                tile_col = (26, 37, 58)
            _fill_shaded_polygon(canvas, quad, tile_col, lift=0.16, shadow=0.18)
            pygame.draw.polygon(canvas, (68, 92, 126), quad, width=max(1, w // 220))

    pygame.draw.polygon(canvas, (98, 128, 168), [p_top, p_right, p_bot, p_left], width=max(2, w // 140))

    # 3D Golden Wooden Ladder climbing diagonally up the left-middle.
    rail_l_bot = tile_pt(0.14, 0.84)
    rail_l_top = tile_pt(0.28, 0.14)
    rail_r_bot = tile_pt(0.32, 0.88)
    rail_r_top = tile_pt(0.46, 0.18)
    rail_r = max(2.2, w * 0.016)

    sh_off = (w * 0.022, h * 0.028)
    _draw_capsule(canvas, (rail_l_bot[0] + sh_off[0], rail_l_bot[1] + sh_off[1]), (rail_l_top[0] + sh_off[0], rail_l_top[1] + sh_off[1]), rail_r, (0, 0, 0, 95))
    _draw_capsule(canvas, (rail_r_bot[0] + sh_off[0], rail_r_bot[1] + sh_off[1]), (rail_r_top[0] + sh_off[0], rail_r_top[1] + sh_off[1]), rail_r, (0, 0, 0, 95))

    for i in range(5):
        t = 0.14 + i * 0.18
        p1 = (rail_l_bot[0] + (rail_l_top[0] - rail_l_bot[0]) * t, rail_l_bot[1] + (rail_l_top[1] - rail_l_bot[1]) * t)
        p2 = (rail_r_bot[0] + (rail_r_top[0] - rail_r_bot[0]) * t, rail_r_bot[1] + (rail_r_top[1] - rail_r_bot[1]) * t)
        _draw_capsule(canvas, (p1[0] + sh_off[0] * 0.7, p1[1] + sh_off[1] * 0.7), (p2[0] + sh_off[0] * 0.7, p2[1] + sh_off[1] * 0.7), rail_r * 0.65, (0, 0, 0, 85))
        _draw_shaded_capsule(canvas, p1, p2, rail_r * 0.74, effects.lighter(gold, 0.08), highlight=0.46)

    _draw_shaded_capsule(canvas, rail_l_bot, rail_l_top, rail_r, gold, highlight=0.48)
    _draw_shaded_capsule(canvas, rail_r_bot, rail_r_top, rail_r, gold, highlight=0.44)

    # Smooth sculpted Emerald Snake built with dense spline samples (silky tube, no beading).
    s_curve = _sample_bezier(
        tile_pt(0.60, 0.18),
        tile_pt(0.92, 0.25),
        tile_pt(0.36, 0.48),
        tile_pt(0.75, 0.56),
        steps=44,
    ) + _sample_bezier(
        tile_pt(0.75, 0.56),
        tile_pt(0.93, 0.60),
        tile_pt(0.64, 0.74),
        tile_pt(0.47, 0.80),
        steps=32,
    )[1:]

    total = len(s_curve)
    radii = [w * (0.038 * (1.0 - 0.66 * (i / max(1, total - 1))) + 0.009) for i in range(total)]

    # Soft cast shadow beneath the snake's coils.
    sh_snake = pygame.Surface((w, h), pygame.SRCALPHA)
    for i in range(total - 1):
        p1, p2 = s_curve[i], s_curve[i + 1]
        _draw_tapered_capsule(
            sh_snake,
            (p1[0] + w * 0.018, p1[1] + h * 0.026),
            (p2[0] + w * 0.018, p2[1] + h * 0.026),
            radii[i],
            radii[i + 1],
            (0, 0, 0, 95),
        )
    sh_snake = pygame.transform.box_blur(sh_snake, max(2, w // 68), repeat_edge_pixels=False)
    canvas.blit(sh_snake, (0, 0))

    # Draw smooth shaded tube in 3 continuous passes: deep underside, mid emerald body, dorsal highlight.
    dark_belly = effects.darker(emerald, 0.46)
    hi_ridge = effects.lighter(emerald, 0.56)
    stripe_col = effects.darker(emerald, 0.26)

    for i in range(total - 2, -1, -1):
        p1, p2 = s_curve[i], s_curve[i + 1]
        r1, r2 = radii[i], radii[i + 1]
        _draw_tapered_capsule(
            canvas,
            (p1[0] + r1 * 0.14, p1[1] + r1 * 0.18),
            (p2[0] + r2 * 0.14, p2[1] + r2 * 0.18),
            r1,
            r2,
            dark_belly,
        )
        _draw_tapered_capsule(canvas, p1, p2, r1 * 0.92, r2 * 0.92, emerald)

    # Subtle rhythmic emerald scale bands along the back.
    for i in range(4, total - 8, 7):
        px, py = s_curve[i]
        r = radii[i]
        pygame.draw.circle(canvas, stripe_col, (int(round(px)), int(round(py))), max(1, int(round(r * 0.58))))

    # Continuous glossy top-left specular ribbon along the spine.
    for i in range(total - 2, 0, -1):
        p1, p2 = s_curve[i], s_curve[i + 1]
        r1, r2 = radii[i], radii[i + 1]
        _draw_tapered_capsule(
            canvas,
            (p1[0] - r1 * 0.28, p1[1] - r1 * 0.30),
            (p2[0] - r2 * 0.28, p2[1] - r2 * 0.30),
            max(1.0, r1 * 0.30),
            max(1.0, r2 * 0.30),
            hi_ridge,
        )

    # Sleek sculpted serpent head + tiny forked magenta tongue + refined golden eyes.
    hx, hy = s_curve[0]
    head_r = w * 0.048
    tongue_base = (hx - head_r * 0.85, hy - head_r * 0.12)
    tongue_mid = (hx - head_r * 1.50, hy - head_r * 0.24)
    _draw_capsule(canvas, tongue_base, tongue_mid, max(1.0, w * 0.0055), (255, 64, 141))
    _draw_capsule(canvas, tongue_mid, (tongue_mid[0] - head_r * 0.40, tongue_mid[1] - head_r * 0.28), max(1.0, w * 0.0045), (255, 64, 141))
    _draw_capsule(canvas, tongue_mid, (tongue_mid[0] - head_r * 0.40, tongue_mid[1] + head_r * 0.20), max(1.0, w * 0.0045), (255, 64, 141))

    # Tapered oval serpent head facing slightly left.
    _draw_shaded_capsule(
        canvas,
        (hx + head_r * 0.18, hy + head_r * 0.06),
        (hx - head_r * 0.56, hy - head_r * 0.10),
        head_r * 0.96,
        emerald,
        r2=head_r * 0.68,
        highlight=0.45,
    )
    eye_r = max(2, int(round(head_r * 0.23)))
    for ex_off, ey_off in ((-0.26, -0.30), (0.06, -0.38)):
        ex = int(round(hx + head_r * ex_off))
        ey = int(round(hy + head_r * ey_off))
        pygame.draw.circle(canvas, (255, 232, 138), (ex, ey), eye_r)
        pygame.draw.circle(canvas, (14, 22, 36), (ex - max(1, eye_r // 3), ey), max(1, int(eye_r * 0.55)))

    # 3D Sculpted Ivory Die resting dynamically at the lower-right foreground.
    die_cx, die_cy = _pt(0.76, 0.72, w, h)
    die_size = w * 0.30
    _blit_blurred_shadow(
        canvas,
        lambda s, sw, sh, col: pygame.draw.ellipse(s, col, (int(sw * 0.60), int(sh * 0.75), int(sw * 0.32), int(sh * 0.15))),
        offset=(w * 0.02, h * 0.03),
        blur=max(6, w // 28),
        alpha=160,
    )
    _draw_iso_die(canvas, die_cx, die_cy, die_size, ivory)


# ---------------------------------------------------------------------------
# Fallback artwork for custom/test game modules
# ---------------------------------------------------------------------------


def _art_fallback(canvas, accent):
    """Draw a generic dimensional game token for unknown module names."""
    w, h = canvas.get_size()
    piece = effects.disc(int(w * 0.30), accent, rings=True)
    canvas.blit(piece, piece.get_rect(center=(w // 2, h // 2)))


_ART_BUILDERS = {
    "tictactoe": _art_tictactoe,
    "draughts": _art_draughts,
    "chess_game": _art_chess,
    "rps": _art_rps,
    "connect_four": _art_connect_four,
    "snakes_ladders": _art_snakes_ladders,
}


def draw_art(module_name, size):
    """Return a cached transparent Surface of studio-lit artwork for module_name.

    ``size`` may be an integer (square size x size) or a (width, height) tuple.
    """
    key_name = module_name.rsplit(".", 1)[-1] if isinstance(module_name, str) else ""
    out_w, out_h = _normalize_size(size)
    cache_key = (key_name, out_w, out_h)
    cached = _ART_CACHE.get(cache_key)
    if cached is not None:
        return cached

    # Render at 2x resolution and smoothscale down for crisp anti-aliased edges.
    scale = 2
    hi_w = out_w * scale
    hi_h = out_h * scale
    hi_canvas = pygame.Surface((hi_w, hi_h), pygame.SRCALPHA)

    builder = _ART_BUILDERS.get(key_name)
    if builder is not None:
        builder(hi_canvas)
    else:
        info = theme.game_info(key_name)
        _art_fallback(hi_canvas, info["accent"])

    final_surface = pygame.transform.smoothscale(hi_canvas, (out_w, out_h))

    if len(_ART_CACHE) >= MAX_CACHE_SIZE:
        oldest_key = next(iter(_ART_CACHE))
        del _ART_CACHE[oldest_key]
    _ART_CACHE[cache_key] = final_surface
    return final_surface
