"""mayapy tests/limits_smoke.py : things earlier versions could not do, each proved in a render.

UDIM textures, several materials on one mesh, mirrored meshes with 3D outlines, the colour offset at
the frame edge, and Arnold lights (with a stand-in plug-in, as Arnold is not needed to run the tests).
"""
import math
import os
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from PySide6 import QtGui, QtWidgets  # noqa: E402
app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["t", "-platform", "offscreen"])
import maya.standalone  # noqa: E402
maya.standalone.initialize()
import maya.cmds as cmds  # noqa: E402
from toon_bridge import exporter, launcher, looks, preflight  # noqa: E402

FOLDER = tempfile.mkdtemp(prefix="toon_limits_")
W, H = 640, 360
failed = []


def check(label, ok, note=""):
    print("%-4s %s %s" % ("OK" if ok else "FAIL", label, note))
    if not ok:
        failed.append(label)


def new_scene(width=32.0):
    cmds.file(new=True, force=True)
    cmds.setAttr("defaultResolution.width", W)
    cmds.setAttr("defaultResolution.height", H)
    cam = cmds.camera(focalLength=50)[0]
    cmds.xform(cam, ws=True, t=(0, 0, width * 50 / 36.0))
    key = cmds.directionalLight(intensity=1.0)
    cmds.xform(cmds.listRelatives(key, parent=True)[0], ro=(-20, 0, 0))
    return cmds.ls(cam, long=True)[0]


def shader(rgb=None, image=None, udim=False):
    sh = cmds.shadingNode("lambert", asShader=True)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sh + "SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader")
    if rgb:
        cmds.setAttr(sh + ".color", *rgb, type="double3")
    if image:
        f = cmds.shadingNode("file", asTexture=True)
        cmds.setAttr(f + ".fileTextureName", image, type="string")
        if udim:
            cmds.setAttr(f + ".uvTilingMode", 3)
        cmds.connectAttr(f + ".outColor", sh + ".color")
    return sg


def render(cam, name, objects=None, **settings):
    for t in looks.mesh_transforms():
        if not looks.get_look(t):
            looks.assign("cel_2d", [t])
    st = dict(outlines=False, background=[1, 1, 1], misregister_px=0)
    st.update(settings)
    shot = exporter.export_shot(cam, 1, 1, os.path.join(FOLDER, name), st, objects=objects)
    code, lines = launcher.run_blocking(launcher.build_command(shot, frame=1))
    if code:
        print("\n".join(lines[-15:]))
    return QtGui.QImage(os.path.join(FOLDER, name, "frames", "toon.0001.png")), lines


def rgb(img, x, y):
    c = img.pixelColor(int(x * W), int(y * H))
    return [round(v, 2) for v in (c.redF(), c.greenF(), c.blueF())]


def flat(path, colour):
    i = QtGui.QImage(64, 64, QtGui.QImage.Format_RGB32)
    i.fill(QtGui.QColor.fromRgbF(*colour))
    i.save(path)


# ---------------------------------------------------------------- UDIM
cam = new_scene()
flat(os.path.join(FOLDER, "col.1001.png"), (1, 0, 0))
flat(os.path.join(FOLDER, "col.1002.png"), (0, 1, 0))
p = cmds.polyPlane(w=20, h=10, sx=2, sy=1, axis=(0, 0, 1), name="udim")[0]
cmds.polyEditUV(p + ".map[*]", su=2, sv=1, pu=0, pv=0)
cmds.sets(p, edit=True, forceElement=shader(image=os.path.join(FOLDER, "col.1001.png"), udim=True))
img, lines = render(cam, "udim")
l, r = rgb(img, .35, .5), rgb(img, .65, .5)
check("UDIM tiles both load", l[0] > .6 > .3 > l[1] and r[1] > .6 > .3 > r[0], "left %s right %s" % (l, r))

# ---------------------------------------------------------------- several materials on one mesh
cam = new_scene()
p = cmds.polyPlane(w=20, h=10, sx=2, sy=1, axis=(0, 0, 1), name="two_mats")[0]
cmds.sets(p + ".f[0]", edit=True, forceElement=shader((1, 0, 0)))
cmds.sets(p + ".f[1]", edit=True, forceElement=shader((0, 0, 1)))
img, lines = render(cam, "faces")
l, r = rgb(img, .35, .5), rgb(img, .65, .5)
check("two materials on one mesh", l[0] > .6 and l[2] < .4 and r[2] > .6 and r[0] < .4, "left %s right %s" % (l, r))

# ---------------------------------------------------------------- mirrored mesh, 3D outlines
cam = new_scene()
grey = shader((.6, .6, .6))
for x, sx in ((-7, 1), (7, -1)):
    o = cmds.polySphere(r=4, name="ball_L" if x < 0 else "ball_R")[0]
    cmds.xform(o, t=(x, 0, 0), s=(sx, 1, 1))
    cmds.sets(o, edit=True, forceElement=grey)
    looks.assign("cel_hard", [cmds.ls(o, long=True)[0]])
img, lines = render(cam, "mirror", outlines=True, line_mode="hull")
diff = n = 0
for y in range(0, H, 3):
    for x in range(0, W // 2, 3):
        a, b = img.pixelColor(x, y).lightnessF(), img.pixelColor(W - 1 - x, y).lightnessF()
        n += 1
        diff += abs(a - b) > .15
check("mirrored mesh renders like its twin", diff / n < .01, "%.2f%% of pixels differ" % (100.0 * diff / n))

# ---------------------------------------------------------------- colour offset at the frame edge
cam = new_scene()
b = cmds.polyCube(w=10, h=30, d=1, name="pillar")[0]
cmds.xform(b, t=(0, -14, 0))                              # leaves the frame at the bottom only
cmds.sets(b, edit=True, forceElement=shader((.1, .1, .1)))
img, lines = render(cam, "edge", misregister_px=6)
top = [rgb(img, x / 40.0, 2.0 / H) for x in range(1, 40)]
check("colour offset does not wrap round the frame", all(min(c) > .97 for c in top))

# ---------------------------------------------------------------- Arnold lights
cam = new_scene()
cmds.delete(cmds.listRelatives(cmds.ls(type="directionalLight"), parent=True))
p = cmds.polyPlane(w=40, h=40, axis=(0, 0, 1), name="wall")[0]
cmds.sets(p, edit=True, forceElement=shader((.5, .5, .5)))
real = "aiAreaLight" in cmds.allNodeTypes()
if not real:
    cmds.loadPlugin(os.path.join(REPO, "tests", "arnold_stand_in.py"), quiet=True)
area = cmds.createNode("aiAreaLight")
t = cmds.listRelatives(area, parent=True, fullPath=True)[0]
cmds.xform(t, t=(0, 0, 100), s=(20, 20, 20))
cmds.setAttr(area + ".exposure", 15)
dome = cmds.createNode("aiSkyDomeLight")
cmds.setAttr(dome + ".intensity", .25)
data = {L["type"]: L for L in exporter.light_data([1])}
check("Arnold area and skydome lights are read", set(data) == {"area", "ambient"}, str(sorted(data)))
check("exposure doubles per stop", abs(data["area"]["frames"]["1"]["intensity"] - 2 ** 15) < 1)
check("scene check accepts an Arnold key light", preflight.check_lights().fix is None, preflight.check_lights().summary)
img, lines = render(cam, "arnold")
check("Arnold lights light the render", any("LIGHT" in s and "AREA" in s for s in lines) and
      not any("default sun" in s for s in lines), str(rgb(img, .5, .5)))
check("no warnings from Blender", not [s for s in lines if "WARN" in s], str([s for s in lines if "WARN" in s]))

print("LIMITS:", "PASS" if not failed else "FAIL %s" % failed)
sys.stdout.flush()
from toon_bridge.standalone import quit_mayapy
quit_mayapy(1 if failed else 0)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
