"""PHASE 3 - metric normalisation, ground-snapping and placement of the Tripo assets + styling props.

Run:  blender -b japanese_modern_house.blend -P scripts/assemble_interiors.py
Safe to re-run: everything it creates is rebuilt from scratch.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Vector
from jmh_lib import *

ASSETS = os.path.join(ROOT, "assets", "tripo")
TAG = "jmh_assembled"
B = Builder(seed=11)
_mesh_cache = {}


def world_bbox(objs):
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def import_and_place_tripo_asset(filepath, target_collection, target_dim_axis, target_size_m, location_xy,
                                 floor_z, rotation_z_deg=0, name=None, prepare=None, collider=None):
    """Import a Tripo GLB, normalise it to metres and snap it flush to a surface.

    target_dim_axis : 'x' | 'y' | 'z' in the asset's NATIVE orientation (all Tripo seats/beds here face +X).
    collider        : None = footprint of the bbox, False = no collider, or (half_x, half_y) override.
    prepare         : optional callback(mesh) that edits the native mesh once, before normalisation.
    Repeated files share one mesh datablock (true instancing).
    """
    key = os.path.splitext(os.path.basename(filepath))[0]
    name = name or key
    coll = collection(target_collection)
    if key not in _mesh_cache:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=filepath)
        new = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        meshes = [o for o in new if o.type == "MESH"]
        for o in meshes:                                   # bake import transforms into the mesh
            o.data.transform(o.matrix_world)
        datas = [o.data for o in meshes]
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)
        for d in datas:
            d.name = key
            for m in d.materials:
                m.name = "tripo_" + key
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image: n.image.name = key + "_" + (n.outputs[0].links[0].to_socket.name.replace(" ", "") if n.outputs[0].links else "tex")
            if prepare:
                prepare(d)
        _mesh_cache[key] = datas
    root = bpy.data.objects.new(name, None)
    root.empty_display_size = .25
    root[TAG] = True; root["tripo_asset"] = key
    coll.objects.link(root)
    objs = []
    for i, d in enumerate(_mesh_cache[key]):
        o = bpy.data.objects.new(f"{name}_mesh{i or ''}", d)
        o[TAG] = True; coll.objects.link(o); o.parent = root; objs.append(o)
    bpy.context.view_layer.update()
    # 1) uniform scale so the requested axis hits the requested size in metres
    lo, hi = world_bbox(objs)
    k = target_size_m / (hi - lo)["xyz".index(target_dim_axis)]
    root.scale = (k, k, k); root.rotation_euler = (0, 0, math.radians(rotation_z_deg))
    bpy.context.view_layer.update()
    # 2) centre on XY and drop bbox_min_z exactly onto the surface
    lo, hi = world_bbox(objs)
    root.location = (location_xy[0] - (lo.x + hi.x) / 2, location_xy[1] - (lo.y + hi.y) / 2, floor_z - lo.z)
    bpy.context.view_layer.update()
    lo, hi = world_bbox(objs)
    err = abs(lo.z - floor_z)
    assert err < 1e-4, f"{name} not grounded ({err})"
    if collider is not False:
        hx, hy = collider or ((hi.x - lo.x) / 2, (hi.y - lo.y) / 2)
        B.col.box(location_xy[0] - hx, location_xy[1] - hy, location_xy[0] + hx, location_xy[1] + hy, floor_z, hi.z, name)
    print(f"PLACED {name:26s} size=({hi.x-lo.x:.2f},{hi.y-lo.y:.2f},{hi.z-lo.z:.2f}) x[{lo.x:.2f},{hi.x:.2f}] y[{lo.y:.2f},{hi.y:.2f}] z[{lo.z:.3f},{hi.z:.2f}]")
    return root, lo, hi


# ------------------------------------------------------------------ per-asset corrections
def fix_tea_set(me):
    """Tripo made the teapot half as wide as the table: shrink the crockery about the tabletop, lower the legs."""
    zs = sorted(v.co.z for v in me.vertices); lo, hi = zs[0], zs[-1]
    # tabletop = densest upward-facing height
    hist = {}
    for p in me.polygons:
        if p.normal.z > .95: hist[round(p.center.z, 2)] = hist.get(round(p.center.z, 2), 0) + p.area
    top = max(hist, key=hist.get)
    up = [v for v in me.vertices if v.co.z > top + .022]
    # split pot (large cluster) from cups along Y so each scales about its own base
    import collections
    adj = collections.defaultdict(set); S = {v.index for v in up}
    for e in me.edges:
        a, b = e.vertices
        if a in S and b in S: adj[a].add(b); adj[b].add(a)
    grid = collections.defaultdict(list)                     # weld UV-seam duplicates
    for v in up: grid[tuple(round(c, 4) for c in v.co)].append(v.index)
    for g in grid.values():
        for i in g[1:]: adj[g[0]].add(i); adj[i].add(g[0])
    seen, comps = set(), []
    for s in S:
        if s in seen: continue
        st, c = [s], []; seen.add(s)
        while st:
            i = st.pop(); c.append(i)
            for j in adj[i] - seen: seen.add(j); st.append(j)
        comps.append(c)
    V = me.vertices
    big = [c for c in comps if len(c) > 60]
    print("  tea set: tabletop", round(top, 3), "clusters", [len(c) for c in big])
    # group small fragments with the nearest large cluster
    cen = [sum((V[i].co for i in c), Vector()) / len(c) for c in big]
    pot = max(range(len(big)), key=lambda k: max(V[i].co.z for i in big[k]))
    for c in comps:
        m = sum((V[i].co for i in c), Vector()) / len(c)
        k = min(range(len(big)), key=lambda q: (cen[q].xy - m.xy).length)
        base = cen[k]; s = .62 if k == pot else .74
        for i in c:
            p = V[i].co
            p.x, p.y = base.x + (p.x - base.x) * s, base.y + (p.y - base.y) * s
            p.z = top + .022 * s + (p.z - top - .022) * s
    for v in V:                                              # chabudai height 0.45 -> 0.35 m
        if v.co.z <= top + .022 or v.index not in S:
            v.co.z = lo + (v.co.z - lo) * .78
    drop = (top + .022 - lo) * .22
    for i in S: V[i].co.z -= drop
    me.update()


def fix_dining_table(me):
    """Tripo's table is 1.16:1. Re-proportion to 2.00 x 0.92 x 0.74 m: leg zones move rigidly, only the span between them changes."""
    P = [v.co for v in me.vertices]
    lo = [min(p[i] for p in P) for i in range(3)]; hi = [max(p[i] for p in P) for i in range(3)]
    k = .74 / (hi[2] - lo[2]); RIGID = .20
    for ax, want in ((0, .46), (1, 1.0)):
        c = (lo[ax] + hi[ax]) / 2; half = (hi[ax] - lo[ax]) / 2 * k; inner = half - RIGID
        for v in me.vertices:
            t = (v.co[ax] - c) * k; s = 1 if t >= 0 else -1; a = abs(t)
            v.co[ax] = s * (a * (want - RIGID) / inner if a < inner else want - (half - a))
    for v in me.vertices: v.co.z *= k
    me.update()


def fix_lamp_cord(me):
    """Drop the loose power cord so the lamp centres on its lantern and nothing crosses the wall."""
    import bmesh
    hi = max(v.co.z for v in me.vertices); lo = min(v.co.z for v in me.vertices); h = hi - lo
    body = [v.co for v in me.vertices if v.co.z > lo + .45 * h]
    cx, cy = sum(c.x for c in body) / len(body), sum(c.y for c in body) / len(body)
    bm = bmesh.new(); bm.from_mesh(me)
    r = max(math.hypot(c.x - cx, c.y - cy) for c in body)
    dead = [v for v in bm.verts if v.co.z < lo + .10 * h and math.hypot(v.co.x - cx, v.co.y - cy) > r * 1.02]
    bmesh.ops.delete(bm, geom=dead, context="VERTS"); bm.to_mesh(me); bm.free(); print("  lamp cord verts removed", len(dead))


# ------------------------------------------------------------------ clean previous run
for o in [o for o in bpy.data.objects if o.get(TAG)]:
    bpy.data.objects.remove(o, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)
before_all = set(bpy.data.objects)
P = lambda f, *a, **k: import_and_place_tripo_asset(os.path.join(ASSETS, f + ".glb"), k.pop("coll", C_TRIPO), *a, **k)

# ------------------------------------------------------------------ hero furniture
RUG = .012
# living: sofa on the west wall facing east, garden to its left
P("japandi_low_sofa", "y", 2.4, (4.02, 4.45), RUG, 0)
P("hinoki_coffee_table", "x", 1.3, (5.35, 4.45), RUG, 90)
P("noguchi_floor_lamp", "z", 1.5, (3.93, 6.02), 0, 90, prepare=fix_lamp_cord, collider=(.28, .28))
# dining in front of the open garden glazing
_, dlo, dhi = P("wabi_sabi_dining_table", "y", 2.0, (8.1, 4.78), 0, 90, prepare=fix_dining_table)
for i, (x, s) in enumerate(((7.62, -1), (8.58, -1), (7.62, 1), (8.58, 1))):
    edge = dlo.y if s < 0 else dhi.y                          # chairs face the table, seats tucked 22 cm under it
    P("japanese_dining_chair", "z", .78, (x, edge + s * (.247 - .20)), 0, 90 if s < 0 else -90, name=f"japanese_dining_chair_{i+1}")
P("kitchen_island", "x", 2.4, (8.15, 2.27), 0, 180)
# tea room
_, tlo, thi = P("chabudai_tea_set", "y", 1.0, (12.25, 2.32), .20, 0, prepare=fix_tea_set)
P("bonsai_sculpture", "z", .65, (12.28, 5.06), .328, 90)
# bedroom / bath
P("japandi_platform_bed", "y", 2.1, (1.29, 8.10), RUG, 0, collider=(1.17, .98))
_, blo, bhi = P("hinoki_soaking_tub", "x", 1.65, (12.35, 9.22), -.02, 0)
# courtyard: the maple's flat display plinth is deliberately buried inside the moss mound
P("japanese_maple_tree", "z", 3.6, GARDEN_FEATURES[0][:2], -.25, 90, collider=False)
P("stone_lantern_toro", "z", 1.1, GARDEN_FEATURES[2][:2], -.31, 15, collider=(.3, .3))

# grounds: the same lantern asset, instanced, marks the gate path and the garden path
P("stone_lantern_toro", "z", 1.1, (3.35, -7.7), GROUND_Z - .03, 0, name="stone_lantern_gate", collider=(.3, .3))
P("stone_lantern_toro", "z", 1.1, (17.1, 5.6), GROUND_Z - .03, 40, name="stone_lantern_path", collider=(.3, .3))

# ------------------------------------------------------------------ complementary procedural styling
def cushion(cx, cy, z, s=.56, h=.075, mat="indigo", grp="Zabuton"):
    n = 10; pts = {}
    f = lambda t: (1 - abs(t) ** 5) ** .5
    for side in (1, -1):
        for i in range(n):
            for j in range(n):
                q, uv = [], []
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    u, v = a / n * 2 - 1, b / n * 2 - 1
                    k = f(u) * f(v)
                    pinch = 1 - .06 * (1 - abs(u)) * abs(v) ** 6 - .06 * (1 - abs(v)) * abs(u) ** 6
                    dip = 1 - .18 * math.exp(-(u * u + v * v) * 30)
                    q.append((cx + u * s / 2 * pinch, cy + v * s / 2 * pinch, z + h / 2 + side * h / 2 * k ** .8 * dip)); uv.append((u * s, v * s))
                B.poly(C_INT, grp, mat, q if side > 0 else q[::-1], uv if side > 0 else uv[::-1], True)

for cx, cy in ((11.42, 2.32), (13.08, 2.32), (12.25, 1.33), (12.25, 3.31)):
    cushion(cx, cy, .20)
cushion(1.02, 5.0, 0, mat="linen", grp="Bedroom_Zabuton")


def vase(x, y, z, prof, mat, grp, s=1, n=28):
    B.lathe(C_INT, grp, mat, x, y, [(r * s, z + h * s) for r, h in prof], n=n)

TALL = [(0, 0), (.05, 0), (.078, .08), (.085, .16), (.06, .24), (.028, .29), (.032, .33), (.024, .33), (.02, .28), (0, .26)]
BOWL = [(0, 0), (.045, 0), (.05, .012), (.11, .055), (.135, .085), (.128, .085), (.10, .055), (.04, .02), (0, .018)]
ROUND = [(0, 0), (.05, 0), (.10, .06), (.11, .12), (.08, .19), (.035, .215), (.038, .235), (.028, .235), (.026, .21), (0, .2)]
def branch(x, y, z, seed, h=.55, grp="Decor_Branches"):
    r = __import__("random").Random(seed)
    for k in range(3):
        p = Vector((x, y, z)); d = Vector((r.uniform(-.35, .35), r.uniform(-.35, .35), 1)).normalized()
        for s in range(6):
            q = p + d * h / 6; B.tube(C_INT, grp, "dark_timber", p, q, .0045 - .0005 * s, .004 - .0005 * s, n=5)
            if s > 1:
                for _ in range(2):
                    a = r.uniform(0, 6.28); t = Vector((math.cos(a), math.sin(a), r.uniform(-.1, .5))).normalized() * .075; w = t.cross(Vector((0, 0, 1))).normalized() * .02
                    B.poly(C_INT, grp, "leaf", [tuple(q), tuple(q + t * .45 + w), tuple(q + t), tuple(q + t * .45 - w)], [(0, 0)] * 4)
            p = q; d = (d + Vector((r.uniform(-.25, .25), r.uniform(-.25, .25), .05))).normalized()

vase(4.62, .25, .60, TALL, "ceramic_dark", "Decor_Sideboard", 1.15); branch(4.62, .25, .95, 4)
vase(5.05, .24, .60, ROUND, "clay", "Decor_Sideboard", .8)
def books(x, y, z, items, grp="Decor_Books"):
    for w, d, h, m in items:
        B.box(C_INT, grp, m, x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + h); B.box(C_INT, grp, "ceramic_white", x - w / 2 + .004, y - d / 2 - .001, z + .004, x + w / 2 + .001, y + d / 2 + .001, z + h - .004); z += h
    return z
z = books(5.6, .26, .60, [(.30, .22, .032, "book_b"), (.27, .20, .026, "book_a"), (.23, .17, .022, "book_c")])
vase(5.6, .26, z, BOWL, "ceramic_white", "Decor_Sideboard", .62)
vase(1.35, 3.17, .95, ROUND, "ceramic_dark", "Decor_Genkan", 1.1); branch(1.35, 3.17, 1.19, 9, .6)
vase(2.15, 3.18, .95, BOWL, "clay", "Decor_Genkan", 1)
vase(11.0, 5.1, .328, TALL, "clay", "Decor_Tokonoma", .8)
vase(13.25, 5.2, 1.145, BOWL, "ceramic_dark", "Decor_Tokonoma", .7); vase(13.8, 5.2, 1.385, ROUND, "ceramic_white", "Decor_Tokonoma", .55)
vase(13.4, 5.1, .58, ROUND, "ceramic_dark", "Decor_Tokonoma", .9); books(13.75, 5.1, .58, [(.2, .26, .03, "book_b"), (.18, .24, .025, "book_a")])
for i, x in enumerate((8.05, 8.2, 8.35)): vase(x, .08, 1.195, [(0, 0), (.032, 0), (.036, .08), (.032, .08), (.028, .01), (0, .01)], ("ceramic_white", "clay", "ceramic_dark")[i], "Decor_Kitchen")
vase(8.75, .085, 1.195, BOWL, "ceramic_white", "Decor_Kitchen", .5); vase(9.2, .085, 1.195, ROUND, "ceramic_dark", "Decor_Kitchen", .6)
B.box(C_INT, "Decor_Kitchen", "oak", 7.86, .06, .90, 8.2, .085, 1.12)
z = books(.31, 4.72, .38, [(.2, .28, .03, "book_a"), (.18, .25, .024, "book_c")])
vase(.3, 5.3, .38, TALL, "ceramic_white", "Decor_Bedroom", .75)
books(.24, 6.81, .42, [(.16, .22, .022, "book_b")])
books(3.35, 9.83, .33, [(.24, .2, .03, "book_a"), (.22, .18, .025, "book_b")]); vase(4.9, 9.82, .33, ROUND, "clay", "Decor_Bedroom", .8)
for y in (6.98, 7.22): B.lathe(C_INT, "Decor_Bath", "ceramic_dark", 13.86, y, [(0, .80), (.03, .80), (.032, .92), (.012, .935), (.012, .965), (0, .965)], n=16)
# tub: still water, and a supply pipe because Tripo's "floor-mounted" faucet stops short of the floor
fx = None
tub = bpy.data.objects["hinoki_soaking_tub_mesh"]
pts = [tub.matrix_world @ v.co for v in tub.data.vertices]
rim = [p for p in pts if p.y > bhi.y - .075]                    # faucet column hangs outside the back wall
low = min(rim, key=lambda p: p.z); near = [p for p in rim if p.z < low.z + .03]
fx = sum((p.x for p in near)) / len(near); fy = sum((p.y for p in near)) / len(near)
B.tube(C_INT, "Bath_FaucetRiser", "black_metal", (fx, fy, -.02), (fx, fy, low.z + .03), .017, n=12)
B.lathe(C_INT, "Bath_FaucetRiser", "black_metal", fx, fy, [(0, -.02), (.045, -.02), (.045, -.008), (.02, -.004), (0, -.004)], n=20)
print("  faucet riser at", round(fx, 2), round(fy, 2), "joins z", round(low.z, 2))
tubtop = max(p.z for p in pts if p.y < blo.y + .1)
B.poly(C_INT, "Bath_TubWater", "water", [(blo.x + .1, blo.y + .09, tubtop - .13), (bhi.x - .1, blo.y + .09, tubtop - .13), (bhi.x - .1, bhi.y - .17, tubtop - .13), (blo.x + .1, bhi.y - .17, tubtop - .13)], [(0, 0)] * 4)

B.flush()
for o in bpy.data.objects:
    if o not in before_all: o[TAG] = True
B.col.save("interiors")
bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
print("ASSEMBLED")
