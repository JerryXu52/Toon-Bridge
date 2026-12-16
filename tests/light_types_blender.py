"""Blender half of tests/light_types.py: the bridge's camera and lights on a plain diffuse floor."""
import json
import os
import sys

import bpy

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "blender"))
import render  # noqa: E402
import toon_materials as tm  # noqa: E402

jobs = sys.argv[-1]
with open(jobs) as f:
    J = json.load(f)
out = {}
for path in J["shots"]:
    with open(path) as f:
        shot = json.load(f)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for ob in render.import_geometry(shot, os.path.dirname(path)):
        if ob.type == "MESH":
            mat = bpy.data.materials.new("plain")
            mat.use_nodes = True
            mat.node_tree.nodes.clear()
            d = mat.node_tree.nodes.new("ShaderNodeBsdfDiffuse")
            d.inputs["Color"].default_value = (J["albedo"],) * 3 + (1,)
            o = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
            mat.node_tree.links.new(d.outputs[0], o.inputs[0])
            ob.data.materials.clear()
            ob.data.materials.append(mat)
    cam = render.build_camera(shot)
    cam.data.type = "ORTHO"                 # the test's own camera; the bridge is checked on perspective
    cam.data.ortho_scale = 1.0
    render.build_lights(shot)
    tm.setup_render(sc, J["size"], J["size"], samples=16)
    tm.setup_world(sc, (0, 0, 0), (0, 0, 0))
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.filepath = path + ".exr"
    sc.frame_set(1)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path + ".exr")
    px, n = img.pixels[:], J["size"]
    out[os.path.basename(os.path.dirname(path))] = {
        k: px[((n - 1 - y) * n + x) * 4 + 1] for k, (x, y) in J["spots"].items()}
with open(jobs + ".out", "w") as f:
    json.dump(out, f)
sys.stdout.flush()
os._exit(0)
