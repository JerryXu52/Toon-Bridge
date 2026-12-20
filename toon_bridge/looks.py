"""Look tags on Maya objects, plus an optional toon preview in the viewport.

A look is stored on the mesh's transform as a string attribute `toonLook`.
Strings survive save/reload and referencing, and are easy to query.
"""
import json
import re
import os

import maya.cmds as cmds

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOKS_JSON = os.path.join(REPO, "blender", "looks.json")
LOOK_ATTR = "toonLook"
DEFAULT_LOOK = "toon_auto"
PREVIEW_ORIG_ATTR = "toonOrigSG"


def load_looks():
    with open(LOOKS_JSON) as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def mesh_transforms(nodes=None):
    """Transforms that own a visible, non-intermediate mesh (long names)."""
    if nodes:
        shapes = cmds.listRelatives(nodes, allDescendents=True, type="mesh", fullPath=True) or []
        shapes += cmds.ls(nodes, type="mesh", long=True) or []
    else:
        shapes = cmds.ls(type="mesh", long=True) or []
    shapes = [s for s in shapes if not cmds.getAttr(s + ".intermediateObject")]
    visible = set(cmds.ls(shapes, visible=True, long=True) or [])
    out = []
    for s in shapes:
        if s not in visible:
            continue
        t = cmds.listRelatives(s, parent=True, fullPath=True)[0]
        if t not in out:
            out.append(t)
    return out


def instance_copies(transforms):
    """The other visible places an instanced mesh appears: {copy's transform path: original transform}.

    mesh_transforms() lists each mesh once, under its first path, so a car half mirrored as an
    instance (scale -1) was never exported. The copies share the original's look and colours.
    """
    chosen, out = set(transforms), {}
    for t in transforms:
        shapes = cmds.listRelatives(t, shapes=True, noIntermediate=True, fullPath=True, type="mesh") or []
        if not shapes:
            continue
        paths = cmds.ls(shapes[0], allPaths=True, long=True) or []
        if len(paths) < 2:
            continue
        visible = set(cmds.ls(paths, visible=True, long=True) or [])
        for p in paths:
            copy = p.rsplit("|", 1)[0]
            if p in visible and copy not in chosen and copy not in out:
                out[copy] = t
    return out


def get_look(transform):
    if cmds.attributeQuery(LOOK_ATTR, node=transform, exists=True):
        return cmds.getAttr(transform + "." + LOOK_ATTR) or None
    return None


SOURCE_ATTR = "toonLookSource"     # "hand" | "style" | "auto": who picked the look


def assign(look, nodes=None, source="hand"):
    """Tag the selected (or given) meshes with `look`. Returns the transforms.

    `source` records who chose it, so switching styles can re-style everything
    except looks an artist picked by hand.
    """
    nodes = nodes or cmds.ls(selection=True, long=True)
    targets = mesh_transforms(nodes)
    for t in targets:
        for attr in (LOOK_ATTR, SOURCE_ATTR):
            if not cmds.attributeQuery(attr, node=t, exists=True):
                cmds.addAttr(t, longName=attr, dataType="string")
        cmds.setAttr(t + "." + LOOK_ATTR, look, type="string")
        cmds.setAttr(t + "." + SOURCE_ATTR, source, type="string")
    return targets


def get_source(transform):
    if cmds.attributeQuery(SOURCE_ATTR, node=transform, exists=True):
        return cmds.getAttr(transform + "." + SOURCE_ATTR) or "hand"
    return "hand" if get_look(transform) else None


def clear(nodes=None):
    nodes = nodes or cmds.ls(selection=True, long=True)
    targets = mesh_transforms(nodes)
    for t in targets:
        for attr in (LOOK_ATTR, SOURCE_ATTR):
            if cmds.attributeQuery(attr, node=t, exists=True):
                cmds.deleteAttr(t + "." + attr)
    return targets


OBJECT_STRENGTH_ATTR = "toonObjectStrength"


def set_strength(value, nodes=None):
    """Style strength (0..1) of the selected or given objects. On a group it covers everything inside
    that has no value of its own. It multiplies the scene's strength. value=None clears it."""
    done = []
    for t in cmds.ls(nodes or cmds.ls(selection=True, long=True), type="transform", long=True) or []:
        plug = t + "." + OBJECT_STRENGTH_ATTR
        has = cmds.attributeQuery(OBJECT_STRENGTH_ATTR, node=t, exists=True)
        if value is None:
            if has:
                cmds.deleteAttr(plug)
        else:
            if not has:
                cmds.addAttr(t, longName=OBJECT_STRENGTH_ATTR, attributeType="double", minValue=0.0,
                             maxValue=1.0, defaultValue=1.0)
            cmds.setAttr(plug, max(0.0, min(1.0, value)))
        done.append(t)
    return done


def get_strength(transform):
    """The object's own strength, or the nearest group's above it, else 1."""
    parts = transform.split("|")
    for i in range(len(parts), 1, -1):
        node = "|".join(parts[:i])
        if cmds.attributeQuery(OBJECT_STRENGTH_ATTR, node=node, exists=True):
            return cmds.getAttr(node + "." + OBJECT_STRENGTH_ATTR)
    return 1.0


def strengths(transforms):
    """get_strength for many objects at once: one scene query instead of one per object and parent."""
    owners = {}
    for node in cmds.ls("*." + OBJECT_STRENGTH_ATTR, objectsOnly=True, long=True, recursive=True) or []:
        owners[node] = cmds.getAttr(node + "." + OBJECT_STRENGTH_ATTR)
    out = {}
    for t in transforms:
        parts = t.split("|")
        out[t] = next((owners["|".join(parts[:i])] for i in range(len(parts), 1, -1)
                       if "|".join(parts[:i]) in owners), 1.0)
    return out


WELD_ATTR = "toonWeldGroup"        # objects sharing a group are joined in Blender, seams welded


def get_weld_group(transform):
    if cmds.attributeQuery(WELD_ATTR, node=transform, exists=True):
        return cmds.getAttr(transform + "." + WELD_ATTR) or None
    return None


def set_weld_group(group, nodes=None):
    """Tag meshes that are one surface split into pieces (e.g. a MetaHuman body and head).

    Blender joins each group and merges the vertices on their shared border, so the ink
    lines do not draw the seam. Pass group=None to clear. Returns the transforms.
    """
    targets = mesh_transforms(nodes or cmds.ls(selection=True, long=True))
    for t in targets:
        if group:
            if not cmds.attributeQuery(WELD_ATTR, node=t, exists=True):
                cmds.addAttr(t, longName=WELD_ATTR, dataType="string")
            cmds.setAttr(t + "." + WELD_ATTR, group, type="string")
        elif cmds.attributeQuery(WELD_ATTR, node=t, exists=True):
            cmds.deleteAttr(t + "." + WELD_ATTR)
    return targets


def objects_with_look(look):
    return [t for t in mesh_transforms() if get_look(t) == look]


def material_key(transform):
    """The Maya shaders an object is painted with (the viewport preview's stand-in is looked past)."""
    sgs = set()
    if cmds.attributeQuery(PREVIEW_ORIG_ATTR, node=transform, exists=True) and \
            cmds.getAttr(transform + "." + PREVIEW_ORIG_ATTR):
        sgs.add(cmds.getAttr(transform + "." + PREVIEW_ORIG_ATTR))
    else:
        for s in cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True) or []:
            sgs.update(cmds.listConnections(s, type="shadingEngine") or [])
    shaders = set()
    for sg in sgs:
        shaders.update(cmds.listConnections(sg + ".surfaceShader") or [sg])
    return tuple(sorted(shaders)) or None


def material_looks(transforms):
    """{material_key: {look: count}} over objects that have a look."""
    out = {}
    for t in transforms:
        look = get_look(t)
        key = material_key(t) if look else None
        if key:
            counts = out.setdefault(key, {})
            counts[look] = counts.get(look, 0) + 1
    return out


def common_look(counts):
    """The look most objects with one material use, or None."""
    if not counts:
        return None
    return max(sorted(counts), key=lambda k: counts[k])


def material_mismatches(transforms):
    """{transform: look} for objects whose look differs from the one their material's other parts use.

    Looks picked by hand or by a fix count first: a style's catch-all look on a new panel should
    follow the paint the artist chose, even when as many parts got the catch-all. Among those
    votes the most used look wins, and needs at least two parts unless the odd one came from a style."""
    tags = {t: get_look(t) for t in transforms}
    keys = {t: material_key(t) for t in transforms if tags[t]}
    src = {t: get_source(t) for t in keys}
    chosen, every = {}, {}
    for t, key in keys.items():
        if not key:
            continue
        for table in ([chosen, every] if src[t] != "style" else [every]):
            c = table.setdefault(key, {})
            c[tags[t]] = c.get(tags[t], 0) + 1
    out = {}
    for t, key in keys.items():
        votes = chosen.get(key) or every.get(key)
        if not votes or (len(votes) < 2 and tags[t] in votes):
            continue
        best = common_look(votes)
        if tags[t] == best:
            continue
        if src[t] == "style" and key in chosen:
            out[t] = best
        elif votes[best] >= 2 and votes[best] > votes.get(tags[t], 0):
            out[t] = best
    return out


# ---------------------------------------------------------------- colours
COLOR_ATTRS = {
    "standardSurface": ("baseColor", "base"),
    "aiStandardSurface": ("baseColor", "base"),
    "openPBRSurface": ("baseColor", "baseWeight"),
    "lambert": ("color", "diffuse"),
    "blinn": ("color", "diffuse"),
    "phong": ("color", "diffuse"),
    "phongE": ("color", "diffuse"),
    "rampShader": ("color[0].color_Color", None),
    "surfaceShader": ("outColor", None),
}


def shading_engine(transform):
    shapes = cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True) or []
    for s in shapes:
        sgs = cmds.listConnections(s, type="shadingEngine") or []
        if sgs:
            return sgs[0]
    return None


def object_color(transform):
    """The object's Maya shader colour (RGB 0-1). Textures fall back to grey.

    If the toon viewport preview is on, the original shader is read instead.
    """
    return sg_color(_object_sg(transform))


def _object_sg(transform):
    sg = None
    if cmds.attributeQuery(PREVIEW_ORIG_ATTR, node=transform, exists=True):
        sg = cmds.getAttr(transform + "." + PREVIEW_ORIG_ATTR) or None
    return sg or shading_engine(transform)


def sg_color(sg):
    """Colour of one shading group's shader (see object_color)."""
    if not sg:
        return [0.8, 0.8, 0.8]
    shaders = cmds.listConnections(sg + ".surfaceShader") or []
    if not shaders:
        return [0.8, 0.8, 0.8]
    shader = shaders[0]
    kind = cmds.nodeType(shader)
    color_attr, weight_attr = COLOR_ATTRS.get(kind, ("color", None))
    if not cmds.objExists(shader + "." + color_attr.split("[")[0]):
        return [0.8, 0.8, 0.8]
    if cmds.listConnections(shader + "." + color_attr, source=True, destination=False):
        return [0.8, 0.8, 0.8]    # textured: no single colour to send
    rgb = list(cmds.getAttr(shader + "." + color_attr)[0])
    if kind in ("lambert", "blinn", "phong", "phongE"):
        weight = 1.0    # Maya's diffuse weight mostly darkens; keep the picked colour
    elif weight_attr and cmds.objExists(shader + "." + weight_attr):
        weight = cmds.getAttr(shader + "." + weight_attr)
        weight = 1.0 if weight <= 0 else min(1.0, weight / 0.8)
    else:
        weight = 1.0
    return [max(0.0, min(1.0, c * weight)) for c in rgb]


def _file_path(node):
    """Resolved image path of a Maya file / aiImage node, or None if missing on disk."""
    kind = cmds.nodeType(node)
    cands = []
    if kind == "file":
        for attr in ("computedFileTextureNamePattern", "fileTextureName"):
            try:
                cands.append(cmds.getAttr(node + "." + attr))
            except (RuntimeError, ValueError):
                pass
    elif kind == "aiImage":
        cands.append(cmds.getAttr(node + ".filename"))
    scene_dir = os.path.dirname(cmds.file(query=True, sceneName=True) or "")
    for c in cands:
        if not c:
            continue
        c = c.replace("<udim>", "<UDIM>")
        for root in ("", scene_dir, os.path.join(scene_dir, "..", "sourceimages"),
                     cmds.workspace(query=True, rootDirectory=True)):
            if not root:
                p = c
            else:
                p = os.path.join(root, c) if not os.path.isabs(c) else os.path.join(root, os.path.basename(c))
            if _exists(p):
                return os.path.abspath(p)
    return None


def _exists(path):
    """A file, or for a UDIM pattern (name.<UDIM>.png) at least one tile on disk."""
    if "<UDIM>" in path:
        import glob
        return bool(glob.glob(path.replace("<UDIM>", "1[0-9][0-9][0-9]")))
    return os.path.isfile(path)


def object_texture(transform):
    """The colour texture feeding the object's shader colour, if there is one.

    Follows the colour input upstream (through colour-correct or multiply
    nodes) to the first file / aiImage node. A UDIM set comes back as its
    name.<UDIM>.ext pattern; Blender loads it as a tiled image.
    """
    return sg_texture(_object_sg(transform))


def sg_texture(sg):
    """Colour texture of one shading group's shader (see object_texture)."""
    if not sg:
        return None
    shaders = cmds.listConnections(sg + ".surfaceShader") or []
    if not shaders:
        return None
    shader = shaders[0]
    color_attr = COLOR_ATTRS.get(cmds.nodeType(shader), ("color", None))[0].split("[")[0]
    if cmds.objExists(shader + "." + color_attr):
        src = cmds.listConnections(shader + "." + color_attr, source=True, destination=False) or []
        if not src:
            return None
        # A file wired straight into the colour input is the colour map whatever it is named
        # (e.g. "C_mask_TEX" on a face mask must not be mistaken for an opacity mask).
        if cmds.nodeType(src[0]) in ("file", "aiImage") and _file_path(src[0]):
            return _file_path(src[0])
        candidates = [src[0]] + (cmds.listHistory(src[0]) or [])
    else:
        # Unknown shader type (e.g. Arnold shader without the Arnold plug-in loaded):
        # we can't tell which input is colour, so search everything upstream.
        candidates = cmds.listHistory(shader) or []
    files = [n for n in candidates if cmds.nodeType(n) in ("file", "aiImage")]
    return _best_color_map(files)


NOT_COLOR = ("norm", "bump", "disp", "gloss", "rough", "spec", "mask", "metal", "ao", "opac", "height")
IS_COLOR = ("diff", "base", "albedo", "col", "dif")


def _best_color_map(files):
    """Pick the most likely colour map: named like a colour map, never a normal/gloss/mask."""
    scored = []
    for f in files:
        path = _file_path(f)
        if not path:
            continue
        key = (f + " " + os.path.basename(path)).lower()
        if any(k in key for k in NOT_COLOR) and not any(k in key for k in IS_COLOR):
            continue
        scored.append((0 if any(k in key for k in IS_COLOR) else 1, path))
    return sorted(scored)[0][1] if scored else None


_FACE_RE = re.compile(r"^(.*?)\.f\[(\d+)(?::(\d+))?\]$")


def material_parts(transform):
    """Face groups of a mesh that carries more than one shading group, else [].

    One mesh can mix looks: e.g. a metal mask combined into a skin head. Each part is
    {"faces": [[first, last], ...], "look", "color", "texture"}; the part's look is the
    shading group's own toonLook attribute if it has one, else the object's look.
    Face indices are Maya's, which the Alembic keeps in order.
    """
    if cmds.attributeQuery(PREVIEW_ORIG_ATTR, node=transform, exists=True) and \
            cmds.getAttr(transform + "." + PREVIEW_ORIG_ATTR):
        return []          # toon viewport preview has replaced the shaders: read the object only
    shapes = cmds.listRelatives(transform, shapes=True, noIntermediate=True, fullPath=True) or []
    if not shapes:
        return []
    shape = shapes[0]
    sgs = []
    for sg in cmds.listConnections(shape, type="shadingEngine") or []:
        if sg not in sgs:
            sgs.append(sg)
    if len(sgs) < 2:
        return []
    names = {transform.split("|")[-1], shape.split("|")[-1], transform, shape}
    nfaces = cmds.polyEvaluate(shape, face=True)
    parts = []
    for sg in sgs:
        ranges = []
        for m in cmds.sets(sg, q=True) or []:
            hit = _FACE_RE.match(m)
            if hit and hit.group(1) in names:
                a = int(hit.group(2)); ranges.append([a, int(hit.group(3) or a)])
            elif m in names:
                ranges.append([0, nfaces - 1])
        if not ranges:
            continue
        look = get_look(sg) if cmds.attributeQuery(LOOK_ATTR, node=sg, exists=True) else None
        parts.append({"faces": sorted(ranges), "look": look or get_look(transform) or DEFAULT_LOOK,
                      "color": sg_color(sg), "texture": sg_texture(sg), "material": sg})
    return parts if len(parts) > 1 else []


def assign_to_material(look, sg):
    """Give one shading group its own look (for meshes that mix materials). None: follow the object."""
    if look is None:
        if cmds.attributeQuery(LOOK_ATTR, node=sg, exists=True):
            cmds.setAttr(sg + "." + LOOK_ATTR, "", type="string")
        return
    if not cmds.attributeQuery(LOOK_ATTR, node=sg, exists=True):
        cmds.addAttr(sg, longName=LOOK_ATTR, dataType="string")
    cmds.setAttr(sg + "." + LOOK_ATTR, look, type="string")


# ---------------------------------------------------------------- viewport preview
def _preview_shader(look_name, look, rgb):
    """A Maya rampShader that roughly mimics the look in Viewport 2.0.

    rampShader with 'Brightness' input and 'None' interpolation gives hard
    bands from the scene lights, like Blender's Shader to RGB + Constant ramp.
    """
    key = "%s_%02x%02x%02x" % (look_name, *[int(round(c * 255)) for c in rgb])
    shader = "toonPreview_" + key
    sg = shader + "SG"
    if cmds.objExists(sg):
        return sg
    shader = cmds.shadingNode("rampShader", asShader=True, name=shader)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sg)
    cmds.connectAttr(shader + ".outColor", sg + ".surfaceShader")
    cmds.setAttr(shader + ".colorInput", 2)        # brightness
    base = rgb if look.get("base_color", "maya") == "maya" else look["base_color"]
    bands = look.get("bands", [[0.0, [1, 1, 1]]])
    for i, (pos, mult) in enumerate(bands):
        c = [b * m for b, m in zip(base, mult)]
        cmds.setAttr("%s.color[%d].color_Position" % (shader, i), pos)
        cmds.setAttr("%s.color[%d].color_Color" % (shader, i), *c, type="double3")
        cmds.setAttr("%s.color[%d].color_Interp" % (shader, i), 0)   # none = hard step
    cmds.setAttr(shader + ".diffuse", 1.0)
    cmds.setAttr(shader + ".specularity", 0.0)
    return sg


def preview_on(nodes=None):
    """Swap tagged meshes to toon preview shaders; remember the originals."""
    looks = load_looks()
    done = []
    for t in nodes or mesh_transforms():
        look_name = get_look(t)
        if not look_name or look_name not in looks:
            continue
        rgb = object_color(t)
        if not cmds.attributeQuery(PREVIEW_ORIG_ATTR, node=t, exists=True):
            orig = shading_engine(t) or "initialShadingGroup"
            cmds.addAttr(t, longName=PREVIEW_ORIG_ATTR, dataType="string")
            cmds.setAttr(t + "." + PREVIEW_ORIG_ATTR, orig, type="string")
        cmds.sets(t, edit=True, forceElement=_preview_shader(look_name, looks[look_name], rgb))
        done.append(t)
    return done


def preview_off(nodes=None):
    """Put the original shaders back and delete unused preview shaders."""
    done = []
    for t in nodes or mesh_transforms():
        if not cmds.attributeQuery(PREVIEW_ORIG_ATTR, node=t, exists=True):
            continue
        orig = cmds.getAttr(t + "." + PREVIEW_ORIG_ATTR)
        if orig and cmds.objExists(orig):
            cmds.sets(t, edit=True, forceElement=orig)
        cmds.deleteAttr(t + "." + PREVIEW_ORIG_ATTR)
        done.append(t)
    for sg in cmds.ls("toonPreview_*SG", type="shadingEngine") or []:
        if not cmds.sets(sg, query=True):
            shaders = cmds.listConnections(sg + ".surfaceShader") or []
            cmds.delete([sg] + shaders)
    return done
