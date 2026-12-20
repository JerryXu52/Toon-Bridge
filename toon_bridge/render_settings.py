"""Render settings in the panel: output size, quality, which GPU, file depth.

Saved with the scene (exporter.render_options), sent to Blender in shot.json and,
for the device, on Blender's command line (launcher.device_args). A summary of
the choices stays on the section's header while it is folded.
"""
import json
import os

import maya.cmds as cmds

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from . import exporter, launcher
from .i18n import tr

DEVICES_VAR = "toonBridgeGpuDevices"     # [(device id, name)] found by `blender --gpu-device help`

SIZES = [   # (label, [w, h] or "maya" or "custom")
    ("From Maya's Render Settings", "maya"),
    ("HD 720p", [1280, 720]),
    ("Full HD 1080p", [1920, 1080]),
    ("QHD 1440p", [2560, 1440]),
    ("4K UHD", [3840, 2160]),
    ("Square", [1080, 1080]),
    ("Vertical (phone)", [1080, 1920]),
    ("Custom", "custom"),
]
PERCENTS = [25, 50, 75, 100, 150, 200]
SHADOWS = [("Low", 0.25), ("Medium", 0.5), ("High", 1.0)]
SAMPLE_PRESETS = [("Draft", 4), ("Good", 16), ("High", 32), ("Best", 64)]
FORMAT_LABELS = [   # (label, Blender file format, what it is for)
    ("PNG", "PNG", "Lossless, keeps transparency. The safe choice."),
    ("JPEG", "JPEG", "Small files for sharing. Lossy, no transparency: a transparent background becomes the background colour."),
    ("TIFF", "TIFF", "Lossless, 8 or 16 bits, keeps transparency. For print and photo editors."),
    ("OpenEXR", "OPEN_EXR", "Linear float for compositing (Nuke, After Effects, Resolve). Maya shows a PNG preview of each frame."),
    ("WebP", "WEBP", "Small files for the web, keeps transparency."),
]
DEPTH_LABELS = {"8": "8-bit", "16": "16-bit", "32": "32-bit float"}
EXR_CODECS = [("ZIP (lossless)", "ZIP"), ("PIZ (lossless, grainy pictures)", "PIZ"), ("DWAA (lossy, small)", "DWAA"),
              ("None", "NONE")]
TIFF_CODECS = [("Deflate (lossless)", "DEFLATE"), ("LZW (lossless)", "LZW"), ("None", "NONE")]
OUTPUTS = [("Next to the scene (toon_bridge folder)", "scene"), ("Maya project's images folder", "project"),
           ("A folder I choose…", "custom")]


def _no_wheel(w):
    """A field in a scrolling panel changes on the wheel only after it is clicked into."""
    w.setFocusPolicy(QtCore.Qt.StrongFocus)
    orig = w.wheelEvent

    def wheel(ev):
        if w.hasFocus():
            orig(ev)
        else:
            ev.ignore()
    w.wheelEvent = wheel
    return w


def arrow_icon(down, color="#c9c6cc", size=10):
    """A small filled triangle: drawn, so it shows whatever fonts the machine has."""
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setPen(QtCore.Qt.NoPen)
    p.setBrush(QtGui.QColor(color))
    if down:
        pts = [QtCore.QPointF(1, 2.5), QtCore.QPointF(size - 1, 2.5), QtCore.QPointF(size / 2.0, size - 2)]
    else:
        pts = [QtCore.QPointF(2.5, 1), QtCore.QPointF(size - 2, size / 2.0), QtCore.QPointF(2.5, size - 1)]
    p.drawPolygon(QtGui.QPolygonF(pts))
    p.end()
    return QtGui.QIcon(pm)


def section_toggle(text):
    """The header of a folding section: left-aligned, an arrow that turns when it opens."""
    b = QtWidgets.QPushButton(text)
    b.setObjectName("sectionToggle")
    b.setCheckable(True)
    b.setIcon(arrow_icon(False))
    b.setIconSize(QtCore.QSize(10, 10))
    b.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
    b.toggled.connect(lambda on: b.setIcon(arrow_icon(on)))
    return b


def open_in_explorer(path):
    """Show a folder (or, if it does not exist yet, the nearest one that does)."""
    import subprocess
    import sys
    while path and not os.path.isdir(path):
        parent = os.path.dirname(path)
        if parent == path:
            break
        path = parent
    if not path:
        return
    if sys.platform.startswith("win"):
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])


def cached_devices():
    if cmds.optionVar(exists=DEVICES_VAR):
        try:
            return [tuple(d) for d in json.loads(cmds.optionVar(query=DEVICES_VAR))]
        except ValueError:
            pass
    return None


def short_gpu_name(name):
    for junk in ("NVIDIA ", "GeForce ", "(R)", "(TM)", " Laptop GPU", " Graphics"):
        name = name.replace(junk, " " if junk.startswith("(") else "")
    return " ".join(name.split())


def summary(o, devices=None):
    """One line for the folded header: 1920×1080 · 16 samples · RTX 3070 Ti."""
    _base, (w, h) = exporter.output_size(o)
    parts = ["%d×%d" % (w, h), tr("%d samples") % o["samples"]]
    if o.get("motion_blur"):
        parts.append(tr("motion blur"))
    if o.get("gpu_device"):
        name = dict(devices or []).get(o["gpu_device"], o["gpu_device"])
        parts.append(short_gpu_name(name))
    elif o.get("gpu_backend") == "opengl":
        parts.append("OpenGL")
    fmt = o.get("file_format", "PNG")
    label = next((l for l, f, _t in FORMAT_LABELS if f == fmt), fmt)
    depth = str(o.get("color_depth", "8"))
    parts.append(label + ("" if depth == "8" else " " + tr(DEPTH_LABELS.get(depth, depth))))
    return "  ·  ".join(parts)


class RenderSettings(QtWidgets.QWidget):
    """A folding section. `changed` fires after the scene's options were saved."""
    changed = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = False
        self._probe = None
        self._custom_folder = ""
        self._saved_codecs = {}
        self.devices = cached_devices() or []
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self.toggle_btn = section_toggle(tr("Render settings"))
        self.toggle_btn.toggled.connect(self._toggled)
        lay.addWidget(self.toggle_btn)

        self.body = QtWidgets.QFrame()
        self.body.setObjectName("subPanel")
        bl = QtWidgets.QVBoxLayout(self.body)
        bl.setContentsMargins(12, 10, 12, 12)
        bl.setSpacing(6)
        lay.addWidget(self.body)

        # -- output size
        size_form = self._group(bl, tr("Output size"))
        self.size_combo = _no_wheel(QtWidgets.QComboBox())
        for label, value in SIZES:
            self.size_combo.addItem(tr(label), value)
        size_form.addRow(tr("Size"), self.size_combo)
        crow = QtWidgets.QHBoxLayout()
        crow.setContentsMargins(0, 0, 0, 0)
        self.w_spin = _no_wheel(QtWidgets.QSpinBox())
        self.h_spin = _no_wheel(QtWidgets.QSpinBox())
        for s in (self.w_spin, self.h_spin):
            s.setRange(16, 16384)
            s.setSuffix(" px")
        self.swap_btn = QtWidgets.QPushButton("⇄")
        self.swap_btn.setFixedWidth(32)
        self.swap_btn.setToolTip(tr("Swap width and height"))
        crow.addWidget(self.w_spin, 1)
        crow.addWidget(QtWidgets.QLabel("×"))
        crow.addWidget(self.h_spin, 1)
        crow.addWidget(self.swap_btn)
        self.custom_w = QtWidgets.QWidget()
        self.custom_w.setLayout(crow)
        size_form.addRow("", self.custom_w)
        self.pct_combo = _no_wheel(QtWidgets.QComboBox())
        for p in PERCENTS:
            self.pct_combo.addItem("%d %%" % p, p)
        self.pct_combo.setToolTip(tr("Render smaller for tests or larger for print. Lines, dots and hatching scale with it,\n"
                                     "so a 50% test looks like the final."))
        size_form.addRow(tr("Scale"), self.pct_combo)
        self.size_lbl = QtWidgets.QLabel("")
        self.size_lbl.setProperty("muted", True)
        size_form.addRow("", self.size_lbl)

        # -- quality
        q_form = self._group(bl, tr("Quality"))
        srow = QtWidgets.QHBoxLayout()
        srow.setContentsMargins(0, 0, 0, 0)
        self.samples_spin = _no_wheel(QtWidgets.QSpinBox())
        self.samples_spin.setRange(1, 1024)
        self.samples_spin.setToolTip(tr("Anti-aliasing: more samples give smoother edges and take longer."))
        srow.addWidget(self.samples_spin)
        self.sample_btns = []
        for label, n in SAMPLE_PRESETS:
            b = QtWidgets.QPushButton(tr(label))
            b.setObjectName("chip")
            b.setToolTip(tr("%d samples") % n)
            b.clicked.connect(lambda _c=False, n=n: self.samples_spin.setValue(n))
            srow.addWidget(b)
            self.sample_btns.append(b)
        srow.addStretch(1)
        q_form.addRow(tr("Samples"), self._wrap(srow))
        self.filter_spin = _no_wheel(QtWidgets.QDoubleSpinBox())
        self.filter_spin.setRange(0.0, 3.0)
        self.filter_spin.setSingleStep(0.25)
        self.filter_spin.setSuffix(" px")
        self.filter_spin.setToolTip(tr("Pixel filter: lower is crisper (ink edges can shimmer), higher is softer."))
        q_form.addRow(tr("Edge softness"), self.filter_spin)
        self.shadow_combo = _no_wheel(QtWidgets.QComboBox())
        for label, v in SHADOWS:
            self.shadow_combo.addItem(tr(label), v)
        self.shadow_combo.setToolTip(tr("Resolution of the shadow maps. Lower is faster and uses less GPU memory."))
        q_form.addRow(tr("Shadow detail"), self.shadow_combo)
        mrow = QtWidgets.QHBoxLayout()
        mrow.setContentsMargins(0, 0, 0, 0)
        self.blur_chk = QtWidgets.QCheckBox(tr("Motion blur"))
        self.shutter_spin = _no_wheel(QtWidgets.QDoubleSpinBox())
        self.shutter_spin.setRange(0.05, 2.0)
        self.shutter_spin.setSingleStep(0.1)
        self.shutter_spin.setPrefix(tr("shutter") + " ")
        self.shutter_spin.setSuffix(" " + tr("frame(s)"))
        self.shutter_spin.setToolTip(tr("How long the shutter stays open, in frames. 0.5 is a film camera's 180°."))
        mrow.addWidget(self.blur_chk)
        mrow.addWidget(self.shutter_spin, 1)
        q_form.addRow("", self._wrap(mrow))

        # -- device
        d_form = self._group(bl, tr("Device"))
        grow = QtWidgets.QHBoxLayout()
        grow.setContentsMargins(0, 0, 0, 0)
        self.gpu_combo = _no_wheel(QtWidgets.QComboBox())
        self.gpu_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.gpu_combo.setMinimumContentsLength(10)
        self.detect_btn = QtWidgets.QPushButton(tr("Detect"))
        self.detect_btn.setToolTip(tr("Ask Blender which graphics cards it can render on"))
        self.detect_btn.clicked.connect(self.detect_devices)
        grow.addWidget(self.gpu_combo, 1)
        grow.addWidget(self.detect_btn)
        d_form.addRow(tr("GPU"), self._wrap(grow))
        self.api_combo = _no_wheel(QtWidgets.QComboBox())
        for label, v in [(tr("Automatic"), "auto"), ("Vulkan", "vulkan"), (tr("OpenGL (compatibility)"), "opengl")]:
            self.api_combo.addItem(label, v)
        self.api_combo.setToolTip(tr("Vulkan is Blender's fast default. Try OpenGL only if renders fail or look broken."))
        d_form.addRow(tr("Graphics API"), self.api_combo)
        self.threads_spin = _no_wheel(QtWidgets.QSpinBox())
        n = os.cpu_count() or 8
        self.threads_spin.setRange(0, n)
        self.threads_spin.setSpecialValueText(tr("All (%d)") % n)
        self.threads_spin.setToolTip(tr("Threads Blender may use for loading the scene and drawing the 2D ink lines.\n"
                                        "Leave a few free to keep Maya smooth during long renders."))
        d_form.addRow(tr("CPU threads"), self.threads_spin)
        note = QtWidgets.QLabel(tr("EEVEE shades on the GPU; the CPU loads the scene and draws the ink lines. "
                                   "CPU-only rendering (Cycles) cannot draw these toon looks."))
        note.setWordWrap(True)
        note.setProperty("muted", True)
        d_form.addRow(note)

        # -- file
        f_form = self._group(bl, tr("File"))
        self.format_combo = _no_wheel(QtWidgets.QComboBox())
        for label, fmt, tip in FORMAT_LABELS:
            self.format_combo.addItem(label, fmt)
            self.format_combo.setItemData(self.format_combo.count() - 1, tr(tip), QtCore.Qt.ToolTipRole)
        f_form.addRow(tr("Format"), self.format_combo)
        self.depth_combo = _no_wheel(QtWidgets.QComboBox())
        f_form.addRow(tr("Bit depth"), self.depth_combo)
        self.quality_spin = _no_wheel(QtWidgets.QSpinBox())
        self.quality_spin.setRange(10, 100)
        self.quality_spin.setSuffix(" %")
        self.quality_spin.setToolTip(tr("Higher keeps more detail and makes bigger files."))
        f_form.addRow(tr("Quality"), self.quality_spin)
        self.codec_combo = _no_wheel(QtWidgets.QComboBox())
        f_form.addRow(tr("Compression"), self.codec_combo)
        self.format_note = QtWidgets.QLabel("")
        self.format_note.setWordWrap(True)
        self.format_note.setProperty("muted", True)
        f_form.addRow(self.format_note)
        self.output_combo = _no_wheel(QtWidgets.QComboBox())
        for label, v in OUTPUTS:
            self.output_combo.addItem(tr(label), v)
        f_form.addRow(tr("Save to"), self.output_combo)
        prow = QtWidgets.QHBoxLayout()
        prow.setContentsMargins(0, 0, 0, 0)
        self.out_edit = QtWidgets.QLineEdit()
        self.out_edit.setToolTip(tr("Frames go into a frames folder in here; a single frame into current_frame\\frames."))
        self.browse_btn = QtWidgets.QPushButton("…")
        self.browse_btn.setFixedWidth(30)
        self.browse_btn.setToolTip(tr("Choose a folder"))
        self.browse_btn.clicked.connect(self.browse)
        self.open_btn = QtWidgets.QPushButton(tr("Open"))
        self.open_btn.setToolTip(tr("Open this folder in Explorer"))
        self.open_btn.clicked.connect(self.open_output)
        prow.addWidget(self.out_edit, 1)
        prow.addWidget(self.browse_btn)
        prow.addWidget(self.open_btn)
        f_form.addRow(tr("Folder"), self._wrap(prow))
        self.out_edit.editingFinished.connect(self._typed_folder)

        rrow = QtWidgets.QHBoxLayout()
        rrow.addStretch(1)
        self.reset_btn = QtWidgets.QPushButton(tr("Reset to defaults"))
        self.reset_btn.clicked.connect(self.reset)
        rrow.addWidget(self.reset_btn)
        bl.addLayout(rrow)

        self._align_labels()
        self._fill_devices()
        for sig in (self.size_combo.currentIndexChanged, self.pct_combo.currentIndexChanged,
                    self.shadow_combo.currentIndexChanged, self.gpu_combo.currentIndexChanged,
                    self.api_combo.currentIndexChanged, self.depth_combo.currentIndexChanged,
                    self.format_combo.currentIndexChanged, self.codec_combo.currentIndexChanged,
                    self.quality_spin.valueChanged, self.output_combo.currentIndexChanged,
                    self.w_spin.valueChanged, self.h_spin.valueChanged, self.samples_spin.valueChanged,
                    self.filter_spin.valueChanged, self.shutter_spin.valueChanged, self.threads_spin.valueChanged,
                    self.blur_chk.toggled):
            sig.connect(self._edited)
        self.swap_btn.clicked.connect(self._swap)
        self.body.setVisible(False)
        self.load()

    # ------------------------------------------------------------ layout helpers
    def _group(self, parent_layout, title):
        lbl = QtWidgets.QLabel(title.upper() if title.isascii() else title)
        lbl.setObjectName("groupTitle")
        parent_layout.addWidget(lbl)
        form = QtWidgets.QFormLayout()
        form.setLabelAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        form.setRowWrapPolicy(QtWidgets.QFormLayout.WrapLongRows)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)
        parent_layout.addLayout(form)
        self._forms = getattr(self, "_forms", []) + [form]
        return form

    def _align_labels(self):
        """One label column across the groups, so the fields line up."""
        labels = []
        for form in self._forms:
            for row in range(form.rowCount()):
                item = form.itemAt(row, QtWidgets.QFormLayout.LabelRole)
                if item and item.widget():
                    labels.append(item.widget())
        width = max([l.sizeHint().width() for l in labels] + [0])
        for l in labels:
            l.setMinimumWidth(width)
            l.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

    def _label_for(self, field):
        for form in self._forms:
            lbl = form.labelForField(field)
            if lbl:
                return lbl
        return QtWidgets.QLabel()

    @staticmethod
    def _wrap(layout):
        w = QtWidgets.QWidget()
        w.setLayout(layout)
        return w

    # ------------------------------------------------------------ state
    def options(self):
        size = self.size_combo.currentData()
        if size == "custom":
            size = [self.w_spin.value(), self.h_spin.value()]
        return {
            "size": size,
            "percent": self.pct_combo.currentData(),
            "samples": self.samples_spin.value(),
            "filter_px": round(self.filter_spin.value(), 3),
            "shadows": self.shadow_combo.currentData(),
            "motion_blur": self.blur_chk.isChecked(),
            "shutter": round(self.shutter_spin.value(), 3),
            "color_depth": self.depth_combo.currentData() or "8",
            "file_format": self.format_combo.currentData(),
            "quality": self.quality_spin.value(),
            "exr_codec": self._codec("OPEN_EXR", "exr_codec"),
            "tiff_codec": self._codec("TIFF", "tiff_codec"),
            "output": self._output_value(),
            "gpu_backend": self.api_combo.currentData(),
            "gpu_device": self.gpu_combo.currentData() or "",
            "threads": self.threads_spin.value(),
        }

    def load(self):
        """Show the open scene's options."""
        self._loading = True
        try:
            o = exporter.render_options()
            size = o["size"]
            i = next((k for k, (_l, v) in enumerate(SIZES) if v == size), None)
            if i is None:
                i = len(SIZES) - 1          # custom
            self.size_combo.setCurrentIndex(i)
            w, h = size if isinstance(size, list) else exporter.output_size(dict(o, percent=100))[0]
            self.w_spin.setValue(int(w))
            self.h_spin.setValue(int(h))
            self.pct_combo.setCurrentIndex(max(0, self.pct_combo.findData(o["percent"])))
            self.samples_spin.setValue(int(o["samples"]))
            self.filter_spin.setValue(float(o["filter_px"]))
            k = min(range(len(SHADOWS)), key=lambda j: abs(SHADOWS[j][1] - float(o["shadows"])))
            self.shadow_combo.setCurrentIndex(k)
            self.blur_chk.setChecked(bool(o["motion_blur"]))
            self.shutter_spin.setValue(float(o["shutter"]))
            self.format_combo.setCurrentIndex(max(0, self.format_combo.findData(o["file_format"])))
            self._saved_codecs = {"exr_codec": o["exr_codec"], "tiff_codec": o["tiff_codec"]}
            self._fill_format_choices(str(o["color_depth"]))
            self.quality_spin.setValue(int(o["quality"]))
            out = o["output"] or "scene"
            self._custom_folder = out if out not in ("scene", "project") else ""
            self.output_combo.setCurrentIndex(max(0, self.output_combo.findData(out if out in ("scene", "project") else "custom")))
            self.out_edit.setText(exporter.output_root(o))
            self.api_combo.setCurrentIndex(max(0, self.api_combo.findData(o["gpu_backend"])))
            self._select_device(o["gpu_device"])
            self.threads_spin.setValue(int(o["threads"]))
        finally:
            self._loading = False
        self._update_view()

    def _edited(self, *_):
        if self._loading:
            return
        if self.sender() is self.size_combo and self.size_combo.currentData() == "custom":
            self._loading = True        # start custom from the size shown until now
            try:
                base, _out = exporter.output_size(dict(exporter.render_options(), percent=100))
                self.w_spin.setValue(base[0])
                self.h_spin.setValue(base[1])
            finally:
                self._loading = False
        if self.sender() is self.format_combo:
            self._loading = True
            try:
                self._fill_format_choices(self.depth_combo.currentData())
            finally:
                self._loading = False
        if self.sender() is self.output_combo and self.output_combo.currentData() == "custom" and not self._custom_folder:
            if not self.browse():                 # nothing chosen: stay where it was
                self.load()
                return
            return                                # browse() saved the choice
        if self.sender() is self.gpu_combo and self.gpu_combo.currentData() and \
                self.api_combo.currentData() == "opengl":
            self.api_combo.setCurrentIndex(self.api_combo.findData("auto"))     # a GPU pick needs Vulkan
        exporter.set_render_options(self.options())
        self.out_edit.setText(exporter.output_root())
        self._update_view()
        self.changed.emit()

    # ------------------------------------------------------------ file format and folder
    def _fill_format_choices(self, depth=None):
        fmt = self.format_combo.currentData()
        _ext, depths, _alpha = exporter.FORMATS[fmt]
        self.depth_combo.blockSignals(True)
        self.depth_combo.clear()
        for d in depths:
            self.depth_combo.addItem(tr(DEPTH_LABELS[d]), d)
        self.depth_combo.setCurrentIndex(max(0, self.depth_combo.findData(depth)))
        self.depth_combo.blockSignals(False)
        codecs = EXR_CODECS if fmt == "OPEN_EXR" else TIFF_CODECS if fmt == "TIFF" else []
        key = "exr_codec" if fmt == "OPEN_EXR" else "tiff_codec"
        self.codec_combo.blockSignals(True)
        self.codec_combo.clear()
        for label, v in codecs:
            self.codec_combo.addItem(tr(label), v)
        saved = getattr(self, "_saved_codecs", {}).get(key)
        self.codec_combo.setCurrentIndex(max(0, self.codec_combo.findData(saved)))
        self.codec_combo.blockSignals(False)

    def _codec(self, fmt, key):
        if self.format_combo.currentData() == fmt and self.codec_combo.currentData():
            self._saved_codecs = dict(getattr(self, "_saved_codecs", {}), **{key: self.codec_combo.currentData()})
        return getattr(self, "_saved_codecs", {}).get(key) or exporter.RENDER_DEFAULTS[key]

    def _output_value(self):
        v = self.output_combo.currentData()
        return (self._custom_folder or "scene") if v == "custom" else v

    def browse(self):
        """Choose an output folder. True if one was chosen."""
        start = self.out_edit.text() or exporter.output_root()
        d = QtWidgets.QFileDialog.getExistingDirectory(self, tr("Output folder"), start)
        if not d:
            return False
        self._set_custom(d)
        return True

    def _typed_folder(self):
        text = self.out_edit.text().strip()
        if text and os.path.normpath(text) != os.path.normpath(exporter.output_root()):
            self._set_custom(text)

    def _set_custom(self, folder):
        self._custom_folder = os.path.normpath(folder)
        self._loading = True
        self.output_combo.setCurrentIndex(self.output_combo.findData("custom"))
        self._loading = False
        exporter.set_render_options(self.options())
        self.out_edit.setText(exporter.output_root())
        self._update_view()
        self.changed.emit()

    def open_output(self):
        open_in_explorer(self.out_edit.text())

    def _swap(self):
        w, h = self.w_spin.value(), self.h_spin.value()
        self._loading = True
        self.w_spin.setValue(h)
        self._loading = False
        self.h_spin.setValue(w)

    def reset(self):
        exporter.set_render_options({})
        self.load()
        self.changed.emit()

    def _update_view(self):
        o = self.options()
        self.custom_w.setVisible(self.size_combo.currentData() == "custom")
        if self.size_combo.currentData() == "maya":
            self.size_combo.setItemText(0, tr("From Maya's Render Settings") + " (%d×%d)" % tuple(
                exporter.output_size(dict(o, percent=100))[0]))
        base, out = exporter.output_size(o)
        self.size_lbl.setText(tr("Renders at %d × %d px") % out)
        self.shutter_spin.setEnabled(self.blur_chk.isChecked())
        fmt = self.format_combo.currentData()
        lossy = fmt in ("JPEG", "WEBP")
        self.quality_spin.setVisible(lossy)
        self._label_for(self.quality_spin).setVisible(lossy)
        has_codec = fmt in ("OPEN_EXR", "TIFF")
        self.codec_combo.setVisible(has_codec)
        self._label_for(self.codec_combo).setVisible(has_codec)
        self.format_note.setText(tr(next(t for _l, f, t in FORMAT_LABELS if f == fmt)))
        for b, (_l, n) in zip(self.sample_btns, SAMPLE_PRESETS):
            b.setProperty("on", n == o["samples"])
            b.style().unpolish(b)
            b.style().polish(b)
        self.toggle_btn.setText("  %s      %s" % (tr("Render settings"), summary(o, self.devices)))

    def _toggled(self, on):
        self.body.setVisible(on)
        self._update_view()
        if on and not self.devices and self._probe is None:
            self.detect_devices()

    # ------------------------------------------------------------ GPUs
    def _fill_devices(self):
        current = self.gpu_combo.currentData()
        self.gpu_combo.blockSignals(True)
        self.gpu_combo.clear()
        self.gpu_combo.addItem(tr("Automatic (Blender's choice)"), "")
        for dev_id, name in self.devices:
            self.gpu_combo.addItem(name, dev_id)
        self.gpu_combo.blockSignals(False)
        self._select_device(current or exporter.render_options().get("gpu_device", ""))

    def _select_device(self, dev_id):
        i = self.gpu_combo.findData(dev_id or "")
        if i < 0 and dev_id:
            self.gpu_combo.addItem(dev_id, dev_id)       # saved with the scene on another machine
            i = self.gpu_combo.count() - 1
        self.gpu_combo.blockSignals(True)
        self.gpu_combo.setCurrentIndex(max(0, i))
        self.gpu_combo.blockSignals(False)

    def detect_devices(self):
        """Run `blender --gpu-device help` in the background; Maya does not wait for it."""
        cmd = launcher.gpu_device_command()
        if not cmd or self._probe is not None:
            return
        self.detect_btn.setEnabled(False)
        self.detect_btn.setText(tr("Detecting…"))
        p = QtCore.QProcess(self)
        p.setProcessChannelMode(QtCore.QProcess.MergedChannels)
        p.finished.connect(lambda *_: self._probe_done(p))
        p.errorOccurred.connect(lambda *_: self._probe_done(p))
        self._probe = p
        p.start(cmd[0], cmd[1:])

    def _probe_done(self, p):
        if self._probe is not p:
            return
        self._probe = None
        try:
            text = bytes(p.readAll()).decode("utf-8", "replace")
            p.deleteLater()
        except RuntimeError:          # the panel closed while Blender was still answering
            return
        found = launcher.parse_gpu_devices(text)
        if found:
            self.devices = found
            cmds.optionVar(stringValue=(DEVICES_VAR, json.dumps(found)))
            self._fill_devices()
        self.detect_btn.setEnabled(True)
        self.detect_btn.setText(tr("Detect"))
        self._update_view()
