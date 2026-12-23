"""Shared helpers for the Japanese Modern House build (1 BU = 1 m, Z up)."""
import json, math, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "assets", "textures")
BLEND = os.path.join(ROOT, "japanese_modern_house.blend")
COLLISION = os.path.join(ROOT, "exports", "collision.json")

# ------------------------------------------------------------------ site data
GROUND_Z = -0.35
GRAVEL_RECT = (0.0, 8.5, 14.0, 16.0)
# raked-ring centres: cx, cy, rx, ry, ring reach
GARDEN_FEATURES = [(9.8, 12.7, 1.5, 1.25, .66), (5.0, 14.0, 1.15, .75, .55), (7.3, 12.0, .5, .5, .44)]
STEPPING = [(7.85, 9.40), (7.35, 10.05), (6.70, 10.60), (5.95, 11.05), (5.15, 11.40),
            (4.30, 11.65), (3.45, 11.95), (2.70, 12.45), (2.15, 13.15)]

# compound (outside the house + Zen courtyard)
WALL_X0, WALL_Y0, WALL_X1, WALL_Y1 = -4.6, -10.5, 29.0, 21.0     # wall centre lines
GATE_X = 1.4
POOL = (19.2, -1.0, 26.4, 2.8)
FIRE = (21.9, 11.9)

C_EXT, C_INT, C_GLASS = "01_Architecture_Exterior", "02_Architecture_Interior", "03_Shoji_And_Glass"
C_TRIPO, C_GARDEN, C_LIGHT = "04_Tripo_Hero_Furniture", "05_Zen_Garden", "06_Lighting_And_Cameras"
COLLECTIONS = [C_EXT, C_INT, C_GLASS, C_TRIPO, C_GARDEN, C_LIGHT]

# metres covered by one texture tile (u along grain, v across)
TILE = {"floor_hinoki": (3.6, 1.6), "deck": (2.0, .96), "ceiling_hinoki": (2.4, 1.2), "hinoki": (2.0, .5),
        "oak": (2.0, .5), "dark_timber": (2.0, .5), "sugi_ban": (1.2, 1.2), "tatami": (.9, .9), "basalt": (1.2, 1.2),
        "bath_stone": (1.2, 1.2), "plaster": (2, 2), "stone_dark": (1.5, 1.5), "granite": (.8, .8), "moss": (.7, .7),
        "kawara": (1.6, 2.4), "washi": (1, 1), "linen": (.5, .5), "indigo": (.4, .4),
        "earth_wall": (1.7, 1.7), "thatch": (1.1, 1.1), "fieldstone": (1.5, 1.5), "pool_water": (2.6, 2.6)}
WORLD_ALIGNED = {"floor_hinoki", "deck", "ceiling_hinoki", "sugi_ban", "tatami", "basalt", "bath_stone", "plaster", "moss"}


def noise1(x, seed=0):
    """Cheap smooth 1D noise, -1..1."""
    return (math.sin(x * 1.7 + seed) + math.sin(x * 3.1 + seed * 2.3) * .5 + math.sin(x * 6.7 + seed * 5.1) * .25) / 1.75


# ------------------------------------------------------------------ colliders
class Collision:
    def __init__(self):
        self.boxes, self.floors = [], []

    def box(self, x0, y0, x1, y1, z0=-.5, z1=3, tag=""):
        self.boxes.append([round(v, 3) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), z0, z1)] + [tag])

    def floor(self, x0, y0, x1, y1, z, tag=""):
        self.floors.append([round(v, 3) for v in (x0, y0, x1, y1, z)] + [tag])

    def save(self, key):
        data = json.load(open(COLLISION)) if os.path.exists(COLLISION) else {}
        data[key] = {"boxes": self.boxes, "floors": self.floors}
        os.makedirs(os.path.dirname(COLLISION), exist_ok=True)
        json.dump(data, open(COLLISION, "w"), indent=0)


# ------------------------------------------------------------------ Blender side
try:
    import bpy
    from mathutils import Vector
except ImportError:
    bpy = None


def collection(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _img(name, srgb):
    im = bpy.data.images.load(os.path.join(TEX, name + ".jpg"), check_existing=True)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    return im


def material(name):
    """Get or create a material by library name."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    out = N["Material Output"]
    if name in TILE or name == "gravel":
        col = N.new("ShaderNodeTexImage"); col.image = _img(name + "_col", True)
        rgh = N.new("ShaderNodeTexImage"); rgh.image = _img(name + "_rgh", False)
        nrm = N.new("ShaderNodeTexImage"); nrm.image = _img(name + "_nrm", False)
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = {"gravel": 1.0, "washi": .3, "plaster": .4}.get(name, .7)
        for i, n in enumerate((col, rgh, nrm)):
            n.location = (-620, 300 - 300 * i)
        nm.location = (-280, -300)
        L.new(col.outputs[0], b.inputs["Base Color"])
        L.new(rgh.outputs[0], b.inputs["Roughness"])
        L.new(nrm.outputs[0], nm.inputs["Color"])
        L.new(nm.outputs[0], b.inputs["Normal"])
        if name == "washi":     # shoji paper: warm light bleeds through
            tr = N.new("ShaderNodeBsdfTranslucent")
            tr.inputs["Color"].default_value = (1, .90, .74, 1)
            mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = .55
            b.inputs["Subsurface Weight"].default_value = .15
            b.inputs["Subsurface Radius"].default_value = (.02, .015, .01)
            L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
        if name == "pool_water":        # tinted clear water with rippled reflections
            t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (.36, .76, .76, 1)
            g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .03; fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.33
            nm.inputs["Strength"].default_value = .14; mx = N.new("ShaderNodeMixShader")
            L.new(nm.outputs[0], g.inputs["Normal"]); L.new(nm.outputs[0], fr.inputs["Normal"]); L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0])
            m.surface_render_method = "BLENDED"
        return m

    def flat(c, r=.5, metal=0, emit=None, strength=0):
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = r
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*emit, 1)
            b.inputs["Emission Strength"].default_value = strength

    WARM = (1.0, .60, .29)       # ~2700 K, linear
    if name in ("glass", "glass_frosted"):
        t = N.new("ShaderNodeBsdfTransparent"); g = N.new("ShaderNodeBsdfGlossy"); mx = N.new("ShaderNodeMixShader")
        fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.35
        g.inputs["Roughness"].default_value = .02
        t.inputs[0].default_value = (.95, .98, .97, 1)
        if name == "glass_frosted":
            t = N.new("ShaderNodeBsdfTranslucent"); t.inputs[0].default_value = (.85, .92, .90, 1)
            g.inputs["Roughness"].default_value = .35
        L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], out.inputs[0])
        m.surface_render_method = "BLENDED" if name == "glass" else "DITHERED"
        flat((.9, .95, .94), .05)
        m.diffuse_color = (.8, .9, .9, .2)
    elif name == "charcoal":      flat((.028, .029, .031), .48)
    elif name == "black_metal":   flat((.012, .012, .013), .38, .8)
    elif name == "black_glass":   flat((.006, .006, .007), .06)
    elif name == "steel":         flat((.42, .42, .42), .28, 1)
    elif name == "ceramic_white": flat((.78, .76, .71), .22)
    elif name == "ceramic_dark":  flat((.045, .043, .042), .45)
    elif name == "clay":          flat((.36, .22, .14), .8)
    elif name == "clay_wall":     flat((.42, .355, .255), .95)
    elif name == "ink":           flat((.01, .01, .01), .85)
    elif name == "book_a":        flat((.55, .50, .42), .8)
    elif name == "book_b":        flat((.10, .16, .15), .8)
    elif name == "book_c":        flat((.42, .13, .07), .8)
    elif name == "rug":           flat((.47, .42, .345), 1)
    elif name == "bamboo":        flat((.20, .29, .075), .38)
    elif name == "bamboo_dry":    flat((.47, .36, .19), .5)
    elif name == "leaf":          flat((.10, .20, .035), .55)
    elif name == "hills":         flat((.105, .150, .135), 1)
    elif name == "mirror":        flat((.9, .9, .9), .02, 1)
    elif name == "water":         flat((.10, .17, .16), .03)
    elif name == "glow_strip":    flat((1, .9, .75), .5, 0, WARM, 14)
    elif name == "glow_paper":    flat((.95, .88, .74), .8, 0, WARM, 2.6)
    elif name == "glow_soft":     flat((.95, .88, .74), .8, 0, WARM, 6)
    elif name == "glow_flame":      flat((1, .35, .06), .9, 0, (1, .36, .015), 1.6)
    elif name == "glow_flame_core": flat((1, .8, .4), .9, 0, (1, .62, .06), 3.0)
    elif name == "glow_ember":      flat((.2, .03, .01), .9, 0, (1, .13, .015), 6)
    else:
        raise KeyError(name)
    if name == "leaf":
        b.inputs["Transmission Weight"].default_value = 0
        m.use_backface_culling = False
    return m


class Builder:
    """Accumulates world-scale geometry, one mesh object per (collection, group, material)."""

    def __init__(self, seed=3):
        self.b = {}
        self.rnd = random.Random(seed)
        self.col = Collision()

    def _batch(self, coll, group, mat):
        return self.b.setdefault((coll, group, mat), dict(v=[], f=[], uv=[], s=[]))

    def poly(self, coll, group, mat, pts, uvs, smooth=False):
        d = self._batch(coll, group, mat)
        i = len(d["v"])
        d["v"].extend(pts); d["f"].append(tuple(range(i, i + len(pts)))); d["uv"].extend(uvs); d["s"].append(smooth)

    # ---- axis-aligned box with grain-following UVs
    def box(self, coll, group, mat, x0, y0, z0, x1, y1, z1, grain=None, collide=False, skip=""):
        lo, hi = (min(x0, x1), min(y0, y1), min(z0, z1)), (max(x0, x1), max(y0, y1), max(z0, z1))
        dim = [hi[i] - lo[i] for i in range(3)]
        order = "xyz"
        g = order.index(grain) if grain else dim.index(max(dim))
        tu, tv = TILE.get(mat, (1, 1))
        ou, ov = (0, 0) if mat in WORLD_ALIGNED else (self.rnd.random(), self.rnd.random())
        F = {"-x": (0, 0), "+x": (0, 1), "-y": (1, 0), "+y": (1, 1), "-z": (2, 0), "+z": (2, 1)}
        for key, (ax, side) in F.items():
            if key in skip:
                continue
            a, b = [i for i in range(3) if i != ax]
            c = [None] * 4
            seq = [(0, 0), (1, 0), (1, 1), (0, 1)]
            if (side == 1) == (ax == 1):
                seq = seq[::-1]
            pts, uvs = [], []
            ug, vg = (a, b) if g == a else (b, a) if g == b else ((a, b) if dim[a] >= dim[b] else (b, a))
            for sa, sb in seq:
                p = [0, 0, 0]
                p[ax] = (lo, hi)[side][ax]; p[a] = (lo, hi)[sa][a]; p[b] = (lo, hi)[sb][b]
                pts.append(tuple(p)); uvs.append((p[ug] / tu + ou, p[vg] / tv + ov))
            self.poly(coll, group, mat, pts, uvs)
        if collide:
            self.col.box(lo[0], lo[1], hi[0], hi[1], lo[2], hi[2], group)

    # ---- square-section beam between two arbitrary points
    def beam(self, coll, group, mat, p, q, w, h):
        p, q = Vector(p), Vector(q)
        d = (q - p); ln = d.length; d.normalize()
        up = Vector((0, 0, 1)) if abs(d.z) < .95 else Vector((1, 0, 0))
        s = d.cross(up).normalized(); u = s.cross(d).normalized()
        c = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        A = [p + s * a + u * b for a, b in c]; B = [q + s * a + u * b for a, b in c]
        tu, tv = TILE.get(mat, (1, 1)); o = self.rnd.random(); v = self.rnd.random()
        for i in range(4):
            j = (i + 1) % 4; e = w if i % 2 == 0 else h
            self.poly(coll, group, mat, [tuple(A[i]), tuple(B[i]), tuple(B[j]), tuple(A[j])],
                      [(o, v), (o + ln / tu, v), (o + ln / tu, v + e / tv), (o, v + e / tv)])
        self.poly(coll, group, mat, [tuple(x) for x in A], [(0, 0), (.05, 0), (.05, .05), (0, .05)])
        self.poly(coll, group, mat, [tuple(x) for x in B[::-1]], [(0, 0), (.05, 0), (.05, .05), (0, .05)])

    # ---- lathe around a vertical axis: profile [(r, z), ...]
    def lathe(self, coll, group, mat, cx, cy, prof, n=20, sx=1, sy=1, smooth=True, wob=0, seed=0):
        tu, tv = TILE.get(mat, (1, 1))
        P = [[(cx + math.cos(a) * r * sx * (1 + wob * noise1(a * 2, seed)), cy + math.sin(a) * r * sy * (1 + wob * noise1(a * 2, seed)), z)
              for a in (2 * math.pi * i / n for i in range(n))] for r, z in prof]
        rr = max(r for r, _ in prof); dist = 0
        for k in range(len(prof) - 1):
            d2 = dist + math.hypot(prof[k + 1][0] - prof[k][0], prof[k + 1][1] - prof[k][1])
            for i in range(n):
                j = (i + 1) % n
                u0, u1 = i / n * 2 * math.pi * rr / tu, (i + 1) / n * 2 * math.pi * rr / tu
                pts = [P[k][i], P[k][j], P[k + 1][j], P[k + 1][i]]
                uv = [(u0, dist / tv), (u1, dist / tv), (u1, d2 / tv), (u0, d2 / tv)]
                if prof[k][0] < 1e-6: pts, uv = pts[1:], uv[1:]
                elif prof[k + 1][0] < 1e-6: pts, uv = pts[:3], uv[:3]
                self.poly(coll, group, mat, pts, uv, smooth)
            dist = d2

    def tube(self, coll, group, mat, p, q, r0, r1=None, n=8, smooth=True):
        r1 = r0 if r1 is None else r1
        p, q = Vector(p), Vector(q); d = (q - p); ln = d.length; d.normalize()
        s = d.cross(Vector((0, 0, 1)) if abs(d.z) < .95 else Vector((1, 0, 0))).normalized(); u = s.cross(d)
        ring = lambda c, r: [tuple(c + s * math.cos(a) * r + u * math.sin(a) * r) for a in (2 * math.pi * i / n for i in range(n))]
        A, B = ring(p, r0), ring(q, r1)
        for i in range(n):
            j = (i + 1) % n
            self.poly(coll, group, mat, [A[j], A[i], B[i], B[j]], [((i + 1) / n, 0), (i / n, 0), (i / n, ln), ((i + 1) / n, ln)], smooth)
        self.poly(coll, group, mat, A, [(0, 0)] * n); self.poly(coll, group, mat, B[::-1], [(0, 0)] * n)

    # ---- organic rock / mound
    def rock(self, coll, group, mat, c, r, seed=0, flat=.55, n=14, m=8, rough=.16):
        tu, tv = TILE.get(mat, (1, 1)); rn = random.Random(seed)
        ph = [rn.random() * 9 for _ in range(6)]
        def pt(i, k):
            a = 2 * math.pi * (i % n) / n; t = math.pi * k / m
            x, y, z = math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)
            d = 1 + rough * (math.sin(x * 3.1 + ph[0]) + math.sin(y * 3.7 + ph[1]) + math.sin(z * 3.3 + ph[2]) + .6 * math.sin(x * 7 + y * 6 + ph[3]))
            return (c[0] + x * d * r[0], c[1] + y * d * r[1], c[2] + (z * d) * r[2])
        for k in range(m):
            for i in range(n):
                P = [pt(i, k + 1), pt(i + 1, k + 1), pt(i + 1, k), pt(i, k)]
                ang = 2 * math.pi * max(r[:2]) / n / tu; hh = math.pi * max(r) / m / tv
                U = [(i * ang, -(k + 1) * hh), ((i + 1) * ang, -(k + 1) * hh), ((i + 1) * ang, -k * hh), (i * ang, -k * hh)]
                if k == 0: P, U = P[:3], U[:3]
                elif k == m - 1: P, U = P[1:], U[1:]
                self.poly(coll, group, mat, P, U, True)

    # ---- wall run with rectangular openings [(a0, a1, z0, z1)]
    def wall(self, coll, group, mat, axis, t0, t1, a0, a1, z0, z1, openings=(), grain=None, collide=False):
        cuts = sorted({a0, a1, *[v for o in openings for v in o[:2] if a0 < v < a1]})
        for s, e in zip(cuts, cuts[1:]):
            mid = (s + e) / 2
            zs = [z0]
            for o in sorted((o for o in openings if o[0] < mid < o[1]), key=lambda o: o[2]):
                zs += [max(z0, o[2]), min(z1, o[3])]
            zs.append(z1)
            for lo, hi in zip(zs[::2], zs[1::2]):
                if hi - lo < 1e-4:
                    continue
                r = (s, t0, lo, e, t1, hi) if axis == "x" else (t0, s, lo, t1, e, hi)
                self.box(coll, group, mat, *r, grain=grain)
                if collide and lo < 1.8 and hi > .3:
                    self.col.box(r[0], r[1], r[3], r[4], lo, hi, group)

    def flush(self):
        for (coll, group, mat), d in self.b.items():
            name = f"{group}__{mat}"
            me = bpy.data.meshes.new(name)
            me.from_pydata(d["v"], [], d["f"])
            uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", [c for p in d["uv"] for c in p])
            me.polygons.foreach_set("use_smooth", d["s"])
            me.materials.append(material(mat))
            if any(d["s"]):
                import bmesh
                bm = bmesh.new(); bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
                bm.to_mesh(me); bm.free()
            me.update()
            o = bpy.data.objects.new(name, me)
            collection(coll).objects.link(o)
        self.b = {}
