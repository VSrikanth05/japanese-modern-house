"""PHASE 5.3 - bake ambient light in Cycles and export the web GLB (never saves the .blend).

blender -b japanese_modern_house.blend -P scripts/export_web.py -- <work_dir> [samples] [lightmap_px]

Large surfaces get a lightmap (UV1); everything else stores per-vertex irradiance in the custom
attribute _IRRAD. Direct sun is subtracted: the viewer adds it live with a real shadow map.
Both are encoded as sqrt(L / SCALE).
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
import numpy as np
from jmh_lib import *

args = sys.argv[sys.argv.index("--") + 1:]
WORK = args[0]; SPP = int(args[1]) if len(args) > 1 else 64; PX = int(args[2]) if len(args) > 2 else 2048
SCALE = 6.0
os.makedirs(WORK, exist_ok=True)
sc = bpy.context.scene; t0 = time.time()
log = lambda *a: print(f"WEB [{time.time()-t0:5.1f}s]", *a, flush=True)

LM = ("Floor_", "Wall_", "Tatami_Mats", "Ceiling_Living", "Ceiling_Tea__", "Ceiling_Bed", "Ceiling_Bath", "Ceiling_Genkan", "Ceiling_Beams", "Cladding_", "Engawa_Deck",
      "Garden_RakedGravel", "GardenWall_Plaster", "Genkan_Niche", "Genkan_ShoeCab", "Genkan_Header", "Kitchen_Tall", "Kitchen_Base", "Kitchen_Counter", "Kitchen_Backsplash",
      "Kitchen_Upper__", "Living_Rug", "Living_Sideboard_", "Bath_Vanity", "Tokonoma__", "Tokonoma_Lintel", "Bedroom_HeadWall", "Bedroom_Rug", "Roof_GableWall", "Roof_HisashiSoffit", "Foundation")
GLASS = ("glass", "glass_frosted", "water", "pool_water", "mirror")
meshes = [o for o in sc.objects if o.type == "MESH"]
mats_of = lambda o: {m.name for m in o.data.materials}
lm = [o for o in meshes if o.name.startswith(LM) and not o.name.startswith(("Genkan_NicheSlats", "Living_SideboardGaps")) and not mats_of(o) & {"glow_strip", "glow_soft", "glow_paper"}]
vx = [o for o in meshes if o not in lm and not (mats_of(o) & set(GLASS)) and not any(m.startswith("glow") for m in mats_of(o))]
seen = set(); vx_bake = [o for o in vx if not (o.data in seen or seen.add(o.data))]


def select(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


# ---- one lightmapped object with a packed second UV set
select(lm); bpy.ops.object.join(); LMO = bpy.context.view_layer.objects.active; LMO.name = "House_Lightmapped"
me = LMO.data
bm = bmesh.new(); bm.from_mesh(me)                             # drop faces nobody can see (glued wall layers etc. stay; tiny slivers go)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-5], context="FACES")
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free()
uv = me.uv_layers.new(name="Lightmap"); me.uv_layers.active = uv
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.lightmap_pack(PREF_CONTEXT="ALL_FACES", PREF_PACK_IN_ONE=True, PREF_NEW_UVLAYER=False, PREF_BOX_DIV=16, PREF_MARGIN_DIV=.12)
bpy.ops.object.mode_set(mode="OBJECT")
uv = me.uv_layers["Lightmap"]
co = np.empty(len(uv.data) * 2, np.float32); uv.data.foreach_get("uv", co); co = co.reshape(-1, 2)
log("lightmap faces", len(me.polygons), "uv range", co.min(), co.max())

# ---- long thin parts need a few extra vertices to carry light along their length
for o in vx_bake:
    if o.get("tripo_asset") or o.parent or o.name.startswith(("Site_", "Roof_Kawara", "Grove", "Pocket_Bamboo", "Decor", "Garden_", "Compound_", "Fire_", "Gate_Thatch")): continue
    bm = bmesh.new(); bm.from_mesh(o.data)
    for _ in range(3):
        long = [e for e in bm.edges if e.calc_length() > .75]
        if not long: break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free()

# ---- bake with smooth shading normals: one normal-map sample per vertex would print noise into the light
NMAPS = []
for m in bpy.data.materials:
    if m.node_tree:
        for l in list(m.node_tree.links):
            if l.to_socket.name == "Normal" and l.from_node.type == "NORMAL_MAP": NMAPS.append((m, l.from_socket, l.to_socket)); m.node_tree.links.remove(l)
# metals have no diffuse component, so they would bake black: treat them as dielectric while baking
METAL = []
for m in bpy.data.materials:
    if not m.node_tree: continue
    for n in m.node_tree.nodes:
        if n.type != "BSDF_PRINCIPLED": continue
        s = n.inputs["Metallic"]; src = s.links[0].from_socket if s.is_linked else None
        if src: m.node_tree.links.remove(s.links[0])
        METAL.append((m, s, s.default_value, src)); s.default_value = 0

# ---- Cycles bake: (everything) - (sun, direct only)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.use_denoising = False
sc.cycles.diffuse_bounces = 4; sc.cycles.max_bounces = 6; sc.cycles.use_adaptive_sampling = True
sc.render.use_persistent_data = True
img = bpy.data.images.new("LM_BAKE", PX, PX, float_buffer=True, alpha=False); img.colorspace_settings.name = "Non-Color"
for m in me.materials:
    n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = img; n.name = "LM_TARGET"
    m.node_tree.nodes.active = n
# Cycles re-syncs the whole scene per baked object, so bake one joined stand-in and map results back by vertex id
offs, total, dups = [], 0, []
for o in vx_bake:
    n = len(o.data.vertices); offs.append((total, n))
    d = o.copy(); d.data = o.data.copy(); sc.collection.objects.link(d); dups.append(d)
    a = d.data.attributes.new("vid", "INT", "POINT"); a.data.foreach_set("value", np.arange(total, total + n, dtype=np.int32)); total += n
select(dups); bpy.ops.object.join(); VXO = bpy.context.view_layer.objects.active; VXO.name = "VX_STANDIN"
for o in vx_bake: o.hide_render = True
VID = np.empty(len(VXO.data.vertices), np.int32); VXO.data.attributes["vid"].data.foreach_get("value", VID)
VXO.data.color_attributes.active_color = VXO.data.color_attributes.new("IRR", "FLOAT_COLOR", "POINT")
log("vertex stand-in", len(VID), "verts from", len(vx_bake), "objects")

def read_img():
    a = np.empty(PX * PX * 4, np.float32); img.pixels.foreach_get(a); return a.reshape(PX, PX, 4)[..., :3].copy()
def read_vx():
    b = np.empty(len(VID) * 4, np.float32); VXO.data.color_attributes["IRR"].data.foreach_get("color", b)
    out = np.zeros((total, 3), np.float32); out[VID] = b.reshape(-1, 4)[:, :3]
    return [out[i:i + n].copy() for i, n in offs]
def bake(filt, spp, spp_vx):
    sc.cycles.samples = spp
    bk = sc.render.bake; bk.use_pass_direct = "DIRECT" in filt; bk.use_pass_indirect = "INDIRECT" in filt; bk.use_pass_color = False; bk.margin = 3; bk.margin_type = "EXTEND"
    me.uv_layers.active = me.uv_layers["Lightmap"]
    select([LMO]); bk.target = "IMAGE_TEXTURES"
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=filt, margin=3, use_clear=True, target="IMAGE_TEXTURES", uv_layer="Lightmap"); log("  lightmap pass", filt)
    sc.cycles.samples = spp_vx; select([VXO]); bk.target = "VERTEX_COLORS"
    bpy.ops.object.bake(type="DIFFUSE", pass_filter=filt, target="VERTEX_COLORS"); log("  vertex pass", filt)
    return read_img(), read_vx()

CACHE = os.path.join(WORK, "bake.npz")                          # set JMH_REUSE=1 to re-export without baking again
REUSE = os.environ.get("JMH_REUSE") == "1" and os.path.exists(CACHE)
if not REUSE: full, vfull = bake({"DIRECT", "INDIRECT"}, SPP * 3, SPP)       # lightmaps cover the big plain walls, where noise shows most
sun = bpy.data.objects["Sun_GoldenHour"]
for o in sc.objects:
    if o.type == "LIGHT" and o is not sun: o.hide_render = True
sc.world = bpy.data.worlds.new("Black"); sc.world.color = (0, 0, 0)
for m in bpy.data.materials:
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED": n.inputs["Emission Strength"].default_value = 0
if REUSE:
    z = np.load(CACHE); full, direct = z["full"], z["direct"]; vfull, vdirect = ([z[k][i:i + n] for i, n in offs] for k in ("vfull", "vdirect")); log("reused bake")
else:
    direct, vdirect = bake({"DIRECT"}, 24, 12)
    np.savez(CACHE, full=full, direct=direct, vfull=np.concatenate(vfull), vdirect=np.concatenate(vdirect))
amb = np.clip(full - direct, 0, None)


def denoise(a):
    """Intel OIDN through a tiny compositor scene (bakes are not denoised by Cycles itself)."""
    src = bpy.data.images.new("DN_IN", PX, PX, float_buffer=True, alpha=False); src.colorspace_settings.name = "Non-Color"
    b = np.ones((PX, PX, 4), np.float32); b[..., :3] = a; src.pixels.foreach_set(b.ravel()); src.filepath_raw = os.path.join(WORK, "dn_in.exr"); src.file_format = "OPEN_EXR"; src.save()
    s2 = bpy.data.scenes.new("DN"); s2.world = None; cd = bpy.data.objects.new("DNc", bpy.data.cameras.new("DNc")); s2.collection.objects.link(cd); s2.camera = cd
    ng = bpy.data.node_groups.new("DN", "CompositorNodeTree"); ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); s2.compositing_node_group = ng
    i = ng.nodes.new("CompositorNodeImage"); i.image = src; dn = ng.nodes.new("CompositorNodeDenoise"); o = ng.nodes.new("NodeGroupOutput")
    ng.links.new(i.outputs[0], dn.inputs[0]); ng.links.new(dn.outputs[0], o.inputs[0])
    r = s2.render; r.engine = "BLENDER_WORKBENCH"; r.resolution_x = r.resolution_y = PX; r.resolution_percentage = 100; r.use_compositing = True
    s2.view_settings.view_transform = "Raw"; r.image_settings.file_format = "OPEN_EXR"; r.image_settings.color_depth = "32"; r.filepath = os.path.join(WORK, "dn_out.exr")
    bpy.ops.render.render(write_still=True, scene="DN")
    im = bpy.data.images.load(r.filepath); im.colorspace_settings.name = "Non-Color"; assert tuple(im.size) == (PX, PX)
    c = np.empty(PX * PX * 4, np.float32); im.pixels.foreach_get(c); c = c.reshape(PX, PX, 4)[..., :3]
    log("denoised, mean before/after", float(a.mean()), float(c.mean())); return np.clip(c, 0, None)


def smooth_mesh(me2, a, rounds):
    """Diffuse vertex irradiance over the surface; vertices merge across UV seams but not across hard edges."""
    n = len(me2.vertices); co = np.empty(n * 3, np.float32); me2.vertices.foreach_get("co", co); no = np.empty(n * 3, np.float32); me2.vertices.foreach_get("normal", no)
    key = np.concatenate([np.round(co.reshape(-1, 3), 4), np.round(no.reshape(-1, 3) * 1.2)], 1)
    _, g = np.unique(key, axis=0, return_inverse=True); g = g.ravel(); m = g.max() + 1
    e = np.empty(len(me2.edges) * 2, np.int32); me2.edges.foreach_get("vertices", e); e = g[e.reshape(-1, 2)]; e = e[e[:, 0] != e[:, 1]]
    v = np.zeros((m, 3)); w = np.zeros(m); np.add.at(v, g, a); np.add.at(w, g, 1); v /= w[:, None]
    deg = np.zeros(m); np.add.at(deg, e[:, 0], 1); np.add.at(deg, e[:, 1], 1)
    for _ in range(rounds):
        s = np.zeros_like(v); np.add.at(s, e[:, 0], v[e[:, 1]]); np.add.at(s, e[:, 1], v[e[:, 0]])
        v = np.where(deg[:, None] > 0, .4 * v + .6 * s / np.maximum(deg, 1)[:, None], v)
    return v[g].astype(np.float32)
mask = full.sum(-1) > 0
amb = denoise(amb)
enc = np.sqrt(np.clip(amb / SCALE, 0, 1))
o8 = bpy.data.images.new("LM_OUT", PX, PX, alpha=False); o8.colorspace_settings.name = "Non-Color"
buf = np.ones((PX, PX, 4), np.float32); buf[..., :3] = enc; o8.pixels.foreach_set(buf.ravel()); o8.filepath_raw = os.path.join(WORK, "lightmap.png"); o8.file_format = "PNG"; o8.save()
log("ambient mean", float(amb[mask].mean()), "p99", float(np.percentile(amb[mask], 99)), "coverage", float(mask.mean()))

def world_verts(o):
    n = len(o.data.vertices); c = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", c); q = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("normal", q)
    M = np.array(o.matrix_world); q = q.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]); return c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
from mathutils import kdtree
AMB = [np.clip(f - d, 0, None) for f, d in zip(vfull, vdirect)]; WV = [world_verts(o) for o in vx_bake]
LC, LN, LA = (np.concatenate([q[a.sum(1) >= .03] for q, a in zip(k, AMB)]) for k in ([w[0] for w in WV], [w[1] for w in WV], AMB))
KD = kdtree.KDTree(len(LC))
for i, c in enumerate(LC): KD.insert(c, i)
KD.balance(); filled = 0

for o, a, (wc, wn) in zip(vx_bake, AMB, WV):
    me2 = o.data
    e = np.empty(len(me2.edges) * 2, np.int32); me2.edges.foreach_get("vertices", e); e = e.reshape(-1, 2)
    for _ in range(4):                                        # vertices buried in a neighbour bake black: refill from lit neighbours
        dark = a.sum(1) < .03
        if not dark.any(): break
        acc = np.zeros_like(a); cnt = np.zeros(len(a))
        for i, j in ((0, 1), (1, 0)):
            ok = ~dark[e[:, j]]; np.add.at(acc, e[ok, i], a[e[ok, j]]); np.add.at(cnt, e[ok, i], 1)
        fix = dark & (cnt > 0); a[fix] = acc[fix] / cnt[fix, None]
    for i in np.nonzero(a.sum(1) < .03)[0]:                   # whole part end buried (bamboo nodes, frame joints): borrow the nearest lit surface
        near = [k for _, k, dist in KD.find_n(wc[i], 12) if dist < .35 and LN[k] @ wn[i] > .2][:4]
        if near: a[i] = LA[near].mean(0); filled += 1
    a = smooth_mesh(me2, a, 14 if len(a) > 5000 else 2)
    at = me2.attributes.new("_IRRAD", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", np.sqrt(np.clip(a / SCALE, 0, 1)).astype(np.float32).ravel())

log("buried vertices filled from neighbours", filled)
bpy.data.objects.remove(VXO, do_unlink=True)

for m, a, b in NMAPS: m.node_tree.links.new(a, b)
for m, s, v, src in METAL:
    s.default_value = v
    if src: m.node_tree.links.new(src, s)

# ---- glTF-friendly materials (Principled only)
def simple(name, col, rough, metal=0, alpha=1, emit=None, es=0, keep_tex=False):
    m = bpy.data.materials.get(name)
    if not m: return
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Subsurface Weight"].default_value = 0
    if not keep_tex: b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1)
    b.inputs["Emission Strength"].default_value = es
W = (1.0, .60, .29)
simple("washi", None, 0, keep_tex=True, emit=(1, .80, .56), es=.35)
simple("glass", (.8, .9, .88), .03, alpha=.10); simple("glass_frosted", (.88, .93, .90), .5, alpha=.86, emit=(.9, .95, .9), es=.25)
simple("pool_water", None, 0, keep_tex=True, alpha=.58)
simple("glow_flame", (1, .3, .05), .9, alpha=.85, emit=(1, .20, .02), es=2.2); simple("glow_flame_core", (1, .7, .3), .9, emit=(1, .46, .08), es=4); simple("glow_ember", (.15, .03, .01), .9, emit=(1, .16, .02), es=3)
simple("water", (.05, .10, .09), .03, alpha=.72); simple("mirror", (.85, .85, .85), .03, 1)
simple("glow_strip", (1, .9, .75), .5, emit=(1, .72, .42), es=6); simple("glow_paper", (.95, .88, .74), .8, emit=(1, .78, .5), es=1.5); simple("glow_soft", (.95, .88, .74), .8, emit=(1, .78, .5), es=2.5)
m = bpy.data.materials.get("tripo_noguchi_floor_lamp")
if m: next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"].default_value = 1.3
for m in LMO.data.materials: m.node_tree.nodes.remove(m.node_tree.nodes["LM_TARGET"])
me.uv_layers.active = me.uv_layers["UVMap"]; me.uv_layers["UVMap"].active_render = True
for m in bpy.data.materials: m.use_backface_culling = m.name not in ("leaf", "washi", "glass", "glass_frosted", "water", "pool_water", "mirror", "kawara", "glow_flame", "glow_flame_core")

bpy.ops.object.select_all(action="DESELECT")
for o in sc.objects:
    if o.type in ("MESH", "EMPTY"): o.hide_set(False); o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(WORK, "raw.glb"), export_format="GLB", use_selection=True, export_attributes=True, export_cameras=False, export_lights=False,
                          export_apply=False, export_tangents=False, export_animations=False, export_image_format="AUTO", export_extras=True)
info = dict(scale=SCALE, sun_dir=list(sun.matrix_world.to_3x3() @ Vector((0, 0, 1))), sun_color=list(sun.data.color), sun_energy=sun.data.energy,
            cams={o.name: dict(pos=list(o.matrix_world.translation), dir=list(o.matrix_world.to_3x3() @ Vector((0, 0, -1)))) for o in bpy.data.objects if o.type == "CAMERA"})
json.dump(info, open(os.path.join(WORK, "scene.json"), "w"))
log("DONE", round(os.path.getsize(os.path.join(WORK, "raw.glb")) / 1e6, 1), "MB")
