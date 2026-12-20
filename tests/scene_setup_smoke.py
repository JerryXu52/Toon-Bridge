"""Match a render and build a character + vehicle scene through the panel, in headless Maya.

    mayapy tests/scene_setup_smoke.py
"""
import faulthandler
import json
import os
import sys
import tempfile

faulthandler.enable()
from PySide6 import QtWidgets  # noqa: E402
app = QtWidgets.QApplication(["scene_setup_smoke"])
import maya.standalone  # noqa: E402
maya.standalone.initialize()
import maya.cmds as cmds  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from toon_bridge import exporter, scene_setup, ui  # noqa: E402

ok = True


def check(name, cond):
    global ok
    ok = ok and bool(cond)
    print("%-4s %s" % ("OK" if cond else "FAIL", name), flush=True)


tmp = tempfile.mkdtemp()
char, veh = os.path.join(tmp, "char.ma"), os.path.join(tmp, "veh.ma")
cmds.polyCube(name="body", width=2, height=9, depth=1)
cmds.directionalLight(name="charSun", intensity=3)
cmds.setAttr("charSun.rotateX" if cmds.objExists("charSun.rotateX") else cmds.listRelatives("charSun", parent=True)[0] + ".rotateX", -40)
cmds.ambientLight(name="charDome", intensity=0.3)
exporter.set_scene_background([0.5, 0.2, 0.6])
cmds.file(rename=char)
cmds.file(save=True, type="mayaAscii")
cam = cmds.camera()[0]
exporter.export_shot(cam, 1, 1, os.path.join(exporter.default_shot_dir(), "current_frame"),
                     {"misregister_px": 3, "on_twos": True, "line_mode": "ink"})
cmds.file(new=True, force=True)
cmds.polyCube(name="hull", width=10, height=6, depth=24)
cmds.setAttr("hullShape.displaySmoothMesh", 2)
cmds.directionalLight(name="carSun")
cmds.file(rename=veh)
cmds.file(save=True, type="mayaAscii")

panel = ui.ToonBridgePanel()
shot = scene_setup.last_render_of(char)
check("the character's last render is found", shot)
check("match render", panel.match_render(shot))
check("print settings reach the panel", panel.settings()["misregister_px"] == 3 and panel.settings()["reference_height"])
visible = cmds.ls(lights=True, visible=True)
check("only the copied lights are on", len(visible) == 2 and "carSun" not in str(visible))

dlg = ui.CombineDialog(panel)
dlg.character.setText(char)
dlg.vehicle.setText(veh)
check("render to match is suggested", dlg.recipe.text() == shot)
check("scene builds", dlg.build(ask=False))
c, v = scene_setup.measure("|char_ROOT"), scene_setup.measure("|car_ROOT")
upm = (c[4] - c[1]) / 1.8
check("vehicle is 4.46 m at the character's scale", abs((v[5] - v[2]) / upm - 4.46) < 0.01)
check("both stand on one ground", abs(c[1] - v[1]) < 1e-4 and cmds.objExists(scene_setup.GROUND))
check("they do not overlap", v[0] > c[3])
check("one light rig", len(cmds.ls(lights=True, visible=True)) == 2)
cmds.select("|car_ROOT")
panel.strength_to_selection(0.3)
cmds.select(clear=True)
p = exporter.export_shot("|persp", 1, 1, os.path.join(tmp, "out"), panel.settings())
with open(p) as f:
    objs = {o["name"]: o for o in json.load(f)["objects"]}
check("smooth preview level is exported", objs["hull"]["smooth"] == 2 and objs["body"]["smooth"] == 0)
panel.strength.setValue(40)
check("a group's strength covers its objects only", objs["hull"]["strength"] == 0.3 and objs["body"]["strength"] == 1.0)
key = cmds.ls(scene_setup.RIG, dagObjects=True, type="directionalLight")[0]
before = exporter.light_ref()
cmds.setAttr(key + ".intensity", 6)
check("a brighter light keeps the normal level", exporter.light_ref() == before and exporter.light_level()[0] > before[0] * 1.9)
panel.set_normal_light()
check("set as normal light", exporter.light_ref() == list(exporter.light_level()))
panel.line_combo.setCurrentIndex(panel.line_combo.findData("both"))
panel.refresh()
check("line choice survives a refresh", panel.settings()["line_mode"] == "both")
saved = os.path.join(tmp, "both.ma")
cmds.file(rename=saved)
cmds.file(save=True, type="mayaAscii")
cmds.file(new=True, force=True)
cmds.file(saved, open=True, force=True)
panel.refresh()
check("settings survive save and reopen", panel.settings()["misregister_px"] == 3)
check("strength survives save and reopen", panel.strength.value() == 40 and panel.settings()["style_strength"] == 0.4)
check("line choice survives save and reopen", panel.settings()["line_mode"] == "both")
panel.choose_style("cel", apply=False)
check("choosing a style replaces the recipe", "reference_height" not in panel.settings())
print("ALL OK" if ok else "FAILED", flush=True)
from toon_bridge.standalone import quit_mayapy
quit_mayapy(0 if ok else 1)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
