"""Compound: village wall, thatched entrance gate, pool garden and campfire circle.

Run:  blender -b japanese_modern_house.blend -P scripts/build_grounds.py   (after build_architecture.py)
The Zen courtyard and house come from build_architecture.py and are not modified here.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from jmh_lib import *

TAG = "jmh_grounds"
for o in [o for o in bpy.data.objects if o.get(TAG)]: bpy.data.objects.remove(o, do_unlink=True)
before = set(bpy.data.objects)
B = Builder(seed=29); rn = B.rnd; G = C_GARDEN
Z = GROUND_Z - .03                                                 # lawn level
X0, Y0, X1, Y1 = WALL_X0, WALL_Y0, WALL_X1, WALL_Y1


def quad(group, mat, pts, uvs, smooth=False, flip=False):
    B.poly(G, group, mat, pts[::-1] if flip else pts, uvs[::-1] if flip else uvs, smooth)


# =============================================================== lawn (grid inside the walls, hole for the pool)
cut = lambda a, b, step, extra: sorted({round(v, 4) for v in [a + (b - a) * i / math.ceil((b - a) / step) for i in range(math.ceil((b - a) / step) + 1)] if all(abs(v - e) > .35 for e in extra)} | set(extra))
xs, ys = cut(X0, X1, 1.6, [POOL[0], POOL[2]]), cut(Y0, Y1, 1.6, [POOL[1], POOL[3]])
for xa, xb in zip(xs, xs[1:]):
    for ya, yb in zip(ys, ys[1:]):
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        if POOL[0] < mx < POOL[2] and POOL[1] < my < POOL[3]: continue
        p = [(xa, ya, Z), (xb, ya, Z), (xb, yb, Z), (xa, yb, Z)]; quad("Site_Lawn", "moss", p, [(q[0] / 1.7, q[1] / 1.7) for q in p], True)
for r in ((-45, -45, X0, 61), (X1, -45, 59, 61), (X0, -45, X1, Y0), (X0, Y1, X1, 61)):
    p = [(r[0], r[1], Z), (r[2], r[1], Z), (r[2], r[3], Z), (r[0], r[3], Z)]; quad("Site_Outside", "moss", p, [(q[0] / 1.7, q[1] / 1.7) for q in p])
B.col.floor(X0, Y0 - 2.5, X1, Y1, Z, "grounds")


# =============================================================== village wall: rubble footing, battered rammed earth, thatch coping
def village_wall(axis, c, a0, a1, seed):
    n = max(1, math.ceil((a1 - a0) / 1.0)); A = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    pt = lambda a, off, z: (a, c + off, z) if axis == "x" else (c + off, a, z)
    wob = lambda a, k: .016 * noise1(a * 1.3 + k * 2.1, seed + k)
    for group, mat, rows in (("Compound_Footing", "fieldstone", ((Z - .1, .30), (-.05, .285), (.24, .27))), ("Compound_Earth", "earth_wall", ((.22, .235), (.7, .22), (1.18, .205), (1.66, .185)))):
        tu = TILE[mat][0]
        for s in (-1, 1):
            for (za, ta), (zb, tb) in zip(rows, rows[1:]):
                for i in range(n):
                    a, b = A[i], A[i + 1]
                    q = [pt(a, s * (ta + wob(a, za)), za), pt(b, s * (ta + wob(b, za)), za), pt(b, s * (tb + wob(b, zb)), zb), pt(a, s * (tb + wob(a, zb)), zb)]
                    quad(group, mat, q, [(a / tu, za / tu), (b / tu, za / tu), (b / tu, zb / tu), (a / tu, zb / tu)], True, flip=(s > 0) == (axis == "x"))
        for a, s in ((a0, -1), (a1, 1)):
            for (za, ta), (zb, tb) in zip(rows, rows[1:]):
                q = [pt(a, -ta, za), pt(a, ta, za), pt(a, tb, zb), pt(a, -tb, zb)]
                quad(group, mat, q, [(-ta / tu, za / tu), (ta / tu, za / tu), (tb / tu, zb / tu), (-tb / tu, zb / tu)], flip=(s > 0) != (axis == "x"))
        if mat == "fieldstone":                                     # ledge on top of the footing
            for i in range(n):
                p = [pt(A[i], -.27, .235), pt(A[i + 1], -.27, .235), pt(A[i + 1], .27, .235), pt(A[i], .27, .235)]
                quad(group, mat, p, [(q[0] / tu, q[1] / tu) for q in p], flip=axis == "y")
    prof = [(-.40, 1.60), (-.44, 1.70), (-.36, 1.83), (-.19, 1.95), (0, 2.0), (.19, 1.95), (.36, 1.83), (.44, 1.70), (.40, 1.60)]
    for i in range(n):
        a, b = A[i], A[i + 1]; v = 0
        for (o0, z0), (o1, z1) in zip(prof, prof[1:]):
            v2 = v + math.hypot(o1 - o0, z1 - z0); ja, jb = (.018 * noise1(q * 2.2, seed + 7) for q in (a, b))
            quad("Compound_Thatch", "thatch", [pt(a, o0, z0 + ja), pt(b, o0, z0 + jb), pt(b, o1, z1 + jb), pt(a, o1, z1 + ja)], [(a / 1.1, v), (b / 1.1, v), (b / 1.1, v2), (a / 1.1, v2)], True, flip=axis == "y"); v = v2
        quad("Compound_Thatch", "thatch", [pt(a, -.40, 1.6), pt(b, -.40, 1.6), pt(b, .40, 1.6), pt(a, .40, 1.6)], [(a, 0), (b, 0), (b, .7), (a, .7)], flip=axis == "x")
        B.tube(G, "Compound_Pegs", "dark_timber", pt((a + b) / 2, -.38, 1.585), pt((a + b) / 2, .38, 1.585), .028, n=6)
    for a, s in ((a0, -1), (a1, 1)):
        quad("Compound_Thatch", "thatch", [pt(a, o, z) for o, z in prof], [(o, z) for o, z in prof], flip=(s > 0) == (axis == "x"))
    for off in (-.03, .03): B.tube(G, "Compound_Pegs", "bamboo_dry", pt(a0, off * 2, 2.02), pt(a1, off * 2, 2.02), .026, n=6)
    r = (a0, c - .3, a1, c + .3) if axis == "x" else (c - .3, a0, c + .3, a1)
    B.col.box(*r, -.5, 3, "compound_wall")

GW = 1.72                                                          # half width of the gate break
village_wall("x", Y0, X0, GATE_X - GW, 1); village_wall("x", Y0, GATE_X + GW, X1, 2)
village_wall("x", Y1, X0, X1, 3); village_wall("y", X0, Y0, Y1, 4); village_wall("y", X1, Y0, Y1, 5)

# =============================================================== entrance gate (yakui-mon posts, thatched kayabuki roof)
gx, gy = GATE_X, Y0
T = "dark_timber"
for s in (-1, 1):
    x = gx + s * 1.5
    B.box(G, "Gate_Timber", T, x - .13, gy - .13, Z, x + .13, gy + .13, 2.62)                       # main posts
    B.box(G, "Gate_Timber", T, x - .09, gy + 1.05, Z, x + .09, gy + 1.23, 2.34)                      # rear posts
    B.box(G, "Gate_Stone", "granite", x - .21, gy - .21, Z - .05, x + .21, gy + .21, Z + .12); B.box(G, "Gate_Stone", "granite", x - .16, gy + .98, Z - .05, x + .16, gy + 1.30, Z + .10)
    B.box(G, "Gate_Timber", T, x - .05, gy, 1.75, x + .05, gy + 1.14, 1.90); B.box(G, "Gate_Timber", T, x - .07, gy - 1.15, 2.30, x + .07, gy + 1.45, 2.46)
    B.col.box(x - .16, gy - .3, x + .16, gy + 1.28, -.5, 3, "gate_post")
    # plank leaf folded back against the side
    lx = gx + s * 1.33
    B.box(G, "Gate_Doors", "oak", lx - .028, gy + .14, Z + .06, lx + .028, gy + 1.42, 1.86, grain="z")
    for z in (.02, .75, 1.55): B.box(G, "Gate_Doors", T, lx - s * .028 - .02, gy + .16, z, lx - s * .028 + .02, gy + 1.40, z + .11)
    for k in range(1, 7): B.box(G, "Gate_DoorGaps", "black_metal", lx - .030, gy + .14 + k * .183, Z + .06, lx + .030, gy + .146 + k * .183, 1.86)
    B.tube(G, "Gate_DoorPull", "black_metal", (lx - s * .05, gy + 1.22, .62), (lx - s * .05, gy + 1.22, .90), .012)
    B.col.box(lx - .06, gy + .1, lx + .06, gy + 1.45, -.5, 3, "gate_door")
    # paper lantern on an iron bracket
    cx, cy = gx + s * 1.06, gy - .62
    B.lathe(G, "Gate_Lanterns", "glow_paper", cx, cy, [(.07, 1.50), (.135, 1.56), (.155, 1.70), (.15, 1.80), (.125, 1.91), (.07, 1.96)], n=20)
    for z in (1.485, 1.95): B.lathe(G, "Gate_LanternCaps", T, cx, cy, [(0, z), (.075, z), (.075, z + .025), (0, z + .025)], n=20)
    B.tube(G, "Gate_LanternCaps", "black_metal", (cx, cy, 1.96), (cx, cy, 2.32), .006, n=6)
B.box(G, "Gate_Timber", T, gx - 1.95, gy - .15, 2.06, gx + 1.95, gy + .15, 2.32); B.box(G, "Gate_Timber", T, gx - 1.75, gy + 1.06, 2.12, gx + 1.75, gy + 1.22, 2.30)
B.box(G, "Gate_Timber", T, gx - 1.95, gy - .72, 2.32, gx + 1.95, gy - .58, 2.42)
B.box(G, "Gate_Stone", "granite", gx - 1.35, gy - .16, Z - .1, gx + 1.35, gy + .16, Z + .035)
B.box(G, "Gate_NamePlate", "hinoki", gx - .34, gy - .185, 2.10, gx + .34, gy - .155, 2.28)
HS, YC_, XA, XB = 1.62, gy + .22, gx - 2.55, gx + 2.55               # thick thatch, ridge along X
zt = lambda e: 2.36 + .58 * e + .13 * e * e; nr, nc = 7, 12
sag = lambda x: .07 * (abs(x - gx) / 2.55) ** 3
def tp(x, e, s, d): return (x, YC_ + s * (HS - e), zt(e) + sag(x) + d)
for i in range(nc):
    xa, xb = XA + (XB - XA) * i / nc, XA + (XB - XA) * (i + 1) / nc
    for s in (-1, 1):
        for k in range(nr):
            e0, e1 = HS * k / nr, HS * (k + 1) / nr; uv = [(xa / 1.1, e0 / .9), (xb / 1.1, e0 / .9), (xb / 1.1, e1 / .9), (xa / 1.1, e1 / .9)]
            quad("Gate_Thatch", "thatch", [tp(xa, e0, s, .30), tp(xb, e0, s, .30), tp(xb, e1, s, .30), tp(xa, e1, s, .30)], uv, True, flip=s > 0)
            quad("Gate_Thatch", "thatch", [tp(xa, e0 + .08, s, -.02), tp(xb, e0 + .08, s, -.02), tp(xb, min(HS, e1 + .08), s, -.02), tp(xa, min(HS, e1 + .08), s, -.02)], uv, flip=s < 0)
        quad("Gate_Thatch", "thatch", [tp(xa, .08, s, -.02), tp(xb, .08, s, -.02), tp(xb, 0, s, .30), tp(xa, 0, s, .30)], [(xa / 1.1, 0), (xb / 1.1, 0), (xb / 1.1, .3), (xa / 1.1, .3)], flip=s > 0)
for x, sx in ((XA, -1), (XB, 1)):
    for s in (-1, 1):
        for k in range(nr):
            e0, e1 = HS * k / nr, HS * (k + 1) / nr
            quad("Gate_Thatch", "thatch", [tp(x, max(.08, e0), s, -.02), tp(x, max(.08, e1), s, -.02), tp(x, e1, s, .30), tp(x, e0, s, .30)], [(e0, 0), (e1, 0), (e1, .3), (e0, .3)], flip=s * sx > 0)
zr = zt(HS) + .32
for dy, dz, r in ((0, .07, .07), (-.12, .0, .06), (.12, .0, .06)): B.tube(G, "Gate_RidgeBamboo", "bamboo_dry", (XA - .08, YC_ + dy, zr + dz), (XB + .08, YC_ + dy, zr + dz), r, n=8)
for i in range(5):                                                  # crossed ridge weights
    x = XA + .55 + i * 1.0
    for s in (-1, 1): B.beam(G, "Gate_Timber", T, (x, YC_ - s * .10, zr + .30), (x, YC_ + s * .50, zr - .24), .07, .06)
for i in range(9):                                                  # exposed pole rafters
    x = XA + .25 + i * (XB - XA - .5) / 8
    for s in (-1, 1): B.tube(G, "Gate_Rafters", "hinoki", tp(x, .16, s, -.06), tp(x, HS, s, -.06), .035, n=7)
for i in range(5): B.box(G, "Site_Path", "stone_dark", .75 + .06 * noise1(i, 8), -6.96 - i * .86, GROUND_Z - .05, 2.05 + .06 * noise1(i, 9), -6.22 - i * .86, GROUND_Z + .02)
B.col.box(X0, Y0 - 1.1, X1, Y0 - .95, -.5, 3, "bounds")              # the tour ends just outside the gate

# =============================================================== pool
x0, y0, x1, y1 = POOL; WZ, BZ = Z - .10, -1.85
def panel(mat, pts, a, b, flip): t = TILE[mat]; quad("Pool_Basin", mat, pts, [(p[a] / t[0], p[b] / t[1]) for p in pts], flip=flip)
nx, ny = 8, 5
for i in range(nx):
    a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
    for lo, hi in ((BZ, -1.1), (-1.1, Z)):
        panel("granite", [(a, y0, lo), (b, y0, lo), (b, y0, hi), (a, y0, hi)], 0, 2, True); panel("granite", [(a, y1, lo), (b, y1, lo), (b, y1, hi), (a, y1, hi)], 0, 2, False)
    for j in range(ny):
        c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny; panel("granite", [(a, c, BZ), (b, c, BZ), (b, d, BZ), (a, d, BZ)], 0, 1, False)
for j in range(ny):
    c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
    for lo, hi in ((BZ, -1.1), (-1.1, Z)):
        panel("granite", [(x0, c, lo), (x0, d, lo), (x0, d, hi), (x0, c, hi)], 1, 2, False); panel("granite", [(x1, c, lo), (x1, d, lo), (x1, d, hi), (x1, c, hi)], 1, 2, True)
for i in range(4): B.box(G, "Pool_Steps", "granite", x0, y1 - 1.7, BZ, x0 + 1.6 - i * .4, y1, BZ + (i + 1) * .27)                 # submerged corner steps
p = [(x0, y0, WZ), (x1, y0, WZ), (x1, y1, WZ), (x0, y1, WZ)]; quad("Pool_Water", "pool_water", p, [(q[0] / 2.6, q[1] / 2.6) for q in p])
for a in ((x0 - .38, y0 - .38, x1 + .38, y0), (x0 - .38, y1, x1 + .38, y1 + .38), (x0 - .38, y0, x0, y1), (x1, y0, x1 + .38, y1)):     # coping, split into slabs
    lx = a[2] - a[0] > a[3] - a[1]; L = (a[2] - a[0]) if lx else (a[3] - a[1]); n = round(L / .95)
    for i in range(n):
        u0, u1 = L * i / n + .004, L * (i + 1) / n - .004; r = (a[0] + u0, a[1], a[0] + u1, a[3]) if lx else (a[0], a[1] + u0, a[2], a[1] + u1)
        B.box(G, "Pool_Coping", "granite", r[0], r[1], Z - .14, r[2], r[3], Z + .06)
B.col.box(x0 - .02, y0 - .02, x1 + .02, y1 + .02, -.6, 3, "pool")
B.col.floor(x0 - .38, y0 - .38, x1 + .38, y1 + .38, Z + .06, "pool")
spout = (x1 + .19, .9)                                              # bamboo spout (kakei) feeding the pool from a boulder
B.rock(G, "Pool_Rocks", "granite", (x1 + .75, .9, Z + .05), (.48, .42, .62), seed=31); B.rock(G, "Pool_Rocks", "granite", (x1 + .85, 1.6, Z), (.36, .34, .34), seed=32); B.rock(G, "Pool_Rocks", "granite", (x1 + .8, .25, Z), (.30, .28, .24), seed=33)
B.tube(G, "Pool_Spout", "bamboo_dry", (x1 + .75, .9, .36), (x1 - .28, .9, .20), .045, n=10); B.tube(G, "Pool_Spout", "water", (x1 - .27, .9, .19), (x1 - .36, .9, WZ), .012, .02, n=6)
B.col.box(x1 + .35, 0, x1 + 1.25, 1.95, -.5, 1, "pool_rocks")
# timber deck with two loungers
dy0, dy1 = y1 + .38, y1 + 2.95; DZ = Z + .10
B.box(G, "Pool_Deck", "deck", x0 - .2, dy0, DZ - .08, x1 + .2, dy1, DZ, grain="x"); B.box(G, "Pool_DeckEdge", T, x0 - .22, dy1, Z - .05, x1 + .22, dy1 + .04, DZ + .003); B.box(G, "Pool_DeckEdge", T, x0 - .24, dy0, Z - .05, x0 - .2, dy1 + .04, DZ + .003); B.box(G, "Pool_DeckEdge", T, x1 + .2, dy0, Z - .05, x1 + .24, dy1 + .04, DZ + .003)
B.col.floor(x0 - .2, dy0, x1 + .2, dy1, DZ, "pool")
for cx in (21.6, 24.2):                                             # heads to the north, feet to the water
    ya, yb = dy0 + .35, dy0 + 1.55
    for s in (-1, 1):
        B.box(G, "Pool_Loungers", "hinoki", cx + s * .34 - .03, ya, DZ + .22, cx + s * .34 + .03, yb + .25, DZ + .29)
        for y in (ya + .12, yb + .1): B.box(G, "Pool_Loungers", "hinoki", cx + s * .34 - .03, y, DZ, cx + s * .34 + .03, y + .06, DZ + .22)
        B.beam(G, "Pool_Loungers", "hinoki", (cx + s * .34, yb, DZ + .27), (cx + s * .34, yb + .62, DZ + .74), .06, .06)
    B.box(G, "Pool_LoungerCushions", "linen", cx - .32, ya, DZ + .29, cx + .32, yb, DZ + .37); B.beam(G, "Pool_LoungerCushions", "linen", (cx, yb - .01, DZ + .335), (cx, yb + .62, DZ + .805), .64, .08)
    B.tube(G, "Pool_LoungerCushions", "indigo", (cx - .27, yb + .53, DZ + .85), (cx + .27, yb + .53, DZ + .85), .075, n=12)
    B.col.box(cx - .38, ya, cx + .38, yb + .68, -.5, 1, "lounger")
B.lathe(G, "Pool_SideTable", "oak", 22.9, dy0 + 1.35, [(0, DZ), (.16, DZ), (.19, DZ + .18), (.22, DZ + .38), (0, DZ + .38)], n=20); B.lathe(G, "Pool_SideTableCups", "ceramic_dark", 22.85, dy0 + 1.33, [(0, DZ + .38), (.035, DZ + .38), (.04, DZ + .46), (.034, DZ + .46), (0, DZ + .39)], n=14)
B.col.box(22.68, dy0 + 1.13, 23.12, dy0 + 1.57, -.5, 1, "side_table")

# =============================================================== campfire circle
fx, fy = FIRE; FZ = Z + .015
B.lathe(G, "Fire_Circle", "granite", fx, fy, [(3.35, Z - .02), (3.35, FZ), (2.2, FZ), (1.2, FZ), (0, FZ)], n=48, wob=.02, seed=2)
B.lathe(G, "Fire_Ash", "ink", fx, fy, [(.56, FZ + .004), (.3, FZ + .03), (0, FZ + .045)], n=20)
for i in range(13):
    a = 2 * math.pi * i / 13; B.rock(G, "Fire_RingStones", "fieldstone", (fx + math.cos(a) * .66, fy + math.sin(a) * .66, FZ + .06), (.17, .15, .15), seed=60 + i, n=9, m=6)
for i in range(6):
    a = 2 * math.pi * i / 6 + .3; B.tube(G, "Fire_Logs", T, (fx + math.cos(a) * .40, fy + math.sin(a) * .40, FZ + .03), (fx - math.cos(a) * .05, fy - math.sin(a) * .05, FZ + .52), .05, .035, n=7)
for a in (.2, 1.7, 3.3): B.tube(G, "Fire_Embers", "glow_ember", (fx + math.cos(a) * .27, fy + math.sin(a) * .27, FZ + .07), (fx - math.cos(a) * .2, fy - math.sin(a) * .2, FZ + .08), .035, n=6)
for i, (r, a, h, w) in enumerate(((.0, 0, .78, .15), (.14, .6, .58, .11), (.15, 2.2, .64, .12), (.13, 3.9, .50, .11), (.16, 5.2, .60, .10), (.2, 1.4, .36, .08), (.21, 3.1, .34, .08), (.2, 4.6, .38, .08))):
    x, y = fx + math.cos(a) * r, fy + math.sin(a) * r
    for mat, k in (("glow_flame", 1), ("glow_flame_core", .55)):
        if k < 1 and i > 4: continue
        B.lathe(G, "Fire_Flames", mat, x, y, [(w * k * f, FZ + .06 + h * k * z) for f, z in ((.45, 0), (.95, .12), (1, .25), (.78, .45), (.45, .68), (.18, .87), (0, 1))], n=9, wob=.12, seed=i)
B.col.box(fx - .72, fy - .72, fx + .72, fy + .72, -.5, 3, "fire_pit")
for i, deg in enumerate((-45, 10, 65, 120, 175)):                    # log benches; opening faces the path from the pool
    a = math.radians(deg); c = Vector((fx + math.cos(a) * 2.15, fy + math.sin(a) * 2.15, 0)); t = Vector((-math.sin(a), math.cos(a), 0)); L = .72
    B.tube(G, "Fire_BenchLogs", "oak", tuple(c - t * L + Vector((0, 0, Z + .30))), tuple(c + t * L + Vector((0, 0, Z + .30))), .165, .155, n=14)
    for s in (-1, 1): B.lathe(G, "Fire_BenchStumps", T, c.x + t.x * s * .46, c.y + t.y * s * .46, [(.15, Z - .02), (.14, Z + .19), (0, Z + .19)], n=12)
    B.beam(G, "Fire_BenchPads", "indigo" if i % 2 else "linen", tuple(c - t * .5 + Vector((0, 0, Z + .478))), tuple(c + t * .5 + Vector((0, 0, Z + .478))), .27, .045)
    for k in (-.45, 0, .45): q = c + t * k; B.col.box(q.x - .22, q.y - .22, q.x + .22, q.y + .22, -.5, 1, "bench")
sx, sy = fx + 2.6, fy - 2.9                                         # firewood stack
for r in range(3):
    for i in range(5 - r): B.tube(G, "Fire_Woodpile", "oak" if (i + r) % 2 else T, (sx - .3, sy + (i + r * .5) * .17, Z + .08 + r * .145), (sx + .3, sy + (i + r * .5) * .17, Z + .08 + r * .145), .08, n=8)
B.col.box(sx - .35, sy - .1, sx + .35, sy + .8, -.5, 1, "woodpile")

# =============================================================== garden path, planting
PATH = [(16.0, -3.1), (16.75, -2.65), (17.35, -1.95), (17.75, -1.1), (17.95, -.2), (18.0, .7), (18.0, 1.6), (18.0, 2.5), (18.0, 3.4), (18.05, 4.3), (18.25, 5.2), (18.55, 6.05), (18.95, 6.85), (19.4, 7.65), (19.9, 8.4), (20.35, 9.15)]
for i, (x, y) in enumerate(PATH):
    B.lathe(G, "Site_GardenPath", "stone_dark", x, y, [(0, Z - .06), (.36, Z - .06), (.36, Z + .015), (.33, Z + .03), (0, Z + .032)], n=16, sx=1.05, sy=.9, wob=.12, seed=i * 2.3, smooth=False)
def shrub(x, y, rx, ry, h, s):
    B.rock(G, "Site_Shrubs2", "moss", (x, y, Z), (rx, ry, h), seed=s, rough=.09, n=14, m=8); B.col.box(x - rx * .85, y - ry * .85, x + rx * .85, y + ry * .85, -.5, 1, "shrub")
for i, (x, y, rx, ry, h) in enumerate(((14.95, 1.0, .42, .7, .45), (14.95, 3.6, .42, .85, .5), (14.95, 6.6, .45, .8, .75), (15.0, 8.6, .4, .6, .55), (27.9, -7.4, .7, .9, .8), (27.8, 5.2, .6, .9, .7), (28.0, 8.4, .5, .8, .55), (24.6, -9.4, 1.2, .55, .7),
                                      (20.4, -9.5, 1.0, .5, .55), (16.0, -9.4, 1.2, .55, .75), (11.6, -9.5, 1.1, .5, .6), (7.4, -9.45, 1.2, .5, .7), (-3.5, -7.6, .6, 1.0, .7), (-3.7, -2.5, .5, 1.1, .6), (-3.6, 4.2, .55, .9, .7), (26.6, 19.6, 1.2, .7, .8), (19.0, 19.8, 1.2, .6, .7), (2.0, 19.9, 1.3, .6, .7), (11.5, 19.9, 1.2, .6, .6))):
    shrub(x, y, rx, ry, h, 200 + i)
for c, r, s in (((17.0, -5.4, Z), (.55, .45, .5), 41), ((17.7, -5.9, Z), (.34, .3, .26), 42), ((26.9, 13.8, Z), (.6, .5, .7), 43), ((27.5, 13.0, Z), (.4, .34, .35), 44), ((16.6, 9.2, Z), (.42, .38, .34), 45)):
    B.rock(G, "Site_Boulders", "granite", c, r, seed=s); B.col.box(c[0] - r[0] * .85, c[1] - r[1] * .85, c[0] + r[0] * .85, c[1] + r[1] * .85, -.5, 1, "boulder")


def bamboo(x, y, h, leaves=150, r=.034):
    p = Vector((x, y, Z)); lean = (rn.uniform(-.05, .05), rn.uniform(-.05, .05)); k = 0
    while p.z < Z + h:
        q = p + Vector((lean[0] * .38 * (1 + k * .2), lean[1] * .38 * (1 + k * .2), .38)); f = 1 - .6 * (p.z - Z) / h
        B.tube(G, "Site_BambooEast", "bamboo", p, q, r * f, r * f * .96, n=6)
        if p.z > Z + h * .35:
            for _ in range(int(leaves * .38 / (h * .65)) + 1):
                a = rn.uniform(0, 6.28); c = q + Vector((math.cos(a), math.sin(a), rn.uniform(-.1, .5))) * rn.uniform(.12, .6)
                t = Vector((math.cos(a + rn.uniform(-.6, .6)), math.sin(a + rn.uniform(-.6, .6)), rn.uniform(-.9, -.2))).normalized() * rn.uniform(.2, .34); w = t.cross(Vector((0, 0, 1))).normalized() * .025
                B.poly(G, "Site_BambooEastLeaves", "leaf", [tuple(c), tuple(c + t * .35 + w), tuple(c + t), tuple(c + t * .35 - w)], [(0, 0)] * 4)
        p = q; k += 1
for i in range(15): bamboo(27.4 + rn.random() * 1.0, -5.5 + i * .5 if i < 5 else 9.6 + (i - 5) * .32, 3.6 + rn.random() * 1.6)
B.col.box(27.2, -5.8, 28.7, -3.2, -.5, 3, "bamboo"); B.col.box(27.2, 9.4, 28.7, 12.8, -.5, 3, "bamboo")
B.col.box(-3.6, 11.0, -1.5, 17.3, -.5, 3, "bamboo"); B.col.box(15.7, 11.0, 17.7, 17.3, -.5, 3, "bamboo")

B.flush()
for o in bpy.data.objects:
    if o not in before: o[TAG] = True
B.col.save("grounds")
print("GROUNDS tris", sum(len(p.vertices) - 2 for o in bpy.data.objects if o.get(TAG) for p in o.data.polygons), "colliders", len(B.col.boxes))
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
