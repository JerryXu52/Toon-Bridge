"""Camera and instancing cases: does the Blender render line up with Maya Software?

    mayapy tests/camera_cases.py [case ...]

Each case builds a small scene (a ring of cubes, a tall marker and a mirrored instance), changes one
camera or scene setting, renders it with Maya Software and through the whole bridge, and compares the
silhouettes: pixels that agree, how far the centre moved and how much the size changed. A case passes
when 98% of pixels agree and the centre moved at most 3 px. Writes renders/camera_cases/<case>.png (Maya | Blender | difference).
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

import maya.standalone  # noqa: E402
maya.standalone.initialize()
import maya.cmds as cmds  # noqa: E402
from PySide6 import QtGui  # noqa: E402

from toon_bridge import exporter, launcher  # noqa: E402

W, H = 480, 270
MAX_MOVE_PX = 3.0      # the silhouettes' centres may differ by this much (anti-aliasing, outline width)
OUT = os.path.join(REPO, "renders", "camera_cases")


def build():
    cmds.file(new=True, force=True)
    cmds.setAttr("defaultResolution.width", W)
    cmds.setAttr("defaultResolution.height", H)
    cmds.setAttr("defaultResolution.deviceAspectRatio", float(W) / H)
    cmds.setAttr("defaultResolution.pixelAspect", 1.0)
    white = cmds.shadingNode("surfaceShader", asShader=True)
    cmds.setAttr(white + ".outColor", 1, 1, 1, type="double3")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
    cmds.connectAttr(white + ".outColor", sg + ".surfaceShader")
    made = []
    for i in range(6):
        c = cmds.polyCube(w=2, h=2, d=2, name="ring%d" % i)[0]
        cmds.move(8 * (i % 3) - 8, 0, 6 * (i // 3) - 3, c)
        cmds.rotate(0, 25 * i, 0, c)
        made.append(c)
    tall = cmds.polyCube(w=1, h=6, d=1, name="marker")[0]
    cmds.move(4, 3, -6, tall)
    made.append(tall)
    # a car-style mirror: the right half is an instance of the left with scale -1
    half = cmds.polyCube(w=3, h=1, d=2, name="door_L")[0]
    cmds.move(-6, 2, 4, half)
    grp = cmds.group(half, name="side_L")
    mirror = cmds.instance(grp, name="side_R")[0]
    cmds.xform(mirror, pivots=(0, 0, 0), worldSpace=True)    # mirror across the centre line, like a car
    cmds.setAttr(mirror + ".scaleX", -1)
    made += [half]
    cmds.sets(made, edit=True, forceElement=sg)
    cam = cmds.rename(cmds.camera(focalLength=35)[0], "shotCam")
    shape = cmds.listRelatives(cam, shapes=True, fullPath=True)[0]
    cmds.move(0, 9, 26, cam)
    cmds.rotate(-18, 0, 0, cam)
    for s in cmds.ls(type="camera"):
        cmds.setAttr(s + ".renderable", False)
    cmds.setAttr(shape + ".renderable", True)
    return cmds.ls(cam, long=True)[0], cmds.listRelatives(cam, shapes=True, fullPath=True)[0]


def _cam(s, **attrs):
    for k, v in attrs.items():
        cmds.setAttr(s + "." + k, v)


CASES = {
    "baseline": lambda s: None,
    "film_offset": lambda s: _cam(s, horizontalFilmOffset=0.25, verticalFilmOffset=-0.15),
    "lens_squeeze": lambda s: _cam(s, lensSqueezeRatio=1.5),
    "camera_scale": lambda s: _cam(s, cameraScale=1.4),
    "post_scale": lambda s: _cam(s, postScale=1.3),
    "film_translate": lambda s: _cam(s, filmTranslateH=0.2, filmTranslateV=0.1),
    "overscan_fit": lambda s: _cam(s, filmFit=3, horizontalFilmAperture=1.0, verticalFilmAperture=1.0),
    "orthographic": lambda s: _cam(s, orthographic=True, orthographicWidth=40.0),
    "pixel_aspect": lambda s: (cmds.setAttr("defaultResolution.deviceAspectRatio", 1.0),
                               cmds.setAttr("defaultResolution.pixelAspect", (1.0 * H) / W)),
}


def mask(path):
    """Foreground pixels. Maya's render has alpha, which is used: Maya Software draws a negative-scale
    instance nearly black, and by brightness the mirrored door would count as missing."""
    src = QtGui.QImage(path)
    alpha = src.hasAlphaChannel()
    img = src.convertToFormat(QtGui.QImage.Format_ARGB32 if alpha else QtGui.QImage.Format_RGB32)
    assert (img.width(), img.height()) == (W, H), (path, img.width(), img.height())
    m = []
    for y in range(H):
        for x in range(W):
            c = img.pixel(x, y)
            m.append((c >> 24) & 255 > 128 if alpha else ((c >> 16) & 255) + ((c >> 8) & 255) + (c & 255) > 60)
    return img.convertToFormat(QtGui.QImage.Format_RGB32), m


def stats(m):
    xs = [i % W for i, v in enumerate(m) if v]
    ys = [i // W for i, v in enumerate(m) if v]
    if not xs:
        return None
    return (sum(xs) / len(xs), sum(ys) / len(ys), max(xs) - min(xs), max(ys) - min(ys))


def run(name):
    cam, shape = build()
    CASES[name](shape)
    out = os.path.join(OUT, name)
    os.makedirs(out, exist_ok=True)
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "mayaSoftware", type="string")
    cmds.setAttr("defaultRenderGlobals.imageFormat", 32)
    cmds.workspace(fileRule=["images", out])
    cmds.file(rename=os.path.join(out, "case.ma"))     # an untitled scene renders to a localized name
    maya_img = cmds.render(cam, x=W, y=H)
    shot = exporter.export_shot(cam, 1, 1, os.path.join(out, "shot"),
                                settings={"outlines": False, "background": [0, 0, 0], "paper": 0,
                                          "misregister_px": 0})
    code, lines = launcher.run_blocking(launcher.build_command(shot, frame=1))
    if code:
        print("\n".join(lines[-15:]))
        return name, 0.0, "Blender failed"
    a, ma = mask(maya_img)
    b, mb = mask(os.path.join(out, "shot", "frames", "toon.0001.png"))
    agree = sum(x == y for x, y in zip(ma, mb)) / float(W * H)
    sa, sb = stats(ma), stats(mb)
    if not (sa and sb):
        return name, 0.0, "nothing rendered"
    moved = ((sa[0] - sb[0]) ** 2 + (sa[1] - sb[1]) ** 2) ** 0.5
    note = "centre moved %.1f px, size %.0f%% x %.0f%%" % (
        moved, 100.0 * sb[2] / max(sa[2], 1), 100.0 * sb[3] / max(sa[3], 1))
    if moved > MAX_MOVE_PX:
        agree = min(agree, 0.0)                  # a missing or shifted object fails even if most pixels agree
    sheet = QtGui.QImage(W * 3, H, QtGui.QImage.Format_RGB32)
    diff = b.copy()
    for i, (x, y) in enumerate(zip(ma, mb)):
        if x != y:
            diff.setPixel(i % W, i // W, QtGui.qRgb(255, 0, 255) if x else QtGui.qRgb(0, 255, 255))
    p = QtGui.QPainter(sheet)
    p.drawImage(0, 0, a)
    p.drawImage(W, 0, b)
    p.drawImage(2 * W, 0, diff)
    p.end()
    sheet.save(os.path.join(OUT, name + ".png"))
    return name, agree, note


def main():
    names = sys.argv[1:] or list(CASES)
    results = [run(n) for n in names]
    print()
    for name, agree, note in results:
        print("CASE %-15s %s  %.2f%% agree  %s" % (name, "PASS" if agree >= 0.98 else "FAIL", 100 * agree, note))
    return all(a >= 0.98 for _, a, _ in results)


if __name__ == "__main__":
    ok = main()
    sys.stdout.flush()
    from toon_bridge.standalone import quit_mayapy
    quit_mayapy(0 if ok else 1)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
