"""Toon Bridge panel: three steps, all inside Maya.

    cmds.toonBridge(open=True)          # once the plug-in is loaded
    import toon_bridge.ui; toon_bridge.ui.show()

  1 STYLE   pick a style card; one click gives every object a look (by name:
            head -> skin, eye -> eyes, ground -> ground). Change any row by hand.
  2 CHECK   pre-flight runs by itself; one "Fix all" button.
  3 RENDER  one button. Frames appear below as Blender finishes them; play
            them, scrub them with the Maya timeline, show them on the camera in
            the viewport, export an MP4, or open the scene in Blender.
"""
import json
import os
import subprocess
import sys
import time

import maya.cmds as cmds
import maya.mel as mel
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from . import exporter, i18n, launcher, looks as looks_mod, preflight, render_settings, scene_setup, styles
from .i18n import say, tr

WINDOW = "toonBridgePanel"
ACCENT = "#ff3d7f"
OK_C, WARN_C, ERR_C = "#3ecf8e", "#f5b83d", "#ff5a5f"
STYLE_ATTR = "defaultRenderGlobals.toonStyle"
IP_NAME = "toonBridgePreview"

QSS = """
QWidget#toonBridgePanel, QScrollArea, QWidget#tbContent { background: #262628; }
QLabel { color: #e8e6e3; }
QLabel[muted="true"] { color: #9a979f; }
QFrame#card { background: #2f2f33; border: 1px solid #3a3a40; border-radius: 10px; }
QLabel#stepNum { background: %(a)s; color: white; border-radius: 12px; font-weight: 700; }
QLabel#stepNum[done="true"] { background: #3ecf8e; }
QLabel#stepTitle { font-size: 14px; font-weight: 700; }
QToolButton#styleCard { background: #232326; border: 2px solid #3a3a40; border-radius: 10px;
    color: #e8e6e3; padding: 6px; font-weight: 600; }
QToolButton#styleCard:hover { border-color: #6a6a74; }
QToolButton#styleCard:checked { border-color: %(a)s; background: #35262d; }
QPushButton { background: #3a3a40; color: #e8e6e3; border: 1px solid #4a4a52; border-radius: 6px;
    padding: 5px 10px; }
QPushButton:hover { background: #45454d; }
QPushButton:disabled { color: #6f6d74; background: #303034; }
QPushButton:checked { background: #4a3540; border-color: %(a)s; }
QPushButton#primary { background: %(a)s; border: none; color: white; font-weight: 700; font-size: 14px;
    padding: 10px; border-radius: 8px; }
QPushButton#primary:hover { background: #ff5c94; }
QPushButton#primary:disabled { background: #5a3a46; color: #b9a6ad; }
QPushButton#seg { border-radius: 0; padding: 5px 12px; }
QPushButton#seg:checked { background: %(a)s; border-color: %(a)s; color: white; font-weight: 600; }
QPushButton#chip { border-radius: 11px; padding: 2px 10px; font-size: 11px; }
QTreeWidget { background: #232326; color: #e8e6e3; border: 1px solid #3a3a40; border-radius: 6px;
    alternate-background-color: #29292c; }
QHeaderView::section { background: #2f2f33; color: #9a979f; border: none; padding: 4px; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit { background: #232326; color: #e8e6e3;
    border: 1px solid #4a4a52; border-radius: 5px; padding: 3px 6px; }
QProgressBar { background: #232326; border: none; border-radius: 4px; max-height: 8px; color: transparent; }
QProgressBar::chunk { background: %(a)s; border-radius: 4px; }
QCheckBox { color: #e8e6e3; }
QPushButton#sectionToggle { color: #c9c6cc; background: #29292d; border: 1px solid #3a3a40; border-radius: 6px;
    padding: 7px 10px; text-align: left; font-weight: 600; }
QPushButton#sectionToggle:hover { background: #313136; }
QPushButton#sectionToggle:checked { background: #29292d; border-color: #4a4a52;
    border-bottom-left-radius: 0; border-bottom-right-radius: 0; }
QFrame#subPanel { background: #29292d; border: 1px solid #4a4a52; border-top: none;
    border-bottom-left-radius: 6px; border-bottom-right-radius: 6px; }
QLabel#groupTitle { color: %(a)s; font-size: 11px; font-weight: 700; padding-top: 4px; }
QPushButton#chip[on="true"] { background: #4a3540; border-color: %(a)s; color: white; }
""" % {"a": ACCENT}


class _NoWheelMixin(object):
    """Ignore the mouse wheel unless the field was clicked into.

    In a scrolling panel the wheel otherwise lands on whatever dropdown is under
    the pointer and silently changes it (found in live Maya: scrolling the panel
    re-assigned an object's look once per wheel step).
    """

    def _no_wheel_init(self):
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class Slider(_NoWheelMixin, QtWidgets.QSlider):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._no_wheel_init()


class Combo(_NoWheelMixin, QtWidgets.QComboBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._no_wheel_init()


LOOK_ROLE = QtCore.Qt.UserRole + 2      # a row's own look in the object list (None: none / the object's)


class LookDelegate(QtWidgets.QStyledItemDelegate):
    """Look column of the object list: text and a swatch on every row, a dropdown only while one is changed.

    One QComboBox per row (31 looks each) made the list take 7 s to rebuild in a 430-object scene,
    freezing Maya on every refresh. The dropdown now exists only for the row that was clicked.
    """

    def __init__(self, panel):
        super().__init__(panel.obj_table)
        self.panel = panel

    def createEditor(self, parent, option, index):
        combo = self.panel.row_editor(self.panel.obj_table.itemFromIndex(index))
        combo.setParent(parent)
        QtCore.QTimer.singleShot(0, combo.showPopup)          # one click opens the list
        return combo

    def setEditorData(self, editor, index):
        pass                                                   # row_editor already chose the current look

    def setModelData(self, editor, model, index):
        pass                                                   # the change is applied as it is picked

    def updateEditorGeometry(self, editor, option, index):
        editor.setGeometry(option.rect)


class SpinBox(_NoWheelMixin, QtWidgets.QSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._no_wheel_init()


class DoubleSpinBox(_NoWheelMixin, QtWidgets.QDoubleSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._no_wheel_init()


def _style_icon(key, w=176, h=100):
    p = styles.icon_path(key)
    if os.path.isfile(p):
        pm = QtGui.QPixmap(p)
    else:
        pm = QtGui.QPixmap(w, h)
        pm.fill(QtGui.QColor("#444"))
    return QtGui.QIcon(pm.scaled(w, h, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation))


_swatches = {}


def _swatch(look):
    """Icon of a look's colours. Kept, because every row of the object list shows every look."""
    key = repr((look.get("base_color"), look.get("bands")))
    if key not in _swatches:
        _swatches[key] = _draw_swatch(look)
    return _swatches[key]


def _draw_swatch(look, size=14):
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    base = look.get("base_color", "maya")
    base = [0.85, 0.55, 0.45] if base == "maya" else base
    p.setBrush(QtGui.QColor.fromRgbF(*[min(1.0, b) for b in base]))
    p.setPen(QtGui.QPen(QtGui.QColor("#111"), 1))
    p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QtGui.QIcon(pm)


class Card(QtWidgets.QFrame):
    """A numbered step: badge, title, one-line hint, then its content."""

    def __init__(self, number, title, hint, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.number = str(number)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 14)
        lay.setSpacing(10)
        head = QtWidgets.QHBoxLayout()
        self.badge = QtWidgets.QLabel(self.number)
        self.badge.setObjectName("stepNum")
        self.badge.setFixedSize(24, 24)
        self.badge.setAlignment(QtCore.Qt.AlignCenter)
        t = QtWidgets.QLabel(title)
        t.setObjectName("stepTitle")
        self.hint = QtWidgets.QLabel(hint)
        self.hint.setProperty("muted", True)
        self.hint.setWordWrap(True)
        head.addWidget(self.badge)
        head.addSpacing(6)
        head.addWidget(t)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addWidget(self.hint)
        self.body = QtWidgets.QVBoxLayout()
        self.body.setSpacing(8)
        lay.addLayout(self.body)

    def set_done(self, done):
        self.badge.setText("✓" if done else self.number)
        self.badge.setProperty("done", bool(done))
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)


LANGUAGE_TIP = "Language · 语言 · Idioma"      # in every language, so it can always be found
SHORT_NAMES = {"en": "EN", "zh_CN": "中文", "es": "ES"}


def language_button(on_pick, parent=None):
    """A small chip, e.g. '🌐 中文 ▾', that opens a menu of the languages.

    on_pick(code) runs on the next event-loop turn: switching rebuilds the window the chip
    sits in, which must not happen inside the chip's own menu signal.
    """
    btn = QtWidgets.QToolButton(parent)
    btn.setObjectName("langChip")
    btn.setPopupMode(QtWidgets.QToolButton.InstantPopup)
    btn.setCursor(QtCore.Qt.PointingHandCursor)
    btn.setToolTip(LANGUAGE_TIP)
    btn.setStyleSheet("QToolButton#langChip{background:#3a3a40;color:#e8e6e3;border:1px solid #4a4a52;"
                      "border-radius:11px;padding:2px 8px;font-size:11px;}"
                      "QToolButton#langChip:hover{background:#45454d;}"
                      "QToolButton#langChip::menu-indicator{image:none;width:0;}")
    menu = QtWidgets.QMenu(btn)
    group = QtGui.QActionGroup(btn)
    for code, name in i18n.LANGUAGES:
        act = menu.addAction(name)
        act.setCheckable(True)
        act.setData(code)
        group.addAction(act)
        act.triggered.connect(lambda _c=False, c=code: c != i18n.language() and QtCore.QTimer.singleShot(
            0, lambda: on_pick(c)))
    btn.setMenu(menu)
    show_language(btn)
    return btn


def show_language(btn):
    """Show the current language on the chip and tick it in its menu (e.g. after a refused switch)."""
    code = i18n.language()
    btn.setText("🌐 %s ▾" % SHORT_NAMES.get(code, code))
    for act in btn.menu().actions():
        act.setChecked(act.data() == code)


def segmented(labels, parent=None):
    """A row of checkable buttons where exactly one is on. Returns (widget, QButtonGroup)."""
    w = QtWidgets.QWidget(parent)
    lay = QtWidgets.QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    group = QtWidgets.QButtonGroup(w)
    for i, text in enumerate(labels):
        b = QtWidgets.QPushButton(text)
        b.setObjectName("seg")
        b.setCheckable(True)
        group.addButton(b, i)
        lay.addWidget(b)
    group.button(0).setChecked(True)
    return w, group


class FrameViewer(QtWidgets.QWidget):
    """Rendered frames with play / scrub. Can follow the Maya timeline."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.frames = {}
        self.fps = 24
        self._cache = {}
        self.label = QtWidgets.QLabel(tr("Your render appears here"))
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setMinimumHeight(220)
        self.label.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.label.setStyleSheet("background:#1b1b1d; color:#6f6d74; border-radius:8px;")
        self.play_btn = QtWidgets.QPushButton("▶")
        self.play_btn.setFixedWidth(40)
        self.play_btn.setCheckable(True)
        self.play_btn.toggled.connect(self._toggle)
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.valueChanged.connect(self._show_index)
        self.frame_lbl = QtWidgets.QLabel("")
        self.frame_lbl.setProperty("muted", True)
        self.frame_lbl.setMinimumWidth(70)
        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self._tick)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self.play_btn)
        row.addWidget(self.slider, 1)
        row.addWidget(self.frame_lbl)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.label, 1)
        lay.addLayout(row)

    def clear(self, text=None):
        text = text or tr("Rendering…")
        self.frames, self._cache = {}, {}
        self.slider.setRange(0, 0)
        self.label.setPixmap(QtGui.QPixmap())
        self.label.setText(text)
        self.frame_lbl.setText("")

    def add(self, frame, path):
        self.frames[frame] = launcher.display_path(path)
        self._cache.pop(frame, None)
        keys = sorted(self.frames)
        self.slider.setRange(0, len(keys) - 1)
        self.slider.setValue(keys.index(frame))
        self._show_index(keys.index(frame))

    def load_folder(self, folder):
        self.clear(tr("Your render appears here"))
        if not os.path.isdir(folder):
            return 0
        for n, path in launcher.frame_files(folder).items():
            self.frames[n] = launcher.display_path(path)
        if self.frames:
            self.slider.setRange(0, len(self.frames) - 1)
            self._show_index(0)
        return len(self.frames)

    def current_path(self):
        keys = sorted(self.frames)
        return self.frames[keys[self.slider.value()]] if keys else None

    def show_frame(self, frame):
        keys = sorted(self.frames)
        if keys:
            nearest = min(keys, key=lambda k: abs(k - frame))
            self.slider.setValue(keys.index(nearest))

    def _show_index(self, i):
        keys = sorted(self.frames)
        if not keys:
            return
        f = keys[max(0, min(i, len(keys) - 1))]
        if f not in self._cache:
            self._cache[f] = QtGui.QPixmap(self.frames[f])
        self.label.setPixmap(self._cache[f].scaled(self.label.size(), QtCore.Qt.KeepAspectRatio,
                                                   QtCore.Qt.SmoothTransformation))
        self.frame_lbl.setText(tr("frame %d") % f)

    def _tick(self):
        if self.frames:
            self.slider.setValue((self.slider.value() + 1) % len(self.frames))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._show_index(self.slider.value())

    def _toggle(self, on):
        self.play_btn.setText("❚❚" if on else "▶")
        if on and len(self.frames) > 1:
            self.timer.start(int(1000 / max(1, self.fps)))
        else:
            self.timer.stop()


class ToonBridgePanel(MayaQWidgetDockableMixin, QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName(WINDOW)
        self.setWindowTitle("Toon Bridge")
        self.setStyleSheet(QSS)
        self.job = None
        self.video_job = None
        self.looks = looks_mod.load_looks()
        self.results = []
        self.style_key = "pop"
        self._jobs = []
        self._log_lines = []
        self._building_table = False
        self._loading = False                 # True while the panel fills its widgets from the scene

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        content = QtWidgets.QWidget()
        content.setObjectName("tbContent")
        lay = QtWidgets.QVBoxLayout(content)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(12)
        lay.addLayout(self._build_header())
        self.render_card = self._build_render()      # built first: other steps read its settings
        self.style_card = self._build_style()
        self.check_card = self._build_check()
        self.result_card = self._build_result()
        for c in (self.style_card, self.check_card, self.render_card, self.result_card):
            lay.addWidget(c)
        lay.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        self.refresh()
        self._install_script_jobs()

    # ------------------------------------------------------------------ header
    def _build_header(self):
        row = QtWidgets.QHBoxLayout()
        col = QtWidgets.QVBoxLayout()
        title = QtWidgets.QLabel("Toon Bridge")
        title.setStyleSheet("font-size:20px; font-weight:800;")
        sub = QtWidgets.QLabel(tr("Render your Maya shot in a comic style with Blender EEVEE"))
        sub.setProperty("muted", True)
        sub.setWordWrap(True)
        col.addWidget(title)
        col.addWidget(sub)
        row.addLayout(col, 1)
        self.blender_chip = QtWidgets.QPushButton()
        self.blender_chip.setObjectName("chip")
        self.blender_chip.clicked.connect(self.browse_blender)
        chips = QtWidgets.QHBoxLayout()
        chips.setSpacing(6)
        self.lang_btn = language_button(self.switch_language)
        chips.addWidget(self.lang_btn)
        chips.addWidget(self.blender_chip)
        row.addLayout(chips)
        row.setAlignment(chips, QtCore.Qt.AlignTop)
        return row

    def switch_language(self, code):
        from . import menu
        return menu.set_language(code)

    def ui_state(self):
        """Choices that live only in the panel (not the scene), to survive a rebuild."""
        return {"range": self.range_group.checkedId(), "start": self.start_spin.value(),
                "end": self.end_spin.value(), "quality": self.quality_group.checkedId(),
                "line": self.line_combo.currentData(), "outline": self.outline_spin.value(),
                "misreg": self.misreg_spin.value(), "twos": self.twos_chk.isChecked(),
                "print": {k: self.settings()[k] for k in ("offset_by_depth", "dots_on", "paper", "layers")},
                "transparent": self.transp_chk.isChecked(), "sel_only": self.sel_only_chk.isChecked(),
                "out": self.out_edit.text(), "advanced": self.adv_btn.isChecked(),
                "preview": self.preview_chk.isChecked(), "follow": self.follow_chk.isChecked(),
                "filter": self.obj_filter.text(), "log": list(self._log_lines),
                "last_shot_dir": getattr(self, "last_shot_dir", None)}

    def _fill_ui_state(self, st):
        self.range_group.button(st["range"]).setChecked(True)
        self.start_spin.setValue(st["start"])
        self.end_spin.setValue(st["end"])
        self.quality_group.button(st["quality"]).setChecked(True)
        self.line_combo.setCurrentIndex(max(0, self.line_combo.findData(st["line"])))
        self.outline_spin.setValue(st["outline"])
        self.misreg_spin.setValue(st["misreg"])
        self.twos_chk.setChecked(st["twos"])
        self._fill_print(st["print"])
        self.transp_chk.setChecked(st["transparent"])
        self.sel_only_chk.setChecked(st["sel_only"])
        self.adv_btn.setChecked(st["advanced"])
        self.preview_chk.blockSignals(True)          # the viewport preview is already on or off
        self.preview_chk.setChecked(st["preview"])
        self.preview_chk.blockSignals(False)
        self.follow_chk.setChecked(st["follow"])
        self.obj_filter.setText(st["filter"])
        self._log_lines = st["log"]
        if st["out"] != self.out_edit.text():
            self.out_edit.setText(st["out"])
            self.load_last_render()
        if st["last_shot_dir"] and os.path.isdir(os.path.join(st["last_shot_dir"], "frames")):
            self.last_shot_dir = st["last_shot_dir"]
            self.viewer.load_folder(self._frames_dir())
            self._update_result_buttons()

    def _update_blender_chip(self):
        path = launcher.find_blender()
        if path:
            v = launcher.blender_version(path) or ""
            self.blender_chip.setText("●  Blender %s" % v)
            self.blender_chip.setStyleSheet("color:%s;" % OK_C)
            self.blender_chip.setToolTip(path + "\n" + tr("Click to choose a different Blender."))
        else:
            self.blender_chip.setText("●  " + tr("Blender not found — set it"))
            self.blender_chip.setStyleSheet("color:%s;" % ERR_C)
            self.blender_chip.setToolTip(tr("Click to choose Blender.app / blender.exe"))

    # ------------------------------------------------------------------ 1 style
    def _build_style(self):
        card = Card(1, tr("Choose a style"), tr("Pick a look for the whole shot. Change any object in the list."))
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self.style_group = QtWidgets.QButtonGroup(self)
        self.style_buttons = {}
        for i, key in enumerate(styles.ORDER):
            st = styles.STYLES[key]
            b = QtWidgets.QToolButton()
            b.setObjectName("styleCard")
            b.setCheckable(True)
            b.setIcon(_style_icon(key))
            b.setIconSize(QtCore.QSize(176, 100))
            b.setMinimumWidth(120)
            b.setText(tr(st["label"]))
            b.setToolTip(tr(st["blurb"]))
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, k=key: self.choose_style(k))
            self.style_group.addButton(b)
            self.style_buttons[key] = b
            grid.addWidget(b, i // 2, i % 2)
        card.body.addLayout(grid)
        srow = QtWidgets.QHBoxLayout()
        self.match_btn = QtWidgets.QPushButton(tr("Match an earlier render…"))
        self.match_btn.setToolTip(tr("Copy the lights, background, image size and line settings of any earlier render"))
        self.match_btn.clicked.connect(lambda: self.match_render())
        self.combine_btn = QtWidgets.QPushButton(tr("Character + vehicle…"))
        self.combine_btn.setToolTip(tr("New scene with both assets at the same scale, under one light setup"))
        self.combine_btn.clicked.connect(lambda: CombineDialog(self).exec())
        srow.addWidget(self.match_btn)
        srow.addWidget(self.combine_btn)
        card.body.addLayout(srow)
        self.style_blurb = QtWidgets.QLabel("")
        self.style_blurb.setProperty("muted", True)
        card.body.addWidget(self.style_blurb)
        strow = QtWidgets.QHBoxLayout()
        strow.addWidget(QtWidgets.QLabel(tr("Style strength")))
        self.strength = Slider(QtCore.Qt.Horizontal)
        self.strength.setRange(0, 100)
        self.strength.setPageStep(10)
        self.strength.setValue(100)
        self.strength.setToolTip(tr("100% is the full style. Lower fades the dots, hatching, rim light, colour offset\n"
                                    "and shadow tint together, and thins the lines. 0% is plain two-tone cel."))
        self.strength_lbl = QtWidgets.QLabel("100%")
        self.strength_lbl.setMinimumWidth(38)
        self.strength.valueChanged.connect(self._strength_changed)
        strow.addWidget(self.strength, 1)
        strow.addWidget(self.strength_lbl)
        card.body.addLayout(strow)

        row = QtWidgets.QHBoxLayout()
        self.apply_btn = QtWidgets.QPushButton(tr("Apply style to all objects"))
        self.apply_btn.clicked.connect(lambda: self.apply_style(overwrite=self.overwrite_chk.isChecked()))
        self.overwrite_chk = QtWidgets.QCheckBox(tr("Also replace looks picked by hand"))
        row.addWidget(self.apply_btn)
        row.addStretch(1)
        self.edit_looks_btn = QtWidgets.QPushButton(tr("Edit looks…"))
        self.edit_looks_btn.setToolTip(tr("Open the Look Editor: the EEVEE node graph of each look, with a live preview"))
        self.edit_looks_btn.clicked.connect(lambda: self.open_look_editor())
        row.addWidget(self.edit_looks_btn)
        card.body.addLayout(row)
        card.body.addWidget(self.overwrite_chk)

        self.obj_filter = QtWidgets.QLineEdit()
        self.obj_filter.setPlaceholderText(tr("Filter objects…"))
        self.obj_filter.textChanged.connect(self._filter_table)
        card.body.addWidget(self.obj_filter)
        self.obj_table = QtWidgets.QTreeWidget()
        self.obj_table.setHeaderLabels([tr("Object"), tr("Look"), tr("Strength")])
        self.obj_table.setRootIsDecorated(True)          # meshes with several materials open up
        self.obj_table.setIndentation(14)
        self.obj_table.setAlternatingRowColors(True)
        self.obj_table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.obj_table.setColumnWidth(0, 150)
        self.obj_table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        head = self.obj_table.header()
        head.setStretchLastSection(False)
        head.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        head.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.obj_table.setMinimumHeight(180)
        self.obj_table.itemSelectionChanged.connect(self._table_to_maya_selection)
        self.obj_table.itemDoubleClicked.connect(
            lambda it, _c: self.open_look_editor(self._row_look(it)))
        # The Look column is text; a dropdown appears only on the row being changed (see LookDelegate)
        self.obj_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.obj_table.setItemDelegateForColumn(1, LookDelegate(self))
        self.obj_table.itemClicked.connect(lambda it, col: col == 1 and self.obj_table.editItem(it, 1))
        self.obj_table.setToolTip(tr("Double-click an object to edit its look"))
        card.body.addWidget(self.obj_table)

        row2 = QtWidgets.QHBoxLayout()
        row2.addWidget(QtWidgets.QLabel(tr("Maya selection →")))
        self.sel_look_combo = self._look_combo()
        row2.addWidget(self.sel_look_combo, 1)
        b = QtWidgets.QPushButton(tr("Assign"))
        b.clicked.connect(self.assign_to_selection)
        row2.addWidget(b)
        card.body.addLayout(row2)
        row3 = QtWidgets.QHBoxLayout()
        lbl = QtWidgets.QLabel(tr("Its style strength"))
        self.sel_strength = SpinBox()
        self.sel_strength.setRange(0, 100)
        self.sel_strength.setSingleStep(10)
        self.sel_strength.setValue(100)
        self.sel_strength.setSuffix(" %")
        tip = tr("Only for the selected objects, multiplied by the scene's style strength above.\n"
                 "Select a group to set a whole character or vehicle at once.")
        lbl.setToolTip(tip)
        self.sel_strength.setToolTip(tip)
        sb = QtWidgets.QPushButton(tr("Set"))
        sb.clicked.connect(lambda: self.strength_to_selection(self.sel_strength.value() / 100.0))
        cb = QtWidgets.QPushButton(tr("Clear"))
        cb.setToolTip(tr("Follow the group above, or the scene"))
        cb.clicked.connect(lambda: self.strength_to_selection(None))
        row3.addWidget(lbl)
        row3.addWidget(self.sel_strength, 1)
        row3.addWidget(sb)
        row3.addWidget(cb)
        card.body.addLayout(row3)
        self.preview_chk = QtWidgets.QCheckBox(tr("Preview looks in the viewport (rough)"))
        self.preview_chk.toggled.connect(self.toggle_preview)
        card.body.addWidget(self.preview_chk)
        return card

    def _look_combo(self, current=None):
        c = Combo()
        # long look names must not make the panel wider than its dock
        c.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.setMinimumContentsLength(10)
        for name, look in self.looks.items():
            c.addItem(_swatch(look), tr(look.get("label", name)), name)
        if current:
            i = c.findData(current)
            if i >= 0:
                c.setCurrentIndex(i)
        return c

    def _scene_style(self):
        if cmds.objExists(STYLE_ATTR):
            k = cmds.getAttr(STYLE_ATTR)
            if k in styles.STYLES:
                return k
        return "pop"

    def _save_scene_style(self, key):
        if not cmds.objExists(STYLE_ATTR):
            cmds.addAttr("defaultRenderGlobals", longName="toonStyle", dataType="string")
        cmds.setAttr(STYLE_ATTR, key, type="string")

    def _save_lines(self, *_args):
        """Line and print choices made in the panel are kept in the scene."""
        if self._loading:
            return
        kept = scene_setup.scene_settings()
        kept.update({k: v for k, v in self.settings().items() if k != "style_strength"})
        scene_setup.save_settings(kept)

    def _quietly(self, fill, *args):
        """Run a method that fills widgets, without taking that for a choice by the user."""
        was, self._loading = self._loading, True
        try:
            fill(*args)
        finally:
            self._loading = was

    def _show_style(self, key):
        self._quietly(self._fill_style, key)

    def _show_recipe(self):
        self._quietly(self._fill_recipe)

    def restore_ui_state(self, st):
        self._quietly(self._fill_ui_state, st)

    def _fill_style(self, key):
        st = styles.STYLES[key]
        self.style_buttons[key].setChecked(True)
        self.style_blurb.setText(tr(st["blurb"]))
        s = st["settings"]
        self.line_combo.setCurrentIndex(max(0, self.line_combo.findData(s.get("line_mode", "ink"))))
        self.misreg_spin.setValue(s.get("misregister_px", 0))
        self.twos_chk.setChecked(s.get("on_twos", False))

    def _strength_changed(self, value):
        self.strength_lbl.setText("%d%%" % value)
        exporter.set_scene_strength(value / 100.0)

    def _show_strength(self):
        value = int(round(exporter.scene_strength() * 100))
        self.strength.blockSignals(True)                 # reading the scene must not mark it changed
        self.strength.setValue(value)
        self.strength.blockSignals(False)
        self.strength_lbl.setText("%d%%" % value)

    def _fill_recipe(self):
        """Line and print settings copied from an earlier render win over the style's own."""
        s = scene_setup.scene_settings()
        if not s:
            return
        self.line_combo.setCurrentIndex(max(0, self.line_combo.findData(s.get("line_mode", "ink"))))
        self.outline_spin.setValue(s.get("outline_scale", 1.0) if s.get("outlines", True) else 0.0)
        self.misreg_spin.setValue(s.get("misregister_px", 0))
        self.twos_chk.setChecked(s.get("on_twos", False))
        self.transp_chk.setChecked(s.get("transparent", False))
        self._fill_print(s)

    def _fill_print(self, s):
        self.depth_chk.setChecked(bool(s.get("offset_by_depth")))
        self.dots_combo.setCurrentIndex(max(0, self.dots_combo.findData(s.get("dots_on", "screen"))))
        self.paper_spin.setValue(int(round(100 * s.get("paper", 0))))
        self.layers_chk.setChecked(bool(s.get("layers")))

    def match_render(self, shot_json=None):
        """Make this scene render like an earlier one. Looks on objects are not changed."""
        if shot_json is None:
            shot_json, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, tr("Choose the shot.json of an earlier render"), self.out_edit.text(), "shot.json (*.json)")
            if not shot_json:
                return False
        try:
            recipe = scene_setup.read_recipe(shot_json)
            cmds.undoInfo(openChunk=True, chunkName="toonMatchRender")
            try:
                hidden, stuck = scene_setup.apply_recipe(recipe)
            finally:
                cmds.undoInfo(closeChunk=True)
        except (OSError, ValueError, KeyError, RuntimeError) as exc:
            self.status(tr("Could not read that render: %s") % exc)
            return False
        self._recipe_applied(scene_setup.style_of(recipe))
        self.status(tr("Matched %s. %d of this scene's lights are hidden.") % (
            os.path.basename(os.path.dirname(os.path.dirname(shot_json))), len(hidden)))
        if stuck:
            cmds.warning(tr("These lights are locked and still on: %s") % ", ".join(stuck))
        return True

    def _recipe_applied(self, style):
        if style:
            self.style_key = style
            self._save_scene_style(style)
        self.refresh()

    def choose_style(self, key, apply=True):
        """Select a style: its render settings, its background, and looks for objects without one."""
        self.style_key = key
        self._show_style(key)
        scene_setup.save_settings(None)
        exporter.set_scene_background(styles.STYLES[key]["background"])
        self._save_scene_style(key)
        self._show_background()
        if apply:
            self.apply_style(overwrite=False)

    def apply_style(self, overwrite=False):
        n = styles.apply(self.style_key, self._meshes(), overwrite=overwrite)
        kept = len([t for t in self._meshes() if looks_mod.get_source(t) == "hand"]) if not overwrite else 0
        self.status(tr("%s: restyled %d object(s)%s.") % (tr(styles.STYLES[self.style_key]["label"]), n,
                    tr(", kept %d you picked by hand") % kept if kept else ""))
        if self.preview_chk.isChecked():
            looks_mod.preview_on()
        self.refresh_table()
        self.run_check()
        return n

    def _selected_objects(self):
        if self.sel_only_chk.isChecked():
            return cmds.ls(selection=True, long=True) or None
        return None

    def _meshes(self):
        return looks_mod.mesh_transforms(self._selected_objects())

    def refresh_table(self):
        """Rebuild the object list. Rows are plain items: in a 430-object car scene, a real dropdown on
        every row took 7 s to build and froze Maya each time the list was refreshed."""
        self._building_table = True
        self.obj_table.setUpdatesEnabled(False)
        self.obj_table.clear()
        meshes = looks_mod.mesh_transforms()
        strengths = looks_mod.strengths(meshes)
        items = []
        for t in meshes:
            it = QtWidgets.QTreeWidgetItem([exporter.short_name(t), "", "%d%%" % round(strengths[t] * 100)])
            it.setData(0, QtCore.Qt.UserRole, t)
            it.setToolTip(0, t)
            it.setFlags(it.flags() | QtCore.Qt.ItemIsEditable)
            self._show_row_look(it, looks_mod.get_look(t))
            items.append(it)
        self.obj_table.addTopLevelItems(items)
        for it, t in zip(items, meshes):
            self._material_rows(it, t)
        self.obj_table.setUpdatesEnabled(True)
        self._building_table = False
        self._filter_table(self.obj_filter.text())

    def _show_row_look(self, item, look):
        """Show a row's own look (None: no look, or for a material row, the object's) as text and a swatch."""
        item.setData(1, LOOK_ROLE, look)
        if look and look in self.looks:
            item.setText(1, tr(self.looks[look].get("label", look)))
            item.setIcon(1, _swatch(self.looks[look]))
        else:
            item.setText(1, (tr("— the object's look —") if item.data(0, QtCore.Qt.UserRole + 1) else
                             tr("— none —")) if not look else look)
            item.setIcon(1, QtGui.QIcon())

    def _material_rows(self, item, transform):
        """One row per material under a mesh that mixes materials, each with its own look."""
        parts = looks_mod.material_parts(transform)
        for part in parts:
            sg = part["material"]
            shaders = cmds.listConnections(sg + ".surfaceShader") or [sg]
            row = QtWidgets.QTreeWidgetItem([shaders[0], "", ""])
            row.setData(0, QtCore.Qt.UserRole, transform)
            row.setData(0, QtCore.Qt.UserRole + 1, sg)
            row.setToolTip(0, tr("The faces with this material. Its look applies on every mesh that mixes materials."))
            row.setFlags(row.flags() | QtCore.Qt.ItemIsEditable)
            item.addChild(row)
            self._show_row_look(row, looks_mod.get_look(sg))
        item.setExpanded(bool(parts))

    def row_editor(self, item):
        """The dropdown for one row of the object list (opens it if needed). Used by LookDelegate."""
        combo = self._look_combo(item.data(1, LOOK_ROLE))
        sg = item.data(0, QtCore.Qt.UserRole + 1)
        if sg or not item.data(1, LOOK_ROLE):
            combo.insertItem(0, tr("— the object's look —") if sg else tr("— none —"), None)
            if not item.data(1, LOOK_ROLE):
                combo.setCurrentIndex(0)

        def changed(_i):
            look = combo.currentData()
            if sg:
                self._material_look_changed(sg, combo)
            else:
                self._row_look_changed(item.data(0, QtCore.Qt.UserRole), combo)
            if look or sg:
                self._show_row_look(item, look)
        combo.currentIndexChanged.connect(changed)
        return combo

    def _material_look_changed(self, sg, combo):
        if self._building_table:
            return
        look = combo.currentData()
        looks_mod.assign_to_material(look, sg)
        self.status("%s → %s" % (sg, look or tr("— the object's look —")))
        QtCore.QTimer.singleShot(0, self.refresh_table)       # other meshes may share the material

    @staticmethod
    def _row_look(item):
        sg = item.data(0, QtCore.Qt.UserRole + 1)
        return (looks_mod.get_look(sg) if sg else None) or looks_mod.get_look(item.data(0, QtCore.Qt.UserRole))

    def _row_look_changed(self, transform, combo):
        if self._building_table:
            return
        look = combo.currentData()
        if look:
            looks_mod.assign(look, [transform])
            if self.preview_chk.isChecked():
                looks_mod.preview_on([transform])
            self.status("%s → %s" % (exporter.short_name(transform), look))
            self.run_check()

    def _filter_table(self, text):
        text = (text or "").lower()
        for i in range(self.obj_table.topLevelItemCount()):
            it = self.obj_table.topLevelItem(i)
            it.setHidden(bool(text) and text not in it.text(0).lower())

    def _table_to_maya_selection(self):
        if self._building_table:
            return
        nodes = [it.data(0, QtCore.Qt.UserRole) for it in self.obj_table.selectedItems()]
        nodes = [n for n in nodes if cmds.objExists(n)]
        if nodes:
            cmds.select(nodes, replace=True)

    def assign_to_selection(self):
        look = self.sel_look_combo.currentData()
        done = looks_mod.assign(look)
        if not done:
            self.status(tr("Select some meshes in Maya first."))
            return []
        if self.preview_chk.isChecked():
            looks_mod.preview_on(done)
        self.status(tr("Gave %d selected object(s) the look %s.") % (len(done), look))
        self.refresh_table()
        self.run_check()
        return done

    def strength_to_selection(self, value):
        """Style strength of the Maya selection (objects or groups); None clears it."""
        done = looks_mod.set_strength(value)
        if not done:
            self.status(tr("Select some objects or a group in Maya first."))
            return []
        self.status(tr("Cleared the strength of %d object(s) or group(s).") % len(done) if value is None else
                    tr("Style strength %d%% on %d object(s) or group(s).") % (round(value * 100), len(done)))
        self.refresh_table()
        return done

    def open_look_editor(self, look=None):
        from . import look_editor
        return look_editor.show(look or self.sel_look_combo.currentData())

    def reload_looks(self):
        """After the Look Editor saves: new or renamed looks appear in every dropdown."""
        self.looks = looks_mod.load_looks()
        cur = self.sel_look_combo.currentData()
        self.sel_look_combo.clear()
        for name, look in self.looks.items():
            self.sel_look_combo.addItem(_swatch(look), tr(look.get("label", name)), name)
        if self.sel_look_combo.findData(cur) >= 0:
            self.sel_look_combo.setCurrentIndex(self.sel_look_combo.findData(cur))
        self.refresh_table()
        self.run_check()

    def toggle_preview(self, on):
        n = looks_mod.preview_on() if on else looks_mod.preview_off()
        self.status((tr("Viewport preview on (%d objects).") if on else tr("Viewport preview off (%d objects).")) % len(n))

    # ------------------------------------------------------------------ 2 check
    def _build_check(self):
        card = Card(2, tr("Check the scene"), tr("Runs by itself. A fix only touches what the check found."))
        row = QtWidgets.QHBoxLayout()
        self.check_summary = QtWidgets.QLabel("")
        self.check_summary.setWordWrap(True)
        self.fix_all_btn = QtWidgets.QPushButton(tr("Fix all"))
        self.fix_all_btn.clicked.connect(self.fix_all)
        recheck = QtWidgets.QPushButton(tr("Check again"))
        recheck.clicked.connect(self.run_check)
        card.body.addWidget(self.check_summary)
        row.addStretch(1)
        row.addWidget(self.fix_all_btn)
        row.addWidget(recheck)
        card.body.addLayout(row)
        self.issue_box = QtWidgets.QVBoxLayout()
        self.issue_box.setSpacing(6)
        card.body.addLayout(self.issue_box)
        return card

    def run_check(self):
        self.results = preflight.run_all(camera=self.cam_combo.currentData(), objects=self._selected_objects())
        for r in self.results:
            # objects without a look get the current style's looks, not a generic default
            if r.title == "Looks assigned" and r.status == preflight.WARN and r.nodes:
                r.fix = lambda nodes=list(r.nodes): styles.apply(self.style_key, nodes)
                r.fix_label = tr("Use %s looks") % tr(styles.STYLES[self.style_key]["label"])
        while self.issue_box.count():
            w = self.issue_box.takeAt(0).widget()
            if w:
                w.hide()                 # gone now: deleteLater waits for the event loop, and until then
                w.setParent(None)        # the old row stays painted over the card
                w.deleteLater()
        issues = [r for r in self.results if r.status != preflight.OK]
        errors = preflight.blocking(self.results)
        for r in issues:
            self.issue_box.addWidget(self._issue_row(r))
        if errors:
            text, color = "✖  " + tr("%d problem(s) to fix before rendering") % len(errors), ERR_C
        elif issues:
            text, color = "✔  " + tr("Ready — %d note(s)") % len(issues), WARN_C
        else:
            text, color = "✔  " + tr("Ready to render"), OK_C
        self.check_summary.setText(text)
        self.check_summary.setStyleSheet("font-weight:600; color:%s;" % color)
        self.fix_all_btn.setVisible(any(r.fix for r in issues))
        self.check_card.set_done(not errors)
        return not errors

    def _issue_row(self, r):
        w = QtWidgets.QFrame()
        w.setStyleSheet("QFrame{background:#262628;border-radius:6px;}")
        outer = QtWidgets.QVBoxLayout(w)
        outer.setContentsMargins(8, 6, 8, 6)
        lay = QtWidgets.QHBoxLayout()
        outer.addLayout(lay)
        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch(1)
        dot = QtWidgets.QLabel("●")
        dot.setStyleSheet("color:%s;" % (ERR_C if r.status == preflight.ERROR else WARN_C))
        text = QtWidgets.QLabel("<b>%s</b><br><span style='color:#9a979f'>%s</span>" % (tr(r.title), r.summary))
        text.setWordWrap(True)
        lay.addWidget(dot, 0, QtCore.Qt.AlignTop)
        lay.addWidget(text, 1)
        if r.nodes:
            s = QtWidgets.QPushButton(tr("Select"))
            s.clicked.connect(lambda _=False, n=r.nodes: cmds.select([x for x in n if cmds.objExists(x)], replace=True))
            buttons.addWidget(s)
        if r.fix:
            f = QtWidgets.QPushButton(r.fix_label or tr("Fix"))
            f.clicked.connect(lambda _=False, rr=r: self._apply_fixes([rr]))
            buttons.addWidget(f)
        if r.nodes or r.fix:
            outer.addLayout(buttons)
        return w

    def _apply_fixes(self, results):
        cmds.undoInfo(openChunk=True, chunkName="toonBridgeFix")
        try:
            for r in results:
                if r.fix:
                    r.fix()
        finally:
            cmds.undoInfo(closeChunk=True)
        self.refresh_table()
        return self.run_check()

    def fix_all(self):
        """Apply every available fix; a fix can uncover the next issue, so loop a few times."""
        for _ in range(3):
            todo = [r for r in self.results if r.fix and r.status != preflight.OK]
            if not todo:
                break
            self._apply_fixes(todo)
        self.status(tr("Fixed what could be fixed automatically (Ctrl+Z undoes a fix)."))
        return not preflight.blocking(self.results)

    # ------------------------------------------------------------------ 3 render
    def _build_render(self):
        card = Card(3, tr("Render"), tr("Blender works in the background; Maya stays usable."))
        form = QtWidgets.QFormLayout()
        form.setLabelAlignment(QtCore.Qt.AlignRight)
        form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        self.cam_combo = Combo()
        self.cam_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cam_combo.setMinimumContentsLength(12)
        form.addRow(tr("Camera"), self.cam_combo)
        range_w, self.range_group = segmented([tr("This frame"), tr("Playback"), tr("Custom")])
        self.range_group.idToggled.connect(lambda _i, _on: self._update_range_label())
        form.addRow(tr("Frames"), range_w)
        crow = QtWidgets.QHBoxLayout()
        crow.setContentsMargins(0, 0, 0, 0)
        self.start_spin = SpinBox()
        self.end_spin = SpinBox()
        for s in (self.start_spin, self.end_spin):
            s.setRange(-100000, 100000)
            s.valueChanged.connect(lambda _v: self._update_range_label())
        crow.addWidget(self.start_spin)
        crow.addWidget(QtWidgets.QLabel(tr("to")))
        crow.addWidget(self.end_spin)
        crow.addStretch(1)
        self.custom_row = QtWidgets.QWidget()
        self.custom_row.setLayout(crow)
        form.addRow("", self.custom_row)
        q_w, self.quality_group = segmented([tr("Final"), tr("Quick preview")])
        for g in (self.range_group, self.quality_group):
            for b in g.buttons():
                b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        form.addRow(tr("Quality"), q_w)
        self.quality_group.idToggled.connect(lambda _i, on: on and self._update_range_label())
        self.live_chk = QtWidgets.QCheckBox(tr("Live light sync"))
        self.live_chk.setToolTip(tr("Watch the Maya lights. When you change one (colour, intensity, shadows, angle,\n"
                                    "cone, visibility, position...), the current frame re-renders in Blender with\n"
                                    "the new light. Only the light data is re-exported, so it is quick."))
        self.live_chk.toggled.connect(self._live_toggled)
        lrow = QtWidgets.QHBoxLayout()
        lrow.setContentsMargins(0, 0, 0, 0)
        lrow.addWidget(self.live_chk)
        lrow.addStretch(1)
        self.light_ref_btn = QtWidgets.QPushButton(tr("Set as normal light"))
        self.light_ref_btn.setToolTip(tr("Looks print their own colours at the light intensity you have now.\n"
                                         "From here, stronger lights brighten the render and weaker ones darken it."))
        self.light_ref_btn.clicked.connect(self.set_normal_light)
        lrow.addWidget(self.light_ref_btn)
        lw = QtWidgets.QWidget()
        lw.setLayout(lrow)
        form.addRow("", lw)
        card.body.addLayout(form)
        self._live_timer = QtCore.QTimer(self)
        self._live_timer.setInterval(400)
        self._live_timer.timeout.connect(self._live_poll)
        self._live_sig = None
        self._live_dirty = 0.0

        self.render_btn = QtWidgets.QPushButton(tr("Render"))
        self.render_btn.setObjectName("primary")
        self.render_btn.clicked.connect(self.render_clicked)
        card.body.addWidget(self.render_btn)
        self.resume_btn = QtWidgets.QPushButton("")
        self.resume_btn.setToolTip(tr("Render the frames that are missing, from the scene as it was when the render started.\n"
                                      "To include later changes, render again."))
        self.resume_btn.setVisible(False)
        self.resume_btn.clicked.connect(self.resume)
        card.body.addWidget(self.resume_btn)
        prow = QtWidgets.QHBoxLayout()
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.stop_btn = QtWidgets.QPushButton(tr("Cancel"))
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self.stop)
        prow.addWidget(self.progress, 1)
        prow.addWidget(self.stop_btn)
        card.body.addLayout(prow)
        self.status_lbl = QtWidgets.QLabel("")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setProperty("muted", True)
        card.body.addWidget(self.status_lbl)

        self.render_settings = render_settings.RenderSettings()
        self.render_settings.changed.connect(self._update_range_label)
        card.body.addSpacing(4)
        card.body.addWidget(self.render_settings)

        self.adv_btn = render_settings.section_toggle("  " + tr("Lines, print and output"))
        self.adv_btn.toggled.connect(self._toggle_advanced)
        card.body.addWidget(self.adv_btn)
        self.adv = QtWidgets.QFrame()
        self.adv.setObjectName("subPanel")
        af = QtWidgets.QFormLayout(self.adv)
        af.setContentsMargins(12, 10, 12, 12)
        af.setLabelAlignment(QtCore.Qt.AlignRight)
        af.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        self.line_combo = Combo()
        for label, mode in [(tr("2D ink lines"), "ink"), (tr("3D outlines (hull)"), "hull"), (tr("Both"), "both")]:
            self.line_combo.addItem(label, mode)
        af.addRow(tr("Lines"), self.line_combo)
        self.outline_spin = DoubleSpinBox()
        self.outline_spin.setRange(0.0, 10.0)
        self.outline_spin.setSingleStep(0.25)
        self.outline_spin.setValue(1.0)
        self.outline_spin.setSuffix(" ×")
        self.outline_spin.setToolTip(tr("0 turns lines off"))
        af.addRow(tr("Line width"), self.outline_spin)
        self.misreg_spin = SpinBox()
        self.misreg_spin.setRange(0, 12)
        self.misreg_spin.setSuffix(" px")
        af.addRow(tr("Colour offset"), self.misreg_spin)
        self.depth_chk = QtWidgets.QCheckBox(tr("Offset grows with depth"))
        self.depth_chk.setToolTip(tr("No offset at the subject, more in front of it and behind it, like a lens going out of focus.\n"
                                     "With Depth of Field on, the camera's Focus Distance sets where it is sharp."))
        af.addRow("", self.depth_chk)
        self.dots_combo = Combo()
        self.dots_combo.addItem(tr("On the picture (print)"), "screen")
        self.dots_combo.addItem(tr("On the surfaces"), "surface")
        self.dots_combo.setToolTip(tr("On the surfaces: dots and hatching move and turn with the objects"))
        af.addRow(tr("Dots"), self.dots_combo)
        self.paper_spin = SpinBox()
        self.paper_spin.setRange(0, 100)
        self.paper_spin.setSingleStep(10)
        self.paper_spin.setSuffix(" %")
        self.paper_spin.setToolTip(tr("Paper fibres, and small flecks where dark ink missed the paper"))
        af.addRow(tr("Paper"), self.paper_spin)
        self.twos_chk = QtWidgets.QCheckBox(tr("Animate on twos"))
        self.twos_chk.setToolTip(tr("Hold each rendered drawing for two frames, like hand-drawn animation"))
        af.addRow("", self.twos_chk)
        self.bg_btn = QtWidgets.QPushButton()
        self.bg_btn.setFixedWidth(70)
        self.bg_btn.clicked.connect(self.pick_background)
        af.addRow(tr("Background"), self.bg_btn)
        self.transp_chk = QtWidgets.QCheckBox(tr("Transparent background"))
        af.addRow("", self.transp_chk)
        self.layers_chk = QtWidgets.QCheckBox(tr("Save layers for compositing"))
        self.layers_chk.setToolTip(tr("In a layers folder next to the frames: colour without ink, the ink lines, distance (EXR),\n"
                                      "and a flat colour for every object to select it by."))
        af.addRow("", self.layers_chk)
        self.line_combo.currentIndexChanged.connect(self._save_lines)
        self.outline_spin.valueChanged.connect(self._save_lines)
        self.misreg_spin.valueChanged.connect(self._save_lines)
        self.depth_chk.toggled.connect(self._save_lines)
        self.dots_combo.currentIndexChanged.connect(self._save_lines)
        self.paper_spin.valueChanged.connect(self._save_lines)
        self.twos_chk.toggled.connect(self._save_lines)
        self.transp_chk.toggled.connect(self._save_lines)
        self.layers_chk.toggled.connect(self._save_lines)
        self.sel_only_chk = QtWidgets.QCheckBox(tr("Only selected objects"))
        self.sel_only_chk.setToolTip(tr("Send just the Maya selection, e.g. to leave out rig control shapes"))
        af.addRow("", self.sel_only_chk)
        self.out_edit = self.render_settings.out_edit     # the folder is chosen in Render settings > File
        self.adv.setVisible(False)
        card.body.addWidget(self.adv)
        return card

    def _toggle_advanced(self, on):
        self.adv.setVisible(on)

    def _update_range_label(self):
        rid = self.range_group.checkedId()
        self.custom_row.setVisible(rid == 2)
        a, b = self.frame_range()
        text = tr("Render frame %d") % a if a == b else tr("Render frames %d–%d") % (a, b)
        _base, (w, h) = exporter.output_size()
        if self.quality_group.checkedId() == 1:
            w, h = w // 2, h // 2                    # a quick preview renders at half size
        self.render_btn.setText("%s   ·   %d×%d" % (text, w, h))

    def frame_range(self):
        rid = self.range_group.checkedId()
        if rid == 0:
            f = int(cmds.currentTime(query=True))
            return f, f
        if rid == 1:
            return (int(cmds.playbackOptions(query=True, minTime=True)),
                    int(cmds.playbackOptions(query=True, maxTime=True)))
        return self.start_spin.value(), self.end_spin.value()

    def settings(self):
        recipe = scene_setup.scene_settings()
        kept = {k: recipe[k] for k in ("line_px", "line_color", "reference_height") if k in recipe}
        return {
            **kept,
            "style_strength": self.strength.value() / 100.0,
            "outlines": self.outline_spin.value() > 0,
            "outline_scale": max(self.outline_spin.value(), 0.01),
            "line_mode": self.line_combo.currentData(),
            "misregister_px": self.misreg_spin.value(),
            "offset_by_depth": self.depth_chk.isChecked(),
            "dots_on": self.dots_combo.currentData(),
            "paper": self.paper_spin.value() / 100.0,
            "on_twos": self.twos_chk.isChecked(),
            "transparent": self.transp_chk.isChecked(),
            "layers": self.layers_chk.isChecked(),
        }

    def _show_background(self):
        rgb = exporter.scene_background() or exporter.DEFAULT_SETTINGS["background"]
        self.bg_btn.setStyleSheet("background:%s; border:1px solid #555; border-radius:5px;"
                                  % QtGui.QColor.fromRgbF(*rgb).name())

    def pick_background(self):
        rgb = exporter.scene_background() or exporter.DEFAULT_SETTINGS["background"]
        c = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(*rgb), self, tr("Background colour"))
        if c.isValid():
            exporter.set_scene_background([c.redF(), c.greenF(), c.blueF()])
            self._show_background()

    def browse_out(self):
        if self.render_settings.browse():
            self.load_last_render()

    def browse_blender(self):
        start = "/Applications" if sys.platform == "darwin" else ""
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Choose Blender"), start)
        if p:
            if p.endswith(".app"):
                p = os.path.join(p, "Contents", "MacOS", "Blender")
            launcher.save_path(p)
            self._update_blender_chip()
            self.run_check()

    def render_clicked(self):
        self.render(ask=True)

    def render(self, current_only=None, ask=True):
        """Check (and fix, if the user agrees), export, start Blender. True if a job started."""
        if self.job and self.job.running():
            return False
        if current_only is not None:
            self.range_group.button(0 if current_only else 1).setChecked(True)
        matched = styles.follow_materials(self._meshes())
        if matched:
            self.refresh_table()
            self._matched_note = tr("%d part(s) now use the look of the other parts with their material: %s.") % (
                len(matched), ", ".join(exporter.short_name(t) for t in matched[:4]) + ("…" if len(matched) > 4 else ""))
        else:
            self._matched_note = ""
        if not self.run_check():
            if not all(r.fix for r in preflight.blocking(self.results)):
                self.status(tr("Fix the red items in step 2 first."))
                return False
            if ask:
                box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Question, "Toon Bridge",
                                            tr("The check found problems it can fix for you."), parent=self)
                go = box.addButton(tr("Fix and render"), QtWidgets.QMessageBox.AcceptRole)
                box.addButton(QtWidgets.QMessageBox.Cancel)
                box.exec()
                if box.clickedButton() is not go:
                    return False
            if not self.fix_all():
                self.status(tr("Some problems need a manual fix (step 2)."))
                return False
        start, end = self.frame_range()
        single = start == end
        root = self.out_edit.text() or exporter.default_shot_dir()
        shot_dir = os.path.join(root, "current_frame") if single else root
        drive = missing_drive(shot_dir)
        if drive:
            self.status(tr("The drive %s is not connected, so the shot can't be written there. "
                           "Plug it back in (or pick another output folder), then render again.") % drive)
            return False
        self.status(tr("Exporting frame %d…") % start if single else tr("Exporting frames %d–%d…") % (start, end))
        # No processEvents() here: pumping Qt events mid-command crashed Maya (see tests/ui_smoke.py).
        try:
            shot = exporter.export_shot(self.cam_combo.currentData(), start, end, shot_dir,
                                        self.settings(), objects=self._selected_objects())
        except Exception as exc:
            self.status(tr("Export failed: %s") % exc)
            return False
        self.last_shot_dir = shot_dir
        return self._start_job(shot)

    def _show_resume(self):
        root = self.out_edit.text()
        left = launcher.unfinished(root) if root else None
        self.resume_btn.setVisible(bool(left))
        if left:
            self.resume_btn.setText(tr("Continue the last render (%d of %d frames done)") % left)

    def resume(self):
        if self.job and self.job.running():
            return False
        self.last_shot_dir = self.out_edit.text()
        return self._start_job(os.path.join(self.last_shot_dir, "shot.json"), resume=True)

    def _start_job(self, shot, status=None, resume=False):
        preview = self.quality_group.checkedId() == 1
        self.job = launcher.BlenderJob(launcher.build_command(shot, preview=preview, resume=resume), self)
        self.job.message.connect(self._log)
        self.job.progress.connect(self._progress)
        self.job.frame_done.connect(self.viewer.add)
        self.job.finished.connect(self._finished)
        self.viewer.clear()
        self.viewer.fps = int(round(exporter._fps()))
        self.progress.setRange(0, 0)
        self._busy(True)
        self.status(status or tr("Blender is rendering…"))
        self.job.start()
        return True

    # ------------------------------------------------------------------ live light sync
    def set_normal_light(self):
        exporter.set_light_ref()
        self.status(tr("The lights as they are now print colours unchanged."))

    def _live_toggled(self, on):
        if on:
            exporter.light_ref()                         # so the first change already has a level to compare with
            self._live_sig = exporter.light_signature()
            self._live_dirty = 0.0
            self._live_timer.start()
            self.status(tr("Live light sync is on: change a light in Maya and this frame re-renders."))
        else:
            self._live_timer.stop()
            self.status(tr("Live light sync is off."))

    def _live_poll(self):
        """Poll the lights; once a change has settled (no edits for ~0.4 s), re-render."""
        try:
            sig = exporter.light_signature()
        except Exception:
            return
        if sig != self._live_sig:
            self._live_sig = sig
            self._live_dirty = time.time()
            return
        if self._live_dirty and time.time() - self._live_dirty > 0.35 and not (self.job and self.job.running()):
            self._live_dirty = 0.0
            self.live_render()

    def live_render(self):
        """Re-render the current frame with the current Maya lights. Reuses the last export of this
        frame and camera (only the lights are rewritten); otherwise does a normal export first."""
        frame = int(round(cmds.currentTime(q=True)))
        root = self.out_edit.text() or exporter.default_shot_dir()
        shot_dir = os.path.join(root, "current_frame")
        shot_json = os.path.join(shot_dir, "shot.json")
        drive = missing_drive(shot_dir)
        if drive:
            self.status(tr("Live light sync: the drive %s is not connected.") % drive)
            return False
        cam = (self.cam_combo.currentData() or "").split("|")[-1]
        reuse = False
        if os.path.isfile(shot_json) and os.path.isfile(os.path.join(shot_dir, "scene.abc")):
            try:
                with open(shot_json) as fh:
                    old = json.load(fh)
                reuse = (int(old["frame_start"]) == frame == int(old["frame_end"]) and
                         old.get("camera", {}).get("name", "").split("|")[-1] == cam)
            except (OSError, ValueError, KeyError):
                reuse = False
        if not reuse:
            return self.render(current_only=True, ask=False)
        try:
            exporter.update_shot_lights(shot_json)
        except Exception as exc:
            self.status(tr("Live light sync failed: %s") % exc)
            return False
        self.last_shot_dir = shot_dir
        return self._start_job(shot_json, status=tr("Lights changed: re-rendering frame %d…") % frame)

    def stop(self):
        if self.job:
            self.job.stop()

    def _progress(self, done, total):
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        if total and done:
            self.status(tr("Blender is rendering: frame %d of %d") % (done, total))

    def _finished(self, ok, summary):
        self._busy(False)
        self.progress.setRange(0, 1)
        self.progress.setValue(1 if ok else 0)
        note = getattr(self, "_matched_note", "")
        if ok and self.job and self.job.frames:
            where = os.path.normpath(self.job.frames[-1])
            self.status("✔ %s  %s%s" % (summary, tr("Saved to %s") % where, ("  " + note) if note else ""))
        else:
            self.status(("✔ " + summary) if ok else summary)
        self._show_saved_to()
        self._show_resume()
        self._write_log()
        self.render_card.set_done(ok)
        self._update_result_buttons()
        if ok and self.ip_btn.isChecked():
            self.show_in_viewport(True)

    def _write_log(self):
        try:
            with open(os.path.join(self._shot_dir(), "render.log"), "w", encoding="utf-8") as f:
                f.write("\n".join(self._log_lines))
        except OSError:
            pass                         # the log is also in the panel

    def _busy(self, on):
        self.render_btn.setEnabled(not on)
        self.resume_btn.setEnabled(not on)
        self.stop_btn.setVisible(on)

    def _log(self, line):
        self._log_lines.append(line)
        del self._log_lines[:-400]

    # ------------------------------------------------------------------ result
    def _build_result(self):
        card = Card(4, tr("Result"), tr("Play it here, or scrub it on the camera in the viewport."))
        card.badge.setText("▶")
        card.number = "▶"
        self.viewer = FrameViewer()
        card.body.addWidget(self.viewer)
        self.follow_chk = QtWidgets.QCheckBox(tr("Follow the Maya timeline"))
        self.follow_chk.setChecked(True)
        card.body.addWidget(self.follow_chk)
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(6)
        self.ip_btn = QtWidgets.QPushButton(tr("Show in viewport"))
        self.ip_btn.setCheckable(True)
        self.ip_btn.setToolTip(tr("Puts the rendered frames on the camera as an image plane:\n"
                                  "look through the camera and scrub the timeline."))
        self.ip_btn.toggled.connect(self.show_in_viewport)
        self.rv_btn = QtWidgets.QPushButton(tr("Render View"))
        self.rv_btn.clicked.connect(self.to_render_view)
        self.mp4_btn = QtWidgets.QPushButton(tr("Export MP4…"))
        self.mp4_btn.clicked.connect(lambda: self.export_mp4())
        self.blend_btn = QtWidgets.QPushButton(tr("Open in Blender"))
        self.blend_btn.clicked.connect(self.open_blend)
        self.folder_btn = QtWidgets.QPushButton(tr("Show files"))
        self.folder_btn.clicked.connect(self.open_folder)
        self.log_btn = QtWidgets.QPushButton(tr("Log"))
        self.log_btn.clicked.connect(self.show_log)
        for i, b in enumerate([self.ip_btn, self.rv_btn, self.mp4_btn, self.blend_btn, self.folder_btn, self.log_btn]):
            grid.addWidget(b, i // 3, i % 3)
        card.body.addLayout(grid)
        srow = QtWidgets.QHBoxLayout()
        srow.setContentsMargins(0, 0, 0, 0)
        self.saved_lbl = QtWidgets.QLabel("")
        self.saved_lbl.setWordWrap(True)
        self.saved_lbl.setProperty("muted", True)
        self.saved_lbl.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.copy_path_btn = QtWidgets.QPushButton(tr("Copy path"))
        self.copy_path_btn.setObjectName("chip")
        self.copy_path_btn.clicked.connect(self.copy_saved_path)
        srow.addWidget(self.saved_lbl, 1)
        srow.addWidget(self.copy_path_btn, 0, QtCore.Qt.AlignTop)
        card.body.addLayout(srow)
        self._show_saved_to()
        return card

    def saved_path(self):
        """The newest rendered frame file of the render shown, or None."""
        frames = launcher.frame_files(self._frames_dir()) if getattr(self, "last_shot_dir", None) else {}
        return max(frames.values(), key=os.path.getmtime) if frames else None

    def _show_saved_to(self):
        if not hasattr(self, "saved_lbl"):
            return
        p = self.saved_path()
        self.saved_lbl.setText(tr("Saved to: %s") % os.path.normpath(p) if p else "")
        self.copy_path_btn.setVisible(bool(p))

    def copy_saved_path(self):
        p = self.saved_path()
        if p:
            QtWidgets.QApplication.clipboard().setText(os.path.normpath(p))
            self.status(tr("Copied %s") % os.path.normpath(p))

    def _shot_dir(self):
        return getattr(self, "last_shot_dir", None) or self.out_edit.text()

    def _frames_dir(self):
        return os.path.join(self._shot_dir(), "frames")

    def _update_result_buttons(self):
        has = bool(self.viewer.frames)
        for b in (self.ip_btn, self.rv_btn, self.mp4_btn, self.folder_btn):
            b.setEnabled(has)
        self.blend_btn.setEnabled(os.path.isfile(os.path.join(self._shot_dir(), "toon_shot.blend")))

    def load_last_render(self):
        """Show frames already on disk for this scene (e.g. rendered last session): the newest of the
        range (frames) and the single frame (current_frame/frames)."""
        shot_dir, _frames = launcher.newest_render(self.out_edit.text())
        n = self.viewer.load_folder(os.path.join(shot_dir, "frames")) if shot_dir else 0
        self.last_shot_dir = shot_dir if n else None
        if n:
            self.status(tr("Showing your last render (%d frames).") % n)
        self._show_saved_to()
        self._show_resume()
        self._update_result_buttons()
        return n

    def show_in_viewport(self, on):
        """An image plane on the render camera with the toon frames, following the timeline."""
        for ip in cmds.ls(IP_NAME + "*", type="imagePlane") or []:
            parent = cmds.listRelatives(ip, parent=True)
            cmds.delete(parent or ip)
        if not on:
            self.status(tr("Removed the toon frames from the camera."))
            return None
        first = self.viewer.frames.get(min(self.viewer.frames)) if self.viewer.frames else None
        cam = self.cam_combo.currentData()
        if not first or not cam:
            self.ip_btn.blockSignals(True)
            self.ip_btn.setChecked(False)
            self.ip_btn.blockSignals(False)
            return None
        shape = cmds.listRelatives(cam, shapes=True, type="camera", fullPath=True)[0]
        _t, s = cmds.imagePlane(camera=shape, fileName=first, name=IP_NAME)
        if len(self.viewer.frames) > 1:
            cmds.setAttr(s + ".useFrameExtension", 1)
        cmds.setAttr(s + ".fit", 1)                       # best fit to the resolution gate
        # The frames are finished display colours. Maya's colour management would run
        # them through its film view transform again and wash them out (seen live).
        cm = s + ".colorManagementEnabled"
        if cmds.objExists(cm):
            for src in cmds.listConnections(cm, source=True, destination=False, plugs=True) or []:
                cmds.disconnectAttr(src, cm)      # it follows the global switch; only this plane opts out
            cmds.setAttr(cm, 0)
        near = cmds.getAttr(shape + ".nearClipPlane")
        cmds.setAttr(s + ".depth", max(near * 2.0, 0.2))  # in front of every object
        self.status(tr("Look through %s and scrub the timeline to see the toon frames.") % exporter.short_name(cam))
        return s

    def to_render_view(self):
        path = self.viewer.current_path()
        if path and not cmds.about(batch=True):
            if not cmds.window("renderViewWindow", exists=True):
                cmds.RenderViewWindow()
            # The frame is finished sRGB. With colour management on, Render View takes it for raw
            # scene-linear data and applies the film view transform again: brighter and washed out.
            cmds.renderWindowEditor("renderView", edit=True, cmEnabled=False, exposure=0.0, gamma=1.0)
            cmds.renderWindowEditor("renderView", edit=True, loadImage=path)
            self._watch_render_view()

    def _watch_render_view(self):
        """Colour management comes back on in Render View when it closes, for Maya's own renders."""
        cmds.scriptJob(uiDeleted=["renderViewWindow", restore_render_view], runOnce=True)

    def export_mp4(self, out_path=None):
        if not out_path:
            default = os.path.join(self._shot_dir(), "toon_shot.mp4")
            out_path, _ = QtWidgets.QFileDialog.getSaveFileName(self, tr("Export MP4"), default, tr("MP4 video (*.mp4)"))
            if not out_path:
                return None
        frames = launcher.frame_files(self._frames_dir())
        exr = frames and all(p.lower().endswith(".exr") for p in frames.values())
        cmd = launcher.video_command(os.path.join(self._frames_dir(), "preview") if exr else self._frames_dir(),
                                     out_path, exporter._fps())
        self.video_job = launcher.BlenderJob(cmd, self)
        self.video_job.finished.connect(lambda ok, s, p=out_path: self.status(
            ("✔ " + tr("Saved %s") % p) if ok and os.path.isfile(p) else tr("MP4 export failed: %s") % s))
        self.status(tr("Writing MP4…"))
        self.video_job.start()
        return self.video_job

    def open_folder(self):
        """Show the frames in Explorer / Finder, with the newest one selected on Windows."""
        p = self.saved_path()
        if p and sys.platform.startswith("win"):
            subprocess.Popen('explorer /select,"%s"' % os.path.normpath(p))
            return
        d = self._frames_dir()
        render_settings.open_in_explorer(d if os.path.isdir(d) else self._shot_dir())

    def open_blend(self):
        blend = os.path.join(self._shot_dir(), "toon_shot.blend")
        blender = launcher.find_blender()
        if os.path.isfile(blend) and blender:
            subprocess.Popen([blender, blend], env=launcher._clean_env())

    def show_log(self):
        box = QtWidgets.QDialog(self)
        box.setWindowTitle(tr("Toon Bridge log"))
        box.resize(640, 420)
        lay = QtWidgets.QVBoxLayout(box)
        t = QtWidgets.QPlainTextEdit("\n".join(self._log_lines) or tr("(nothing yet)"))
        t.setReadOnly(True)
        lay.addWidget(t)
        b = QtWidgets.QPushButton(tr("Save a problem report…"))
        b.setToolTip(tr("A zip with versions, the scene check, settings, this log and shot.json.\n"
                        "It holds object and texture names, but no geometry or pictures."))
        b.clicked.connect(lambda: self.save_report())
        lay.addWidget(b)
        box.show()

    def save_report(self, path=None):
        from . import report
        if not path:
            path = QtWidgets.QFileDialog.getSaveFileName(
                self, tr("Save a problem report…"), os.path.join(os.path.expanduser("~"), "toon_bridge_report.zip"),
                "ZIP (*.zip)")[0]
        if not path:
            return None
        try:
            report.save(path, "\n".join(self._log_lines), self.results or [], self.settings(),
                        os.path.join(self._shot_dir(), "shot.json"), cmds.about(installedVersion=True))
        except OSError as exc:
            self.status(tr("The report could not be saved: %s") % exc)
            return None
        self.status(tr("Report saved: %s") % path)
        return path

    # ------------------------------------------------------------------ plumbing
    def status(self, text):
        self.status_lbl.setText(text)
        say("[Toon Bridge] " + text)

    def refresh(self, *_args):
        """Re-read the scene: cameras, style, objects, background, check, last render."""
        self._update_blender_chip()
        cur = self.cam_combo.currentData()
        self.cam_combo.clear()
        for c in exporter.render_cameras():
            self.cam_combo.addItem(exporter.short_name(c), c)
        if cur and self.cam_combo.findData(cur) >= 0:
            self.cam_combo.setCurrentIndex(self.cam_combo.findData(cur))
        self.start_spin.setValue(int(cmds.playbackOptions(query=True, minTime=True)))
        self.end_spin.setValue(int(cmds.playbackOptions(query=True, maxTime=True)))
        self.out_edit.setText(exporter.output_root())
        self.style_key = self._scene_style()
        self._show_style(self.style_key)
        self._show_recipe()
        self._show_strength()
        self._show_background()
        self.render_settings.load()
        self.refresh_table()
        self._update_range_label()
        self.run_check()
        self.load_last_render()

    def _install_script_jobs(self):
        if cmds.about(batch=True):
            return
        self._jobs.append(cmds.scriptJob(event=["timeChanged", self._time_changed], protected=False))
        self._jobs.append(cmds.scriptJob(event=["SceneOpened", self._scene_changed], protected=False))
        self._jobs.append(cmds.scriptJob(event=["NewSceneOpened", self._scene_changed], protected=False))
        jobs = list(self._jobs)
        self.destroyed.connect(lambda *_a: kill_jobs(jobs))

    def _scene_changed(self):
        try:
            self.refresh()
        except RuntimeError:
            pass

    def _time_changed(self):
        try:
            if self.follow_chk.isChecked() and self.viewer.frames:
                self.viewer.show_frame(int(cmds.currentTime(query=True)))
            if self.range_group.checkedId() == 0:
                self._update_range_label()
        except RuntimeError:       # panel already deleted
            pass

    def dockCloseEventTriggered(self):
        kill_jobs(self._jobs)
        self._jobs = []


def restore_render_view():
    if cmds.renderWindowEditor("renderView", exists=True):
        cmds.renderWindowEditor("renderView", edit=True, cmEnabled=True)


class CombineDialog(QtWidgets.QDialog):
    """Pick a character file and a vehicle file; get one scene at one scale with one light rig."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("Character + vehicle scene"))
        self.setMinimumWidth(560)
        form = QtWidgets.QFormLayout(self)
        self.character, self.vehicle, self.recipe = (QtWidgets.QLineEdit() for _ in range(3))
        self.character_m, self.vehicle_m = DoubleSpinBox(), DoubleSpinBox()
        for spin, value in ((self.character_m, 1.8), (self.vehicle_m, 4.46)):
            spin.setRange(0.1, 100.0)
            spin.setSuffix(" m")
            spin.setValue(value)
        maya_files = "Maya (*.ma *.mb)"
        form.addRow(tr("Character file"), self._pick_row(self.character, maya_files))
        form.addRow(tr("Character height"), self.character_m)
        form.addRow(tr("Vehicle file"), self._pick_row(self.vehicle, maya_files))
        form.addRow(tr("Vehicle length"), self.vehicle_m)
        form.addRow(tr("Render to match"), self._pick_row(self.recipe, "shot.json (*.json)"))
        self.character.textChanged.connect(self._suggest_recipe)
        note = QtWidgets.QLabel(tr("Both files are referenced, so later edits to them show up here. "
                                   "Save them first: only what is on disk is used."))
        note.setWordWrap(True)
        note.setProperty("muted", True)
        form.addRow(note)
        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        cancel = QtWidgets.QPushButton(tr("Cancel"))
        cancel.clicked.connect(self.reject)
        self.go = QtWidgets.QPushButton(tr("Build scene"))
        self.go.setObjectName("primary")
        self.go.clicked.connect(self.build)
        row.addWidget(cancel)
        row.addWidget(self.go)
        form.addRow(row)

    def _pick_row(self, edit, pattern):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        b = QtWidgets.QPushButton("…")
        b.setFixedWidth(30)

        def pick():
            p, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Choose a file"), edit.text(), pattern)
            if p:
                edit.setText(p)
        b.clicked.connect(pick)
        lay.addWidget(edit, 1)
        lay.addWidget(b)
        return w

    def _suggest_recipe(self, path):
        """The character's own last render is the one the scene should look like."""
        self.recipe.setText(scene_setup.last_render_of(path) or "")

    def build(self, *_args, ask=True):
        panel = self.parent()
        files = [self.character.text(), self.vehicle.text()] + ([self.recipe.text()] if self.recipe.text() else [])
        missing = [f for f in files if not os.path.isfile(f)]
        if missing:
            panel.status(tr("File not found: %s") % (missing[0] or "?"))
            QtWidgets.QMessageBox.warning(self, "Toon Bridge", tr("File not found: %s") % (missing[0] or "?")) if ask else None
            return False
        if ask and not mel.eval('saveChanges("file -f -new")'):
            return False                                   # the user cancelled Maya's save prompt
        cmds.file(new=True, force=True)
        recipe = scene_setup.read_recipe(self.recipe.text()) if self.recipe.text() else None
        try:
            info = scene_setup.combine(self.character.text(), self.vehicle.text(), self.character_m.value(),
                                       self.vehicle_m.value(), recipe)
        except RuntimeError as exc:
            panel.status(tr("Could not build the scene: %s") % exc)
            return False
        panel._recipe_applied(scene_setup.style_of(recipe) if recipe else None)
        panel.status(tr("Scene built: vehicle scaled %.3f to match the character. Save it, pick a camera, render.")
                     % info["scale"])
        self.accept()
        return True


def kill_jobs(jobs):
    for j in jobs:
        try:
            if cmds.scriptJob(exists=j):
                cmds.scriptJob(kill=j, force=True)
        except RuntimeError:
            pass


def missing_drive(path):
    """The external drive a path lives on, if that drive isn't mounted (e.g. /Volumes/Jerry unplugged); else None."""
    parts = os.path.abspath(path).split(os.sep)
    if len(parts) > 2 and parts[1] == "Volumes":
        drive = os.sep.join(parts[:3])
        if not os.path.isdir(drive):
            return drive
    return None


_panel = None


def panel():
    return _panel


def show():
    """Open (or re-open) the panel, docked on the right of Maya."""
    global _panel
    ctrl = WINDOW + "WorkspaceControl"
    if cmds.workspaceControl(ctrl, exists=True):
        cmds.deleteUI(ctrl)
    if _panel is not None:
        try:
            kill_jobs(_panel._jobs)
            _panel.deleteLater()
        except RuntimeError:
            pass
    _panel = ToonBridgePanel()
    _panel.show(dockable=True, floating=False, area="right", width=460, height=900)
    return _panel


def close():
    global _panel
    if _panel is not None:
        try:
            kill_jobs(_panel._jobs)
        except RuntimeError:
            pass
    ctrl = WINDOW + "WorkspaceControl"
    if cmds.workspaceControl(ctrl, exists=True):
        cmds.deleteUI(ctrl)
    _panel = None
