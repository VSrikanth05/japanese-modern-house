"""PHASE 6 - verification renders.

blender -b japanese_modern_house.blend -P scripts/render_qa.py -- <out_dir> <engine EEVEE|CYCLES> <samples> <width> <cam[,cam...]>
Camera name QA_TopDown hides roof + ceilings for the cutaway.
"""
import sys
import bpy

out, engine, spp, width, cams = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
sc.render.engine = "CYCLES" if engine == "CYCLES" else "BLENDER_EEVEE"
if engine == "CYCLES": sc.cycles.samples = int(spp)
else: sc.eevee.taa_render_samples = int(spp)
INTERIOR = ("Walk_Start_Camera", "Cam_02_Living_Room", "Cam_03_Tatami_Room", "Cam_04_Kitchen", "Cam_05_Master_Bedroom", "Cam_06_Hinoki_Bath")
BASE_EXPOSURE = sc.view_settings.exposure
for mk in list(sc.timeline_markers): mk.camera = None          # markers would override the chosen camera
for c in cams.split(","):
    cut = c == "QA_TopDown"
    for o in bpy.data.objects:
        if o.name.startswith(("Roof_", "Ceiling_")):
            o.hide_render = cut
    sc.camera = bpy.data.objects[c]
    inside = c in INTERIOR and engine == "CYCLES"               # expose and white-balance for 2700 K lamplight, as a photographer would
    sc.view_settings.exposure = 1.0 if inside else BASE_EXPOSURE
    sc.view_settings.use_white_balance = inside; sc.view_settings.white_balance_temperature = 4600
    sc.render.resolution_x = int(width); sc.render.resolution_y = int(int(width) * (.92 if cut else .5625)); sc.render.resolution_percentage = 100
    sc.render.filepath = f"{out}/{c}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", c)
