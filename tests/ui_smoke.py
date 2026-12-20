"""Drive the real plug-in and panel in headless Maya, like a user would.

    mayapy tests/ui_smoke.py [--shot docs/images/panel.png]

Loads plug-ins/toonBridge.py, builds the presentation scene, then in the panel:
picks a style (looks assigned by name), runs the check, Fix all, renders this
frame and a 4-frame range through the background Blender job, puts the frames
on the camera as an image plane, and exports an MP4. With --shot it also saves
an image of the panel (the panel is never shown on screen).
"""
import faulthandler
import os
import sys

faulthandler.enable()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")     # no windows: with macOS's own, processEvents never returns
os.environ.setdefault("TOON_BRIDGE_LANG", "en")               # the checks read English labels
from PySide6 import QtCore, QtWidgets  # noqa: E402
app = QtWidgets.QApplication(["ui_smoke"])   # before Maya, or Maya makes a non-GUI Qt app
import maya.standalone  # noqa: E402
maya.standalone.initialize()
import maya.cmds as cmds  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [REPO, os.path.join(REPO, "demo")]
PLUGIN = os.path.join(REPO, "plug-ins", "toonBridge.py")

ok = True


def check(name, cond):
    global ok
    ok = ok and bool(cond)
    print("%-4s %s" % ("OK" if cond else "FAIL", name), flush=True)


def wait(job, seconds=180):
    loop = QtCore.QEventLoop()
    result = {}
    job.finished.connect(lambda good, summary: (result.update(ok=good, summary=summary), loop.quit()))
    QtCore.QTimer.singleShot(seconds * 1000, loop.quit)
    if job.running():
        loop.exec()
    return result


cmds.loadPlugin(PLUGIN)
check("plug-in loads", cmds.pluginInfo("toonBridge", query=True, loaded=True))
check("toonBridge command registered", "toonBridge" in (cmds.pluginInfo("toonBridge", query=True, command=True) or []))

import make_presentation_scene as ps  # noqa: E402
from toon_bridge import launcher, looks, styles, ui  # noqa: E402

cam = ps.build()
panel = ui.ToonBridgePanel()
panel.resize(480, 2000)
panel.cam_combo.setCurrentIndex(panel.cam_combo.findText("shotCam"))
out = os.path.join(REPO, "renders", "ui_smoke")
panel.out_edit.setText(out)

check("four style cards", len(panel.style_buttons) == 4)
check("table lists every mesh", panel.obj_table.topLevelItemCount() == len(looks.mesh_transforms()))
check("check finds the planted duplicate names", not panel.run_check())

panel.choose_style("pop")
check("style: head gets the skin look", looks.get_look("|bean_GRP|bean_rig|bean_root_jnt|bean_mid_jnt|bean_top_jnt|bean_head") == "pop_skin")
check("style: eyes get the eye look", looks.get_look("|bean_GRP|bean_rig|bean_root_jnt|bean_mid_jnt|bean_top_jnt|bean_eye_L") == "flat_ink")
check("style: roof top gets the ground look", looks.get_look("|roofA_top") == "pop_ground")
check("style: hand-picked looks kept", looks.get_look("|antenna") == "pop_comic")
check("style sets print effects", panel.misreg_spin.value() == 3 and panel.twos_chk.isChecked())
check("style saved in the scene", cmds.getAttr("defaultRenderGlobals.toonStyle") == "pop")

panel.choose_style("cel", apply=False)
n = panel.apply_style(overwrite=True)
check("apply style replaces all looks when asked",
      all(looks.get_look(t) == styles.look_for("cel", t) for t in looks.mesh_transforms())
      and looks.get_look("|antenna") == "cel_2d")
panel.choose_style("pop", apply=False)
panel.apply_style(overwrite=True)

row = panel.obj_table.topLevelItem(0)
check("rows show their look as text, with no widget per row",
      row.text(1) and panel.obj_table.itemWidget(row, 1) is None)
combo = panel.row_editor(row)          # what clicking the Look column opens
target = row.data(0, QtCore.Qt.UserRole)
combo.setCurrentIndex(combo.findData("manga_ink"))
check("changing a row's look tags the object", looks.get_look(target) == "manga_ink")
check("...and the row shows it", row.data(1, ui.LOOK_ROLE) == "manga_ink")

check("Fix all clears the errors", panel.fix_all())
panel.choose_style("flat")
check("switching style restyles style/auto looks", looks.get_look("|bean_GRP|bean_rig|bean_root_jnt|bean_mid_jnt|bean_top_jnt|bean_head") == "flat_ink")
check("...but keeps the look picked by hand", looks.get_look(target) == "manga_ink")
panel.choose_style("pop")
check("check is green after fixing", panel.run_check())

two = cmds.polyCube(name="two_mats")[0]
for i, faces in enumerate(("f[0:2]", "f[3:5]")):
    sh = cmds.shadingNode("lambert", asShader=True, name="partMat%d" % i)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="partSG%d" % i)
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader")
    cmds.sets("%s.%s" % (two, faces), edit=True, forceElement=sg)
looks.assign("cel_2d", [cmds.ls(two, long=True)[0]])
panel.refresh_table()
rows = [panel.obj_table.topLevelItem(i) for i in range(panel.obj_table.topLevelItemCount())]
row = [r for r in rows if r.text(0) == "two_mats"][0]
check("a mesh with two materials shows a row for each", row.childCount() == 2 and
      all(r.childCount() == 0 for r in rows if r is not row))
combo = panel.row_editor(row.child(1))
check("...following the object until told otherwise", combo.currentData() is None)
sg = row.child(1).data(0, QtCore.Qt.UserRole + 1)
combo.setCurrentIndex(combo.findData("flat_ink"))
check("a material can have its own look", sorted(p["look"] for p in looks.material_parts(cmds.ls(two, long=True)[0]))
      == ["cel_2d", "flat_ink"])
combo.setCurrentIndex(0)
check("...and go back to the object's", not looks.get_look(sg))
cmds.delete(two)
app.processEvents()
panel.refresh_table()

cmds.currentTime(40)
panel._time_changed()        # in the GUI a timeChanged scriptJob calls this; mayapy has no scriptJobs
check("render button names the frame and size", panel.render_btn.text().startswith("Render frame 40   ·   "))
started = panel.render(current_only=True, ask=False)
res = wait(panel.job)
png = os.path.join(out, "current_frame", "frames", "toon.0040.png")
check("render this frame", started and res.get("ok") and os.path.isfile(png))
check("frame shown in the viewer", panel.viewer.current_path() == png)

light = cmds.ls(type="directionalLight")[0]
cmds.setAttr(light + ".intensity", cmds.getAttr(light + ".intensity") * .4)
before = os.path.getmtime(png)
panel._log_lines = []
started = panel.live_render()
res = wait(panel.job)
check("a light change re-renders with the same ink lines", started and res.get("ok") and
      os.path.getmtime(png) > before and any("INK 40 reused" in x for x in panel._log_lines))
cmds.setAttr(light + ".intensity", cmds.getAttr(light + ".intensity") / .4)

panel.depth_chk.setChecked(True)
panel.dots_combo.setCurrentIndex(panel.dots_combo.findData("surface"))
panel.paper_spin.setValue(40)
panel._show_style(panel.style_key)
panel._show_recipe()
st = panel.settings()
check("print choices are kept in the scene", (st["offset_by_depth"], st["dots_on"], st["paper"]) == (True, "surface", .4))
panel.render(current_only=True, ask=False)
res = wait(panel.job)
check("render with depth offset, surface dots and paper", res.get("ok"))
panel.depth_chk.setChecked(False)
panel.dots_combo.setCurrentIndex(0)
panel.paper_spin.setValue(0)

panel.range_group.button(2).setChecked(True)
panel.start_spin.setValue(37)
panel.end_spin.setValue(40)
check("custom range label", panel.render_btn.text().startswith("Render frames 37–40"))
panel.render(ask=False)
res = wait(panel.job)
check("render a range: 4 frames", res.get("ok") and len(panel.viewer.frames) == 4)

panel.viewer.show_frame(39)
check("viewer follows a timeline frame", panel.viewer.current_path().endswith("toon.0039.png"))
shot_json = os.path.join(out, "shot.json")
since = os.path.getmtime(shot_json)
for n in (39, 40):
    os.remove(os.path.join(out, "frames", "toon.%04d.png" % n))
kept = os.path.getmtime(os.path.join(out, "frames", "toon.0037.png"))
panel._show_resume()
check("an unfinished render offers to continue", not panel.resume_btn.isHidden() and "2 of 4" in panel.resume_btn.text())
panel.resume()
res = wait(panel.job)
check("...and makes only the missing frames", res.get("ok") and os.path.getmtime(shot_json) == since
      and os.path.getmtime(os.path.join(out, "frames", "toon.0037.png")) == kept
      and os.path.isfile(os.path.join(out, "frames", "toon.0040.png")) and panel.resume_btn.isHidden())
panel.resume_btn.setVisible(True)
for n in range(37, 41):
    os.utime(os.path.join(out, "frames", "toon.%04d.png" % n), (since - 100, since - 100))
panel.resume()
QtCore.QTimer.singleShot(1200, panel.stop)
res = wait(panel.job)
check("Cancel says what was finished", not res.get("ok") and res.get("summary", "").startswith("Stopped."))
panel.resume()
res = wait(panel.job)
check("a cancelled render can go on", res.get("ok") and launcher.unfinished(out) is None
      and not [f for f in os.listdir(out) if f.startswith("unfinished")])
rep = panel.save_report(os.path.join(out, "report.zip"))
import zipfile  # noqa: E402
with zipfile.ZipFile(rep) as z:
    text = "".join(z.read(n).decode("utf-8") for n in z.namelist())
    check("problem report: versions, log and shot, without the home folder",
          {"report.txt", "log.txt", "shot.json"} == set(z.namelist()) and "Blender 5" in text
          and os.path.expanduser("~") not in text)

ip = panel.show_in_viewport(True)
check("image plane on the camera, frame-synced", ip and cmds.getAttr(ip + ".useFrameExtension") == 1)
panel.show_in_viewport(False)
check("image plane removed", not cmds.ls("toonBridgePreview*", type="imagePlane"))

mp4 = os.path.join(out, "test.mp4")
if os.path.isfile(mp4):
    os.remove(mp4)
res = wait(panel.export_mp4(mp4))
check("Export MP4", res.get("ok") and os.path.isfile(mp4) and os.path.getsize(mp4) > 10000)

panel.refresh()                       # what opening the scene again does
panel.out_edit.setText(out)           # (refresh resets Output to the scene's default folder)
check("last render reloads", panel.load_last_render() == 4)

# Render settings: saved in the scene, shown on the button, sent to Blender
from toon_bridge import exporter, render_settings  # noqa: E402
rs = panel.render_settings
rs.size_combo.setCurrentIndex(rs.size_combo.findData([1280, 720]))
rs.pct_combo.setCurrentIndex(rs.pct_combo.findData(50))
rs.blur_chk.setChecked(True)
check("render settings are kept in the scene", exporter.render_options()["size"] == [1280, 720]
      and exporter.render_options()["percent"] == 50 and exporter.render_options()["motion_blur"])
check("output size follows them", exporter.output_size() == ((1280, 720), (640, 360)))
check("render button shows the size", panel.render_btn.text().endswith("640×360"))
check("folded header sums them up", "640×360" in rs.toggle_btn.text())
rs.size_combo.setCurrentIndex(rs.size_combo.findData("custom"))
check("custom size starts from the size shown", (rs.w_spin.value(), rs.h_spin.value()) == (1280, 720))
rs.swap_btn.click()
check("swap width and height", exporter.render_options()["size"] == [720, 1280])
rs.reset()
check("reset to defaults", exporter.render_options() == exporter.RENDER_DEFAULTS and not rs.custom_w.isVisibleTo(rs))
check("the check compares looks per material", any(r.title == "Same material, same look" for r in panel.results))
rs.format_combo.setCurrentIndex(rs.format_combo.findData("OPEN_EXR"))
check("EXR offers half and full float", [rs.depth_combo.itemData(i) for i in range(rs.depth_combo.count())] == ["16", "32"]
      and not rs.codec_combo.isHidden() and rs.quality_spin.isHidden())         # (the section is folded)
check("EXR frames are named .exr", exporter.frame_pattern() == "frames/toon.####.exr")
rs.format_combo.setCurrentIndex(rs.format_combo.findData("JPEG"))
check("JPEG shows quality, not compression", not rs.quality_spin.isHidden() and rs.codec_combo.isHidden())
rs.output_combo.setCurrentIndex(rs.output_combo.findData("project"))
check("save to the Maya project's images folder", panel.out_edit.text() == exporter.output_root()
      and os.path.join("images", "toon_bridge") in panel.out_edit.text())
rs._set_custom(out)
check("a chosen folder is kept in the scene", exporter.render_options()["output"] == os.path.normpath(out))
panel.refresh()
check("...and survives a refresh", os.path.normpath(panel.out_edit.text()) == os.path.normpath(out))
check("the Result card says where the frames are", panel.saved_lbl.text().endswith(".png"))
rs.reset()
panel.out_edit.setText(out)

if "--shot" in sys.argv:
    dst = os.path.join(REPO, sys.argv[sys.argv.index("--shot") + 1])
    panel.range_group.button(0).setChecked(True)
    cmds.currentTime(40)
    panel._update_range_label()
    panel.viewer.load_folder(os.path.join(out, "frames"))
    panel.viewer.show_frame(40)
    panel.run_check()
    # Never shown on screen, so the scroll area never sizes its content: grab the content
    # itself at the dock's width (460) and its natural height.
    content = panel.findChild(QtWidgets.QWidget, "tbContent")
    content.setFixedWidth(460)
    content.layout().activate()
    content.resize(460, content.layout().totalHeightForWidth(460) if content.layout().hasHeightForWidth()
                   else content.sizeHint().height())
    content.layout().activate()
    panel.viewer._show_index(panel.viewer.slider.value())
    content.grab().save(dst)
    print("PANEL", dst, flush=True)

cmds.unloadPlugin("toonBridge")
check("plug-in unloads", not cmds.pluginInfo("toonBridge", query=True, loaded=True))
print("UI SMOKE:", "PASS" if ok else "FAIL", flush=True)
from toon_bridge.standalone import quit_mayapy
quit_mayapy(0 if ok else 1)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
