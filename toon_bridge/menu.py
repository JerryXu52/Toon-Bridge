"""The 'Toon Bridge' menu in Maya's main menu bar, and the actions behind it."""
import os
import webbrowser

import maya.cmds as cmds
import maya.mel as mel

from . import i18n, styles
from .i18n import tr

MENU = "toonBridgeMenu"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMOS = [  # labels go through tr() when the menu is built
    ("Rooftop jump (presentation scene)", "presentation.ma"),
    ("Bean park (simple demo)", "toon_demo.ma"),
]
README = "https://github.com/JerryXu52/Toon-Bridge#readme"


def open_panel():
    from . import ui
    p = ui.panel()
    try:
        if p is not None and p.isVisible():
            return p
    except RuntimeError:
        pass
    return ui.show()


def open_look_editor(look=None):
    from . import look_editor
    open_panel()
    return look_editor.show(look)


def render(current_only):
    p = open_panel()
    return p.render(current_only=current_only)


def set_style(key):
    if key not in styles.STYLES:
        cmds.warning(tr("Toon Bridge: unknown style '%s' (use %s)") % (key, ", ".join(styles.ORDER)))
        return
    open_panel().choose_style(key)


def open_demo(filename):
    path = os.path.join(REPO, "demo", filename)
    if cmds.file(query=True, modified=True):
        go, cancel = tr("Open demo"), tr("Cancel")
        answer = cmds.confirmDialog(title="Toon Bridge", message=tr("Open the demo scene? Unsaved changes will be lost."),
                                    button=[go, cancel], defaultButton=cancel,
                                    cancelButton=cancel, dismissString=cancel)
        if answer != go:
            return
    cmds.file(path, open=True, force=True)
    find_demo_textures()
    open_panel()


def find_demo_textures():
    """The demo scene stores full paths from the computer it was made on: where a file is
    missing, use this copy's demo/textures, and empty image planes whose frame is gone."""
    changed = cmds.file(query=True, modified=True)
    for node in cmds.ls(type="file") or []:
        old = cmds.getAttr(node + ".fileTextureName") or ""
        new = os.path.join(REPO, "demo", "textures", os.path.basename(old.replace("\\", "/")))
        if old and not os.path.isfile(old) and os.path.isfile(new):
            cmds.setAttr(node + ".fileTextureName", new.replace("\\", "/"), type="string")
    for node in cmds.ls(type="imagePlane") or []:
        name = cmds.getAttr(node + ".imageName")
        if name and not os.path.isfile(name):
            cmds.setAttr(node + ".imageName", "", type="string")
    cmds.file(modified=changed)


def play_demo():
    """Build the presentation scene and click through the panel with captions (about 40 s)."""
    import importlib.util
    path = os.path.join(REPO, "demo", "autoplay_demo.py")
    spec = importlib.util.spec_from_file_location("toon_bridge_autoplay_demo", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    open_panel()
    return mod.run()


def set_language(code):
    """Switch the interface language: rebuild the menu, the panel and the Look Editor in it.

    Panel choices and unsaved Look Editor edits carry over. Refused while a render runs,
    because rebuilding the panel would stop the Blender job it owns.
    """
    from . import look_editor, ui
    p = ui.panel()
    try:
        busy = p is not None and p.job is not None and p.job.running()
    except RuntimeError:
        p, busy = None, False
    if busy:
        p.status(tr("Wait for the render to finish before changing the language."))
        ui.show_language(p.lang_btn)
        try:
            if look_editor.editor() is not None:
                ui.show_language(look_editor.editor().lang_btn)
        except RuntimeError:
            pass
        return False
    i18n.set_language(code)
    if cmds.menu(MENU, exists=True):
        build()
    try:
        visible = p is not None and p.isVisible()
    except RuntimeError:
        visible = False
    if visible:
        state = p.ui_state()
        p.live_chk.setChecked(False)
        ui.show().restore_ui_state(state)
    ed = look_editor.editor()
    try:
        ed_open = ed is not None and ed.isVisible()
    except RuntimeError:
        ed_open = False
    if ed_open:
        state = ed.editor_state()
        look_editor.show(state["name"]).restore_editor_state(state)
    i18n.say("[Toon Bridge] " + tr("Language: %s") % i18n.language_name(code))
    return True


def build():
    remove()
    main = mel.eval("$tmp = $gMainWindow")
    cmds.menu(MENU, label="Toon Bridge", parent=main, tearOff=True)
    cmds.menuItem(label=tr("Open Toon Bridge"), annotation=tr("The three-step panel: style, check, render"),
                  command=lambda *_: open_panel(), image="render.png")
    cmds.menuItem(label=tr("Look Editor…"), annotation=tr("Edit each look's EEVEE node graph with a live preview"),
                  command=lambda *_: open_look_editor())
    cmds.menuItem(divider=True)
    cmds.menuItem(label=tr("Render This Frame"), command=lambda *_: render(True))
    cmds.menuItem(label=tr("Render Shot"), command=lambda *_: render(False))
    cmds.menuItem(divider=True, dividerLabel=tr("Style"))
    for key in styles.ORDER:
        cmds.menuItem(label=tr(styles.STYLES[key]["label"]), annotation=tr(styles.STYLES[key]["blurb"]),
                      command=lambda *_a, k=key: set_style(k))
    cmds.menuItem(divider=True)
    cmds.menuItem(label=tr("Demo Scenes"), subMenu=True, tearOff=False)
    for label, fn in DEMOS:
        cmds.menuItem(label=tr(label), command=lambda *_a, f=fn: open_demo(f))
    cmds.setParent("..", menu=True)
    cmds.menuItem(label=tr("Play Demo (auto, with captions)"), command=lambda *_: play_demo())
    cmds.menuItem(divider=True)
    cmds.menuItem(label=tr("Language"), subMenu=True, tearOff=False)
    cmds.radioMenuItemCollection()
    for code, name in i18n.LANGUAGES:
        cmds.menuItem(label=name, radioButton=(code == i18n.language()),
                      command=lambda *_a, c=code: set_language(c))
    cmds.setParent("..", menu=True)
    cmds.menuItem(label=tr("Help (README)"), command=lambda *_: webbrowser.open(README))
    return MENU


def remove():
    if cmds.menu(MENU, exists=True):
        cmds.deleteUI(MENU)
