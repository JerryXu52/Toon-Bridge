"""blender -b --factory-startup --python tests/print_smoke_blender.py : the steps after EEVEE.

Ink layer (smooth, same weight, reused), colour plates, depth offset, paper, and dots that stick to a
moving and a bending surface.
"""
import os
import sys
import tempfile

import bpy
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [REPO, os.path.join(REPO, "blender")]
import finish  # noqa: E402
import toon_materials as tm  # noqa: E402

failed = []


def check(label, good, note=""):
    print("%-4s %s %s" % ("OK" if good else "FAIL", label, note), flush=True)
    if not good:
        failed.append(label)


TMP = tempfile.mkdtemp(prefix="toon_print_")
W, H = 480, 270

# ---------------------------------------------------------------- arrays
a = np.ones((20, 30, 4), np.float32)
a[:, :, :3] = .8
a[0:3, 10:20, :3] = .1
p = finish.plates(a, 4)
check("colour plates do not wrap round the frame", np.allclose(p[-6:], a[-6:]))
check("one offset everywhere equals the same offset per pixel",
      np.allclose(p, finish.plates(a, np.full((20, 30), 4))))
d = finish.depth_amount(np.array([5.0, 10.0, 2.5, 1e6]), 5.0, 4)
check("depth offset: none at the focus, full at twice the distance, capped", list(d) == [0, 4, 8, 8], str(list(d)))
ink = np.zeros((20, 30, 4), np.float32)
ink[5, 5] = (.1, .05, .1, 1)
clear = np.zeros((20, 30, 4), np.float32)
o = finish.over(clear, ink)
check("ink shows on a transparent picture", o[5, 5, 3] == 1 and o[5, 6, 3] == 0)
g = finish.paper(np.dstack([np.full((270, 480, 3), .6, np.float32), np.ones((270, 480), np.float32)]), 1.0)
check("paper keeps the overall tone", abs(g[..., :3].mean() - .6) < .02 and g[..., :3].std() > .01)

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=(0, 0, 0))
ball = bpy.context.object
bpy.ops.object.light_add(type="SUN", rotation=(.4, .3, 0))
bpy.context.object.data.energy = 3.14
bpy.ops.object.camera_add(location=(0, -6, 0), rotation=(np.pi / 2, 0, 0))
sc.camera = bpy.context.object
tm.setup_render(sc, W, H, samples=4)
tm.setup_world(sc, (1, 1, 1), (0, 0, 0))
look = {"base_color": [.9, .4, .3], "bands": [[0, [1, 1, 1]]],
        "halftone": {"per_screen": 40, "below": 5.0, "max_dot": .5, "color": [0, 0, 0]}}
mat = tm.build_look("dots", look)
ball.data.materials.append(mat)
tm.set_aspect(W / H)



def shot(name):
    sc.render.filepath = os.path.join(TMP, name + ".png")
    bpy.ops.render.render(write_still=True)
    return finish.load(sc.render.filepath)


# ink
tm.setup_ink_lines(sc, bpy.context.view_layer, color=(0, 0, 0), outer_px=3, inner_px=1.5)
sc.render.filepath = os.path.join(TMP, "direct.png")
bpy.ops.render.render(write_still=True)                       # Freestyle's own way, for comparison
direct = finish.load(sc.render.filepath)
layer = finish.InkLayer(sc, bpy.context.view_layer, os.path.join(TMP, "lines"), "k1")
a1 = layer.get(1)
al = a1[..., 3]
check("ink lines have soft edges", ((al > .05) & (al < .95)).sum() > 100, "%d edge pixels" % ((al > .05) & (al < .95)).sum())
radius = (al > .5).any(1).sum() / 2
check("ink line weight is the width asked for", abs(al.sum() / (2 * np.pi * radius) - 3) < .6,
      "%.2f px, asked 3" % (al.sum() / (2 * np.pi * radius)))
check("settings are back after drawing ink", sc.render.resolution_x == W and bpy.context.view_layer.use_solid
      and not sc.render.use_freestyle)
off = np.abs(finish.over(shot("plain"), a1) - direct)[..., :3].max(2)
check("picture + ink layer = picture drawn with ink", (off > .1).mean() < .002,
      "mean %.5f, %.3f%% of pixels off by more than 0.1" % (off.mean(), 100 * (off > .1).mean()))
t = os.path.getmtime(layer.path(1))
again = finish.InkLayer(sc, bpy.context.view_layer, layer.folder, "k1")
again.get(1)
check("the same shot uses its ink again", os.path.getmtime(layer.path(1)) == t)
finish.InkLayer(sc, bpy.context.view_layer, layer.folder, "k2")
check("a changed shot draws new ink", not os.path.exists(layer.path(1)))
dist = finish.distance_pass(sc, bpy.context.view_layer, os.path.join(TMP, "d.exr"))
check("distance pass", abs(dist[H // 2, W // 2] - 5) < .05 and dist[2, 2] > 1e5, "%.3f" % dist[H // 2, W // 2])

# dots on surfaces: when the ball moves, they must move with it
def same(u, v):
    """1 = the same pattern."""
    return float(np.corrcoef(u.ravel(), v.ravel())[0, 1])


def spacing(u):
    """Size of the pattern in pixels: its strongest frequency."""
    f = np.abs(np.fft.fft2(u - u.mean()))
    fy, fx = np.unravel_index(f.argmax(), f.shape)
    n = u.shape[0]
    return n / np.hypot(min(fy, n - fy), min(fx, n - fx))


sc.camera.data.type = "ORTHO"                     # so the moved ball looks the same
sc.camera.data.ortho_scale = 4.0
def ortho_crop(img, x):
    cx = int(round(W / 2 + x * W / 4.0))
    return img[H // 2 - 40:H // 2 + 40, cx - 40:cx + 40, 0]


MOVE = .534                                       # not a whole number of dots
first = ortho_crop(shot("s0"), 0)
screen_size = spacing(first)
ball.location.x = MOVE
moved_screen = same(first, ortho_crop(shot("s1"), MOVE))
ball.location.x = 0
bpy.context.view_layer.update()
tm.stick_to_surface(2.25)
first = ortho_crop(shot("t0"), 0)
check("surface dots are drawn", first.std() > .1, "%.2f" % first.std())
ball.location.x = MOVE
moved_surface = same(first, ortho_crop(shot("t1"), MOVE))
check("surface dots move with the object, screen dots do not", moved_surface > .9 > .6 > moved_screen,
      "match %.2f on surfaces, %.2f on the picture" % (moved_surface, moved_screen))
check("surface dots are as big as screen dots", .8 < spacing(first) / screen_size < 1.25,
      "%.1f and %.1f px" % (spacing(first), screen_size))

print("PRINT:", "PASS" if not failed else "FAIL %s" % failed, flush=True)
os._exit(1 if failed else 0)
