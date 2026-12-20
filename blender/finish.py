"""What happens to a frame after EEVEE: ink on top, print plates out of register, paper.

All of it works on numpy arrays (height x width x 4, values as in the PNG), so every step can be tested
without rendering. Array row 0 is the bottom of the picture, as Blender stores images.
"""
import os

import bpy
import numpy as np


def png_depth(path):
    """Bits per channel of a PNG (8 or 16), from its header."""
    try:
        with open(path, "rb") as f:
            head = f.read(26)
        return 16 if len(head) == 26 and head[24] == 16 else 8
    except OSError:
        return 8


def load(path):
    """The pixels as stored in the file, 0..1. Read as data: Blender otherwise turns a 16-bit PNG
    into linear light, and the picture written back comes out darker."""
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.is_data = True
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(h, w, 4)


def _float_image(a, alpha):
    """A float image holding `a` (straight alpha, as read from a PNG) as raw data. Blender keeps float
    pixels premultiplied and divides by alpha again when it writes a PNG, so premultiply here."""
    h, w = a.shape[:2]
    a = np.clip(a, 0.0, 1.0).astype(np.float32)
    a[..., :3] *= a[..., 3:4]
    img = bpy.data.images.new("tb_finish", w, h, alpha=alpha, float_buffer=True)
    img.colorspace_settings.is_data = True
    img.pixels.foreach_set(np.ascontiguousarray(a).ravel())
    return img


def save(path, a, alpha=False, depth=8):
    """Write the values as they are; depth 16 keeps a 16-bit render 16-bit."""
    h, w = a.shape[:2]
    if depth == 16:
        img = _float_image(a, alpha)
    else:
        img = bpy.data.images.new("tb_finish", w, h, alpha=alpha)
        img.pixels.foreach_set(np.ascontiguousarray(a, dtype=np.float32).ravel())
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def write_final(scene, src, dst, fmt, depth, quality=90, exr_codec="ZIP", tiff_codec="DEFLATE",
                background=(0.92, 0.91, 0.87), preview=None):
    """Write a finished PNG frame as JPEG, TIFF, OpenEXR or WebP.

    The PNG holds display colours. EXR is a linear format by convention, so those are turned back
    into linear light (an EXR viewer's sRGB view shows the same picture); the others keep them.
    JPEG has no transparency: a transparent picture is laid over the background colour.
    """
    a = load(src)
    alpha = bool((a[..., 3] < 1.0).any())
    if preview:
        os.makedirs(os.path.dirname(preview), exist_ok=True)
        save(preview, a, alpha, 8)
    if fmt == "JPEG" and alpha:
        k = a[..., 3:4]
        a[..., :3] = a[..., :3] * k + np.asarray(background, np.float32)[:3] * (1.0 - k)
        a[..., 3] = 1.0
        alpha = False
    if fmt == "OPEN_EXR":
        a[..., :3] = _linear(a[..., :3])
    img = _float_image(a, alpha)
    ims = scene.render.image_settings
    keep = (ims.file_format, ims.color_mode, ims.color_depth, ims.quality, ims.exr_codec, ims.tiff_codec)
    try:
        ims.file_format = fmt
        ims.color_mode = "RGBA" if alpha and fmt != "JPEG" else "RGB"
        ims.color_depth = depth
        ims.quality = int(quality)
        if fmt == "OPEN_EXR":
            ims.exr_codec = exr_codec
        if fmt == "TIFF":
            ims.tiff_codec = tiff_codec
        img.save_render(dst, scene=scene)
    finally:
        ims.file_format = keep[0]                          # the next frame is drawn as PNG again
        ims.color_mode, ims.color_depth, ims.quality, ims.exr_codec, ims.tiff_codec = keep[1:]
        bpy.data.images.remove(img)


def _linear(x):
    return np.where(x <= 0.04045, x / 12.92, ((np.maximum(x, 0.04045) + 0.055) / 1.055) ** 2.4)


def _display(x):
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 0.0031308) ** (1 / 2.4) - 0.055)


def over(colour, ink):
    """Ink layer on top of the picture, mixed as light (what Blender does when it draws the lines itself).
    A transparent picture gains the ink's alpha."""
    out = colour.copy()
    m = ink[..., 3] > 0                                    # a few percent of the picture
    a, below = ink[m][:, 3:4], colour[m][:, 3:4]
    total = a + below * (1 - a)
    rgb = (_linear(ink[m][:, :3]) * a + _linear(colour[m][:, :3]) * below * (1 - a)) / total
    out[m] = np.hstack([_display(rgb), total])
    return out


def _move(channel, dx, dy):
    """Shift by (dx right, dy up) pixels; the edges repeat instead of wrapping round the frame."""
    h, w = channel.shape
    p = abs(dx) + abs(dy)
    padded = np.pad(channel, p, mode="edge")
    return padded[p - dy:p - dy + h, p - dx:p - dx + w]


def plates(a, amount):
    """Red plate right/down and blue plate left/up: the off-register look of cheap print.

    `amount` is a number of pixels, or an array with a whole number of pixels for every pixel.
    """
    out = a.copy()
    if np.isscalar(amount):
        out[..., 0] = _move(a[..., 0], amount, -amount)
        out[..., 2] = _move(a[..., 2], -amount, amount)
        return out
    for px in np.unique(amount):
        px = int(px)
        if px:
            m = amount == px
            out[..., 0][m] = _move(a[..., 0], px, -px)[m]
            out[..., 2][m] = _move(a[..., 2], -px, px)[m]
    return out


def depth_amount(distance, focus, px):
    """Plate offset per pixel: none at the focus distance, `px` at twice that distance, at most 2 x `px`.
    It grows like a lens's blur does (|1 - focus / distance|), so backgrounds split into colour plates."""
    return np.rint(np.minimum(2.0 * px * np.abs(1.0 - focus / np.maximum(distance, 1e-4)), 2.0 * px)).astype(int)


_papers = {}


def paper_grain(h, w):
    """Two fixed patterns for a frame size: soft fibres (-1..1) and small flecks (0..1)."""
    if (h, w) not in _papers:
        rng = np.random.default_rng(7)                     # the same sheet for every frame
        s = h / 1080.0

        def blurred(sy, sx):
            f = np.fft.rfft2(rng.standard_normal((h, w)))
            fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :]
            n = np.fft.irfft2(f * np.exp(-2 * np.pi ** 2 * ((fy * sy * s) ** 2 + (fx * sx * s) ** 2)), (h, w))
            return n / n.std()
        fibre = np.clip((blurred(1.0, 3.5) + blurred(3.5, 1.0) + blurred(14, 14)) / 5.0, -1, 1)
        fleck = np.clip((blurred(0.8, 0.8) - 2.0) / 0.8, 0, 1)
        _papers.clear()
        _papers[(h, w)] = fibre.astype(np.float32), fleck.astype(np.float32)
    return _papers[(h, w)]


def paper(a, amount, stock=(0.96, 0.94, 0.89)):
    """Print on paper: uneven tone from the fibres, and flecks where dark ink missed the paper."""
    fibre, fleck = paper_grain(*a.shape[:2])
    out = a.copy()
    rgb = a[..., :3] * (1 + 0.10 * amount * fibre[..., None])
    dark = 1 - a[..., :3].mean(2)
    m = (amount * 0.8 * fleck * dark)[..., None]
    out[..., :3] = np.clip(rgb * (1 - m) + np.asarray(stock, np.float32) * m, 0, 1)
    return out


def finish(path, ink=None, offset=0, distance=None, focus=1.0, paper_amount=0.0, alpha=False):
    """Read the rendered PNG, apply the steps that are on, write it back."""
    if ink is None and not offset and not paper_amount:
        return
    depth = png_depth(path)
    a = load(path)
    if ink is not None:
        a = over(a, ink)
    if offset:
        a = plates(a, offset if distance is None else depth_amount(distance, focus, offset))
    if paper_amount:
        a = paper(a, paper_amount)
    save(path, a, alpha, depth)


class InkLayer(object):
    """The ink lines of a shot as their own pictures (lines/ink.####.png next to the shot).

    Freestyle takes most of a frame's time whatever the picture size, and the lines do not depend on
    lights or colours. So they are drawn alone and kept: a render where only the lights changed uses
    them again.
    """

    def __init__(self, scene, view_layer, folder, key):
        self.scene, self.view_layer, self.folder = scene, view_layer, folder
        self.fresh = True
        mark = os.path.join(folder, "key.txt")
        try:
            with open(mark) as f:
                self.fresh = f.read() != key
        except OSError:
            pass
        if self.fresh:
            os.makedirs(folder, exist_ok=True)
            for n in os.listdir(folder):
                if n.startswith("ink.") or n == "key.txt":
                    os.remove(os.path.join(folder, n))
            with open(mark, "w") as f:
                f.write(key)
        scene.render.use_freestyle = False

    def path(self, frame):
        return os.path.join(self.folder, "ink.%04d.png" % frame)

    def cached(self, frame):
        return os.path.isfile(self.path(frame))

    def get(self, frame):
        if not self.cached(frame):
            self._draw(self.path(frame))
        return load(self.path(frame))

    def _draw(self, path):
        vl, r = self.view_layer, self.scene.render
        im = r.image_settings
        keep = (r.film_transparent, r.filepath, im.color_mode, vl.use_solid, vl.use_sky)
        try:
            r.use_freestyle, r.film_transparent, r.filepath = True, True, path
            im.color_mode, vl.use_solid, vl.use_sky = "RGBA", False, False
            bpy.ops.render.render(write_still=True)
        finally:
            r.use_freestyle = False
            r.film_transparent, r.filepath, im.color_mode, vl.use_solid, vl.use_sky = keep


def _override_pass(scene, view_layer, path, mat, samples, exr=False, transparent=True):
    """Render the frame with one material on everything."""
    r, ee = scene.render, scene.eevee
    im = r.image_settings
    keep = (r.film_transparent, r.filepath, ee.taa_render_samples, im.file_format, im.color_mode, im.color_depth)
    try:
        view_layer.material_override = mat
        r.film_transparent, r.filepath, ee.taa_render_samples = transparent, path, samples
        if exr:
            im.file_format, im.color_mode, im.color_depth = "OPEN_EXR", "RGBA", "32"
        else:
            im.color_mode = "RGBA"
        bpy.ops.render.render(write_still=True)
    finally:
        view_layer.material_override = None
        r.film_transparent, r.filepath, ee.taa_render_samples = keep[:3]
        im.file_format, im.color_mode, im.color_depth = keep[3:]


def _flat_material(name, source, output, socket):
    """An emission material fed by one node."""
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        nodes.clear()
        src, emit, out = (nodes.new("ShaderNode" + n) for n in (source, "Emission", "OutputMaterial"))
        links.new(src.outputs[output], emit.inputs[socket])
        links.new(emit.outputs[0], out.inputs["Surface"])
        if source == "Attribute":
            src.attribute_type, src.attribute_name = "OBJECT", MATTE_ATTR
    return mat


def distance_pass(scene, view_layer, path, keep=False):
    """Distance from the camera to what each pixel shows, in Blender units (the background is very far).
    With `keep` the picture stays on disk as a layer."""
    _override_pass(scene, view_layer, path, _flat_material("TB Distance", "CameraData", "View Distance", "Strength"),
                   1, exr=True)
    a = load(path)
    if not keep:
        os.remove(path)
    return np.where(a[..., 3] > 0.5, a[..., 0], 1e6)


MATTE_ATTR = "tb_matte"


def matte_colours(objects):
    """Give every object its own flat colour. Returns {object name: "#rrggbb" as in the picture}."""
    import colorsys
    names = {}
    for i, ob in enumerate(sorted((o for o in objects if o.type == "MESH"), key=lambda o: o.name)):
        rgb = colorsys.hsv_to_rgb((i * 0.618034) % 1.0, (1.0, 0.7, 0.45)[i % 3], (1.0, 0.8, 0.6)[(i // 3) % 3])
        ob[MATTE_ATTR] = [float(_linear(np.float64(c))) for c in rgb]
        names[ob.name] = "#%02x%02x%02x" % tuple(int(round(c * 255)) for c in rgb)
    return names


def matte_pass(scene, view_layer, path):
    _override_pass(scene, view_layer, path, _flat_material("TB Matte", "Attribute", "Color", "Color"),
                   scene.eevee.taa_render_samples)
