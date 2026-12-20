"""Render a shot exported from Maya with toon looks in EEVEE.

    blender -b --factory-startup --python blender/render.py -- <shot.json> [--frame N] [--preview]

Steps:
  1. import the Alembic cache Maya wrote (geometry + animation)
  2. append each look's material from look_library.blend and assign it by
     object name (names come from shot.json, written by toon_bridge/exporter.py)
  3. add inverted-hull outlines
  4. rebuild camera and lights from shot.json, one key per frame, using the
     conversion in toon_bridge/convert.py
  5. render each frame to PNG, printing TOONBRIDGE lines Maya reads for progress

The finished scene is also saved next to the frames as toon_shot.blend, so it
can be opened in Blender to inspect or tweak.
"""
import json
import math
import os
import shutil
import sys
import time

import bpy
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)
import finish  # noqa: E402
import node_graph  # noqa: E402
import toon_materials as tm  # noqa: E402
from toon_bridge import convert, lookdefs  # noqa: E402

LIBRARY = os.path.join(HERE, "look_library.blend")
LOOKS_JSON = os.path.join(HERE, "looks.json")
DEFAULT_LOOK = "toon_auto"


def say(*parts):
    """Progress line for Maya (it scans stdout for the TOONBRIDGE prefix)."""
    print("TOONBRIDGE", *parts, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("usage: render.py -- shot.json [--frame N] [--preview] [--resume]")
    args = {"shot": os.path.abspath(argv[0]), "frame": None, "preview": "--preview" in argv,
            "no_render": "--no-render" in argv, "resume": "--resume" in argv}
    if "--frame" in argv:
        args["frame"] = int(argv[argv.index("--frame") + 1])
    return args


def load_looks(path=None):
    """The look library: blender/looks.json, or the file the Look Editor passes in."""
    with open(path or LOOKS_JSON) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def append_materials(names):
    """Hand-edited materials from look_library.blend (looks marked "source": "blend")."""
    wanted = set()
    for n in names:
        wanted.update([n, n + "__outline"])
    with bpy.data.libraries.load(LIBRARY, link=False) as (src, dst):
        dst.materials = [m for m in src.materials if m in wanted]
    return {m.name: m for m in dst.materials if m is not None}


def materials_for(names, looks, levels=None, light_ref=None):
    """Build each look's node tree from its data, so edits show up on the next render.

    A look marked "source": "blend" uses the material from look_library.blend
    instead, for node trees an artist edited by hand in Blender.
    """
    mats = {}
    from_blend = [n for n in names if looks[n].get("source") == "blend"]
    if from_blend and os.path.isfile(LIBRARY):
        mats.update(append_materials(from_blend))
    for n in names:
        if n not in mats:
            mats[n] = node_graph.material_for(n, looks[n])
            tm.clean_transparency(mats[n])
            outline = tm.build_outline(n, looks[n])
            if outline:
                mats[n + "__outline"] = outline
    for n in names:
        if levels and light_ref:
            tm.apply_light_level(mats[n], levels, light_ref, brightness=not looks[n].get("backdrop"))
    return mats


def apply_render_options(scene, st, preview=False):
    """The panel's Render settings that are not resolution or samples (exporter.RENDER_DEFAULTS)."""
    r = scene.render
    r.filter_size = max(0.0, min(10.0, float(st.get("filter_px", 1.5))))
    scene.eevee.shadow_resolution_scale = max(0.1, min(1.0, float(st.get("shadows", 1.0))))
    r.use_motion_blur = bool(st.get("motion_blur")) and not preview
    if r.use_motion_blur:
        r.motion_blur_shutter = max(0.01, float(st.get("shutter", 0.5)))
    # Frames are drawn and finished as PNG (the ink layer and print effects read PNG), 16-bit whenever the
    # chosen format keeps more than 8 bits, then written in that format (finish.write_final).
    fmt, depth = final_format(st)
    r.image_settings.color_depth = "16" if depth != "8" else "8"
    say("OPTIONS", "%dx%d" % (r.resolution_x, r.resolution_y), "samples", scene.eevee.taa_render_samples,
        "filter %.2g" % r.filter_size, "shadows %.2g" % scene.eevee.shadow_resolution_scale,
        "blur %s" % ("%.2g" % r.motion_blur_shutter if r.use_motion_blur else "off"), fmt, "%s-bit" % depth)


FORMAT_DEPTHS = {"PNG": ("8", "16"), "JPEG": ("8",), "TIFF": ("8", "16"), "OPEN_EXR": ("16", "32"), "WEBP": ("8",)}


def final_format(st):
    """(Blender file format, bit depth) of the frames asked for, made valid."""
    fmt = st.get("file_format", "PNG")
    fmt = fmt if fmt in FORMAT_DEPTHS else "PNG"
    depth = str(st.get("color_depth", "8"))
    return fmt, depth if depth in FORMAT_DEPTHS[fmt] else FORMAT_DEPTHS[fmt][0]


def deliver(scene, st, part, path):
    """Put a finished frame (a PNG) in place as the frame file, in the chosen format."""
    fmt, depth = final_format(st)
    if fmt == "PNG":
        os.replace(part, path)          # already drawn at this depth
        return
    finish.write_final(scene, part, path, fmt, depth, quality=int(st.get("quality", 90)),
                       exr_codec=st.get("exr_codec", "ZIP"), tiff_codec=st.get("tiff_codec", "DEFLATE"),
                       background=st.get("background", [0.92, 0.91, 0.87]),
                       preview=preview_path(path) if fmt == "OPEN_EXR" else None)
    os.remove(part)


def preview_path(path):
    """EXR frames get an 8-bit PNG next to them, in preview/, for Maya's viewer, image plane and MP4."""
    folder, name = os.path.split(path)
    return os.path.join(folder, "preview", os.path.splitext(name)[0] + ".png")


def style_strength(settings):
    return max(0.0, min(1.0, float(settings.get("style_strength", 1.0))))


def texture_exists(path):
    """A file, or for a UDIM pattern (name.<UDIM>.png) at least one tile on disk."""
    if path and "<UDIM>" in path:
        import glob
        return bool(glob.glob(path.replace("<UDIM>", "1[0-9][0-9][0-9]")))
    return bool(path) and os.path.isfile(path)


def load_image(path):
    """Load a texture; a UDIM pattern becomes a tiled image (Blender finds every tile)."""
    if "<UDIM>" not in path:
        return bpy.data.images.load(path, check_existing=True)
    import glob
    first = sorted(glob.glob(path.replace("<UDIM>", "1[0-9][0-9][0-9]")))[0]
    img = bpy.data.images.load(first, check_existing=False)
    img.source = "TILED"
    return img


def textured_copy(mat, path, obj_name, steps=0):
    """Per-object copy of a look whose base colour comes from the Maya texture.

    The look's 'Maya colour' Attribute node is swapped for an Image Texture (UVs come across in the
    Alembic). With `steps`, a photo prints as flat colours: each channel is rounded to that many steps,
    spaced evenly to the eye, and the look's saturation boost is toned down (photos already have theirs).
    """
    new = mat.copy()
    new.name = "%s__%s" % (mat.name, obj_name)
    nodes, links = new.node_tree.nodes, new.node_tree.links
    for n in list(nodes):
        if n.type == "ATTRIBUTE" and n.attribute_name == tm.COLOR_ATTR:
            img = nodes.new("ShaderNodeTexImage")
            img.image = load_image(path)
            img.location = n.location
            out = img.outputs["Color"]
            if steps:
                out = print_steps(nodes, links, out, steps, n.location)
            for link in list(n.outputs["Color"].links):
                links.new(out, link.to_socket)
            nodes.remove(n)
    if steps and "TB Saturation" in nodes:
        s = nodes["TB Saturation"].inputs["Saturation"]
        s.default_value = 1.0 + (s.default_value - 1.0) * 0.3
    say("TEXTURE", obj_name, os.path.basename(path))
    return new


def print_steps(nodes, links, colour, steps, at):
    """Round a colour to `steps` levels per channel, in gamma 2.2 so dark tones keep theirs."""
    def add(kind, dx, **attrs):
        n = nodes.new(kind)
        n.location = (at.x + dx, at.y - 160)
        for k, v in attrs.items():
            setattr(n, k, v)
        return n
    size = 1.0 / max(1, steps - 1)
    to_eye, half, snap, back = (add("ShaderNodeGamma", 200), add("ShaderNodeVectorMath", 400, operation="ADD"),
                                add("ShaderNodeVectorMath", 600, operation="SNAP"), add("ShaderNodeGamma", 800))
    to_eye.inputs["Gamma"].default_value = 1 / 2.2
    half.inputs[1].default_value = (size / 2,) * 3
    snap.inputs[1].default_value = (size,) * 3
    back.inputs["Gamma"].default_value = 2.2
    links.new(colour, to_eye.inputs["Color"])
    links.new(to_eye.outputs[0], half.inputs[0])
    links.new(half.outputs[0], snap.inputs[0])
    links.new(snap.outputs[0], back.inputs["Color"])
    return back.outputs[0]


def import_geometry(shot, shot_dir):
    abc = os.path.join(shot_dir, shot["alembic"])
    before = set(bpy.data.objects)
    # Alembic is Y-up; Blender's importer turns it Z-up. scale=0.01: cm -> m.
    bpy.ops.wm.alembic_import(filepath=abc, scale=convert.CM_TO_M, set_frame_range=False)
    for extra in shot.get("alembic_extra", []):          # instance copies (exporter.export_instance_copies)
        bpy.ops.wm.alembic_import(filepath=os.path.join(shot_dir, extra), scale=convert.CM_TO_M,
                                  set_frame_range=False)
    return [o for o in bpy.data.objects if o not in before]


def object_info(by_name, name):
    """shot.json's entry for a Blender object; a renamed instance copy (door_L.001) uses door_L's."""
    if name in by_name:
        return by_name[name]
    base, _, tail = name.rpartition(".")
    return by_name.get(base, {}) if base and tail.isdigit() else {}


def colour_copy(mat, rgb, name):
    """Copy of a look with the per-object 'Maya colour' attribute replaced by a fixed colour."""
    new = mat.copy()
    new.name = "%s__%s" % (mat.name, name)
    nodes, links = new.node_tree.nodes, new.node_tree.links
    for n in list(nodes):
        if n.type == "ATTRIBUTE" and n.attribute_name == tm.COLOR_ATTR:
            c = nodes.new("ShaderNodeRGB")
            c.outputs[0].default_value = (*rgb[:3], 1.0)
            c.location = n.location
            for link in list(n.outputs["Color"].links):
                links.new(c.outputs[0], link.to_socket)
            nodes.remove(n)
    return new


def assign_parts(ob, parts, mats, looks):
    """One material slot per Maya shading group; faces keep Maya's order through Alembic.

    Returns the look of the largest part, which drives the object's outline.
    """
    index = [0] * len(ob.data.polygons)
    sizes = []
    for slot, part in enumerate(parts):
        look = part.get("look", DEFAULT_LOOK)
        look = look if look in looks else DEFAULT_LOOK
        tag = "%s_%s" % (ob.name, part.get("material", slot))
        tex = part.get("texture")
        if texture_exists(tex):
            mat = textured_copy(mats[look], tex, tag, steps=lookdefs.normalize(looks[look])["texture_steps"])
        else:
            mat = colour_copy(mats[look], part.get("color", [0.8, 0.8, 0.8]), tag)
        ob.data.materials.append(mat)
        n = 0
        for a, b in part["faces"]:
            for f in range(a, min(b, len(index) - 1) + 1):
                index[f] = slot
                n += 1
        sizes.append((n, look))
        say("PART", ob.name, part.get("material", slot), look, n, "faces")
    ob.data.polygons.foreach_set("material_index", index)
    mark_same_look_seams(ob.data, index, [p.get("look", DEFAULT_LOOK) for p in parts])
    ob.data.update()
    return max(sizes)[1]


def mark_same_look_seams(me, index, part_looks):
    """Freestyle face marks where two parts with the same look meet (e.g. head and body skin).

    Freestyle inks every material boundary; between two skin materials that line is a seam,
    not a contour, so those faces are marked and the inner lineset skips them (as weld_groups does).
    """
    owner = {}
    for poly in me.polygons:
        for ek in poly.edge_keys:
            owner.setdefault(ek, []).append(poly.index)
    marks = [False] * len(me.polygons)
    n = 0
    for faces in owner.values():
        if len(faces) == 2:
            a, b = faces
            if index[a] != index[b] and part_looks[index[a]] == part_looks[index[b]]:
                marks[a] = marks[b] = True
                n += 1
    if not n:
        return
    if hasattr(me.polygons[0], "use_freestyle_mark"):        # Blender < 4.1
        for i, m in enumerate(marks):
            me.polygons[i].use_freestyle_mark = m
    else:
        attr = me.attributes.get("freestyle_face") or me.attributes.new("freestyle_face", "BOOLEAN", "FACE")
        attr.data.foreach_set("value", marks)
    say("SEAM", me.name, n, "same-look edges marked")


def add_smooth(ob, level):
    """Repeat Maya's smooth mesh preview: the Alembic holds the cage, as Maya stores it."""
    mod = ob.modifiers.new("MayaSmooth", "SUBSURF")
    mod.levels = mod.render_levels = level
    mod.boundary_smooth = "PRESERVE_CORNERS"           # Maya's default boundary rule
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))


def apply_looks(shot, imported, looks, outlines_on, hull=True):
    """Give every imported mesh its look. Returns the hull outlines to add once the camera exists:
    [(object, outline material, width in metres as the look sets it)] (see add_hulls)."""
    by_name = {o["name"]: o for o in shot["objects"]}
    hulls = []
    used = set()
    for ob in imported:
        if ob.type == "MESH":
            info = object_info(by_name, ob.name)
            used.add(info.get("look", DEFAULT_LOOK))
            used.update(p.get("look", DEFAULT_LOOK) for p in info.get("parts", []))
    used = {u if u in looks else DEFAULT_LOOK for u in used}
    mats = materials_for(sorted(used), looks,
                         light_levels(shot), shot.get("settings", {}).get("light_ref"))
    styled = StyledMaterials(mats, style_strength(shot.get("settings", {})))
    scale = shot.get("settings", {}).get("outline_scale", 1.0)
    report = []
    for ob in imported:
        if ob.type != "MESH":
            continue
        info = object_info(by_name, ob.name)
        look = info.get("look", DEFAULT_LOOK)
        if look not in looks:
            say("WARN unknown look", look, "on", ob.name, "-> using", DEFAULT_LOOK)
            look = DEFAULT_LOOK
        ob[tm.COLOR_ATTR] = info.get("color", [0.8, 0.8, 0.8])
        if looks[look].get("backdrop"):                  # the ground melts into the background
            ob[tm.COLOR_ATTR] = shot.get("settings", {}).get("background", [0.92, 0.91, 0.87])
        if looks[look].get("shadow") is False:           # clear glass lets the light in
            ob.visible_shadow = False
        if looks[look].get("ink") is False:              # small print, glowing marks: no ink lines
            no_ink = bpy.data.collections.get(tm.NO_INK) or bpy.data.collections.new(tm.NO_INK)
            if no_ink.name not in bpy.context.scene.collection.children:
                bpy.context.scene.collection.children.link(no_ink)
            no_ink.objects.link(ob)
        if info.get("mesh"):                             # letters with holes, see exporter.holed_mesh
            me = bpy.data.meshes.new(ob.name + "_holes")
            me.from_pydata([convert.axis(p) for p in info["mesh"]["points"]], [], info["mesh"]["triangles"])
            ob.data = me
        ob.data.materials.clear()
        parts = info.get("parts") or []
        own = styled.at(info.get("strength", 1.0))
        if parts:
            # one mesh, several Maya materials (e.g. a metal mask combined into a skin head)
            look = assign_parts(ob, parts, own, looks)
        else:
            mat = own[look]
            tex = info.get("texture")
            if texture_exists(tex):
                mat = textured_copy(mat, tex, ob.name, steps=lookdefs.normalize(looks[look])["texture_steps"])
            ob.data.materials.append(mat)
            # one material for every face (Alembic face sets would add more slots)
            for poly in ob.data.polygons:
                poly.material_index = 0
        if info.get("smooth"):
            add_smooth(ob, info["smooth"])
        o = lookdefs.normalize(looks[look])["outline"]
        width = (o.get("width_cm", 0) if o.get("enabled") else 0) * convert.CM_TO_M * scale
        if outlines_on and hull and width > 0:
            hulls.append((ob, mats.get(look + "__outline"), width))
        report.append((ob.name, look))
    for name, look in sorted(report):
        say("LOOK", name, look)
    missing = set(by_name) - {n for n, _ in report}
    for name in sorted(missing):
        say("WARN not found in Alembic:", name)
    return hulls


# The looks' hull widths were tuned on the demo shot, whose camera sees 2.5 m at the subject.
REFERENCE_VIEW_M = 2.5
HULL_MAX_SHARE = 0.08        # a hull is never thicker than this share of its own object's size


def add_hulls(scene, hulls):
    """Inverted-hull outlines, as thick on screen as in the demo shot whatever the scene's scale.

    A look's width is in centimetres for a life-size shot. A scale model (a 24 cm car filling the frame)
    would otherwise get shells 14x too thick: dark copies of panels standing off the car, and small
    parts such as emblems swallowed by a blob. So the width follows how much the camera sees, and is
    capped by the object's own size.
    """
    if not hulls:
        return
    from mathutils import Vector
    bpy.context.view_layer.update()
    scene.frame_set(scene.frame_start)
    k = view_height(scene) / REFERENCE_VIEW_M
    capped = 0
    for ob, mat, width in hulls:
        corners = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        size = max(max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3))
        w = width * k
        if size > 0 and w > size * HULL_MAX_SHARE:
            w = size * HULL_MAX_SHARE
            capped += 1
        tm.add_outline(ob, mat, w)
    say("HULLS", len(hulls), "scale %.3g" % k, "(%d thinned to fit small objects)" % capped if capped else "")


def weld_groups(shot, imported, hull):
    """Join objects tagged with the same weld group and merge their shared border vertices.

    A character split into pieces (MetaHuman body + head) otherwise gets an ink line along
    the seam, because Freestyle draws every open border. Only static meshes are joined: an
    object whose geometry is read from the Alembic cache (it deforms) would lose its animation.
    """
    import bmesh
    groups = {}
    meshes = {ob.name: ob for ob in imported if ob.type == "MESH"}
    for info in shot["objects"]:
        g = info.get("weld")
        if g and info["name"] in meshes:
            groups.setdefault(g, []).append(meshes[info["name"]])
    for g, obs in sorted(groups.items()):
        if len(obs) < 2:
            continue
        if hull or any(m.type == "MESH_SEQUENCE_CACHE" for ob in obs for m in ob.modifiers):
            say("WARN weld group", g, "skipped (deforming mesh or hull outlines)")
            continue
        target = obs[0]
        names = "+".join(o.name for o in obs[1:])          # read before join removes them
        with bpy.context.temp_override(active_object=target, selected_editable_objects=obs,
                                       selected_objects=obs, object=target):
            bpy.ops.object.join()
        bm = bmesh.new()
        bm.from_mesh(target.data)
        border = [v for v in bm.verts if v.is_boundary]
        pairs = bmesh.ops.find_doubles(bm, verts=border, dist=1e-3)["targetmap"]   # object units (cm)
        kept = set(pairs.values())
        bmesh.ops.weld_verts(bm, targetmap=pairs)
        merged = len(pairs)
        seam = {f.index for v in kept if v.is_valid for f in v.link_faces}
        bm.to_mesh(target.data)
        bm.free()
        # The pieces keep their own materials, so the seam is now a material boundary.
        # Mark its faces; the inner ink lines skip marked faces (see setup_ink_lines).
        me = target.data
        if hasattr(me.polygons[0], "use_freestyle_mark"):        # Blender < 4.1
            for i in seam:
                me.polygons[i].use_freestyle_mark = True
        else:                                                    # a face attribute since 4.1
            attr = me.attributes.get("freestyle_face") or me.attributes.new("freestyle_face", "BOOLEAN", "FACE")
            marks = [False] * len(me.polygons)
            for i in seam:
                marks[i] = True
            attr.data.foreach_set("value", marks)
        me.update()
        say("WELD", g, names, "into", target.name, merged, "verts")


def key_matrix(ob, rows, frame):
    ob.matrix_world = Matrix(rows)
    ob.keyframe_insert("location", frame=frame)
    ob.keyframe_insert("rotation_euler", frame=frame)
    if any(abs(s - 1.0) > 1e-5 for s in ob.scale):          # area lights are sized by their scale
        ob.keyframe_insert("scale", frame=frame)


def build_camera(shot):
    c = shot["camera"]
    w, h = shot["resolution"]
    data = bpy.data.cameras.new(c["name"])
    cam = bpy.data.objects.new(c["name"], data)
    bpy.context.scene.collection.objects.link(cam)
    film = convert.film(c, w, h)     # squeeze, camera scale, post scale, film offset/translate, ortho
    data.sensor_fit = film["sensor_fit"]
    data.sensor_width = film["sensor_width"]
    data.sensor_height = film["sensor_height"]
    data.shift_x, data.shift_y = film["shift_x"], film["shift_y"]
    if "ortho_scale" in film:
        data.type = "ORTHO"
        data.ortho_scale = film["ortho_scale"]
    scene = bpy.context.scene
    scene.render.pixel_aspect_x, scene.render.pixel_aspect_y = convert.pixel_aspect(w, h, c.get("device_aspect"))
    data.clip_start, data.clip_end = convert.clip(c["near"], c["far"])
    for f, v in sorted(c["frames"].items(), key=lambda kv: int(kv[0])):
        key_matrix(cam, convert.matrix(v["matrix"]), int(f))
        data.lens = v["focal"]
        data.keyframe_insert("lens", frame=int(f))
    bpy.context.scene.camera = cam
    return cam


def spot_cone(cone_deg, penumbra_deg):
    """Maya cone + penumbra -> Blender (spot_size rad, spot_blend).
    Positive penumbra fades outward past the cone edge, negative fades inward."""
    if penumbra_deg >= 0:
        size = cone_deg + 2 * penumbra_deg
        blend = (2 * penumbra_deg / size) if size > 0 else 0.0
    else:
        size = cone_deg
        blend = (2 * -penumbra_deg / size) if size > 0 else 0.0
    return math.radians(max(1.0, min(size, 180.0))), max(0.0, min(blend, 1.0))


class StyledMaterials(object):
    """The shot's look materials at any style strength. Objects can differ, so each strength in use
    gets its own copy of a look: object strength x scene strength."""

    def __init__(self, mats, scene_strength):
        self.mats, self.scene, self.made = mats, scene_strength, {}

    def at(self, object_strength):
        k = round(max(0.0, min(1.0, self.scene * float(object_strength))), 2)
        if k >= 1.0:
            return self.mats
        if k not in self.made:
            self.made[k] = _Strength(self.mats, k)
        return self.made[k]


class _Strength(dict):
    def __init__(self, mats, k):
        super().__init__()
        self.mats, self.k = mats, k

    def __missing__(self, look):
        mat = self.mats[look].copy()
        mat.name = "%s@%d%%" % (look, round(self.k * 100))
        tm.apply_strength(mat, self.k)
        self[look] = mat
        return mat


def light_levels(shot):
    """{frame: (directional, ambient)} total intensity as luminance, or None when the shot also has
    point, spot or area lights: those fall off across a surface, so there is no one level to use."""
    lights = shot.get("lights", [])
    if not any(L["type"] == "directional" for L in lights) or \
            any(L["type"] not in ("directional", "ambient") for L in lights):
        return None
    levels = {}
    for f in sorted({f for L in lights for f in L["frames"]}, key=int):
        total = {"directional": 0.0, "ambient": 0.0}
        for L in lights:
            v = L["frames"].get(f) or next(iter(L["frames"].values()))
            if v.get("visible", True):
                col = v.get("color", L["color"])
                total[L["type"]] += v["intensity"] * sum(c * w for c, w in zip(col, tm.LUMA))
        if not any(L["type"] == "ambient" for L in lights):      # the fixed fill set up in main()
            total["ambient"] = sum(c * w for c, w in zip(shot.get("settings", {}).get("ambient", [0.04, 0.04, 0.05]), tm.LUMA))
        levels[int(f)] = (total["directional"], total["ambient"])
    return levels


def _ambient_of(lights, frame):
    amb = [0.0, 0.0, 0.0]
    for L in lights:
        if L["type"] != "ambient":
            continue
        v = L["frames"].get(str(frame)) or next(iter(L["frames"].values()))
        if not v.get("visible", True):
            continue
        col = v.get("color", L["color"])
        amb = [a + c * v["intensity"] for a, c in zip(amb, col)]
    return amb


def subject_distance(position):
    """Distance in cm from a light to the shot's objects: the median over meshes of the nearest point of
    each one's bounding box. Lights without Maya's quadratic decay are matched at this distance."""
    from mathutils import Vector
    out = []
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        near = Vector([min(max(position[i], min(p[i] for p in pts)), max(p[i] for p in pts)) for i in range(3)])
        out.append((near - Vector(position)).length / convert.CM_TO_M)
    out.sort()
    return out[len(out) // 2] if out else 100.0


def light_power(L, v, kind, rows):
    """Blender power for one Maya point, spot or area light at one frame."""
    d = subject_distance([r[3] for r in rows[:3]])
    if kind != "AREA":
        return convert.point_power(v["intensity"], L.get("decay", 0), d)
    side = [math.sqrt(sum(rows[r][c] ** 2 for r in range(3))) for c in (0, 1)]          # the light's scale
    size = 1.0 if v.get("normalize", True) else 4.0 * side[0] * side[1]
    if L.get("renderer") == "arnold":
        return convert.arnold_area_power(v["intensity"], size)
    return convert.area_power(v["intensity"], L.get("decay", 0), d, size)


AMBIENT_KEYS = {}     # frame -> ambient fill colour, keyed onto the world after setup_world


def build_lights(shot):
    """Maya lights -> Blender lights. Every parameter is keyed per frame, so changes made in Maya
    (colour, intensity, shadows, softness, diffuse/specular, spot cone, visibility) show up here."""
    made = []
    lights = shot["lights"]
    frames = sorted({int(f) for L in lights for f in L["frames"]})
    AMBIENT_KEYS.clear()
    for f in frames:
        AMBIENT_KEYS[f] = _ambient_of(lights, f)
    for L in lights:
        if L["type"] == "ambient":
            continue
        kind = {"directional": "SUN", "point": "POINT", "spot": "SPOT", "area": "AREA"}.get(L["type"])
        if kind is None:
            say("WARN skipped light", L["name"], L["type"])
            continue
        data = bpy.data.lights.new(L["name"], kind)
        tm.toon_light(data)
        if kind == "AREA":
            data.shape = "SQUARE"
            data.size = 2.0 * convert.CM_TO_M        # Maya area light: 2x2 units, sized by its scale
        ob = bpy.data.objects.new(L["name"], data)
        bpy.context.scene.collection.objects.link(ob)
        for f, v in sorted(L["frames"].items(), key=lambda kv: int(kv[0])):
            f = int(f)
            key_matrix(ob, convert.matrix(v["matrix"]), f)
            data.color = v.get("color", L["color"])
            data.keyframe_insert("color", frame=f)
            if kind == "SUN":
                data.energy = convert.sun_strength(v["intensity"])
            else:
                data.energy = light_power(L, v, kind, convert.matrix(v["matrix"]))
            data.keyframe_insert("energy", frame=f)
            if "emit_diffuse" in v:
                data.diffuse_factor = 1.0 if v["emit_diffuse"] else 0.0
                data.specular_factor = 1.0 if v.get("emit_specular", True) else 0.0
                data.keyframe_insert("diffuse_factor", frame=f)
                data.keyframe_insert("specular_factor", frame=f)
            if "shadows" in v:
                data.use_shadow = v["shadows"]
                data.keyframe_insert("use_shadow", frame=f)
            if kind == "SUN" and "light_angle_deg" in v:
                data.angle = math.radians(max(0.0, v["light_angle_deg"]))
                data.keyframe_insert("angle", frame=f)
            if kind in ("POINT", "SPOT") and "light_radius" in v:
                data.shadow_soft_size = max(0.0, v["light_radius"]) * convert.CM_TO_M
                data.keyframe_insert("shadow_soft_size", frame=f)
            if kind == "SPOT":
                data.spot_size, data.spot_blend = spot_cone(v.get("cone_deg", L.get("cone_deg", 40)),
                                                            v.get("penumbra_deg", L.get("penumbra_deg", 0)))
                data.keyframe_insert("spot_size", frame=f)
                data.keyframe_insert("spot_blend", frame=f)
            ob.hide_render = not v.get("visible", True)
            ob.keyframe_insert("hide_render", frame=f)
        made.append(ob)
        first = L["frames"][min(L["frames"], key=int)]
        say("LIGHT", L["name"], kind, "intensity %.3g" % first["intensity"],
            "color", [round(c, 3) for c in first.get("color", L["color"])],
            "shadows", first.get("shadows", "default"))
    if not made:
        say("WARN no lights in shot: adding a default sun")
        data = bpy.data.lights.new("default_sun", "SUN")
        data.energy = math.pi
        tm.toon_light(data)
        ob = bpy.data.objects.new("default_sun", data)
        ob.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
        bpy.context.scene.collection.objects.link(ob)
    return AMBIENT_KEYS[frames[0]] if frames else [0.0, 0.0, 0.0]


def key_ambient(scene):
    """Key the world's ambient fill per frame when the Maya ambient light changes over the shot."""
    vals = list(AMBIENT_KEYS.values())
    if len(vals) < 2 or all(v == vals[0] for v in vals):
        return
    node = scene.world.node_tree.nodes.get("ToonAmbient")
    if node is None:
        return
    for f, amb in AMBIENT_KEYS.items():
        node.inputs["Color"].default_value = (*amb, 1)
        node.inputs["Color"].keyframe_insert("default_value", frame=f)


class DeformBaker(object):
    """Give Freestyle a plain mesh for every deforming Alembic object.

    Deforming meshes (skinned, blendshapes) are read by a Mesh Sequence Cache
    modifier. EEVEE shades them correctly, but Freestyle drew their lines from
    stale geometry (a ghost outline from another pose). So on each frame we
    evaluate the cache into an ordinary mesh, swap it in, and switch the cache
    off. Objects that only move (no cache modifier) are left alone.
    """

    def __init__(self, scene):
        self.scene = scene
        self.items = []
        for ob in scene.objects:
            if ob.type != "MESH":
                continue
            cache = next((m for m in ob.modifiers if m.type == "MESH_SEQUENCE_CACHE"), None)
            if cache:
                self.items.append((ob, cache, ob.data))
        if self.items:
            say("DEFORMING", len(self.items), "object(s) baked per frame for ink lines")

    def bake(self):
        for ob, cache, source in self.items:
            # evaluate the original cache-driven mesh, without outlines
            old = ob.data
            ob.data = source
            cache.show_viewport = True
            cache.show_render = True
            hull = [m for m in ob.modifiers if m.type == "SOLIDIFY"]
            smooth = [m for m in ob.modifiers if m.type == "SUBSURF"]      # baked in, so off afterwards
            for m in smooth:
                m.show_viewport = True
            for m in hull:
                m.show_viewport = False
            dg = bpy.context.evaluated_depsgraph_get()
            dg.update()
            baked = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True,
                                                    depsgraph=dg)
            ob.data = baked
            cache.show_viewport = False
            cache.show_render = False
            for m in smooth:
                m.show_viewport = m.show_render = False
            for m in hull:
                m.show_viewport = True
            if old is not source:
                bpy.data.meshes.remove(old)
        bpy.context.view_layer.update()


def ink_key(shot, args):
    """Changes whenever the ink lines could: everything in the shot but the lights and the print effects."""
    import hashlib
    part = {k: v for k, v in shot.items() if k not in ("lights", "lights_updated", "exported", "maya_scene")}
    part["settings"] = {k: v for k, v in shot.get("settings", {}).items() if k not in (
        "background", "ambient", "light_ref", "samples", "misregister_px", "offset_by_depth", "paper", "dots_on",
        "on_twos", "transparent", "layers", "shadows", "color_depth", "gpu_backend", "gpu_device", "threads",
        "file_format", "quality", "exr_codec", "tiff_codec", "output")}
    files = [os.path.join(os.path.dirname(args["shot"]), a) for a in [shot["alembic"]] + shot.get("alembic_extra", [])]
    files.append(shot.get("looks_file") or os.path.join(HERE, "looks.json"))
    stamps = [(os.path.getsize(p), os.path.getmtime(p)) for p in files if os.path.isfile(p)]
    text = json.dumps([INK_VERSION, part, stamps, args["preview"]], sort_keys=True)
    return hashlib.md5(text.encode("utf-8")).hexdigest()


INK_VERSION = 1
LAYER_FILES = ("colour.%04d.png", "ink.%04d.png", "mattes.%04d.png", "distance.%04d.exr")


def subject_depth(scene):
    """Distance from the camera to the subject: the median over meshes whose middle is in the picture."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    cam, inside, every = scene.camera, [], []
    for ob in scene.objects:
        if ob.type == "MESH":
            mid = ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box), Vector()) / 8)
            v = world_to_camera_view(scene, cam, mid)
            if v.z > 0:
                every.append(v.z)
                if 0 < v.x < 1 and 0 < v.y < 1:
                    inside.append(v.z)
    found = sorted(inside or every)
    return found[len(found) // 2] if found else 5.0


def view_height(scene):
    """Height in Blender units that the camera sees at the subject."""
    frame = scene.camera.data.view_frame(scene=scene)
    up = max(c.y for c in frame) - min(c.y for c in frame)
    return up / abs(frame[0].z) * subject_depth(scene)


def main():
    args = parse_args()
    t0 = time.time()
    with open(args["shot"]) as f:
        shot = json.load(f)
    shot_dir = os.path.dirname(args["shot"])
    st = shot.get("settings", {})
    state = os.path.join(shot_dir, "render.json")       # a resumed render keeps the quality it started with
    if args["resume"] and os.path.isfile(state):
        with open(state) as f:
            args["preview"] = json.load(f).get("preview", False)
    elif not args["no_render"]:
        with open(state, "w") as f:
            json.dump({"preview": args["preview"]}, f)
    looks = load_looks(shot.get("looks_file") or None)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = int(round(shot.get("fps", 24)))

    imported = import_geometry(shot, shot_dir)
    say("IMPORTED", len(imported), "objects")
    line_mode = st.get("line_mode", "ink")       # ink | hull | both
    hulls = apply_looks(shot, imported, looks, st.get("outlines", True), hull=line_mode in ("hull", "both"))
    weld_groups(shot, imported, hull=line_mode in ("hull", "both"))
    build_camera(shot)
    scene.frame_start, scene.frame_end = shot["frame_start"], shot["frame_end"]
    add_hulls(scene, hulls)
    ambient = build_lights(shot)
    if not any(ambient):
        ambient = st.get("ambient", [0.04, 0.04, 0.05])

    w, h = shot["resolution"]
    # Line and print sizes are pixels at reference_height, so a small test matches the big final.
    print_scale = h / float(st["reference_height"]) if st.get("reference_height") else 1.0
    strength = style_strength(st)
    samples = 4 if args["preview"] else st.get("samples", 16)
    tm.setup_render(scene, w, h, samples=samples, transparent=st.get("transparent", False))
    apply_render_options(scene, st, preview=args["preview"])
    if args["preview"]:
        scene.render.resolution_percentage = 50
    tm.setup_world(scene, st.get("background", [0.92, 0.91, 0.87]), ambient)
    if any(AMBIENT_KEYS.get(f, [0]) != [0.0, 0.0, 0.0] for f in AMBIENT_KEYS):
        key_ambient(scene)
    if st.get("outlines", True) and line_mode in ("ink", "both"):
        px = max(1.0, st.get("line_px", 2.6) * print_scale * (0.6 + 0.4 * strength)) * st.get("outline_scale", 1.0)
        tm.setup_ink_lines(scene, bpy.context.view_layer, color=st.get("line_color", [0.07, 0.05, 0.09]),
                           outer_px=px, inner_px=px * 0.5)
        say("LINES ink", px)

    if args["frame"] is not None:
        frames = [args["frame"]]
    else:
        frames = list(range(shot["frame_start"], shot["frame_end"] + 1))
    scene.frame_start, scene.frame_end = shot["frame_start"], shot["frame_end"]

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(shot_dir, "toon_shot.blend"))
    say("SETUP", "%.1fs" % (time.time() - t0))
    if args["no_render"]:
        return

    # normpath: "frames/toon.####.png" joined on Windows gave "...\shot\frames/toon.0040.png", a path
    # that never equals the one Maya builds, so the panel did not recognise its own frames
    pattern = os.path.normpath(os.path.join(shot_dir, shot.get("output", "frames/toon.####.png")))
    os.makedirs(os.path.dirname(pattern), exist_ok=True)
    say("TOTAL", len(frames))
    baker = DeformBaker(scene) if scene.render.use_freestyle else None
    ink = None
    if scene.render.use_freestyle:
        ink = finish.InkLayer(scene, bpy.context.view_layer, os.path.join(shot_dir, "lines"), ink_key(shot, args))
    tm.set_aspect(float(w) / float(h))
    if st.get("dots_on") == "surface":
        scene.frame_set(shot["frame_start"])
        tm.stick_to_surface(view_height(scene))
    shift = int(st.get("misregister_px", 0))
    if shift:
        shift = int(round(shift * print_scale * strength)) if strength < 1.0 else \
            max(1, int(round(shift * print_scale)))
    if args["preview"]:
        shift = shift // 2
    on_twos = st.get("on_twos", False) and len(frames) > 1
    by_depth = bool(shift and st.get("offset_by_depth"))
    grain = max(0.0, min(1.0, float(st.get("paper", 0)))) * min(1.0, strength)
    layers = os.path.join(shot_dir, "layers") if st.get("layers") else None
    if layers:
        os.makedirs(layers, exist_ok=True)
        with open(os.path.join(layers, "mattes.json"), "w") as fh:
            json.dump(finish.matte_colours(scene.objects), fh, indent=1)
    exported = os.path.getmtime(args["shot"])
    last = None
    for i, f in enumerate(frames):
        path = pattern.replace("####", "%04d" % f)
        # frames are made under another name, so a file in frames/ is always a finished frame
        part = os.path.join(shot_dir, "unfinished.%04d.png" % f)
        if args["resume"] and os.path.isfile(path) and os.path.getmtime(path) >= exported:
            last = path
            say("FRAME", f, i + 1, len(frames), path)
            continue
        if on_twos and (f - frames[0]) % 2 == 1 and last:
            # animate "on twos": hold the previous drawing for a second frame
            shutil.copyfile(last, part)
            if os.path.isfile(preview_path(last)):
                shutil.copyfile(preview_path(last), preview_path(path))
            for name in LAYER_FILES if layers else ():           # held frames have layers too: no gaps
                held = os.path.join(layers, name % (f - 1))
                if os.path.isfile(held):
                    shutil.copyfile(held, os.path.join(layers, name % f))
            os.replace(part, path)
            say("FRAME", f, i + 1, len(frames), path)
            continue
        scene.frame_set(f)
        if baker:
            baker.bake()
        scene.render.filepath = part
        bpy.ops.render.render(write_still=True)
        if layers:
            shutil.copyfile(part, os.path.join(layers, "colour.%04d.png" % f))
            finish.matte_pass(scene, bpy.context.view_layer, os.path.join(layers, "mattes.%04d.png" % f))
        lines = None
        if ink:
            say("INK", f, "reused" if ink.cached(f) else "drawn")
            lines = ink.get(f)
            if layers:
                shutil.copyfile(ink.path(f), os.path.join(layers, "ink.%04d.png" % f))
        far = focus = None
        if layers or by_depth:
            far = finish.distance_pass(scene, bpy.context.view_layer,
                                       os.path.join(layers or shot_dir, "distance.%04d.exr" % f), keep=bool(layers))
        if by_depth:
            focus = shot["camera"]["frames"].get(str(f), {}).get("focus", 0) * convert.CM_TO_M or subject_depth(scene)
        finish.finish(part, lines, shift, far if by_depth else None, focus, grain, alpha=st.get("transparent", False))
        deliver(scene, st, part, path)
        last = path
        say("FRAME", f, i + 1, len(frames), path)
    say("DONE", "%.1fs" % (time.time() - t0))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # make failures visible to Maya, then exit non-zero
        import traceback
        traceback.print_exc()
        say("ERROR", exc)
        sys.stdout.flush()
        os._exit(1)
