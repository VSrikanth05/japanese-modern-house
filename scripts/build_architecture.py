"""PHASE 1 - architectural shell, roof, engawa and zen garden (1 BU = 1 m).

Run:  blender -b --factory-startup -P scripts/build_architecture.py
Creates japanese_modern_house.blend and the architecture half of exports/collision.json.

Axes: X = west->east (0..14), Y = street->garden (0..16), Z up, main floor = 0.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from jmh_lib import *

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.unit_settings.system = "METRIC"
for c in COLLECTIONS:
    collection(c)
B = Builder()
H = 2.8                       # ceiling height
DOOR = 2.2                    # door head


# =============================================================== small kits
def slats(coll, group, mat, axis, pos, a0, a1, z0, z1, w=.03, d=.04, pitch=.075):
    n = max(1, int((a1 - a0 - w) / pitch)); p = (a1 - a0 - w) / n
    for i in range(n + 1):
        a = a0 + i * p
        if axis == "x": B.box(coll, group, mat, a, pos - d / 2, z0, a + w, pos + d / 2, z1, skip="" if n < 40 else "-z")
        else: B.box(coll, group, mat, pos - d / 2, a, z0, pos + d / 2, a + w, z1)


def frame_box(coll, group, mat, axis, pos, d, a0, a1, z0, z1):
    if axis == "x": B.box(coll, group, mat, a0, pos - d / 2, z0, a1, pos + d / 2, z1)
    else: B.box(coll, group, mat, pos - d / 2, a0, z0, pos + d / 2, a1, z1)


def sheet(coll, group, mat, axis, pos, a0, a1, z0, z1):
    tu, tv = TILE.get(mat, (1, 1))
    P = [(a0, z0), (a1, z0), (a1, z1), (a0, z1)]
    pts = [(a, pos, z) if axis == "x" else (pos, a, z) for a, z in P]
    B.poly(coll, group, mat, pts, [(a / tu, z / tv) for a, z in P])


def shoji(group, axis, pos, a0, a1, z0, z1, cols=4, rows=6, kick=.0, wood="hinoki", paper="washi", collide=True):
    """Lattice panel: stiles + kumiko both faces of a single paper sheet."""
    st, d = .038, .032
    frame_box(C_GLASS, group, wood, axis, pos, d, a0, a0 + st, z0, z1)
    frame_box(C_GLASS, group, wood, axis, pos, d, a1 - st, a1, z0, z1)
    frame_box(C_GLASS, group, wood, axis, pos, d, a0 + st, a1 - st, z1 - st, z1)
    frame_box(C_GLASS, group, wood, axis, pos, d, a0 + st, a1 - st, z0, z0 + .06)
    zb = z0 + .06
    if kick:
        frame_box(C_GLASS, group, wood, axis, pos, d * .5, a0 + st, a1 - st, zb, z0 + kick)
        frame_box(C_GLASS, group, wood, axis, pos, d, a0 + st, a1 - st, z0 + kick, z0 + kick + .03)
        zb = z0 + kick + .03
    sheet(C_GLASS, group, paper, axis, pos, a0 + st, a1 - st, zb, z1 - st)
    for i in range(1, cols):
        a = a0 + st + (a1 - a0 - 2 * st) * i / cols
        frame_box(C_GLASS, group, wood, axis, pos, .018, a - .006, a + .006, zb, z1 - st)
    for i in range(1, rows):
        z = zb + (z1 - st - zb) * i / rows
        frame_box(C_GLASS, group, wood, axis, pos, .016, a0 + st, a1 - st, z - .006, z + .006)
    if collide:
        r = (a0, pos - .04, a1, pos + .04) if axis == "x" else (pos - .04, a0, pos + .04, a1)
        B.col.box(*r, z0, z1, group)


def glass_panel(group, axis, pos, a0, a1, z0, z1, frame="black_metal", glass="glass", mull=0, collide=True, st=.045):
    d = .045
    for s, e in ((a0, a0 + st), (a1 - st, a1)):
        frame_box(C_GLASS, group, frame, axis, pos, d, s, e, z0, z1)
    frame_box(C_GLASS, group, frame, axis, pos, d, a0 + st, a1 - st, z0, z0 + .06)
    frame_box(C_GLASS, group, frame, axis, pos, d, a0 + st, a1 - st, z1 - st, z1)
    for i in range(1, mull + 1):
        z = z0 + (z1 - z0) * i / (mull + 1)
        frame_box(C_GLASS, group, frame, axis, pos, .02, a0 + st, a1 - st, z - .011, z + .011)
    sheet(C_GLASS, group, glass, axis, pos, a0 + st, a1 - st, z0 + .06, z1 - st)
    if collide:
        r = (a0, pos - .04, a1, pos + .04) if axis == "x" else (pos - .04, a0, pos + .04, a1)
        B.col.box(*r, z0, z1, group)


def trim(coll, group, mat, axis, pos, a0, a1, z0, z1, w=.07, d=.2, sill=False):
    """Casing around an opening."""
    frame_box(coll, group, mat, axis, pos, d, a0 - w, a0, z0, z1 + w)
    frame_box(coll, group, mat, axis, pos, d, a1, a1 + w, z0, z1 + w)
    frame_box(coll, group, mat, axis, pos, d, a0, a1, z1, z1 + w)
    if sill:
        frame_box(coll, group, mat, axis, pos, d + .04, a0 - w, a1 + w, z0 - .05, z0)


# =============================================================== floors
F = lambda g, m, x0, y0, x1, y1, z, t=.12, gr="y", tag="": (
    B.box(C_INT, g, m, x0, y0, z - t, x1, y1, z, grain=gr, skip="-z"), B.col.floor(x0, y0, x1, y1, z, tag or g))
F("Floor_Living", "floor_hinoki", 3.3, 0, 10.5, 6.5, 0, gr="x", tag="living")
F("Floor_Bedroom", "floor_hinoki", 0, 3.4, 3.3, 6.5, 0, gr="x", tag="bedroom")
F("Floor_Bedroom", "floor_hinoki", 0, 6.5, 5.6, 10.0, 0, gr="x", tag="bedroom")
F("Floor_Genkan", "basalt", 0, 0, 3.3, 3.4, -.15, gr="x", tag="genkan")
F("Floor_Bath", "bath_stone", 10.5, 5.4, 14.0, 10.0, -.02, gr="x", tag="bath")
B.box(C_INT, "Genkan_Kamachi", "dark_timber", 3.24, 0, -.16, 3.40, 3.0, .004)           # step edge
F("Floor_TatamiPlatform", "hinoki", 10.42, 0, 14.0, 5.4, .188, t=.2, gr="y", tag="tatami")
B.box(C_INT, "Tatami_StepEdge", "dark_timber", 10.40, 1.0, .0, 10.455, 4.86, .196)

# tatami: 2.85 x 3.80 m, classic non-grid layout; heri = dark cloth borders on long edges
tx, ty, u = 10.83, .42, .95
for cx, cy, o in [(0, 0, "h"), (2, 0, "v"), (0, 1, "v"), (1, 1, "v"), (2, 2, "v"), (0, 3, "h")]:
    w, l = (2, 1) if o == "h" else (1, 2)
    x0, y0, x1, y1 = tx + cx * u, ty + cy * u, tx + (cx + w) * u, ty + (cy + l) * u
    g = .004
    B.box(C_INT, "Tatami_Mats", "tatami", x0 + g, y0 + g, .15, x1 - g, y1 - g, .20, grain="x" if o == "h" else "y", skip="-z")
    e = .032
    if o == "h": strips = [(x0 + g, y0 + g, x1 - g, y0 + e), (x0 + g, y1 - e, x1 - g, y1 - g)]
    else: strips = [(x0 + g, y0 + g, x0 + e, y1 - g), (x1 - e, y0 + g, x1 - g, y1 - g)]
    for s in strips:
        B.box(C_INT, "Tatami_Heri", "indigo", s[0], s[1], .19, s[2], s[3], .2025, skip="-z")

# foundation + engawa
B.box(C_EXT, "Foundation", "granite", -.12, -.12, GROUND_Z - .1, 14.12, 6.5, -.16)
B.box(C_EXT, "Foundation", "granite", -.12, 6.5, GROUND_Z - .1, 5.62, 10.12, -.16)
B.box(C_EXT, "Foundation", "granite", 10.38, 6.5, GROUND_Z - .1, 14.12, 10.12, -.16)
B.box(C_EXT, "Engawa_Deck", "deck", 5.65, 6.5, -.09, 10.35, 8.5, -.03, grain="x")
B.box(C_EXT, "Engawa_Edge", "dark_timber", 5.65, 8.46, -.17, 10.35, 8.52, -.028)
for x in (5.9, 7.2, 8.8, 10.1):
    B.box(C_EXT, "Engawa_Edge", "granite", x - .12, 8.2, GROUND_Z - .05, x + .12, 8.44, -.16)
B.col.floor(5.6, 6.4, 10.4, 8.52, -.03, "engawa")

# =============================================================== exterior walls (15 cm: plaster in, shou sugi ban out)
ext = [  # axis, inner face pos, outward dir, a0, a1, openings, inner material
    ("x", 0, -1, -.15, 14.15, [(.7, 3.1, -.2, DOOR), (4.3, 6.0, .75, 2.2), (11.2, 13.3, .62, 2.15)], "plaster"),    # street (south)
    ("y", 0, -1, 0, 10.0, [(4.3, 5.7, .9, 2.1)], "plaster"),                                                        # west
    ("x", 10.0, 1, -.15, 5.65, [(1.0, 4.8, .35, 1.10)], "plaster"),                                                 # bedroom north
    ("y", 5.5, 1, 6.45, 10.0, [(7.0, 8.4, .02, DOOR)], "plaster"),                                                  # bedroom east -> engawa
    ("y", 10.5, -1, 6.45, 10.0, [(7.2, 9.4, 1.95, 2.45)], "bath_stone"),                                            # bath west -> engawa
    ("x", 10.0, 1, 10.35, 14.15, [(10.62, 13.9, .02, 2.62)], "bath_stone"),                                         # bath north -> pocket garden
    ("y", 14.0, 1, 0, 10.0, [(1.2, 3.4, 1.0, 2.15)], "plaster"),                                                    # east
]
for ax, p, d, a0, a1, ops, inner in ext:
    zb = -.16
    ti = sorted((p, p + d * .07)); to = sorted((p + d * .07, p + d * .15))
    top = H + .12
    if ax == "y" and p == 14.0:       # east wall: plaster in tea room, stone in bath
        B.wall(C_INT, "Wall_East", "clay_wall", ax, *ti, a0, 5.4, zb, top, ops)
        B.wall(C_INT, "Wall_EastBath", "bath_stone", ax, *ti, 5.4, a1, zb, top, [], grain="y")
    elif p == 0 and ax == "x":
        B.wall(C_INT, "Wall_South", inner, ax, *ti, a0, 10.5, zb, top, ops)
        B.wall(C_INT, "Wall_SouthTea", "clay_wall", ax, *ti, 10.5, a1, zb, top, ops)
    else:
        B.wall(C_INT, "Wall_Ext_Inner", inner, ax, *ti, a0, a1, zb, top, ops)
    B.wall(C_EXT, "Cladding_ShouSugiBan", "sugi_ban", ax, *to, a0, a1, zb, top, ops, grain="z", collide=True)
    for o in ops:
        mid = p + d * .075
        trim(C_EXT, "Window_Casings", "hinoki" if inner != "bath_stone" else "dark_timber", ax, mid, o[0], o[1], max(o[2], -.1), o[3], w=.05, d=.19, sill=o[2] > .3)
# corner boards
for x, y in ((-.15, -.15), (14.05, -.15), (-.15, 10.05), (5.55, 10.05), (10.35, 10.05), (14.05, 10.05)):
    B.box(C_EXT, "Corner_Posts", "dark_timber", x - .012, y - .012, -.2, x + .112, y + .112, H + .1)

# =============================================================== interior walls (10 cm)
def iwall(name, axis, pos, a0, a1, ma, mb, ops=()):
    """ma = material on the low side, mb = material on the high side."""
    B.wall(C_INT, name, ma, axis, pos - .05, pos, a0, a1, -.16, H + .1, ops, collide=True)
    B.wall(C_INT, name, mb, axis, pos, pos + .05, a0, a1, -.16, H + .1, ops, collide=True)

iwall("Wall_Genkan_Bedroom", "x", 3.45, 0, 3.5, "plaster", "plaster")
iwall("Wall_Living_BedroomW", "y", 3.5, 3.0, 6.5, "plaster", "plaster")
iwall("Wall_Living_BedroomN", "x", 6.5, 3.5, 5.6, "plaster", "plaster", [(4.35, 5.35, -.2, DOOR)])
iwall("Wall_Living_Tea", "y", 10.5, 0, 5.4, "plaster", "clay_wall", [(2.4, 4.8, .19, 2.36)])
iwall("Wall_Living_Bath", "y", 10.5, 5.4, 6.55, "plaster", "bath_stone", [(5.5, 6.5, -.2, DOOR)])
iwall("Wall_Tea_Bath", "x", 5.45, 10.45, 14.0, "clay_wall", "bath_stone")
trim(C_INT, "Door_Casings", "dark_timber", "x", 6.5, 4.35, 5.35, 0, DOOR, d=.12, w=.05)
trim(C_INT, "Door_Casings", "dark_timber", "y", 10.5, 2.4, 4.8, .2, 2.36, d=.12, w=.05)
B.box(C_INT, "Door_Casings", "dark_timber", 10.44, 5.45, DOOR, 10.56, 6.55, DOOR + .06)
# skirting
for a in [("x", 6.43, 3.55, 4.3), ("x", 6.43, 5.4, 5.6), ("x", .012, 3.55, 6.25)]:
    frame_box(C_INT, "Skirting", "dark_timber", a[0], a[1], .02, a[2], a[3], 0, .05)

# =============================================================== genkan
sheet_y = .0
for i, (a0, a1, y) in enumerate(((1.9, 3.1, -.055), (1.86, 3.06, -.10))):     # one leaf slid behind the other: 1.2 m clear
    z0 = -.15
    frame_box(C_GLASS, "Genkan_Doors", "dark_timber", "x", y, .036, a0, a0 + .06, z0, DOOR)
    frame_box(C_GLASS, "Genkan_Doors", "dark_timber", "x", y, .036, a1 - .06, a1, z0, DOOR)
    frame_box(C_GLASS, "Genkan_Doors", "dark_timber", "x", y, .036, a0, a1, DOOR - .06, DOOR)
    frame_box(C_GLASS, "Genkan_Doors", "dark_timber", "x", y, .036, a0, a1, z0, z0 + .12)
    slats(C_GLASS, "Genkan_Doors", "dark_timber", "x", y, a0 + .06, a1 - .06, z0 + .12, DOOR - .06, w=.022, d=.026, pitch=.075)
    if i == 0:
        sheet(C_GLASS, "Genkan_Doors", "glass_frosted", "x", y - .016, a0 + .06, a1 - .06, z0 + .12, DOOR - .06)
B.col.box(1.86, -.15, 3.1, 0, -.2, 3, "genkan_door")
# koshi cedar privacy screen
slats(C_INT, "Genkan_Koshi", "oak", "y", 3.44, .02, .98, 0, H, w=.032, d=.07, pitch=.082)
B.box(C_INT, "Genkan_Koshi", "dark_timber", 3.39, 0, -.0, 3.49, 1.02, .06)
B.box(C_INT, "Genkan_Koshi", "dark_timber", 3.39, .98, 0, 3.49, 1.06, H)
B.col.box(3.38, 0, 3.5, 1.06, -.2, 3, "koshi")
# header above the genkan opening
B.box(C_INT, "Genkan_Header", "dark_timber", 3.38, 1.06, 2.42, 3.5, 3.0, 2.60)
B.box(C_INT, "Genkan_Header", "plaster", 3.40, 1.06, 2.60, 3.48, 3.0, H)
# floating shoe cabinet recessed in the north niche + under-glow
B.box(C_INT, "Genkan_ShoeCabinet", "oak", .12, 3.0, .12, 2.75, 3.4, .92, grain="x", collide=True)
B.box(C_INT, "Genkan_ShoeCabinet", "stone_dark", .10, 2.985, .92, 2.77, 3.4, .95)
for i in range(1, 5):
    x = .12 + 2.63 * i / 5
    B.box(C_INT, "Genkan_ShoeGaps", "black_metal", x - .003, 2.996, .13, x + .003, 3.01, .91)
B.box(C_INT, "Genkan_LED", "glow_strip", .2, 3.2, .108, 2.67, 3.22, .119)
B.box(C_INT, "Genkan_NicheSide", "plaster", 2.77, 2.98, -.15, 3.5, 3.4, H, collide=True)
B.box(C_INT, "Genkan_NicheSide", "plaster", 0, 3.0, 2.2, 2.77, 3.4, H)
slats(C_INT, "Genkan_NicheSlats", "oak", "x", 3.385, .03, 2.75, .95, 2.2, w=.03, d=.02, pitch=.06)
B.box(C_INT, "Genkan_LED", "glow_strip", .1, 3.36, 2.185, 2.7, 3.38, 2.199)
B.box(C_INT, "Genkan_Bench", "oak", .1, .55, .24, .5, 1.75, .30, grain="y", collide=True)
B.box(C_INT, "Genkan_Bench", "black_metal", .15, .6, -.15, .45, .64, .24); B.box(C_INT, "Genkan_Bench", "black_metal", .15, 1.66, -.15, .45, 1.7, .24)

# =============================================================== living room + kitchen
zc = H + .02
B.box(C_INT, "Ceiling_Living", "ceiling_hinoki", 3.5, 0, H, 10.5, 6.5, H + .1, grain="x")
for i in range(7):
    x = 4.0 + i
    B.box(C_INT, "Ceiling_Beams", "dark_timber", x - .06, 0, H - .19, x + .06, 6.5, H)
B.box(C_INT, "Ceiling_Beams", "dark_timber", 3.5, 3.08, H - .27, 10.5, 3.24, H - .03)
# garden glazing: 4 leaves, two centre leaves slid behind the outer ones -> 2.5 m clear opening
DZ = 2.42
for a0, a1, y in ((5.6, 6.88, 6.53), (9.12, 10.4, 6.53), (5.68, 6.96, 6.475), (9.04, 10.32, 6.475)):
    glass_panel("Living_SlidingGlass", "x", y, a0, a1, 0, DZ)
frame_box(C_GLASS, "Living_GlassFrame", "black_metal", "x", 6.5, .14, 5.5, 10.5, DZ, DZ + .07)
frame_box(C_GLASS, "Living_GlassFrame", "black_metal", "x", 6.5, .14, 5.5, 10.5, -.03, .004)
sheet(C_GLASS, "Living_Transom", "glass", "x", 6.5, 5.6, 10.4, DZ + .07, H)
for x in (5.55, 10.45):
    frame_box(C_GLASS, "Living_GlassFrame", "black_metal", "x", 6.5, .14, x - .05, x + .05, 0, H + .1)
for i in range(1, 4):
    x = 5.6 + 4.8 * i / 4
    frame_box(C_GLASS, "Living_GlassFrame", "black_metal", "x", 6.5, .05, x - .018, x + .018, DZ + .07, H)
# street window (entrance hall) with exterior koshi
for a in ((4.3, 5.15), (5.15, 6.0)):
    glass_panel("Living_StreetWindow", "x", -.06, *a, .75, 2.2, collide=False)
slats(C_EXT, "Koshi_Street", "dark_timber", "x", -.19, 4.2, 6.1, .66, 2.28, w=.03, d=.04, pitch=.09)
for z in (.62, 2.28): B.box(C_EXT, "Koshi_Street", "dark_timber", 4.16, -.215, z, 6.14, -.165, z + .04)

# kitchen wall X 6.3..10.4
kx0, kx1 = 6.3, 10.42
B.box(C_INT, "Kitchen_Tall", "charcoal", 9.72, .005, 0, kx1, .64, H - .0, collide=True)
B.box(C_INT, "Kitchen_Gaps", "black_metal", 10.065, .635, .08, 10.071, .643, 2.5)
B.box(C_INT, "Kitchen_Gaps", "black_metal", 9.72, .635, 1.2, kx1, .643, 1.206)
B.box(C_INT, "Kitchen_Plinth", "black_metal", kx0 + .02, .01, 0, 9.72, .55, .1)
B.box(C_INT, "Kitchen_Base", "charcoal", kx0, .005, .1, 9.72, .60, .86, collide=True)
for i in range(1, 6):
    x = kx0 + (9.72 - kx0) * i / 6
    B.box(C_INT, "Kitchen_Gaps", "black_metal", x - .003, .59, .11, x + .003, .603, .85)
B.box(C_INT, "Kitchen_Gaps", "oak", kx0 + .02, .598, .80, 9.70, .618, .825)                     # oak finger-pull rail
# counter with real recesses: sink X 7.0-7.75, hob X 8.35-9.15
for x0, x1 in ((kx0 - .02, 7.0), (7.75, 8.35), (9.15, 9.72)):
    B.box(C_INT, "Kitchen_Counter", "stone_dark", x0, .0, .86, x1, .62, .90)
for x0, x1 in ((7.0, 7.75), (8.35, 9.15)):
    B.box(C_INT, "Kitchen_Counter", "stone_dark", x0, 0, .86, x1, .12, .90)
    B.box(C_INT, "Kitchen_Counter", "stone_dark", x0, .52, .86, x1, .62, .90)
B.box(C_INT, "Kitchen_Sink", "steel", 7.0, .12, .862, 7.75, .52, .866)
for r in ((7.0, .12, 7.02, .52), (7.73, .12, 7.75, .52), (7.0, .12, 7.75, .14), (7.0, .5, 7.75, .52)):
    B.box(C_INT, "Kitchen_Sink", "steel", r[0], r[1], .862, r[2], r[3], .897)
B.tube(C_INT, "Kitchen_Tap", "black_metal", (7.37, .07, .9), (7.37, .07, 1.22), .013)
B.tube(C_INT, "Kitchen_Tap", "black_metal", (7.37, .07, 1.21), (7.37, .29, 1.21), .011)
B.box(C_INT, "Kitchen_Hob", "black_glass", 8.35, .12, .862, 9.15, .52, .893)
for x, y in ((8.55, .32), (8.95, .32)):
    B.lathe(C_INT, "Kitchen_Hob", "steel", x, y, [(.085, .8935), (.09, .895), (.094, .8935)], n=28)
B.box(C_INT, "Kitchen_Backsplash", "stone_dark", kx0 - .02, .0, .90, 9.72, .014, 1.50)
B.box(C_INT, "Kitchen_Upper", "charcoal", kx0, 0, 1.5, 9.72, .33, 2.34)
slats(C_INT, "Kitchen_UpperSlats", "oak", "x", .345, kx0, 9.72, 1.5, 2.34, w=.036, d=.028, pitch=.06)
B.box(C_INT, "Kitchen_Upper", "charcoal", kx0, 0, 2.34, 9.72, .36, H)
B.box(C_INT, "Kitchen_LED", "glow_strip", kx0 + .05, .27, 1.488, 9.68, .29, 1.4995)
B.box(C_INT, "Kitchen_EndPanel", "oak", kx0 - .05, .0, 0, kx0 - .02, .64, H, grain="z", collide=True)
B.box(C_INT, "Kitchen_Shelf", "oak", 7.9, .015, 1.17, 9.5, .15, 1.195)

# sideboard under the street window
B.box(C_INT, "Living_Sideboard", "oak", 4.25, .05, .18, 6.0, .47, .60, grain="x", collide=True)
B.box(C_INT, "Living_Sideboard", "black_metal", 4.35, .1, 0, 4.38, .42, .18); B.box(C_INT, "Living_Sideboard", "black_metal", 5.87, .1, 0, 5.9, .42, .18)
for x in (4.83, 5.42): B.box(C_INT, "Living_SideboardGaps", "black_metal", x - .003, .466, .19, x + .003, .473, .59)
B.box(C_INT, "Living_Rug", "rug", 3.62, 2.9, 0, 6.15, 6.0, .012)
# art above sofa: plaster relief panel in timber frame
B.box(C_INT, "Living_Art", "dark_timber", 3.552, 3.75, 1.15, 3.585, 5.15, 1.95)
B.box(C_INT, "Living_Art", "washi", 3.58, 3.78, 1.18, 3.59, 5.12, 1.92)
for y, r, m in ((4.2, .24, "indigo"), (4.72, .13, "clay")):
    n = 40; P = [(3.5915, y + math.cos(2 * math.pi * i / n) * r, 1.55 + math.sin(2 * math.pi * i / n) * r) for i in range(n)]
    B.poly(C_INT, "Living_ArtDiscs", m, P, [(p[1], p[2]) for p in P])

# =============================================================== tea room
B.box(C_INT, "Ceiling_Tea", "ceiling_hinoki", 10.5, 0, H, 14.0, 5.4, H + .1, grain="y")
for i in range(7):
    x = 10.9 + i * .47
    B.box(C_INT, "Ceiling_TeaBattens", "dark_timber", x - .012, 0, H - .025, x + .012, 4.8, H)
# half-open shoji: 2.4 m opening, one 1.2 m leaf slid over the other -> Y 3.6..4.8 clear
shoji("Tea_Shoji", "y", 10.525, 2.42, 3.60, .20, 2.36, cols=4, rows=7, kick=.32)
shoji("Tea_Shoji", "y", 10.475, 2.40, 3.58, .20, 2.36, cols=4, rows=7, kick=.32)
shoji("Tea_WindowS", "x", -.03, 11.2, 12.25, .62, 2.15, cols=4, rows=5, collide=False)
shoji("Tea_WindowS", "x", -.03, 12.25, 13.3, .62, 2.15, cols=4, rows=5, collide=False)
slats(C_EXT, "Koshi_Tea", "dark_timber", "x", -.19, 11.1, 13.4, .53, 2.23, w=.03, d=.04, pitch=.09)
for z in (.49, 2.23): B.box(C_EXT, "Koshi_Tea", "dark_timber", 11.06, -.215, z, 13.44, -.165, z + .04)
shoji("Tea_WindowE", "y", 14.03, 1.2, 2.3, 1.0, 2.15, cols=5, rows=4, collide=False)
shoji("Tea_WindowE", "y", 14.03, 2.3, 3.4, 1.0, 2.15, cols=5, rows=4, collide=False)
# tokonoma: raised slab, post, lowered lintel, scroll, staggered shelves
B.box(C_INT, "Tokonoma", "dark_timber", 10.55, 4.72, .19, 13.02, 5.4, .32, grain="x")
B.box(C_INT, "Tokonoma", "stone_dark", 10.57, 4.76, .32, 12.9, 5.395, .328)
B.col.box(10.55, 4.86, 14, 5.4, 0, 3, "tokonoma")
B.lathe(C_INT, "Tokonoma_Post", "dark_timber", 12.98, 4.78, [(.062, .19), (.055, 1.4), (.058, H)], n=12, wob=.06)
B.box(C_INT, "Tokonoma", "dark_timber", 10.55, 4.74, 2.28, 12.95, 4.82, 2.38)
B.box(C_INT, "Tokonoma_Lintel", "clay_wall", 10.55, 4.75, 2.38, 12.95, 4.81, H)
B.box(C_INT, "Tokonoma_Shelves", "oak", 13.03, 4.8, .19, 14, 5.4, .58, grain="x")
B.box(C_INT, "Tokonoma_Shelves", "dark_timber", 13.03, 5.02, 1.12, 13.62, 5.4, 1.145)
B.box(C_INT, "Tokonoma_Shelves", "dark_timber", 13.45, 5.02, 1.36, 14, 5.4, 1.385)
B.box(C_INT, "Tokonoma_Shelves", "dark_timber", 13.5, 5.04, 1.145, 13.53, 5.38, 1.36)
B.box(C_INT, "Tokonoma_Scroll", "indigo", 11.30, 5.375, .85, 11.84, 5.385, 2.18)
B.box(C_INT, "Tokonoma_Scroll", "washi", 11.35, 5.368, 1.05, 11.79, 5.376, 1.98)
B.tube(C_INT, "Tokonoma_Scroll", "dark_timber", (11.26, 5.37, .85), (11.88, 5.37, .85), .016)
n = 60
for i in range(n - 6):                                       # brushed enso circle
    a, b = (2 * math.pi * (k / n) + 1.9 for k in (i, i + 1)); t = i / (n - 7)
    w0, w1 = (.012 + .022 * math.sin(math.pi * min(1, v * 1.15)) for v in (t, t + 1 / n))
    q = lambda r, g: (11.57 + math.cos(g) * r, 5.366, 1.58 + math.sin(g) * r)
    B.poly(C_INT, "Tokonoma_Enso", "ink", [q(.15 - w0, a), q(.15 + w0 * .4, a), q(.15 + w1 * .4, b), q(.15 - w1, b)], [(0, 0)] * 4)
# washi ceiling pendant
B.box(C_INT, "Tea_Pendant", "glow_paper", 12.05, 2.12, 2.30, 12.45, 2.52, 2.58)
for x in (12.04, 12.44):
    for y in (2.11, 2.51): B.box(C_INT, "Tea_PendantFrame", "dark_timber", x, y, 2.28, x + .02, y + .02, H)
for z in (2.28, 2.585):
    for a in ((12.04, 2.11, 12.46, 2.13), (12.04, 2.51, 12.46, 2.53), (12.04, 2.11, 12.06, 2.53), (12.44, 2.11, 12.46, 2.53)):
        B.box(C_INT, "Tea_PendantFrame", "dark_timber", a[0], a[1], z, a[2], a[3], z + .018)

# =============================================================== bedroom
B.box(C_INT, "Ceiling_Bedroom", "plaster", 0, 3.5, H, 3.5, 6.5, H + .1)
B.box(C_INT, "Ceiling_Bedroom", "plaster", 0, 6.5, H, 5.5, 10.0, H + .1)
# dropped cove along the headboard wall
B.box(C_INT, "Ceiling_BedCove", "hinoki", .0, 6.6, 2.58, .62, 9.98, 2.62, grain="y")
B.box(C_INT, "Ceiling_BedCove", "hinoki", .60, 6.6, 2.58, .62, 9.98, 2.70, grain="y")
B.box(C_INT, "Ceiling_BedCoveLED", "glow_strip", .50, 6.7, 2.622, .53, 9.9, 2.636)
B.box(C_INT, "Bedroom_HeadWall", "dark_timber", 0, 6.6, 0, .02, 9.98, 2.58, grain="z")
slats(C_INT, "Bedroom_HeadSlats", "oak", "y", .037, 6.62, 9.97, 0, 2.58, w=.036, d=.034, pitch=.062)
for y in (6.66, 9.24):                                      # nightstands either side of the bed
    B.box(C_INT, "Bedroom_Nightstand", "oak", .08, y, .16, .5, y + .32, .42, grain="y", collide=True)
    B.box(C_INT, "Bedroom_Nightstand", "black_metal", .14, y + .05, 0, .44, y + .27, .16)
    B.lathe(C_INT, "Bedroom_Pendant", "glow_paper", .3, y + .16, [(.0, 1.02), (.07, 1.03), (.10, 1.12), (.10, 1.24), (.07, 1.33), (.0, 1.34)], n=20)
    B.tube(C_INT, "Bedroom_PendantCord", "black_metal", (.3, y + .16, 1.34), (.3, y + .16, 2.58), .004, n=6)
glass_panel("Bedroom_GardenWindow", "x", 10.06, 1.0, 2.9, .35, 1.10, collide=False)
glass_panel("Bedroom_GardenWindow", "x", 10.06, 2.9, 4.8, .35, 1.10, collide=False)
B.box(C_INT, "Bedroom_WindowBench", "hinoki", 2.9, 9.66, .27, 5.3, 9.99, .33, grain="x", collide=True)
B.box(C_INT, "Bedroom_WindowBench", "hinoki", 2.95, 9.68, 0, 3.0, 9.98, .27); B.box(C_INT, "Bedroom_WindowBench", "hinoki", 5.2, 9.68, 0, 5.25, 9.98, .27)
for a in ((7.0, 7.7), (7.7, 8.4)):
    shoji("Bedroom_ShojiEngawa", "y", 5.56, *a, .02, DOOR, cols=3, rows=7, kick=.32)
for a in ((4.3, 5.0), (5.0, 5.7)):
    shoji("Bedroom_ShojiW", "y", -.05, *a, .9, 2.1, cols=3, rows=4, collide=False)
# fusuma: door slid open against the bedroom side, and oshiire closet fronts
def fusuma(group, axis, pos, a0, a1, z0, z1, side):
    frame_box(C_GLASS, group, "washi", axis, pos, .024, a0 + .02, a1 - .02, z0 + .02, z1 - .02)
    for s, e, lo, hi in ((a0, a0 + .02, z0, z1), (a1 - .02, a1, z0, z1), (a0, a1, z0, z0 + .02), (a0, a1, z1 - .02, z1)):
        frame_box(C_GLASS, group, "dark_timber", axis, pos, .034, s, e, lo, hi)
    c = (a0 + .10, z0 + .92); P = []
    for i in range(18):
        t = 2 * math.pi * i / 18; a, z = c[0] + math.cos(t) * .03, c[1] + math.sin(t) * .03
        P.append((a, pos + side * .0135, z) if axis == "x" else (pos + side * .0135, a, z))
    B.poly(C_GLASS, group + "_Pull", "black_metal", P if side * (1 if axis == "y" else -1) > 0 else P[::-1], [(0, 0)] * 18)
fusuma("Bedroom_FusumaDoor", "x", 6.575, 3.30, 4.33, .005, DOOR, 1)
B.col.box(3.30, 6.5, 4.35, 6.60, 0, 3, "fusuma")
for i in range(3):
    fusuma("Bedroom_Oshiire", "x", 3.53, .15 + i * 1.08, .15 + (i + 1) * 1.08, .04, 2.3, 1)
B.box(C_INT, "Bedroom_OshiireHead", "dark_timber", .05, 3.5, 2.30, 3.45, 3.56, 2.37)
# low writing desk in the reading alcove
B.box(C_INT, "Bedroom_Desk", "oak", .06, 4.35, .34, .56, 5.65, .38, grain="y", collide=True)
for y in (4.42, 5.55): B.box(C_INT, "Bedroom_Desk", "oak", .1, y, 0, .5, y + .04, .34)
B.box(C_INT, "Bedroom_Rug", "rug", .9, 6.9, 0, 3.5, 9.1, .012)

# =============================================================== bath
B.box(C_INT, "Ceiling_Bath", "ceiling_hinoki", 10.5, 5.45, H, 14.0, 10.0, H + .1, grain="y")
for i, (a0, a1) in enumerate(((10.62, 11.7), (11.7, 12.8), (12.8, 13.9))):
    glass_panel("Bath_GardenGlass", "x", 10.07, a0, a1, .02, 2.62, glass="glass_frosted" if i == 0 else "glass")
glass_panel("Bath_Clerestory", "y", 10.43, 7.2, 8.3, 1.95, 2.45, glass="glass_frosted", collide=False)
glass_panel("Bath_Clerestory", "y", 10.43, 8.3, 9.4, 1.95, 2.45, glass="glass_frosted", collide=False)
# sliding hinoki door parked open on the bath side
B.box(C_GLASS, "Bath_SlidingDoor", "hinoki", 10.565, 6.55, 0, 10.60, 7.55, DOOR, grain="z")
slats(C_GLASS, "Bath_SlidingDoor", "dark_timber", "y", 10.607, 6.6, 7.5, .05, DOOR - .05, w=.02, d=.014, pitch=.09)
B.col.box(10.5, 6.55, 10.62, 7.55, 0, 3, "bath_door")
B.box(C_INT, "Bath_DoorTrack", "black_metal", 10.555, 5.5, DOOR + .01, 10.61, 7.6, DOOR + .05)
# floating stone double vanity
B.box(C_INT, "Bath_Vanity", "oak", 13.50, 6.15, .46, 14, 8.05, .74, grain="y", collide=True)
B.box(C_INT, "Bath_VanityTop", "stone_dark", 13.44, 6.1, .74, 14, 8.1, .80)
B.box(C_INT, "Bath_VanityGaps", "black_metal", 13.495, 7.097, .47, 13.503, 7.103, .73)
for y in (6.62, 7.58):
    B.lathe(C_INT, "Bath_Basins", "ceramic_white", 13.70, y, [(.0, .80), (.12, .80), (.185, .88), (.20, .925), (.19, .925), (.17, .88), (.10, .825), (.0, .82)], n=32)
    B.tube(C_INT, "Bath_Taps", "black_metal", (13.995, y, 1.06), (13.80, y, 1.06), .011)
    B.tube(C_INT, "Bath_Taps", "black_metal", (13.805, y, 1.065), (13.805, y, 1.02), .010)
def disc(group, mat, x, y, z, r0, r1, n=56):
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        q = lambda r, t: (x, y + math.cos(t) * r, z + math.sin(t) * r)
        P = [q(r1, a), q(r0, a), q(r0, b), q(r1, b)] if r0 else [q(r1, a), (x, y, z), q(r1, b)]
        B.poly(C_INT, group, mat, P, [(0, 0)] * len(P))
disc("Bath_MirrorGlow", "glow_soft", 13.965, 7.1, 1.62, .47, .53)
disc("Bath_Mirror", "mirror", 13.955, 7.1, 1.62, 0, .48)
# duckboard, stool, bucket, towel shelf, rain shower
for i in range(9):
    B.box(C_INT, "Bath_Duckboard", "hinoki", 11.0 + i * .2, 7.95, .005, 11.15 + i * .2, 8.6, .035)
for y in (8.05, 8.42): B.box(C_INT, "Bath_Duckboard", "hinoki", 11.0, y, -.02, 12.75, y + .05, .005)
B.box(C_INT, "Bath_Stool", "hinoki", 10.72, 8.72, .24, 11.04, 8.98, .27);
for y in (8.74, 8.93): B.box(C_INT, "Bath_Stool", "hinoki", 10.74, y, -.02, 11.02, y + .03, .24)
B.lathe(C_INT, "Bath_Bucket", "hinoki", 10.88, 9.36, [(0, -.02), (.10, -.02), (.125, .17), (.112, .17), (.09, .0), (0, .0)], n=20)
B.tube(C_INT, "Bath_Shower", "black_metal", (10.53, 9.0, 1.0), (10.53, 9.0, 1.88), .011)
B.tube(C_INT, "Bath_Shower", "black_metal", (10.53, 9.0, 1.87), (10.78, 9.0, 1.84), .010)
B.lathe(C_INT, "Bath_Shower", "black_metal", 10.78, 9.0, [(0, 1.82), (.09, 1.82), (.09, 1.835), (0, 1.845)], n=20)
B.box(C_INT, "Bath_TowelShelf", "hinoki", 11.4, 5.5, 1.35, 12.7, 5.74, 1.38)
B.box(C_INT, "Bath_LED", "glow_strip", 11.42, 5.505, 1.335, 12.68, 5.52, 1.349)
for i, x in enumerate((11.6, 11.95, 12.3)):
    for k in range(3 - (i % 2)): B.box(C_INT, "Bath_Towels", "linen", x - .13, 5.53, 1.38 + k * .06, x + .13, 5.72, 1.435 + k * .06)

# genkan ceiling
B.box(C_INT, "Ceiling_Genkan", "ceiling_hinoki", 0, 0, H, 3.5, 3.5, H + .1, grain="x")

# =============================================================== roof (irimoya main + kirizuma wings, shared concave curve)
Z0 = 2.98
P = lambda e: Z0 + .30 * e + .055 * e * e                     # height at horizontal distance e from the eave
XW, XE, YS, YN, YG = -.9, 14.9, -1.0, 7.1, 10.95              # eave lines, wing gable end
EG = 1.6                                                       # hip skirt depth
XG0, XG1 = XW + EG, XE - EG
YC = (YS + YN) / 2; EM = (YN - YS) / 2
WL = (XW, 6.45); WR = (9.55, XE)
KP = .27
PROF = [(0, 0), (.1, .040), (.21, .062), (.32, .040), (.42, 0), (.71, -.010)]


def lift(c, a0, a1):
    """sori: gentle upturn of the eave line toward corners."""
    t = abs((c - (a0 + a1) / 2) / ((a1 - a0) / 2))
    return .13 * t ** 4


def slope(to_xyz, c0, c1, emin, emax, lift_rng, flip, rows=7, eave=True, sof=True):
    cols = []
    k = math.floor(c0 / KP)
    while k * KP < c1:
        cols += [((k + s) * KP, z) for s, z in PROF if c0 < (k + s) * KP < c1]; k += 1
    cols = [(c0, 0)] + cols + [(c1, 0)]
    def col_pts(c, dz, rr):
        a, b = max(0, emin(c)), max(emin(c), emax(c))
        L = lift(c, *lift_rng)
        return [to_xyz(c, a + (b - a) * r / rr, P(a + (b - a) * r / rr) + dz + L * max(0, 1 - (a + (b - a) * r / rr) / 2.2)) + (a + (b - a) * r / rr,) for r in range(rr + 1)]
    def strip(cs, group, mat, off, rr, rev, smooth):
        pts = [(c, col_pts(c, z + off, rr)) for c, z in cs]
        for (ca, A), (cb, Bb) in zip(pts, pts[1:]):
            for r in range(rr):
                q = [A[r], Bb[r], Bb[r + 1], A[r + 1]]; cc = [ca, cb, cb, ca]
                if abs(A[r + 1][3] - A[r][3]) + abs(Bb[r + 1][3] - Bb[r][3]) < 1e-5: continue
                tu, tv = TILE[mat]
                uv = [(cc[i] / tu, q[i][3] / tv) for i in range(4)]
                v = [x[:3] for x in q]
                if rev: v, uv = v[::-1], uv[::-1]
                B.poly(C_EXT, group, mat, v, uv, smooth)
    strip(cols, "Roof_Kawara", "kawara", 0, rows, flip, True)
    n = max(2, int((c1 - c0) / .7)); plain = [(c0 + (c1 - c0) * i / n, 0) for i in range(n + 1)]
    if sof:
        strip(plain, "Roof_Soffit", "ceiling_hinoki", -.10, 4, not flip, False)
    if eave:
        for (ca, _), (cb, _) in zip(plain, plain[1:]):
            if emin((ca + cb) / 2) > .02: continue
            za, zb = Z0 + lift(ca, *lift_rng), Z0 + lift(cb, *lift_rng)
            B.beam(C_EXT, "Roof_Fascia", "dark_timber", to_xyz(ca, .015, za - .055), to_xyz(cb, .015, zb - .055), .04, .10)
        k = math.ceil(c0 / KP)
        while k * KP < c1 - .1:                                # round eave-end tiles
            c = (k + .21) * KP
            if c0 < c < c1 and emin(c) <= .02:
                z = Z0 + lift(c, *lift_rng) + .012
                B.tube(C_EXT, "Roof_EaveCaps", "kawara", to_xyz(c, -.03, z), to_xyz(c, .05, z + .015), .052, n=10, smooth=False)
            k += 1
        c = c0 + .35                                            # exposed rafters under the deep eave
        while c < c1 - .2:
            if emin(c) <= .02 and emax(c) > .3:
                e1 = min(1.15, emax(c)); L = lift(c, *lift_rng)
                B.beam(C_EXT, "Roof_Rafters", "hinoki", to_xyz(c, .06, P(.06) + L - .155), to_xyz(c, e1, P(e1) + L * .5 - .155), .055, .09)
            c += .42


BIG = 99
emaxS = lambda x: min(EM, x - XW if x < XG0 else BIG, XE - x if x > XG1 else BIG)
def eminN(x):                                                   # valley: stop where a wing roof takes over
    if x < WL[1]: return min(x - WL[0], WL[1] - x, EM) - .06
    if x > WR[0]: return min(x - WR[0], WR[1] - x, EM) - .06
    return 0
main_l = (XW, XE)
slope(lambda x, e, z: (x, YS + e, z), XW + .001, XE - .001, lambda x: 0, emaxS, main_l, False)
slope(lambda x, e, z: (x, YN - e, z), XG0, XG1, eminN, lambda x: EM, main_l, True)
# west / east skirts continue straight into the wing outer slopes
def skirt(side, wing):
    X = XW if side < 0 else XE; hw = (wing[1] - wing[0]) / 2
    f = (lambda y, e, z: (X + e, y, z)) if side < 0 else (lambda y, e, z: (X - e, y, z))
    emax = lambda y: min(EG + .02, y - YS) if y < 3.3 else hw
    slope(f, YS + .001, YG, lambda y: 0, emax, (YS, YG), side < 0)
    # wing inner slope facing the courtyard
    Xi = wing[1] if side < 0 else wing[0]
    f2 = (lambda y, e, z: (Xi - e, y, z)) if side < 0 else (lambda y, e, z: (Xi + e, y, z))
    slope(f2, 4.2, YG, lambda y: max(0, YN - y) if y < YN else 0, lambda y: max(hw, YN - y if y < YN else 0) if YN - y < hw else hw, (3.0, YG), side > 0)
skirt(-1, WL); skirt(1, WR)


def ridge(p, q, w=.26, h=.24, ends=(True, True)):
    p, q = Vector(p), Vector(q); d = (q - p).normalized()
    for i, (ww, zz) in enumerate(((w + .06, .04), (w, .10), (w - .05, .16))):
        o = Vector((0, 0, zz)); B.beam(C_EXT, "Roof_Ridge", "kawara", p + o, q + o, ww, .055)
    o = Vector((0, 0, h)); B.tube(C_EXT, "Roof_Ridge", "kawara", p + o, q + o, .085, n=12)
    for e, (pt, s) in zip(ends, ((p, -1), (q, 1))):               # onigawara end ornament
        if e:
            c = pt + d * s * .03
            B.beam(C_EXT, "Roof_Onigawara", "kawara", c + Vector((0, 0, -.06)), c + Vector((0, 0, .42)), .34, .09) if abs(d.y) > .5 else \
                B.box(C_EXT, "Roof_Onigawara", "kawara", c.x - .045, c.y - .17, c.z - .06, c.x + .045, c.y + .17, c.z + .42)
            B.tube(C_EXT, "Roof_Onigawara", "kawara", c + Vector((0, 0, .46)) - d * .14, c + Vector((0, 0, .46)) + d * .14, .07, n=12)


ridge((XG0 - .28, YC, P(EM) - .02), (XG1 + .28, YC, P(EM) - .02))
hwL, hwR = (WL[1] - WL[0]) / 2, (WR[1] - WR[0]) / 2
ridge(((WL[0] + WL[1]) / 2, 4.0, P(hwL) - .02), ((WL[0] + WL[1]) / 2, YG + .02, P(hwL) - .02), ends=(False, True))
ridge(((WR[0] + WR[1]) / 2, 5.3, P(hwR) - .02), ((WR[0] + WR[1]) / 2, YG + .02, P(hwR) - .02), ends=(False, True))
for X, s in ((XW, 1), (XE, -1)):                                  # hip ridges on the street corners
    pts = [(X + s * e, YS + e, P(e) + .13 * max(0, 1 - e / 2.2) + .05) for e in (.03, .55, 1.05, EG)]
    for a, b in zip(pts, pts[1:]):
        B.tube(C_EXT, "Roof_Ridge", "kawara", a, b, .085, n=10)
    # hip rafter below the corner so the soffit seam is covered
    B.beam(C_EXT, "Roof_Rafters", "hinoki", (X + s * .05, YS + .05, P(0) + .0), (X + s * 1.0, YS + 1.0, P(1.0) - .14), .09, .12)


def gable(axis, pos, out, c, hw, e_from, zbase, over):
    """Triangular gable wall + bargeboards following the roof curve. e_from: half width where wall starts."""
    n = 10
    prof = [(-hw + 2 * hw * i / (2 * n)) for i in range(2 * n + 1)]
    pt = lambda t, z, o=0: (pos + out * o, c + t, z) if axis == "x" else (c + t, pos + out * o, z)
    w = [t for t in prof if abs(t) <= e_from + 1e-6]
    for a, b in zip(w, w[1:]):
        za, zb = P(hw - abs(a)) - .06, P(hw - abs(b)) - .06
        if max(za, zb) <= zbase: continue
        q = [pt(a, zbase), pt(b, zbase), pt(b, max(zb, zbase)), pt(a, max(za, zbase))]
        uv = [(p2[2] / 2, (a if i in (0, 3) else b) / 2) for i, p2 in enumerate(q)]
        flip = (axis == "x") == (out > 0)
        B.poly(C_EXT, "Roof_GableWall", "plaster", q if flip else q[::-1], uv if flip else uv[::-1])
    for a, b in zip(prof, prof[1:]):
        za, zb = P(hw - abs(a)), P(hw - abs(b))
        if min(za, zb) < zbase - .45: continue
        B.beam(C_EXT, "Roof_Bargeboard", "dark_timber", pt(a, za - .10, over), pt(b, zb - .10, over), .05, .22)
    zt = P(hw)
    z = zbase + .12
    while z < zt - .35:                                            # timber lattice in the gable
        half = next((abs(t) for t in prof if P(hw - abs(t)) - .1 > z), 0) - .05
        if half > .1: B.beam(C_EXT, "Roof_GableLattice", "dark_timber", pt(-half, z, .03), pt(half, z, .03), .04, .05)
        z += .32
    B.beam(C_EXT, "Roof_GableLattice", "dark_timber", pt(0, zbase, .035), pt(0, zt - .15, .035), .10, .05)
    B.beam(C_EXT, "Roof_GableLattice", "dark_timber", pt(0, zt - .12, over + .03), pt(0, zt - .62, over + .03), .16, .04)  # gegyo pendant

gable("x", XG0 + .02, -1, YC, EM, EM - EG + .15, P(EG) - .03, .30)
gable("x", XG1 - .02, 1, YC, EM, EM - EG + .15, P(EG) - .03, .30)
gable("y", 10.155, 1, (WL[0] + WL[1]) / 2, hwL, hwL - .72, H + .12, .80)
gable("y", 10.155, 1, (WR[0] + WR[1]) / 2, hwR, hwR - .72, H + .12, .80)
# main gable overhang strips (roof edge beyond the gable wall)
for xa, xb in ((XG0 - .30, XG0 + .001), (XG1 - .001, XG1 + .30)):
    n = 8
    for s, Y in ((1, YS), (-1, YN)):
        for i in range(n):
            e0, e1 = EG - .05 + (EM - EG + .05) * i / n, EG - .05 + (EM - EG + .05) * (i + 1) / n
            q = [(xa, Y + s * e0, P(e0)), (xb, Y + s * e0, P(e0)), (xb, Y + s * e1, P(e1)), (xa, Y + s * e1, P(e1))]
            for dz, mat, rv in ((.03, "kawara", s < 0), (-.05, "ceiling_hinoki", s > 0)):
                v = [(p3[0], p3[1], p3[2] + dz) for p3 in q]; uv = [(p3[0] / 1.6, p3[1] / 2.4) for p3 in q]
                B.poly(C_EXT, "Roof_Kawara" if dz > 0 else "Roof_Soffit", mat, v[::-1] if rv else v, uv[::-1] if rv else uv)
# frieze board closing the gap between the wall tops and the sloping soffit
def frieze(axis, c0, c1, inner, outer, eave, rng):
    n = max(1, round((c1 - c0) / .7)); e = (outer + inner) / 2 - eave if eave < outer else eave - (outer + inner) / 2
    for i in range(n):
        a, b = c0 + (c1 - c0) * i / n, c0 + (c1 - c0) * (i + 1) / n
        top = P(e) - .055 + min(lift(a, *rng), lift(b, *rng)) * max(0, 1 - e / 2.2)
        lo, hi = sorted((inner, outer))
        r = (a, lo, 2.88, b, hi, top) if axis == "x" else (lo, a, 2.88, hi, b, top)
        B.box(C_EXT, "Roof_Frieze", "sugi_ban", *r, grain="z")
frieze("x", -.09, 14.09, .02, -.10, YS, (XW, XE))
frieze("y", -.09, 10.13, .02, -.10, XW, (YS, YG)); frieze("y", -.09, 10.13, 13.98, 14.10, XE, (YS, YG))
frieze("y", 6.9, 10.13, 5.48, 5.60, WL[1], (3.0, YG)); frieze("y", 6.9, 10.13, 10.52, 10.40, WR[0], (3.0, YG))
# engawa lean-to (hisashi)
ez = lambda y: 2.84 - (y - 6.5) * .165
xs = [5.66 + (10.34 - 5.66) * i / 120 for i in range(121)]
for xa, xb in zip(xs, xs[1:]):
    za, zb = (.02 * math.cos(2 * math.pi * x / .234) for x in (xa, xb))
    B.poly(C_EXT, "Roof_Hisashi", "kawara", [(xa, 6.58, ez(6.58) + za), (xa, 9.05, ez(9.05) + za), (xb, 9.05, ez(9.05) + zb), (xb, 6.58, ez(6.58) + zb)][::-1],
           [(xa / 1.6, 0), (xa / 1.6, 1), (xb / 1.6, 1), (xb / 1.6, 0)][::-1], True)
P4 = [(5.66, 6.55, ez(6.55) - .05), (10.34, 6.55, ez(6.55) - .05), (10.34, 9.05, ez(9.05) - .05), (5.66, 9.05, ez(9.05) - .05)]
B.poly(C_EXT, "Roof_HisashiSoffit", "ceiling_hinoki", P4[::-1], [(p4[0] / 2.4, p4[1] / 1.2) for p4 in P4][::-1])
B.beam(C_EXT, "Roof_HisashiFascia", "dark_timber", (5.66, 9.05, ez(9.05) - .02), (10.34, 9.05, ez(9.05) - .02), .035, .10)
for i in range(12):
    x = 5.8 + i * .4
    B.beam(C_EXT, "Roof_HisashiRafters", "hinoki", (x, 6.58, ez(6.58) - .095), (x, 8.98, ez(8.98) - .095), .05, .085)
B.beam(C_EXT, "Engawa_Posts", "hinoki", (5.66, 8.36, ez(8.36) - .21), (10.34, 8.36, ez(8.36) - .21), .11, .14)
for x in (5.74, 7.0, 9.0, 10.26):
    B.box(C_EXT, "Engawa_Posts", "hinoki", x - .055, 8.305, -.03, x + .055, 8.415, ez(8.36) - .27, collide=True)
slats(C_EXT, "Engawa_Koshi", "dark_timber", "x", 8.36, 5.80, 6.94, -.03, ez(8.36) - .28, w=.03, d=.045, pitch=.095)
B.col.box(5.74, 8.3, 7.0, 8.42, -.1, 3, "engawa_koshi")

# =============================================================== zen garden
x0, y0, x1, y1 = GRAVEL_RECT
for r in ((0, 10.0, 14, 16), (5.5, 8.5, 10.5, 10.0)):
    q = [(r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])]
    B.poly(C_GARDEN, "Garden_RakedGravel", "gravel", [(x, y, GROUND_Z) for x, y in q], [((x - x0) / (x1 - x0), (y - y0) / (y1 - y0)) for x, y in q])
# perimeter wall: plaster panels, dark timber frame, tiled coping
TOP = 1.10
def garden_wall(axis, t0, t1, a0, a1):
    B.wall(C_GARDEN, "GardenWall_Plaster", "plaster", axis, t0, t1, a0, a1, GROUND_Z + .25, TOP)
    B.wall(C_GARDEN, "GardenWall_Base", "granite", axis, t0 - .03, t1 + .03, a0, a1, GROUND_Z - .1, GROUND_Z + .25)
    n = round((a1 - a0) / 2)
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        frame_box(C_GARDEN, "GardenWall_Timber", "dark_timber", axis, (t0 + t1) / 2, t1 - t0 + .05, a - .06, a + .06, GROUND_Z + .25, TOP)
    for z in (GROUND_Z + .25, TOP - .12):
        frame_box(C_GARDEN, "GardenWall_Timber", "dark_timber", axis, (t0 + t1) / 2, t1 - t0 + .04, a0, a1, z, z + .09)
    c = (t0 + t1) / 2
    for s in (-1, 1):
        q = [(a0 - .1, c, TOP + .20), (a1 + .1, c, TOP + .20), (a1 + .1, c + s * .28, TOP + .03), (a0 - .1, c + s * .28, TOP + .03)]
        uv = [(p5[0] / 1.6, 0 if i < 2 else .14) for i, p5 in enumerate(q)]
        v = [(a, t, z) if axis == "x" else (t, a, z) for a, t, z in q]
        if (s > 0) != (axis == "x"): v, uv = v[::-1], uv[::-1]
        B.poly(C_GARDEN, "GardenWall_Coping", "kawara", v, uv)
        frame_box(C_GARDEN, "GardenWall_Timber", "dark_timber", axis, c + s * .26, .03, a0 - .1, a1 + .1, TOP - .03, TOP + .035)
    a = (a0 - .1, c, TOP + .22), (a1 + .1, c, TOP + .22)
    B.tube(C_GARDEN, "GardenWall_Coping", "kawara", *[(p6[0], p6[1], p6[2]) if axis == "x" else (p6[1], p6[0], p6[2]) for p6 in a], .06, n=10)
    r = (a0, t0, a1, t1) if axis == "x" else (t0, a0, t1, a1)
    B.col.box(*r, -.5, 3, "garden_wall")
garden_wall("x", 16.0, 16.18, -.18, 14.18)
garden_wall("y", -.18, 0, 10.15, 16.0)
garden_wall("y", 14.0, 14.18, 10.15, 16.0)
B.col.floor(0, 8.5, 14, 16, GROUND_Z, "garden")
# kutsunugi-ishi (shoe stone) and stepping stones
B.lathe(C_GARDEN, "Garden_ShoeStone", "granite", 8.0, 8.82, [(0, -.42), (.98, -.42), (1.0, -.22), (.95, -.19), (0, -.185)], n=22, sx=.78, sy=.30, wob=.05, seed=3, smooth=False)
B.col.floor(7.3, 8.55, 8.7, 9.08, -.19, "shoe_stone")
for i, (x, y) in enumerate(STEPPING):
    r = .33 + .05 * noise1(i * 2.3, 1)
    B.lathe(C_GARDEN, "Garden_SteppingStones", "stone_dark", x, y, [(0, -.40), (r, -.40), (r, -.315), (r * .93, -.295), (0, -.292)], n=18, sx=1.05, sy=.9, wob=.12, seed=i * 1.7, smooth=False)
# maple mound, moss islands and rocks
mx, my = GARDEN_FEATURES[0][:2]
B.rock(C_GARDEN, "Garden_MapleMound", "moss", (mx, my, GROUND_Z - .02), (1.42, 1.17, .46), seed=5, rough=.05, n=28, m=12)
B.col.box(mx - .45, my - .45, mx + .45, my + .45, -.5, 3, "maple_trunk")
for c, r, s in (((8.72, 12.15, -.32), (.34, .26, .30), 1), ((10.75, 13.3, -.32), (.40, .30, .42), 2), ((10.35, 11.85, -.33), (.22, .17, .16), 8)):
    B.rock(C_GARDEN, "Garden_Rocks", "granite", c, r, seed=s)
gx, gy = GARDEN_FEATURES[1][:2]
B.rock(C_GARDEN, "Garden_MossIsland", "moss", (gx, gy, GROUND_Z - .02), (1.05, .68, .16), seed=9, rough=.06, n=24, m=10)
for c, r, s in (((4.75, 14.05, -.3), (.36, .30, .85), 3), ((5.38, 13.85, -.3), (.30, .26, .45), 4), ((4.32, 13.75, -.32), (.24, .2, .22), 6)):
    B.rock(C_GARDEN, "Garden_Rocks", "granite", c, r, seed=s)
    B.col.box(c[0] - r[0] * .8, c[1] - r[1] * .8, c[0] + r[0] * .8, c[1] + r[1] * .8, -.5, 1, "rock")
B.rock(C_GARDEN, "Garden_LanternBase", "moss", (7.3, 12.0, GROUND_Z - .02), (.46, .46, .08), seed=2, rough=.05, n=18, m=8)
# stone bench
B.box(C_GARDEN, "Garden_Bench", "granite", .7, 14.0, .03, 2.3, 14.45, .15, collide=True)
for x in (.95, 1.85): B.box(C_GARDEN, "Garden_Bench", "granite", x, 14.06, GROUND_Z - .05, x + .22, 14.39, .03)
# moss borders along the walls
for i in range(16):
    B.rock(C_GARDEN, "Garden_MossBorder", "moss", (.5 + i * .87, 15.82 + .05 * noise1(i, 2), GROUND_Z), (.62, .30, .10 + .04 * noise1(i, 4)), seed=20 + i, rough=.08, n=12, m=6)
for i in range(6):
    B.rock(C_GARDEN, "Garden_MossBorder", "moss", (.15, 10.6 + i * .9, GROUND_Z), (.28, .62, .11), seed=50 + i, rough=.08, n=12, m=6)

# private bamboo pocket garden outside the bath
B.box(C_GARDEN, "Pocket_Moss", "moss", 10.9, 10.15, GROUND_Z - .05, 14, 11.4, GROUND_Z + .03)
for i in range(24):                                                # yotsume bamboo fence
    x = 10.92 + i * .131
    B.tube(C_GARDEN, "Pocket_BambooFence", "bamboo_dry", (x, 11.42, GROUND_Z), (x, 11.42, 1.55), .040, n=7)
for i in range(8):
    y = 10.3 + i * .15
    B.tube(C_GARDEN, "Pocket_BambooFence", "bamboo_dry", (10.92, y, GROUND_Z), (10.92, y, 1.55), .040, n=7)
for z in (.2, .85, 1.35):
    B.tube(C_GARDEN, "Pocket_BambooFence", "dark_timber", (10.86, 11.36, z), (14.0, 11.36, z), .02, n=6)
    B.tube(C_GARDEN, "Pocket_BambooFence", "dark_timber", (10.98, 10.2, z), (10.98, 11.45, z), .02, n=6)
B.col.box(10.85, 10.1, 14, 11.48, -.5, 3, "pocket_garden")
for c, r, s in (((11.6, 10.75, -.3), (.26, .2, .26), 12), ((13.3, 10.6, -.3), (.32, .22, .2), 13)):
    B.rock(C_GARDEN, "Pocket_Rocks", "granite", c, r, seed=s)

rn = B.rnd
def bamboo(group, x, y, h, r=.028, leaves=46, z=GROUND_Z):
    lean = (rn.uniform(-.05, .05), rn.uniform(-.05, .05)); seg = .34; k = 0; p = Vector((x, y, z))
    while p.z < z + h:
        q = p + Vector((lean[0] * seg * (1 + k * .22), lean[1] * seg * (1 + k * .22), seg)); f = 1 - .6 * (p.z - z) / h
        B.tube(C_GARDEN, group, "bamboo", p, q, r * f, r * f * .96, n=6)
        B.tube(C_GARDEN, group, "bamboo_dry", q - Vector((0, 0, .008)), q + Vector((0, 0, .008)), r * f * 1.15, n=6)
        if p.z > z + h * .38:
            for _ in range(int(leaves * seg / (h * .62)) + 1):
                a = rn.uniform(0, 6.28); d = Vector((math.cos(a), math.sin(a), rn.uniform(-.1, .5))) * rn.uniform(.12, .5)
                c = q + d; t = Vector((math.cos(a + rn.uniform(-.6, .6)), math.sin(a + rn.uniform(-.6, .6)), rn.uniform(-.9, -.2))).normalized() * rn.uniform(.18, .32)
                w = t.cross(Vector((0, 0, 1))).normalized() * .024
                B.poly(C_GARDEN, group + "Leaves", "leaf", [tuple(c), tuple(c + t * .35 + w), tuple(c + t), tuple(c + t * .35 - w)], [(0, 0)] * 4)
        p = q; k += 1
for x, y, h in ((11.2, 10.7, 3.2), (11.55, 11.12, 3.8), (12.05, 10.95, 3.0), (12.45, 11.18, 3.9), (12.95, 11.0, 3.4), (13.3, 11.2, 3.7), (13.7, 10.85, 3.1), (12.7, 10.6, 2.6)):
    bamboo("Pocket_Bamboo", x, y, h, leaves=130)
# borrowed scenery: bamboo groves flanking the property, forecourt, far hills
for i in range(26):
    s = i % 2
    bamboo("Grove_Bamboo", (-1.6 - rn.random() * 1.8) if s else (15.8 + rn.random() * 1.8), 11.2 + i * .23, 4.2 + rn.random() * 1.6, r=.036, leaves=170)
# lawn, compound wall, gate, pool and campfire live in build_grounds.py
B.box(C_GARDEN, "Site_Forecourt", "granite", -1.5, -6.5, GROUND_Z - .2, 15.5, -.15, GROUND_Z - .01, skip="-z")
for i in range(6):
    B.box(C_GARDEN, "Site_Path", "stone_dark", .75 + .06 * noise1(i, 3), -6.1 + i * .86, GROUND_Z - .05, 2.05 + .06 * noise1(i, 5), -5.36 + i * .86, GROUND_Z + .02)
B.box(C_GARDEN, "Site_Path", "granite", .45, -1.05, GROUND_Z - .1, 3.3, -.15, -.17)                         # porch slab
B.col.floor(-1.5, -6.5, 15.5, 0, GROUND_Z, "forecourt"); B.col.floor(.45, -1.05, 3.3, .02, -.17, "porch")
for i, (x, y, sx) in enumerate(((5.2, -1.0, 1.1), (7.4, -1.1, 1.4), (12.2, -1.05, 1.5), (9.8, -1.0, .9))):
    B.rock(C_GARDEN, "Site_Shrubs", "moss", (x, y, GROUND_Z), (sx, .42, .42), seed=70 + i, rough=.07, n=18, m=8)
    B.col.box(x - sx * .9, y - .36, x + sx * .9, y + .36, -.5, 1, "shrub")
n = 96
for ring, (R0, hh, sd) in enumerate(((60, 7, 1), (95, 15, 4))):
    Hh = [hh * (.62 + .38 * noise1(i * 2 * math.pi / n * 3, sd) + .12 * noise1(i * 2 * math.pi / n * 11, sd)) for i in range(n)]; Hh.append(Hh[0])
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        q = [(7 + math.cos(t) * R, 8 + math.sin(t) * R, z) for t, R, z in ((a, R0, -1), (b, R0, -1), (b, R0 + 14, Hh[i + 1]), (a, R0 + 14, Hh[i]))]
        B.poly(C_GARDEN, "Site_Hills", "hills", q[::-1], [(0, 0)] * 4, True)

B.flush()
B.col.save("architecture")
tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print(f"ARCH objects={len(bpy.data.objects)} tris={tris} colliders={len(B.col.boxes)}")
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
