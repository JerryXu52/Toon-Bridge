"""Export a Maya shot for Blender: an Alembic cache plus shot.json.

Alembic carries the geometry and its animation (including skinned and
deforming meshes). Everything that has to be converted exactly - camera,
lights, look names, colours - goes into shot.json as raw Maya values, and
blender/render.py converts them with toon_bridge/convert.py. Keeping the
conversion in one small, tested file is what makes the lighting match.
"""
import datetime
import json
import os

import maya.cmds as cmds

from . import looks as looks_mod

LIGHT_TYPES = {
    "directionalLight": "directional",
    "pointLight": "point",
    "spotLight": "spot",
    "areaLight": "area",
    "ambientLight": "ambient",
    "aiAreaLight": "area",           # Arnold; the types exist only while its plug-in is loaded
    "aiSkyDomeLight": "ambient",
}


def light_shapes():
    """Every light in the scene that can be converted, Arnold's included."""
    found = cmds.ls(lights=True, long=True) or []
    known = set(cmds.allNodeTypes())
    for kind in ("aiAreaLight", "aiSkyDomeLight"):
        if kind in known:
            found += [s for s in cmds.ls(type=kind, long=True) or [] if s not in found]
    return found


def unread_lights():
    """Lights that will not be converted: unsupported types, or Arnold lights without its plug-in."""
    out = []
    for shape in cmds.ls(lights=True, long=True) or []:
        if cmds.nodeType(shape) not in LIGHT_TYPES:
            out.append(cmds.listRelatives(shape, parent=True, fullPath=True)[0])
    for node in cmds.ls(type="unknownDag", long=True) or []:
        if "Light" in (cmds.unknownNode(node, query=True, realClassName=True) or ""):
            out.append(node)
    return out

DEFAULT_SETTINGS = {
    "outlines": True,
    "transparent": False,
    "samples": 16,
    "background": [0.92, 0.91, 0.87],
    "ambient": [0.04, 0.04, 0.05],
    "outline_scale": 1.0,
    "line_mode": "ink",          # ink = Freestyle 2D lines, hull = inverted hull, both
    "line_px": 3.2,
    "line_color": [0.05, 0.03, 0.07],
    "misregister_px": 0,         # pop art: offset red/blue print plates by N pixels
    "offset_by_depth": False,    # the offset is zero at the focus and grows with distance from it
    "paper": 0.0,                # 0..1: paper fibres and flecks
    "dots_on": "screen",         # dots and hatching stay on the "screen" (print) or on the "surface"
    "layers": False,             # also write colour, distance and object mattes for compositing
    "reference_height": 0,       # image height the pixel sizes are meant for; 0 = use them as they are
    "style_strength": 1.0,       # 1 = the full style, 0 = plain two-tone cel (toon_materials.apply_strength)
    "on_twos": False,            # pop art: hold each rendered frame for two frames
}


def short_name(node):
    return node.split("|")[-1].split(":")[-1]


def default_shot_dir():
    scene = cmds.file(query=True, sceneName=True)
    if scene:
        base = os.path.splitext(os.path.basename(scene))[0]
        root = os.path.join(os.path.dirname(scene), "toon_bridge")
    else:
        base = "untitled"
        root = os.path.join(os.path.expanduser("~"), "toon_bridge")
    return os.path.join(root, base)


def render_cameras():
    """Cameras worth rendering: non-startup cameras first, then persp."""
    cams = []
    for shape in cmds.ls(type="camera", long=True) or []:
        t = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        if not cmds.camera(shape, query=True, startupCamera=True):
            cams.append(t)
    persp = cmds.ls("|persp", long=True)
    return cams + persp


def _shape(transform, kind=None):
    shapes = cmds.listRelatives(transform, shapes=True, fullPath=True, type=kind) or []
    return shapes[0] if shapes else None


def _resolution():
    return [cmds.getAttr("defaultResolution.width"), cmds.getAttr("defaultResolution.height")]


def _fps():
    unit = cmds.currentUnit(query=True, time=True)
    table = {"game": 15, "film": 24, "pal": 25, "ntsc": 30, "show": 48, "palf": 50, "ntscf": 60}
    if unit in table:
        return table[unit]
    if unit.endswith("fps"):
        return float(unit[:-3])
    return 24


def camera_data(cam, frames):
    shape = _shape(cam, "camera")
    data = {
        "name": short_name(cam),
        "h_aperture": cmds.getAttr(shape + ".horizontalFilmAperture"),
        "v_aperture": cmds.getAttr(shape + ".verticalFilmAperture"),
        "film_fit": cmds.getAttr(shape + ".filmFit"),
        "near": cmds.getAttr(shape + ".nearClipPlane"),
        "far": cmds.getAttr(shape + ".farClipPlane"),
        # the rest of the film settings that move or stretch the picture (convert.film)
        "squeeze": cmds.getAttr(shape + ".lensSqueezeRatio"),
        "camera_scale": cmds.getAttr(shape + ".cameraScale"),
        "post_scale": cmds.getAttr(shape + ".postScale"),
        "film_offset": [cmds.getAttr(shape + ".horizontalFilmOffset"), cmds.getAttr(shape + ".verticalFilmOffset")],
        "film_translate": [cmds.getAttr(shape + ".filmTranslateH"), cmds.getAttr(shape + ".filmTranslateV")],
        "ortho": bool(cmds.getAttr(shape + ".orthographic")),
        "ortho_width": cmds.getAttr(shape + ".orthographicWidth"),
        "device_aspect": cmds.getAttr("defaultResolution.deviceAspectRatio"),
        "frames": {},
    }
    for f in frames:
        data["frames"][str(f)] = {
            "matrix": cmds.getAttr(cam + ".worldMatrix[0]", time=f),
            "focal": cmds.getAttr(shape + ".focalLength", time=f),
        }
        if cmds.getAttr(shape + ".depthOfField", time=f):          # where the colour offset is zero
            data["frames"][str(f)]["focus"] = cmds.getAttr(shape + ".focusDistance", time=f)
    return data


def _visible_at(node, f):
    """Visibility of a DAG node and all its parents at frame f."""
    parts = node.split("|")
    for i in range(2, len(parts) + 1):
        n = "|".join(parts[:i])
        if cmds.attributeQuery("visibility", node=n, exists=True) and not cmds.getAttr(n + ".visibility", time=f):
            return False
    return True


def _exposure(shape, f):
    """2^exposure for Arnold lights, and for Maya lights when Arnold is the scene's renderer."""
    arnold = cmds.nodeType(shape).startswith("ai")
    attr = "exposure" if arnold else "aiExposure"
    if not cmds.attributeQuery(attr, node=shape, exists=True):
        return 1.0
    if not arnold and cmds.getAttr("defaultRenderGlobals.currentRenderer") != "arnold":
        return 1.0
    return 2.0 ** cmds.getAttr(shape + "." + attr, time=f)


def _light_frame(shape, t, kind, f):
    """Every light parameter that changes the Blender render, at frame f (raw Maya values)."""
    g = lambda a: cmds.getAttr(shape + "." + a, time=f)
    has = lambda a: cmds.attributeQuery(a, node=shape, exists=True)
    v = {
        "matrix": cmds.getAttr(t + ".worldMatrix[0]", time=f),
        "intensity": g("intensity") * _exposure(shape, f),
        "color": list(g("color")[0]),
        "visible": _visible_at(shape, f),
    }
    if kind != "ambient":
        v["emit_diffuse"] = bool(g("emitDiffuse")) if has("emitDiffuse") else True
        v["emit_specular"] = bool(g("emitSpecular")) if has("emitSpecular") else True
        v["shadows"] = bool(g("aiCastShadows")) if has("aiCastShadows") and cmds.nodeType(shape).startswith("ai") else bool((has("useRayTraceShadows") and g("useRayTraceShadows")) or
                            (has("useDepthMapShadows") and g("useDepthMapShadows")))
        v["shadow_color"] = list(g("shadColor")[0]) if has("shadColor") else [0.0, 0.0, 0.0]
    if kind == "directional" and has("lightAngle"):
        v["light_angle_deg"] = g("lightAngle")
    if kind in ("point", "spot") and has("lightRadius"):
        v["light_radius"] = g("lightRadius")
    if kind == "spot":
        v["cone_deg"] = g("coneAngle")
        v["penumbra_deg"] = g("penumbraAngle")
        v["dropoff"] = g("dropoff")
    if kind == "area":
        v["normalize"] = bool(g("normalize")) if has("normalize") else False
    if kind == "ambient" and has("ambientShade"):
        v["ambient_shade"] = g("ambientShade")
    return v


def light_data(frames):
    """Lights for shot.json. Every render-relevant parameter is sampled per frame, so a change made
    in Maya (by hand or animated) reaches Blender. Lights hidden on every frame are left out."""
    out = []
    for shape in light_shapes():
        kind = LIGHT_TYPES.get(cmds.nodeType(shape))
        t = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        if kind is None:
            continue
        per = {str(f): _light_frame(shape, t, kind, f) for f in frames}
        if not any(v["visible"] for v in per.values()):
            continue
        first = per[str(frames[0])]
        L = {
            "name": short_name(t),
            "type": kind,
            "color": first["color"],          # kept for older readers; per-frame values win
            "frames": per,
        }
        if kind in ("point", "spot", "area") and cmds.objExists(shape + ".decayRate"):
            L["decay"] = cmds.getAttr(shape + ".decayRate")
        if cmds.nodeType(shape).startswith("ai"):
            L["renderer"] = "arnold"
        if kind == "spot":
            L["cone_deg"] = first["cone_deg"]
            L["penumbra_deg"] = first["penumbra_deg"]
        out.append(L)
    return out


LIGHT_REF_ATTR = "defaultRenderGlobals.toonLightRef"
LUMA = (0.2126, 0.7152, 0.0722)


def light_level():
    """(directional, ambient) total light intensity now, as luminance; visible lights only."""
    f = cmds.currentTime(query=True)
    total = {"directional": 0.0, "ambient": 0.0}
    for L in light_data([int(f)]):
        v = L["frames"][str(int(f))]
        if L["type"] in total and v["visible"]:
            total[L["type"]] += v["intensity"] * sum(c * w for c, w in zip(v["color"], LUMA))
    return total["directional"], total["ambient"] or sum(c * w for c, w in zip(DEFAULT_SETTINGS["ambient"], LUMA))


def set_light_ref(level=None):
    """Call the current light intensity normal: looks print their own colours at this level, and
    brighter or darker lights brighten or darken the render from here."""
    if not cmds.objExists(LIGHT_REF_ATTR):
        cmds.addAttr("defaultRenderGlobals", longName="toonLightRef", dataType="string")
    cmds.setAttr(LIGHT_REF_ATTR, json.dumps(list(level or light_level())), type="string")


def light_ref():
    """The scene's normal light level; the first render records the one it starts with."""
    text = cmds.getAttr(LIGHT_REF_ATTR) if cmds.objExists(LIGHT_REF_ATTR) else ""
    if not text:
        if light_level()[0] <= 0.0:
            return None
        set_light_ref()
        text = cmds.getAttr(LIGHT_REF_ATTR)
    return json.loads(text)


def light_signature():
    """Cheap fingerprint of every light's current state (for live light sync)."""
    f = cmds.currentTime(q=True)
    sig = []
    for shape in light_shapes():
        kind = LIGHT_TYPES.get(cmds.nodeType(shape))
        if kind:
            t = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
            v = _light_frame(shape, t, kind, f)
            sig.append((shape, json.dumps(v, sort_keys=True, default=str)))
    sig.append(("strength", scene_strength()))          # live sync follows the style strength too
    sig.append(("normal", cmds.getAttr(LIGHT_REF_ATTR) if cmds.objExists(LIGHT_REF_ATTR) else ""))
    return tuple(sig)


def update_shot_lights(shot_json):
    """Rewrite only the lights of an exported shot (geometry and camera stay). Returns the path."""
    with open(shot_json) as fh:
        shot = json.load(fh)
    frames = list(range(int(shot["frame_start"]), int(shot["frame_end"]) + 1))
    shot["lights"] = light_data(frames)
    shot.setdefault("settings", {}).update(light_ref=light_ref(), style_strength=scene_strength())
    shot["lights_updated"] = datetime.datetime.now().isoformat(timespec="seconds")
    with open(shot_json, "w") as fh:
        json.dump(shot, fh, indent=1)
    return shot_json


BG_ATTR = "defaultRenderGlobals.toonBackground"


def scene_background():
    """The scene's toon background colour (saved with the scene), or None."""
    if cmds.objExists(BG_ATTR):
        return list(cmds.getAttr(BG_ATTR)[0])
    return None


STRENGTH_ATTR = "defaultRenderGlobals.toonStrength"


def scene_strength():
    """How strong the style is in this scene, 0..1 (saved with the scene)."""
    return cmds.getAttr(STRENGTH_ATTR) if cmds.objExists(STRENGTH_ATTR) else 1.0


def set_scene_strength(value):
    if not cmds.objExists(STRENGTH_ATTR):
        cmds.addAttr("defaultRenderGlobals", longName="toonStrength", attributeType="double",
                     minValue=0.0, maxValue=1.0, defaultValue=1.0)
    cmds.setAttr(STRENGTH_ATTR, max(0.0, min(1.0, value)))


def set_scene_background(rgb):
    if not cmds.objExists(BG_ATTR):
        cmds.addAttr("defaultRenderGlobals", longName="toonBackground", usedAsColor=True,
                     attributeType="float3")
        for ch in "RGB":
            cmds.addAttr("defaultRenderGlobals", longName="toonBackground" + ch,
                         attributeType="float", parent="toonBackground")
    cmds.setAttr(BG_ATTR, *rgb, type="float3")


# ---------------------------------------------------------------- render options
RENDER_ATTR = "defaultRenderGlobals.toonRender"
RENDER_DEFAULTS = {
    "size": "maya",          # "maya" = Maya's Render Settings, or [width, height]
    "percent": 100,          # scale of that size; lines and dots scale with it
    "samples": 16,           # EEVEE anti-aliasing samples
    "filter_px": 1.5,        # pixel filter: lower is sharper, higher is softer
    "shadows": 1.0,          # shadow map resolution scale (0.25 low .. 1 high)
    "motion_blur": False,
    "shutter": 0.5,          # in frames
    "file_format": "PNG",    # PNG | JPEG | TIFF | OPEN_EXR | WEBP (FORMATS)
    "color_depth": "8",      # bits per channel the format offers: PNG/TIFF 8 or 16, EXR 16 (half) or 32
    "quality": 90,           # JPEG and WebP
    "exr_codec": "ZIP",      # ZIP (lossless), PIZ (lossless, grainy pictures), DWAA (lossy, small), NONE
    "tiff_codec": "DEFLATE", # DEFLATE, LZW, NONE
    "output": "scene",       # "scene" (toon_bridge next to the scene), "project" (the Maya project's images), or a folder
    "gpu_backend": "auto",   # "auto" | "vulkan" | "opengl"
    "gpu_device": "",        # Vulkan device id from `blender --gpu-device help`; "" = Blender's choice
    "threads": 0,            # CPU threads for lines and scene set-up; 0 = all
}


# file_format -> (extension, bit depths offered, keeps transparency)
FORMATS = {
    "PNG": ("png", ["8", "16"], True),
    "JPEG": ("jpg", ["8"], False),
    "TIFF": ("tif", ["8", "16"], True),
    "OPEN_EXR": ("exr", ["16", "32"], True),
    "WEBP": ("webp", ["8"], True),
}
FRAME_PREFIX = "toon"


def frame_pattern(options=None):
    """Where frames go inside a shot folder, e.g. frames/toon.####.exr."""
    o = options or render_options()
    ext = FORMATS.get(o.get("file_format"), FORMATS["PNG"])[0]
    return "frames/%s.####.%s" % (FRAME_PREFIX, ext)


def project_images_dir():
    """The Maya project's images folder (Project Window > Images), or None without a project."""
    try:
        root = cmds.workspace(query=True, rootDirectory=True)
        rule = cmds.workspace(fileRuleEntry="images") or "images"
    except RuntimeError:
        return None
    if not root:
        return None
    return os.path.normpath(rule if os.path.isabs(rule) else os.path.join(root, rule))


def output_root(options=None):
    """The folder a render of this scene writes into (its shot.json, frames/, ...)."""
    o = options or render_options()
    where = o.get("output") or "scene"
    if where == "scene":
        return os.path.normpath(default_shot_dir())
    base = os.path.basename(default_shot_dir())          # the scene's name
    if where == "project":
        images = project_images_dir()
        return os.path.normpath(os.path.join(images, "toon_bridge", base)) if images else \
            os.path.normpath(default_shot_dir())
    return os.path.normpath(where)


def render_options():
    """The scene's render options (saved with the scene), filled in with the defaults."""
    out = dict(RENDER_DEFAULTS)
    text = cmds.getAttr(RENDER_ATTR) if cmds.objExists(RENDER_ATTR) else ""
    if text:
        try:
            out.update({k: v for k, v in json.loads(text).items() if k in RENDER_DEFAULTS})
        except ValueError:
            pass
    return out


def set_render_options(options):
    """Keep only what differs from the defaults, so new defaults reach old scenes."""
    if not cmds.objExists(RENDER_ATTR):
        cmds.addAttr("defaultRenderGlobals", longName="toonRender", dataType="string")
    diff = {k: v for k, v in (options or {}).items() if k in RENDER_DEFAULTS and RENDER_DEFAULTS[k] != v}
    cmds.setAttr(RENDER_ATTR, json.dumps(diff) if diff else "", type="string")


def output_size(options=None):
    """((width, height) before the percentage, (width, height) rendered). Rendered sizes are even,
    which H.264 video needs."""
    o = options or render_options()
    base = _resolution() if o.get("size", "maya") == "maya" else [int(v) for v in o["size"]]
    pct = max(1, int(o.get("percent", 100)))
    out = [max(2, int(round(v * pct / 100.0 / 2.0)) * 2) for v in base]
    return tuple(base), tuple(out)


def alembic_roots(transforms):
    """Drop transforms whose ancestor is already exported (it comes along)."""
    chosen = set(transforms)
    roots = []
    for t in transforms:
        parts = t.split("|")
        ancestors = {"|".join(parts[:i]) for i in range(2, len(parts))}
        if not ancestors & chosen:
            roots.append(t)
    return roots


def export_alembic(roots, start, end, path):
    if not cmds.pluginInfo("AbcExport", query=True, loaded=True):
        cmds.loadPlugin("AbcExport", quiet=True)
    # writeCreases: Maya crease edges reach Blender, where smoothed meshes are subdivided again
    job = "-frameRange %d %d -uvWrite -writeCreases -worldSpace -writeVisibility -stripNamespaces -dataFormat ogawa" % (start, end)
    for r in roots:
        job += " -root %s" % r
    job += ' -file "%s"' % path.replace("\\", "/")
    cmds.AbcExport(j=job)


def _unshared_root(path):
    """The nearest node on `path` that has only this one path: where an instance copy must be exported.

    Given |side_R|door_L, where door_L itself is shared by side_L and side_R, AbcExport writes it at
    side_L's place (its first path). Exported from side_R, which is not shared, the copy carries
    side_R's transform (the mirror) and lands where Maya shows it.
    """
    parts = path.split("|")
    for i in range(len(parts), 1, -1):
        node = "|".join(parts[:i])
        if len(cmds.ls(node, allPaths=True, long=True) or [node]) == 1:
            return node
    return path


def export_instance_copies(copies, start, end, shot_dir):
    """Write the instance copies to Alembic files of their own; returns the file names.

    They cannot go in scene.abc: a copy is often named like the mesh it repeats (the door_L under
    side_R, where side_R instances side_L), and the top level of one Alembic needs unique names.
    Each file only needs its own names unique, so copies fill as few files as that allows.
    Blender renames a clashing copy door_L.001; render.py finds its look by the name before the dot.
    """
    batches = []                      # [(names in the file, roots)]
    for root in alembic_roots(list(dict.fromkeys(_unshared_root(c) for c in copies))):
        name = short_name(root)
        free = next((b for b in batches if name not in b[0]), None)
        if free is None:
            free = (set(), [])
            batches.append(free)
        free[0].add(name)
        free[1].append(root)
    files = []
    for i, (_names, roots) in enumerate(batches, 1):
        name = "scene.instances%d.abc" % i
        export_alembic(roots, start, end, os.path.join(shot_dir, name))
        files.append(name)
    return files


def smooth_level(transform):
    """Subdivision level of Maya's smooth mesh preview (the 3 key) on this object, 0 if off."""
    shape = _shape(transform, "mesh")
    if not shape or not cmds.getAttr(shape + ".displaySmoothMesh"):
        return 0
    return min(3, int(cmds.getAttr(shape + ".smoothLevel")))


def holed_mesh(transform):
    """Triangles of a mesh whose faces have holes (Type tool letters: 8, 6, A), else None.

    Alembic has no faces with holes, so the hole would be filled in. Only still meshes:
    the points are read once, in object space, at the current frame.
    """
    from maya.api import OpenMaya as om
    shape = _shape(transform, "mesh")
    fn = om.MFnMesh(om.MSelectionList().add(shape).getDagPath(0))
    moving = [n for n in cmds.ls(cmds.listHistory(shape) or [], type="geometryFilter")
              if cmds.nodeType(n) not in ("shellDeformer", "vectorAdjust")]      # the Type tool's own
    if not len(fn.getHoles()) or moving:
        return None
    tris = list(fn.getTriangles()[1])
    return {"points": [[round(c, 6) for c in (p.x, p.y, p.z)] for p in fn.getPoints(om.MSpace.kObject)],
            "triangles": [tris[i:i + 3] for i in range(0, len(tris), 3)]}


def export_shot(camera, start, end, shot_dir=None, settings=None, objects=None, looks_file=None):
    """Write <shot_dir>/scene.abc and <shot_dir>/shot.json. Returns the json path."""
    shot_dir = shot_dir or default_shot_dir()
    os.makedirs(shot_dir, exist_ok=True)
    start, end = int(start), int(end)
    frames = list(range(start, end + 1))
    transforms = looks_mod.mesh_transforms(objects)
    if not transforms:
        raise RuntimeError("Nothing to export: no visible meshes.")

    abc = os.path.join(shot_dir, "scene.abc")
    roots = alembic_roots(transforms)
    export_alembic(roots, start, end, abc)
    copies = looks_mod.instance_copies(transforms)
    extra = export_instance_copies(copies, start, end, shot_dir)

    obj_info = []
    for t in transforms:
        obj_info.append({
            "name": short_name(t),
            "maya_path": t,
            "look": looks_mod.get_look(t) or looks_mod.DEFAULT_LOOK,
            "color": looks_mod.object_color(t),
            "texture": looks_mod.object_texture(t),
            "weld": looks_mod.get_weld_group(t),
            "smooth": smooth_level(t),
            "strength": looks_mod.get_strength(t),
        })
        holed = holed_mesh(t)
        if holed:
            obj_info[-1]["mesh"] = holed
        parts = looks_mod.material_parts(t)
        if parts:
            obj_info[-1]["parts"] = parts
    by_path = {o["maya_path"]: o for o in obj_info}
    for copy, original in copies.items():       # an instance looks like the mesh it repeats
        obj_info.append(dict(by_path[original], name=short_name(copy), maya_path=copy, instance_of=original))

    st = dict(DEFAULT_SETTINGS)
    bg = scene_background()
    if bg:
        st["background"] = bg
    st["style_strength"] = scene_strength()
    st["light_ref"] = light_ref()
    ropts = render_options()
    st.update(ropts)
    st.update(settings or {})
    base, size = output_size(ropts)
    if size != base and not st.get("reference_height"):
        st["reference_height"] = base[1]      # a 50% test keeps the final's line and dot sizes
    cam = camera_data(camera, frames)
    if ropts.get("size", "maya") != "maya":
        cam["device_aspect"] = size[0] / float(size[1])     # Maya's own aspect belongs to Maya's size
    shot = {
        "version": 1,
        "maya_scene": cmds.file(query=True, sceneName=True),
        "exported": datetime.datetime.now().isoformat(timespec="seconds"),
        "frame_start": start,
        "frame_end": end,
        "fps": _fps(),
        "resolution": list(size),
        "alembic": "scene.abc",
        "alembic_extra": extra,          # instance copies whose names clash with scene.abc's

        "output": frame_pattern(ropts),
        "camera": cam,
        "lights": light_data(frames),
        "objects": obj_info,
        "settings": st,
    }
    if looks_file:                 # the Look Editor previews unsaved looks from a temp file
        shot["looks_file"] = os.path.abspath(looks_file)
    path = os.path.join(shot_dir, "shot.json")
    with open(path, "w") as f:
        json.dump(shot, f, indent=1)
    return path
