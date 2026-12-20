"""Light accuracy, every type:  mayapy tests/light_types.py

Lights a grey Lambert floor with one Maya light at a time, renders it in Maya Software and through
the bridge's own light code in Blender (plain diffuse, no toon bands), and compares brightness in
the middle of the floor and off to the side. This is how convert.py's light units are checked.
"""
import json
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

from toon_bridge import exporter, launcher, looks  # noqa: E402

SIZE, ALBEDO = 200, 0.5
SPOTS = {"middle": (100, 100), "side": (100, 40)}        # 100 px = half the floor
# kind, distance in cm, decay rate (None = the type has none), largest error allowed (middle, side)
CASES = [("directional", 100, None, .02, .02)]
CASES += [(k, d, dec, .05, .12) for k in ("point", "spot", "area") for d in (60, 300) for dec in (0, 1, 2)]


def build(kind, dist, decay):
    cmds.file(new=True, force=True)
    cmds.colorManagementPrefs(edit=True, cmEnabled=False)
    floor = cmds.polyPlane(w=100, h=100, sx=1, sy=1, name="floor")[0]
    sh = cmds.shadingNode("lambert", asShader=True)
    cmds.setAttr(sh + ".color", ALBEDO, ALBEDO, ALBEDO, type="double3")
    cmds.setAttr(sh + ".diffuse", 1.0)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader")
    cmds.sets(floor, edit=True, forceElement=sg)
    cam, cs = cmds.camera(orthographic=True, orthographicWidth=100)
    cmds.xform(cam, ws=True, t=(0, 500, 0), ro=(-90, 0, 0))
    cmds.setAttr(cs + ".farClipPlane", 10000)
    cmds.setAttr(cs + ".renderable", 1)
    node = cmds.shadingNode(kind + "Light", asLight=True)
    node = cmds.listRelatives(node, shapes=True)[0] if cmds.nodeType(node) == "transform" else node
    t = cmds.listRelatives(node, parent=True)[0]
    cmds.xform(t, ws=True, t=(0, dist, 0), ro=(-90, 0, 0))
    if kind == "area":
        cmds.setAttr(t + ".s", 10, 10, 10)
    if kind == "spot":
        cmds.setAttr(node + ".coneAngle", 170)
    if decay is not None:
        cmds.setAttr(node + ".decayRate", decay)
    # an intensity that lands mid-grey whatever the decay
    level = 1.2 * dist ** (decay or 0)
    if kind == "area":
        level *= dist * dist / 9.87
        if dist == 300:                     # half the cases with Normalize off: brightness grows with size
            cmds.setAttr(node + ".normalize", 0)
            level /= 400.0
    cmds.setAttr(node + ".intensity", level)
    return cam, floor


def maya_values(cam, folder):
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "mayaSoftware", type="string")
    cmds.setAttr("defaultRenderGlobals.imageFormat", 32)
    cmds.setAttr("defaultRenderGlobals.enableDefaultLight", 0)
    for q, a in (("defaultRenderQuality.edgeAntiAliasing", 0),):
        cmds.setAttr(q, a)
    cmds.workspace(fileRule=["images", folder])
    img = QtGui.QImage(cmds.render(cam, x=SIZE, y=SIZE))
    assert not img.isNull(), "Maya Software wrote no image"
    return {k: img.pixelColor(*p).greenF() for k, p in SPOTS.items()}


def main():
    folder = tempfile.mkdtemp(prefix="toon_lights_")
    want, shots = {}, []
    for i, (kind, dist, decay, _a, _b) in enumerate(CASES):
        cam, _floor = build(kind, dist, decay)
        key = "%s_%d_%s" % (kind, dist, decay)
        want[key] = maya_values(cam, folder)
        shots.append(exporter.export_shot(cmds.ls(cam, long=True)[0], 1, 1, os.path.join(folder, key)))
    jobs = os.path.join(folder, "jobs.json")
    with open(jobs, "w") as f:
        json.dump({"shots": shots, "size": SIZE, "spots": SPOTS, "albedo": ALBEDO}, f)
    cmd = [launcher.find_blender(), "-b", "--factory-startup", "--python",
           os.path.join(REPO, "tests", "light_types_blender.py"), "--", jobs]
    code, lines = launcher.run_blocking(cmd)
    if code:
        print("\n".join(lines[-25:]))
        return False
    with open(jobs + ".out") as f:
        got = json.load(f)
    ok = True
    for kind, dist, decay, tol_m, tol_s in CASES:
        key = "%s_%d_%s" % (kind, dist, decay)
        w, g = want[key], got[key]
        good = all(abs(g[k] - w[k]) <= t for k, t in (("middle", tol_m), ("side", tol_s)))
        ok = ok and good
        print("LIGHT %-20s Maya %.3f / %.3f   bridge %.3f / %.3f   %s" % (
            key, w["middle"], w["side"], g["middle"], g["side"], "OK" if good else "OFF"))
    print("LIGHT TYPES:", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    good = main()
    sys.stdout.flush()
    from toon_bridge.standalone import quit_mayapy
    quit_mayapy(0 if good else 1)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
