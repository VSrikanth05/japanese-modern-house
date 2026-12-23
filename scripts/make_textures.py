"""Procedurally synthesises every architectural PBR texture (numpy, tileable, seeded).

Baking the procedural patterns to images keeps Blender (EEVEE + Cycles) and the
browser walkthrough visually identical, since glTF cannot carry shader-node noise.

Run:  blender -b --factory-startup -P scripts/make_textures.py
"""
import os
import numpy as np
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def save(name, arr, srgb=True):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = np.clip(arr if arr.ndim == 3 else arr[..., None], 0, 1)
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = os.path.join(OUT, name + ".jpg")
    img.file_format = "JPEG"
    bpy.context.scene.render.image_settings.quality = 92
    img.save(quality=92)
    bpy.data.images.remove(img)


def noise(h, w, sx, sy, beta=1.0):
    """Tileable gaussian-spectrum noise, feature size sx, sy in pixels. Range ~0..1."""
    fx = np.fft.rfftfreq(w)[None, :] * sx
    fy = np.fft.fftfreq(h)[:, None] * sy
    amp = 1 / (1 + (fx ** 2 + fy ** 2) * 6) ** beta
    amp[0, 0] = 0
    f = np.fft.rfft2(rng.standard_normal((h, w))) * amp
    n = np.fft.irfft2(f, s=(h, w))
    return np.clip(n / (n.std() * 5) + .5, 0, 1)


def normal(height, strength):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * strength
    n = np.stack([-dx, dy, np.ones_like(height)], -1)      # image rows run downwards
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * .5 + .5


def ramp(t, a, b):
    t = t[..., None]
    return np.array(a) * (1 - t) + np.array(b) * t


def emit(name, col, rough, height, strength):
    save(name + "_col", col)
    save(name + "_rgh", rough, False)
    save(name + "_nrm", normal(height, strength), False)
    print("texture", name, col.shape)


def grain(h, w, rings=9.0):
    """Wood grain running along +U (image x)."""
    v = np.linspace(0, 1, h, endpoint=False)[:, None]
    warp = noise(h, w, 500, 60, 1.6)
    ring = .5 + .5 * np.sin(2 * np.pi * (rings * v + 5 * warp))
    fibre = noise(h, w, 260, 1.6, 1.0)
    broad = noise(h, w, 700, 90, 1.6)
    return ring ** 2 * .35 + fibre * .4 + broad * .25, fibre


def wood(name, light, dark, rough, rings=9, size=1024, contrast=1.0):
    g, fib = grain(size // 2, size, rings)
    g = np.clip((g - .5) * contrast + .5, 0, 1)
    emit(name, ramp(g, light, dark), np.clip(rough + (fib - .5) * .25, 0, 1), -g * .5 + fib * .3, 1.2)


def planks(name, light, dark, rough, rows, cols, h, w, gap=2, tone=.16):
    """Wide boards along U, staggered butt joints; tile = rows boards x cols lengths."""
    ph = h // rows
    col = np.zeros((h, w, 3)); rgh = np.zeros((h, w)); hgt = np.zeros((h, w))
    base, fib = grain(h, w, rows * 1.5)
    for r in range(rows):
        off = int(rng.random() * w)
        cuts = sorted(((np.arange(cols) * w // cols) + off + rng.integers(-w // 12, w // 12, cols)) % w)
        for c in range(cols):
            a, b = cuts[c], cuts[(c + 1) % cols]
            xs = np.arange(a, b if b > a else b + w) % w
            y0 = r * ph
            src = np.roll(np.roll(base, rng.integers(0, h), 0), rng.integers(0, w), 1)[y0:y0 + ph][:, xs]
            sf = np.roll(fib, rng.integers(0, h), 0)[y0:y0 + ph][:, xs]
            t = 1 + (rng.random() - .5) * 2 * tone
            block = ramp(np.clip(src, 0, 1), light, dark) * t
            hh = sf * .25 - src * .15
            edge = np.zeros_like(src)
            edge[:gap] = 1; edge[:, :gap] = 1
            block *= (1 - .62 * edge)[..., None]
            hh = hh - edge * 1.2
            col[np.ix_(np.arange(y0, y0 + ph), xs)] = block
            hgt[np.ix_(np.arange(y0, y0 + ph), xs)] = hh
            rgh[np.ix_(np.arange(y0, y0 + ph), xs)] = rough + (sf - .5) * .2 + edge * .3
    emit(name, col, rgh, hgt, 1.6)


def tiles(name, a, b, rough, nx, ny, size, grout, grout_col, stagger=False, cleft=1.0):
    h = w = size
    n1, n2 = noise(h, w, 160, 160, 1.4), noise(h, w, 9, 9, 1.0)
    x, y = np.meshgrid(np.arange(w), np.arange(h))
    tw, th = w // nx, h // ny
    row = y // th
    xs = (x + (row % 2) * (tw // 2 if stagger else 0)) % w
    ci = xs // tw
    tone = rng.random((ny, nx))[row % ny, ci % nx]
    e = np.minimum.reduce([xs % tw, tw - 1 - xs % tw, y % th, th - 1 - y % th])
    g = (e < grout).astype(float)
    t = np.clip(n1 * .55 + n2 * .25 + tone * .3 - .1, 0, 1)
    col = ramp(t, a, b) * (1 - g[..., None]) + np.array(grout_col) * g[..., None]
    emit(name, col, np.clip(rough + (n1 - .5) * .35 + g * .3, 0, 1), (n1 * 1.5 + n2 * .4) * cleft - g * 2, 1.3)


def sugi_ban(size=1024, boards=8):
    """Charred cedar: alligator-crackle char on vertical boards. U = board length."""
    h = w = size
    # stretched cellular pattern
    n = 900
    pts = np.stack([rng.random(n) * w, rng.random(n) * h], 1)
    x, y = np.meshgrid(np.arange(w), np.arange(h))
    d1 = np.full((h, w), 1e9); d2 = np.full((h, w), 1e9)
    warp = (noise(h, w, 40, 40) - .5) * 30
    for px, py in pts:
        dx = np.abs(x + warp - px); dx = np.minimum(dx, w - dx) * .45
        dy = np.abs(y - py); dy = np.minimum(dy, h - dy)
        d = dx * dx + dy * dy
        m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d)); d1 = np.where(m, d, d1)
    crack = np.clip((np.sqrt(d2) - np.sqrt(d1)) / 7, 0, 1)
    fib = noise(h, w, 120, 1.5)
    bh = h // boards
    e = np.minimum(y % bh, bh - 1 - y % bh)
    gap = (e < 4).astype(float)
    tone = rng.random(boards)[y // bh]
    t = np.clip(crack * .55 + fib * .35 + tone * .15 - .05, 0, 1)
    col = ramp(t, (.075, .07, .07), (.21, .195, .185)) * (1 - .8 * gap)[..., None]
    emit("sugi_ban", col, np.clip(.72 - crack * .22 + (fib - .5) * .2, 0, 1), crack * 1.5 + fib * .5 - gap * 4, 1.5)


def tatami(size=1024):
    h = w = size
    x, y = np.meshgrid(np.arange(w), np.arange(h))
    per = 16
    ribs = .5 + .5 * np.cos(2 * np.pi * y / per)
    rush = .5 + .5 * np.sin(2 * np.pi * x / 8 + np.pi * ((y // per) % 2))
    n, f = noise(h, w, 200, 200, 1.5), noise(h, w, 60, 1.2)
    t = np.clip(.25 * ribs + .15 * rush + .3 * f + .3 * n, 0, 1)
    col = ramp(t, (.56, .52, .34), (.80, .76, .55))
    emit("tatami", col, .78 + (f - .5) * .2, ribs * 1.2 + rush * .5 + f * .3, 1.1)


def simple(name, a, b, rough, s1, s2, k, strength=1.0, size=512):
    n1, n2 = noise(size, size, s1, s1, 1.4), noise(size, size, s2, s2, .9)
    t = np.clip(n1 * (1 - k) + n2 * k, 0, 1)
    emit(name, ramp(t, a, b), np.clip(rough + (n2 - .5) * .2, 0, 1), n1 + n2 * k, strength)


def kawara(size=512, courses=8):
    """Roof-tile courses: stepped overlaps every tile/8 along V."""
    n1, n2 = noise(size, size, 90, 90, 1.4), noise(size, size, 6, 6, .9)
    y = np.arange(size)[:, None] * np.ones((1, size))
    f = (y % (size // courses)) / (size // courses)
    seam = (f < .1).astype(float)
    t = np.clip(n1 * .6 + n2 * .3 + (rng.random(courses)[(y // (size // courses)).astype(int)] - .5) * .2, 0, 1)
    col = ramp(t, (.085, .09, .10), (.20, .207, .22)) * (1 - .55 * seam)[..., None]
    emit("kawara", col, .44 + (n1 - .5) * .3 + seam * .2, f * 3 + n2 * .4, 1.0)


# ---- raked gravel: ONE unique map over the whole courtyard (X -0..14, Y 8.5..16) ----
# Ring centres must match GARDEN_FEATURES in jmh_lib.py
def gravel():
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from jmh_lib import GARDEN_FEATURES, GRAVEL_RECT
    x0, y0, x1, y1 = GRAVEL_RECT
    W = 4096; H = int(W * (y1 - y0) / (x1 - x0))
    X, Y = np.meshgrid(np.linspace(x0, x1, W, dtype=np.float32), np.linspace(y1, y0, H, dtype=np.float32))
    period = .11
    phase = Y / period + (noise(H, W, 900, 900, 2) - .5) * .25
    for cx, cy, rx, ry, reach in GARDEN_FEATURES:
        k = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2)
        d = (k - 1) * min(rx, ry)
        phase = np.where(d < reach, d / period, phase)
    wave = .5 + .5 * np.cos(2 * np.pi * phase)
    g1, g2 = noise(H, W, 3, 3, .7), noise(H, W, 7, 7, .9)
    t = np.clip(.30 * wave + .45 * g1 + .25 * g2, 0, 1)
    col = ramp(t, (.52, .50, .46), (.90, .885, .85))
    emit("gravel", col, .88 + (g1 - .5) * .1, wave * 5 + g1 * 1.6 + g2 * 1.2, .55)


def village():
    """Compound wall, gate and pool textures."""
    s = 1024
    # rammed earth: ochre clay in horizontal lifts with straw flecks
    y = np.arange(s)[:, None] * np.ones((1, s)); n1, n2 = noise(s, s, 180, 60, 1.4), noise(s, s, 5, 5, .9)
    lift = .5 + .5 * np.cos(2 * np.pi * (y / s * 6 + (noise(s, s, 400, 400, 2) - .5) * .7)); fleck = (noise(s, s, 16, 1.4, .8) > .70).astype(float)
    t = np.clip(n1 * .5 + n2 * .2 + lift * .25, 0, 1)
    emit("earth_wall", ramp(t, (.555, .44, .305), (.765, .66, .50)) * (1 - fleck[..., None]) + np.array((.80, .70, .50)) * fleck[..., None], .93 + (n2 - .5) * .1, n1 * 2 + n2 + lift * .8 + fleck * .4, 1.4)
    # thatch: straw running down the slope (+V), trimmed in courses
    f1, f2 = noise(s, s, 2.0, 170, .9), noise(s, s, 5, 60, 1.0); c = (y % (s // 5)) / (s // 5); cut = (c < .035).astype(float)
    t = np.clip(f1 * .6 + f2 * .4, 0, 1)
    emit("thatch", ramp(t, (.275, .222, .145), (.645, .555, .39)) * (1 - .45 * cut)[..., None], .95 + (f1 - .5) * .08, f1 * 2.2 + f2 + c * 1.5, 1.8)
    # fieldstone rubble with clay mortar
    n = 46; P = rng.random((n, 2)) * s; X, Y = np.meshgrid(np.arange(s), np.arange(s)); w1, w2 = (noise(s, s, 70, 70) - .5) * 60, (noise(s, s, 70, 70) - .5) * 60
    d1 = np.full((s, s), 1e9); d2 = d1.copy(); idx = np.zeros((s, s), int)
    for i, (px, py) in enumerate(P):
        dx = np.abs((X + w1 - px + s / 2) % s - s / 2); dy = np.abs((Y + w2 - py + s / 2) % s - s / 2) * 1.35; d = np.hypot(dx, dy); m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d)); d1 = np.where(m, d, d1); idx = np.where(m, i, idx)
    e = np.clip((d2 - d1) / 26, 0, 1); tone = rng.random(n)[idx]; g = noise(s, s, 5, 5, .8); t = np.clip(tone * .6 + g * .4, 0, 1)
    k = np.clip(e * 2.2, 0, 1)[..., None]
    emit("fieldstone", ramp(t, (.27, .26, .245), (.56, .54, .50)) * k + np.array((.24, .19, .13)) * (1 - k), .85 + (g - .5) * .15, np.sqrt(e) * 9 + g * 1.2, 1.1)
    # pool surface ripples
    h = noise(512, 512, 90, 70, 1.3) + noise(512, 512, 34, 28, 1.2) * .45
    emit("pool_water", np.ones((512, 512, 3)) * (.12, .42, .42), np.full((512, 512), .05), h, 7)


if __name__ == "__main__":
    planks("floor_hinoki", (.80, .665, .49), (.62, .47, .30), .42, 8, 2, 1024, 1536, tone=.09)
    planks("deck", (.60, .455, .31), (.42, .30, .19), .6, 8, 1, 1024, 1024, gap=5, tone=.13)
    planks("ceiling_hinoki", (.80, .66, .48), (.66, .50, .33), .55, 8, 1, 1024, 1024, tone=.07)
    wood("hinoki", (.80, .665, .49), (.64, .485, .32), .5)
    wood("oak", (.66, .485, .31), (.46, .315, .18), .48, 12)
    wood("dark_timber", (.155, .115, .088), (.07, .052, .042), .52, 10)
    sugi_ban()
    tatami()
    tiles("basalt", (.115, .118, .125), (.235, .235, .24), .5, 2, 2, 1024, 3, (.05, .05, .05))
    tiles("bath_stone", (.13, .132, .138), (.25, .25, .255), .4, 2, 4, 1024, 2, (.07, .07, .07), True, .6)
    simple("plaster", (.80, .765, .70), (.88, .85, .795), .9, 180, 5, .35, .5)
    simple("stone_dark", (.085, .085, .09), (.17, .168, .168), .38, 90, 4, .4, .3)
    simple("granite", (.33, .33, .32), (.60, .59, .565), .82, 60, 3, .55, 1.6)
    simple("moss", (.10, .16, .045), (.29, .36, .11), .95, 40, 4, .55, 2.2)
    kawara()
    simple("washi", (.90, .865, .78), (.97, .945, .885), .9, 60, 7, .5, .3)
    simple("linen", (.70, .655, .56), (.84, .80, .715), .95, 30, 2, .6, 1.2)
    simple("indigo", (.055, .075, .125), (.12, .155, .235), .95, 30, 2, .6, 1.2)
    gravel()
    village()
