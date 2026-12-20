"""Build the panel and the Look Editor in every language in headless Maya.

    mayapy tests/i18n_smoke.py [--shots docs/images]

Checks that text changes with the language, that a rebuilt panel keeps the
user's choices (what switching language does), and that the Look Editor keeps
unsaved edits across a rebuild. With --shots it saves panel_<lang>.png and
look_editor_<lang>.png. No Blender renders; the Look Editor works on a copy of
looks.json.
"""
import os
import shutil
import sys
import tempfile

from PySide6 import QtCore, QtWidgets
app = QtWidgets.QApplication(["i18n_smoke"])   # before Maya, or Maya makes a non-GUI Qt app
import maya.standalone  # noqa: E402
maya.standalone.initialize()
import maya.cmds as cmds  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [REPO, os.path.join(REPO, "demo")]
from toon_bridge import i18n, look_editor, ui  # noqa: E402

ok = True


def check(name, cond):
    global ok
    ok = ok and bool(cond)
    print("%-4s %s" % ("OK" if cond else "FAIL", name), flush=True)


def grab_panel(panel, path):
    content = panel.findChild(QtWidgets.QWidget, "tbContent")
    content.setFixedWidth(460)
    content.layout().activate()
    content.resize(460, content.sizeHint().height())
    content.layout().activate()
    content.grab().save(path)


shots = None
if "--shots" in sys.argv:
    shots = os.path.join(REPO, sys.argv[sys.argv.index("--shots") + 1])
    os.makedirs(shots, exist_ok=True)

import make_presentation_scene as ps  # noqa: E402
ps.build()
tmp = tempfile.mkdtemp()
lib = os.path.join(tmp, "looks.json")
shutil.copy(os.path.join(REPO, "blender", "looks.json"), lib)

expected = {"en": ("Render frame 40", "Choose a style", "Save looks"),
            "zh_CN": ("渲染第 40 帧", "选择风格", "保存外观"),
            "es": ("Renderizar fotograma 40", "Elige un estilo", "Guardar estilos")}
cmds.currentTime(40)
for code in i18n.CODES:
    i18n.set_language(code, save=False)
    panel = ui.ToonBridgePanel()
    panel.resize(480, 2000)
    panel._update_range_label()
    render_txt, style_title, save_txt = expected[code]
    check("%s: render button" % code, panel.render_btn.text().startswith(render_txt + "   ·   "))
    labels = [w.text() for w in panel.findChildren(QtWidgets.QLabel)]
    check("%s: step title" % code, style_title in labels)
    ticked = [a.data() for a in panel.lang_btn.menu().actions() if a.isChecked()]
    check("%s: language chip shows it" % code, panel.lang_btn.text() == "🌐 %s ▾" % ui.SHORT_NAMES[code]
          and ticked == [code])
    check("%s: language chip is small" % code, panel.lang_btn.isVisibleTo(panel)
          and panel.lang_btn.sizeHint().height() <= 30 and panel.lang_btn.sizeHint().width() <= 110)
    check("%s: style card name" % code, panel.style_buttons["pop"].text() == i18n.tr("Pop-Art Comic"))
    summaries = [i18n.tr("%d problem(s) to fix before rendering").split("%d")[-1], i18n.tr("Ready to render"),
                 i18n.tr("Ready — %d note(s)").split("%d")[-1]]
    check("%s: check summary translated" % code, any(s in panel.check_summary.text() for s in summaries))
    if code != "en":
        english = {"Render", "Fix all", "Check again", "Assign", "Camera", "Frames", "Quality"}
        texts = {b.text() for b in panel.findChildren(QtWidgets.QPushButton)} | set(labels)
        check("%s: no English button or label left" % code, not (english & texts))
    ed = look_editor.LookEditor(looks_path=lib)
    ed.resize(1260, 640)
    check("%s: Look Editor save button" % code, ed.save_btn.text() == save_txt)
    check("%s: node title" % code, ed.graph.items["halftone"].title == i18n.tr("Halftone Dots"))
    if shots:
        grab_panel(panel, os.path.join(shots, "panel_%s.png" % code))
        ed.select_node("halftone")
        ed.grab().save(os.path.join(shots, "look_editor_%s.png" % code))
    for j in (ed.sync_job, ed.preview_job):
        if j is not None and j.running():
            j.stop()
    ed.preview_timer.stop()
    ed.deleteLater()
    if code != "en":
        ui.kill_jobs(panel._jobs)
        panel.deleteLater()

# switching language rebuilds the panel: its own choices must carry over
i18n.set_language("en", save=False)
panel = ui.ToonBridgePanel()
panel.range_group.button(2).setChecked(True)
panel.start_spin.setValue(12)
panel.end_spin.setValue(30)
panel.quality_group.button(1).setChecked(True)
panel.misreg_spin.setValue(7)
panel.transp_chk.setChecked(True)
panel.adv_btn.setChecked(True)
panel.obj_filter.setText("bean")
state = panel.ui_state()
i18n.set_language("es", save=False)
new = ui.ToonBridgePanel()
new.restore_ui_state(state)
check("rebuild keeps the frame range", new.frame_range() == (12, 30))
check("rebuild keeps quick preview", new.quality_group.checkedId() == 1)
check("rebuild keeps advanced settings", new.misreg_spin.value() == 7 and new.transp_chk.isChecked()
      and new.adv.isVisibleTo(new))
check("rebuild keeps the object filter", new.obj_filter.text() == "bean")
check("rebuilt panel is in Spanish", new.render_btn.text().startswith("Renderizar fotogramas 12–30"))

# the Look Editor keeps unsaved edits across a rebuild
i18n.set_language("en", save=False)
ed = look_editor.LookEditor(looks_path=lib)
ed.select_look("pop_comic")
ed.look()["saturation"] = 2.2
ed.select_node("halftone")
st = ed.editor_state()
ed.preview_timer.stop()
i18n.set_language("zh_CN", save=False)
ed2 = look_editor.LookEditor(looks_path=lib).restore_editor_state(st)
ed2.preview_timer.stop()
check("Look Editor keeps the unsaved edit", ed2.looks["pop_comic"]["saturation"] == 2.2 and ed2.is_dirty())
check("Look Editor keeps the look and node", ed2.name == "pop_comic" and ed2.selected == "halftone")
check("Look Editor rebuilt in Chinese", ed2.dirty_lbl.text() == "● 有未保存的更改")

i18n.set_language("en", save=False)
print("I18N SMOKE:", "PASS" if ok else "FAIL", flush=True)
from toon_bridge.standalone import quit_mayapy
quit_mayapy(0 if ok else 1)  # shuts Maya down first: os._exit alone crashes it (standalone.py)
