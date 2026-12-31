"""Shaded drawing helpers and colour utilities for Game Hub.

Every surface-creating helper caches its result in a bounded dictionary and
returns a shared ``pygame.Surface`` that callers must **not** modify.
Sizes are real pixels (use ``view.u``); only ``draw_card`` takes a design rectangle.
All functions work without an active display window (no ``convert_alpha``).
"""

import math
import pygame
import view

# Maximum number of cached rendered surfaces before evicting the oldest entry.
MAX_CACHE_SIZE = 256

# Shared cache of rendered surfaces keyed by normalized arguments.
_CACHE = {}

# Tiny permanent cache for colour-independent unit light maps, keyed by (kind, map size).
_LIGHT_MAPS = {}

# Shared top-left-front studio light direction (unit vector) and half-vector.
_LIGHT_DIR = (-0.52, -0.56, 0.645)
_HALF_DIR = (-0.287, -0.309, 0.907)


def clear_cache():
    """Remove all cached surfaces from the effects cache."""
    _CACHE.clear()


def _map_size(n):
    """Return the light-map size for this window, so big pieces never use an enlarged map."""
    return n * math.ceil(view.scale)


def _clamp_byte(value):
    """Clamp a number into an integer colour channel in 0..255."""
    return max(0, min(255, int(round(value))))


def _clamp_unit(value):
    """Clamp a number into a float in 0.0..1.0."""
    return max(0.0, min(1.0, float(value)))


def _rgb(colour):
    """Normalize any RGB/RGBA colour sequence into a hashable 3-int tuple."""
    return (_clamp_byte(colour[0]), _clamp_byte(colour[1]), _clamp_byte(colour[2]))


def _rgba(colour):
    """Normalize an RGB or RGBA colour into a hashable 4-int tuple."""
    r, g, b = _rgb(colour)
    a = _clamp_byte(colour[3]) if len(colour) >= 4 else 255
    return (r, g, b, a)


def _cache_get(key):
    """Look up a key in the bounded cache, or return None if absent."""
    return _CACHE.get(key)


def _cache_put(key, value):
    """Store a surface in the bounded cache, evicting the oldest if full."""
    if key not in _CACHE and len(_CACHE) >= MAX_CACHE_SIZE:
        oldest_key = next(iter(_CACHE))
        del _CACHE[oldest_key]
    _CACHE[key] = value
    return value


def mix(a, b, t):
    """Blend RGB colour ``a`` toward RGB colour ``b`` by fraction ``t`` (0..1)."""
    factor = _clamp_unit(t)
    ar, ag, ab = _rgb(a)
    br, bg, bb = _rgb(b)
    return (
        _clamp_byte(ar + (br - ar) * factor),
        _clamp_byte(ag + (bg - ag) * factor),
        _clamp_byte(ab + (bb - ab) * factor),
    )


def lighter(colour, amount):
    """Return a lighter copy of ``colour`` blended toward white by ``amount``."""
    return mix(colour, (255, 255, 255), amount)


def darker(colour, amount):
    """Return a darker copy of ``colour`` blended toward black by ``amount``."""
    return mix(colour, (0, 0, 0), amount)


def _rounded_mask(size, radius):
    """Build a supersampled anti-aliased white rounded-rectangle alpha mask."""
    width, height = size
    # Power-of-two supersampling keeps interior alpha exact (255) under smoothscale.
    scale = 4 if width * height <= 90000 else 2
    big_w = width * scale
    big_h = height * scale
    big_radius = min(radius * scale, min(big_w, big_h) // 2)

    big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
    pygame.draw.rect(big, (255, 255, 255, 255), (0, 0, big_w, big_h), border_radius=big_radius)
    return pygame.transform.smoothscale(big, (width, height))


def _circle_mask(diameter):
    """Build a supersampled anti-aliased white circle alpha mask."""
    scale = 4 if diameter <= 140 else 2
    big_size = diameter * scale
    big = pygame.Surface((big_size, big_size), pygame.SRCALPHA)
    center = big_size // 2
    # Inset by 1 supersampled pixel so the outer AA fringe never touches the edge.
    pygame.draw.circle(big, (255, 255, 255, 255), (center, center), center - 1)
    return pygame.transform.smoothscale(big, (diameter, diameter))


def vertical_gradient(size, top, bottom, radius=0):
    """Return a vertical gradient Surface from ``top`` to ``bottom``.

    Returns a shared cached Surface; callers must not modify it.
    """
    width = max(1, int(size[0]))
    height = max(1, int(size[1]))
    top_rgb = _rgb(top)
    bot_rgb = _rgb(bottom)
    rad = max(0, int(radius))

    key = ("vgrad", width, height, top_rgb, bot_rgb, rad)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    # Draw a 1-pixel wide vertical strip, then stretch horizontally for speed.
    strip = pygame.Surface((1, height), pygame.SRCALPHA)
    denom = max(1, height - 1)
    for y in range(height):
        colour = mix(top_rgb, bot_rgb, y / denom)
        strip.set_at((0, y), (*colour, 255))

    surface = pygame.transform.scale(strip, (width, height))
    if rad > 0:
        mask = _rounded_mask((width, height), rad)
        surface.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    return _cache_put(key, surface)


def soft_shadow(size, radius, blur=16, alpha=120):
    """Return a softly blurred drop-shadow Surface for a rounded rectangle.

    The returned Surface has size ``(w + 2 * blur, h + 2 * blur)`` so the
    blurred shadow fades cleanly to transparent before reaching the edges.
    Returns a shared cached Surface; callers must not modify it.
    """
    width = max(1, int(size[0]))
    height = max(1, int(size[1]))
    rad = max(0, int(radius))
    pad = max(0, int(blur))
    peak_alpha = _clamp_byte(alpha)

    key = ("shadow", width, height, rad, pad, peak_alpha)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    full_w = width + 2 * pad
    full_h = height + 2 * pad

    if pad == 0 or peak_alpha == 0:
        surface = pygame.Surface((full_w, full_h), pygame.SRCALPHA)
        if peak_alpha > 0:
            mask = _rounded_mask((width, height), rad)
            tint = pygame.Surface((width, height), pygame.SRCALPHA)
            tint.fill((0, 0, 0, peak_alpha))
            tint.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            surface.blit(tint, (0, 0))
        return _cache_put(key, surface)

    # Blur at half resolution for large blurs, then smoothscale up for silkiness.
    if pad >= 8 and full_w >= 24 and full_h >= 24:
        small_w = max(4, full_w // 2)
        small_h = max(4, full_h // 2)
        sx = small_w / full_w
        sy = small_h / full_h
        work = pygame.Surface((small_w, small_h), pygame.SRCALPHA)
        inner = pygame.Rect(
            int(round(pad * sx)),
            int(round(pad * sy)),
            max(1, int(round(width * sx))),
            max(1, int(round(height * sy))),
        )
        small_rad = max(0, int(round(rad * min(sx, sy))))
        pygame.draw.rect(work, (0, 0, 0, peak_alpha), inner, border_radius=small_rad)
        step = max(1, int(round(pad * sx / 3.0)))
        for _ in range(3):
            work = pygame.transform.box_blur(work, step, repeat_edge_pixels=False)
        surface = pygame.transform.smoothscale(work, (full_w, full_h))
    else:
        surface = pygame.Surface((full_w, full_h), pygame.SRCALPHA)
        pygame.draw.rect(surface, (0, 0, 0, peak_alpha), (pad, pad, width, height), border_radius=rad)
        step = max(1, pad // 3)
        passes = 3 if pad >= 3 else 1
        for _ in range(passes):
            surface = pygame.transform.box_blur(surface, step, repeat_edge_pixels=False)

    return _cache_put(key, surface)


def blit_shadow(surface, shadow, pos, card, radius):
    """Blit a shadow, leaving out the middle that the solid card (pixel rect) covers anyway."""
    area = shadow.get_rect(topleft=pos)
    hole = card.inflate(-radius, -radius).clip(area)
    for part in (
        (area.left, area.top, area.width, hole.top - area.top),
        (area.left, hole.bottom, area.width, area.bottom - hole.bottom),
        (area.left, hole.top, hole.left - area.left, hole.height),
        (hole.right, hole.top, area.right - hole.right, hole.height),
    ):
        part = pygame.Rect(part)
        surface.blit(shadow, part, part.move(-area.left, -area.top))


def _card_body(size, colour, radius, elevation):
    """Build and cache the shaded body, subtle rim, and top highlight of a card."""
    width, height = size
    rgb = _rgb(colour)
    rad = max(0, int(radius))
    elev_key = round(max(0.0, float(elevation)), 2)

    key = ("card_body", width, height, rgb, rad, elev_key)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    # Subtle top-to-bottom sheen simulating soft overhead studio lighting.
    lift = 0.06 + 0.03 * min(elev_key, 2.5)
    top_col = lighter(rgb, lift)
    bot_col = darker(rgb, 0.11)
    body = vertical_gradient((width, height), top_col, bot_col, radius=rad).copy()

    # Supersampled subtle outer rim + delicate top-edge catch-light.
    scale = 4 if width * height <= 90000 else 2
    big_w = width * scale
    big_h = height * scale
    big_rad = min(rad * scale, min(big_w, big_h) // 2)

    # Outer rim border: calm, tactile, never a harsh neon stroke.
    rim_big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
    line = scale * view.u(1)
    rim_col = (*lighter(rgb, 0.22), 86)
    pygame.draw.rect(rim_big, rim_col, (0, 0, big_w, big_h), width=line, border_radius=big_rad)
    rim = pygame.transform.smoothscale(rim_big, (width, height))

    # Crisp thin top specular bevel fading smoothly down the upper corners.
    hi_big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)
    hi_col = (*lighter(rgb, 0.56), 125)
    pygame.draw.rect(
        hi_big,
        hi_col,
        (line, line, max(1, big_w - 2 * line), max(1, big_h - 2 * line)),
        width=line,
        border_radius=max(0, big_rad - line),
    )
    hi = pygame.transform.smoothscale(hi_big, (width, height))

    # Fade the top highlight smoothly so it only graces the top edge and upper bend.
    fade_h = max(4, min(height, max(rad + view.u(6), height // 4)))
    fade_strip = pygame.Surface((1, height), pygame.SRCALPHA)
    for y in range(fade_h):
        t = 1.0 - (y / max(1, fade_h - 1))
        alpha_val = int(round(255 * (t * t)))
        fade_strip.set_at((0, y), (255, 255, 255, alpha_val))
    fade_mask = pygame.transform.scale(fade_strip, (width, height))
    hi.blit(fade_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)

    body.blit(rim, (0, 0))
    body.blit(hi, (0, 0))
    return _cache_put(key, body)


def draw_card(surface, rect, colour, radius=16, elevation=1):
    """Draw a tactile shaded card with shadow, gentle gradient, and top highlight.

    ``rect`` and ``radius`` are in design units.
    """
    if rect[2] <= 0 or rect[3] <= 0:
        return
    r = view.rect(rect)
    radius = view.u(radius)

    elev = max(0.0, float(elevation))
    if elev > 0.0:
        # Broad soft drop shadow shifted gently down-right (light is top-left).
        drop_blur = view.u(max(6, int(round(10 + 8 * elev))))
        drop_alpha = min(215, int(round(95 + 36 * elev)))
        drop_dx = view.u(max(1, int(round(1.8 * elev))))
        drop_dy = view.u(max(2, int(round(4 + 4.0 * elev))))
        drop = soft_shadow((r.width, r.height), radius, blur=drop_blur, alpha=drop_alpha)
        surface.blit(drop, (r.x - drop_blur + drop_dx, r.y - drop_blur + drop_dy))

        # Tighter contact shadow right under the card to ground it on the table.
        contact_blur = view.u(max(3, int(round(4 + 1.5 * elev))))
        contact_alpha = min(185, int(round(95 + 18 * elev)))
        contact_dy = view.u(max(1, int(round(1 + elev))))
        contact = soft_shadow((r.width, r.height), radius, blur=contact_blur, alpha=contact_alpha)
        surface.blit(contact, (r.x - contact_blur, r.y - contact_blur + contact_dy))

    body = _card_body((r.width, r.height), colour, radius, elev)
    surface.blit(body, r.topleft)


def _shade_from_normal(nx, ny, nz, base_ambient, diffuse_gain, spec_scale, grad_bias=0.0):
    """Compute (diffuse_shade, specular) lighting factors for a surface normal."""
    lx, ly, lz = _LIGHT_DIR
    hx, hy, hz = _HALF_DIR

    diffuse = max(0.0, nx * lx + ny * ly + nz * lz)
    # Soft fill + Lambertian shading + gentle bounce light from the lower-right table.
    bounce = max(0.0, nx * 0.50 + ny * 0.62 + nz * 0.12) * (1.0 - nz) * 0.22
    shade = base_ambient + diffuse_gain * (diffuse ** 0.90) + bounce + grad_bias
    shade = max(0.10, min(1.0, shade))

    ndh = max(0.0, nx * hx + ny * hy + nz * hz)
    # Softbox studio reflection: wide satin sheen + gentle highlight, no harsh white dot.
    fresnel = ((1.0 - nz) ** 2.6) * max(0.0, -nx * 0.60 - ny * 0.60 + 0.28) * 0.28
    spec = ((ndh ** 12) * 0.20 + (ndh ** 42) * 0.17) * spec_scale + fresnel
    spec = max(0.0, min(0.50, spec))
    return shade, spec


def _sphere_light_maps():
    """Build and cache reusable square diffuse and specular light maps for spheres."""
    n = _map_size(48)
    cached = _LIGHT_MAPS.get(("sphere", n))
    if cached is not None:
        return cached

    shade_buf = bytearray(n * n * 4)
    spec_buf = bytearray(n * n * 4)
    idx = 0

    for y in range(n):
        ny = (y + 0.5) / n * 2.0 - 1.0
        ny2 = ny * ny
        for x in range(n):
            nx = (x + 0.5) / n * 2.0 - 1.0
            d2 = nx * nx + ny2
            if d2 >= 1.0:
                d = math.sqrt(d2)
                sx, sy, sz = nx / d, ny / d, 0.0
            else:
                sx, sy, sz = nx, ny, math.sqrt(1.0 - d2)

            shade, spec = _shade_from_normal(sx, sy, sz, 0.20, 0.80, 1.0)
            v = _clamp_byte(shade * 255)
            s = _clamp_byte(spec * 255)
            shade_buf[idx] = v
            shade_buf[idx + 1] = v
            shade_buf[idx + 2] = v
            shade_buf[idx + 3] = 255
            spec_buf[idx] = s
            spec_buf[idx + 1] = s
            spec_buf[idx + 2] = s
            spec_buf[idx + 3] = 255
            idx += 4

    shade_surf = pygame.image.frombytes(bytes(shade_buf), (n, n), "RGBA")
    spec_surf = pygame.image.frombytes(bytes(spec_buf), (n, n), "RGBA")
    _LIGHT_MAPS[("sphere", n)] = (shade_surf, spec_surf)
    return shade_surf, spec_surf


def _disc_slope(dist, rings):
    """Return the radial height slope dh/dr for a machined tabletop disc."""
    if rings:
        # Outer rounded chamfer curving down to the table.
        if dist >= 0.88:
            t = min(1.0, (dist - 0.88) / 0.12)
            return -3.4 * (t ** 1.35)
        # Raised outer rim top crest.
        if dist >= 0.80:
            t = (dist - 0.84) / 0.04
            return -0.24 * t
        # Recessed inner wall rising smoothly up to the raised rim.
        if dist >= 0.70:
            t = (dist - 0.70) / 0.10
            return 1.45 * math.sin(math.pi * t)
        # Subtle turned concentric groove in the center dish.
        if 0.45 <= dist <= 0.55:
            t = (dist - 0.45) / 0.10
            return -0.62 * math.sin(2.0 * math.pi * t)
        # Gently domed satin center face.
        return -0.28 * (dist / 0.70)

    # Plain disc: sleek subtle dome with a crisp chamfered outer edge.
    if dist >= 0.87:
        t = min(1.0, (dist - 0.87) / 0.13)
        return -0.35 - 3.3 * (t ** 1.35)
    return -0.35 * (dist / 0.87)


def _disc_light_maps(rings):
    """Build and cache reusable square diffuse and specular light maps for discs."""
    n = _map_size(112)
    map_key = ("disc_rings" if rings else "disc_plain", n)
    cached = _LIGHT_MAPS.get(map_key)
    if cached is not None:
        return cached

    shade_buf = bytearray(n * n * 4)
    spec_buf = bytearray(n * n * 4)
    idx = 0

    for y in range(n):
        py = (y + 0.5) / n * 2.0 - 1.0
        py2 = py * py
        for x in range(n):
            px = (x + 0.5) / n * 2.0 - 1.0
            dist = math.sqrt(px * px + py2)
            clamped_d = min(1.0, dist)
            slope = _disc_slope(clamped_d, rings)

            if dist > 1e-6:
                ux, uy = px / dist, py / dist
                nx = -slope * ux
                ny = -slope * uy
                nz = 1.0
                inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                nx *= inv_len
                ny *= inv_len
                nz *= inv_len
            else:
                nx, ny, nz = 0.0, 0.0, 1.0

            # Overhead top-left softbox falloff across the whole disc surface.
            grad = -0.22 * (px * 0.65 + py * 0.76)
            shade, spec = _shade_from_normal(nx, ny, nz, 0.22, 0.74, 0.88, grad_bias=grad)

            # Soft radial bevel highlight on the upper-left outer rim.
            if 0.86 <= clamped_d <= 0.99:
                rim_dir = max(0.0, (-px * 0.68 - py * 0.73) / max(0.001, clamped_d))
                spec = min(0.52, spec + (rim_dir ** 2.2) * 0.20)

            v = _clamp_byte(shade * 255)
            s = _clamp_byte(spec * 255)
            shade_buf[idx] = v
            shade_buf[idx + 1] = v
            shade_buf[idx + 2] = v
            shade_buf[idx + 3] = 255
            spec_buf[idx] = s
            spec_buf[idx + 1] = s
            spec_buf[idx + 2] = s
            spec_buf[idx + 3] = 255
            idx += 4

    shade_surf = pygame.image.frombytes(bytes(shade_buf), (n, n), "RGBA")
    spec_surf = pygame.image.frombytes(bytes(spec_buf), (n, n), "RGBA")
    _LIGHT_MAPS[map_key] = (shade_surf, spec_surf)
    return shade_surf, spec_surf


def _glow_alpha_map():
    """Build and cache a reusable square smooth radial falloff mask for glows."""
    n = _map_size(64)
    cached = _LIGHT_MAPS.get(("glow_mask", n))
    if cached is not None:
        return cached

    buf = bytearray(n * n * 4)
    idx = 0
    for y in range(n):
        ny = (y + 0.5) / n * 2.0 - 1.0
        ny2 = ny * ny
        for x in range(n):
            nx = (x + 0.5) / n * 2.0 - 1.0
            d2 = nx * nx + ny2
            if d2 >= 1.0:
                alpha = 0
            else:
                # Smooth cubic-like falloff that reaches exact zero at the edge.
                falloff = (1.0 - d2) ** 2.4
                alpha = _clamp_byte(falloff * 255)
            buf[idx] = 255
            buf[idx + 1] = 255
            buf[idx + 2] = 255
            buf[idx + 3] = alpha
            idx += 4

    mask = pygame.image.frombytes(bytes(buf), (n, n), "RGBA")
    _LIGHT_MAPS[("glow_mask", n)] = mask
    return mask


def _draw_round_contact_shadow(target, center, radius):
    """Draw a soft ambient and tight contact shadow beneath a circular piece."""
    cx, cy = center
    size = target.get_width()

    # Soft ambient drop shadow shifted gently down-right.
    ambient = pygame.Surface((size, size), pygame.SRCALPHA)
    ax = int(round(cx + radius * 0.08))
    ay = int(round(cy + radius * 0.14))
    pygame.draw.circle(ambient, (0, 0, 0, 105), (ax, ay), max(1, int(round(radius * 0.96))))
    blur_a = max(2, int(round(radius * 0.12)))
    for _ in range(2):
        ambient = pygame.transform.box_blur(ambient, blur_a, repeat_edge_pixels=False)
    target.blit(ambient, (0, 0))

    # Tight darker contact shadow hugging the lower-right underside of the piece.
    contact = pygame.Surface((size, size), pygame.SRCALPHA)
    kx = int(round(cx + radius * 0.03))
    ky = int(round(cy + radius * 0.06))
    pygame.draw.circle(contact, (0, 0, 0, 145), (kx, ky), max(1, int(round(radius * 0.95))))
    blur_k = max(1, int(round(radius * 0.05)))
    contact = pygame.transform.box_blur(contact, blur_k, repeat_edge_pixels=False)
    target.blit(contact, (0, 0))


def _apply_light_maps(diameter, rgb, shade_map, spec_map):
    """Shade a circular body of ``diameter`` using cached diffuse and specular maps."""
    body = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
    body.fill((*rgb, 255))

    scaled_shade = pygame.transform.smoothscale(shade_map, (diameter, diameter))
    body.blit(scaled_shade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    # Tint specular slightly with the piece colour so highlights look satin, not chalky.
    spec_tint = lighter(rgb, 0.66)
    spec_layer = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
    spec_layer.fill((*spec_tint, 255))
    scaled_spec = pygame.transform.smoothscale(spec_map, (diameter, diameter))
    spec_layer.blit(scaled_spec, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    body.blit(spec_layer, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # Mask cleanly to the 4x supersampled anti-aliased circle silhouette.
    mask = _circle_mask(diameter)
    body.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return body


def disc(radius, colour, rings=True):
    """Return a shaded, dimensional circular game disc Surface.

    The disc of radius ``radius`` sits centered on the returned Surface with
    transparent padding around it so the soft contact shadow never clips.
    Blit with ``surface.blit(img, img.get_rect(center=(x, y)))``.
    Returns a shared cached Surface; callers must not modify it.
    """
    rad = max(2, int(radius))
    rgb = _rgb(colour)
    use_rings = bool(rings)

    key = ("disc", rad, rgb, use_rings)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    pad = max(4, int(round(rad * 0.25)))
    total = 2 * (rad + pad)
    center = rad + pad

    surface = pygame.Surface((total, total), pygame.SRCALPHA)
    _draw_round_contact_shadow(surface, (center, center), rad)

    shade_map, spec_map = _disc_light_maps(use_rings)
    body = _apply_light_maps(rad * 2, rgb, shade_map, spec_map)
    surface.blit(body, (pad, pad))

    return _cache_put(key, surface)


def ball(radius, colour):
    """Return a shaded, dimensional spherical game ball Surface.

    The ball of radius ``radius`` sits centered on the returned Surface with
    transparent padding around it so the soft contact shadow never clips.
    Blit with ``surface.blit(img, img.get_rect(center=(x, y)))``.
    Returns a shared cached Surface; callers must not modify it.
    """
    rad = max(2, int(radius))
    rgb = _rgb(colour)

    key = ("ball", rad, rgb)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    pad = max(4, int(round(rad * 0.25)))
    total = 2 * (rad + pad)
    center = rad + pad

    surface = pygame.Surface((total, total), pygame.SRCALPHA)
    _draw_round_contact_shadow(surface, (center, center), rad)

    shade_map, spec_map = _sphere_light_maps()
    body = _apply_light_maps(rad * 2, rgb, shade_map, spec_map)
    surface.blit(body, (pad, pad))

    return _cache_put(key, surface)


def glow(radius, colour, alpha=90):
    """Return a soft radial glow Surface of size ``(radius * 2, radius * 2)``.

    Returns a shared cached Surface; callers must not modify it.
    """
    rad = max(1, int(radius))
    rgb = _rgb(colour)
    peak_alpha = _clamp_byte(alpha)

    key = ("glow", rad, rgb, peak_alpha)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    diameter = rad * 2
    surface = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
    if peak_alpha > 0:
        surface.fill((*rgb, peak_alpha))
        mask = pygame.transform.smoothscale(_glow_alpha_map(), (diameter, diameter))
        surface.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    return _cache_put(key, surface)


def _capsule_surface(length, width, rgba):
    """Build and cache a horizontal anti-aliased capsule with round ends."""
    r, g, b, a = rgba
    key = ("capsule", length, width, r, g, b, a)
    cached = _cache_get(key)
    if cached is not None:
        return cached

    scale = 4 if width <= 20 else 2
    pad = 2
    out_w = length + width + pad * 2
    out_h = width + pad * 2

    big_w = out_w * scale
    big_h = out_h * scale
    big = pygame.Surface((big_w, big_h), pygame.SRCALPHA)

    # Draw solid opaque capsule at high resolution so end caps never double-blend.
    radius_big = (width * scale) / 2.0
    cy = big_h / 2.0
    left_x = (pad * scale) + radius_big
    right_x = left_x + length * scale

    solid = (r, g, b, 255)
    pygame.draw.circle(big, solid, (int(round(left_x)), int(round(cy))), int(round(radius_big)))
    if length > 0:
        pygame.draw.circle(big, solid, (int(round(right_x)), int(round(cy))), int(round(radius_big)))
        rect_top = int(round(cy - radius_big))
        rect_h = max(1, int(round(radius_big * 2.0)))
        pygame.draw.rect(
            big,
            solid,
            (int(round(left_x)), rect_top, max(1, int(round(length * scale))), rect_h),
        )

    capsule = pygame.transform.smoothscale(big, (out_w, out_h))
    if a < 255:
        fade = pygame.Surface((out_w, out_h), pygame.SRCALPHA)
        fade.fill((255, 255, 255, a))
        capsule.blit(fade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    return _cache_put(key, capsule)


def rounded_line(surface, colour, start, end, width):
    """Draw an anti-aliased line segment with smooth round ends onto ``surface``."""
    stroke = int(round(width))
    if stroke <= 0:
        return

    rgba = _rgba(colour)
    if rgba[3] == 0:
        return

    x1, y1 = float(start[0]), float(start[1])
    x2, y2 = float(end[0]), float(end[1])
    dx = x2 - x1
    dy = y2 - y1
    length = math.hypot(dx, dy)

    capsule = _capsule_surface(int(round(length)), stroke, rgba)
    mid_x = (x1 + x2) * 0.5
    mid_y = (y1 + y2) * 0.5

    if length < 1e-4 or abs(dy) < 1e-4:
        rendered = capsule
    elif abs(dx) < 1e-4:
        rendered = pygame.transform.rotate(capsule, 90)
    else:
        angle_deg = -math.degrees(math.atan2(dy, dx))
        rendered = pygame.transform.rotozoom(capsule, angle_deg, 1.0)

    rect = rendered.get_rect(center=(int(round(mid_x)), int(round(mid_y))))
    surface.blit(rendered, rect)
