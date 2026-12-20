# Toon Bridge

**English** · [简体中文](README.zh-CN.md)

**Render your Maya shots as pop-art comics, cel animation or manga, with Blender doing the
rendering in the background.** You stay in Maya the whole time: pick a style, press
**Render**, and the finished frames come back into the panel.

- **One panel, three steps**: choose a style, check the scene, render.
- **Four styles**: Pop-Art Comic (halftone dots, hatching, ink lines, off-register print,
  animation on twos), Cel 2D, Manga Ink and Flat 2D.
- **Control**: style strength for the scene or per object, live light sync, and a node-based Look Editor.
- **Interface in English, 简体中文 and Español.**

**You need** Autodesk Maya (tested with 2026 and 2027) and [Blender](https://www.blender.org/download/) 4.2
or newer (tested with 5.3). Tested on macOS and Windows; Linux is untested.

**Get it:** download the [latest release](https://github.com/JerryXu52/Toon-Bridge/releases/latest),
unzip it somewhere permanent, and drag `drag_into_maya.py` into a Maya viewport.

Made by **Jianrui (Jerry) Xu**, SVA MFA Computer Arts. Free to use under the [MIT License](LICENSE).

![Demo shot rendered through the bridge](docs/images/demo_pop.gif)

*The demo shot: modelled, rigged, animated and lit in Maya; rendered by Blender
EEVEE through Toon Bridge in the pop-art comic look.*

| ▶ Videos | |
|---|---|
| [**Demo video**](docs/video/toon_bridge_demo.mp4) (43 s) | Maya render vs Toon Bridge side by side, print effects on/off, look library, camera match |
| [**Presentation demo script**](docs/PRESENTATION_DEMO.md) | the rooftop scene staged for a live demo, step by step |
| [**Stress-test video**](docs/video/stress_test.mp4) (35 s) | scanned humans, a robot rig and a town environment from Maya's example scenes, all through the bridge |

---

## How to use it

<img src="docs/images/panel.png" align="right" width="300" alt="The Toon Bridge panel in Maya after a render">

**Install once (a Maya plug-in)**
1. Install **Blender 4.2+** (tested with 5.3). On a Mac it is found automatically in `/Applications`.
2. Download the [latest release](https://github.com/JerryXu52/Toon-Bridge/releases/latest) and unzip it
   (or clone this repo). Keep the folder where it is afterwards: Maya runs the tool from there.
3. **Drag `drag_into_maya.py` into a Maya viewport**. That registers the
   plug-in (`plug-ins/toonBridge.py`) as a Maya module, ticks *Auto load* in the Plug-in Manager,
   and adds a **Toon Bridge** menu to Maya's menu bar. Nothing to do on later starts.

**Every shot: three steps in one panel** (*Toon Bridge → Open Toon Bridge*)

| | Step | What you do |
|---|---|---|
| **1** | **Choose a style** | Click a style card: **Pop-Art Comic**, **Cel 2D**, **Manga Ink** or **Flat 2D**. Every object gets a look at once (a name like *head* gets skin, *eye* gets eyes, *ground/floor/roof* gets ground). Change any object in the list. |
| **2** | **Check the scene** | Runs by itself. If something is red, click **Fix all**. |
| **3** | **Render** | Pick *This frame*, *Playback* or *Custom* and press the big **Render** button. Maya stays usable while Blender renders. Tick **Live light sync** and the frame re-renders whenever you change a Maya light (colour, intensity, angle, shadows, cone…). |
| ▶ | **Result** | Frames appear as they finish. **Play**, or keep *Follow the Maya timeline* on and scrub. **Show in viewport** puts the toon frames on the camera so you can scrub them in the Maya viewport. **Export MP4** writes a video (Blender's built-in encoder, nothing else to install). |

The small **🌐** button at the top switches the interface between English, 简体中文 and Español
([more below](#languages-english-简体中文-español)). Everything is also in the **Toon Bridge** menu
(*Render This Frame*, *Render Shot*, a style switch, *Language* and *Demo Scenes*), and as a command: `toonBridge -renderShot;` /
`cmds.toonBridge(style="cel")`. Line style, colour offset, animate on twos, background
colour are under **Lines, print and output**; the output folder and file format are under **Render settings**.

**Try it:** *Toon Bridge → Play Demo* builds the rooftop scene and clicks through the panel
with captions (about 40 s). Or open *Toon Bridge → Demo Scenes → Rooftop jump* and press **Render**.

**Your own looks: the Look Editor** (*Toon Bridge → Look Editor…*, the **Edit looks…** button,
or double-click an object in the list). Every look is an EEVEE node graph; the editor
draws it like Blender's node editor and lets you change every node, with a preview
Blender renders in the background as you edit, on a test swatch or **this frame of your shot**:

![Look Editor](docs/images/look_editor.png)

| Node | What you can change |
|---|---|
| **Bands** (Color Ramp, Constant) | drag stops, double-click to add one, pick each band's colour |
| **Base Colour** | the object's Maya colour, or a fixed colour |
| **Saturation** | 0–2.5 |
| **Specular** | on/off, roughness, cut-off, colour |
| **Halftone Dots** | on/off, dots per screen, where dots start, biggest dot, angle, dot colour |
| **Hatching** | on/off, how dark, lines per screen, width, angle, ink colour |
| **Rim Light** | on/off, edge threshold, colour, add or replace |
| **Outline** | on/off, width, colour (3D outline style) |

Click the dot in an optional node's header to switch it off; the wire then bypasses it
(dashed), like a muted node in Blender.

**Full node graph.** Switch the editor to **Full node graph** to see and edit the *real*
EEVEE node tree Blender builds (Pop-Art Comic: 54 nodes, 67 links), every Math node included:

![Full node graph](docs/images/node_graph.png)

| Do | How |
|---|---|
| Change a number | **drag it sideways on the node** to scrub (Shift = fine), or **click it and type** (`1/3` works) |
| Change a colour / a setting / a checkbox | click it **on the node**: colour picker, Blender's dropdown, toggle |
| Edit anything else (vectors, ramps, labels) | the inspector on the right |
| Connect / reconnect / pull off a wire | drag from an output to an input; drag a linked input away |
| Add a node (50 types, Blender's menu: Input, Shader, Texture, Color, Converter, Vector, Layout, Group) | right-click the graph or **Shift+A** |
| **Node groups** | select nodes → **Ctrl+G**; **Tab** (or double-click) goes inside, Tab comes back out; **Ctrl+Alt+G** ungroups; add more copies from *Add → Group* |
| **Frames** | select nodes → **Ctrl+J**; drag the frame to move everything in it; **Alt+P** takes a node out |
| **Reroutes** | right-click a wire → *Insert reroute here* (or *Add → Layout → Reroute*) |
| **Image Texture** | click the image row on the node, or *Browse…* in the inspector (with a thumbnail) |
| Tidy the graph | right-click → *Arrange all nodes* (Blender's template graph is arranged automatically) |
| Delete / mute | **X** or Delete / right-click |
| Navigate | wheel zoom, middle-drag or Alt+drag pan, **F** frame all |
| Undo / redo | **Ctrl+Z** / **Ctrl+Shift+Z** |

![Groups, frames and on-node values](docs/images/node_graph_layout.png)

After each change Blender rebuilds the graph in the background (about a second) and sends back
its exact version, so sockets appear and disappear as in Blender (switch a Mix node to *Float*
and its colour inputs hide), and the preview updates in the same pass. A look you edit this way
saves its full graph and renders from it; **Reset to simple controls** goes back to the template. **Save looks** writes `blender/looks.json`, and the
next render uses it. Duplicate a look to make your own. For node trees you'd rather build
in Blender's own node editor, edit `blender/look_library.blend` and tick
*Use the version hand-edited in look_library.blend* for that look.

<br clear="right">

### Render settings

In step 3, kept with the scene. When the section is folded, its header shows a summary, e.g. `1920×1080 · 16 samples · RTX 3070 Ti`.

* **Output size**: Maya's Render Settings, a preset (720p, 1080p, 1440p, 4K, square, vertical) or custom, and a
  **scale** from 25% to 200%. Lines, dots and hatching scale with it, so a 50% test looks like the final.
* **Quality**: anti-aliasing **samples** (Draft 4, Good 16, High 32, Best 64), **edge softness** (pixel filter),
  **shadow detail**, and **motion blur** with its shutter in frames.
* **Device**: the **GPU** Blender renders on (*Detect* lists them), the **graphics API** (Vulkan, or OpenGL if a
  driver misbehaves) and the **CPU threads** Blender may use. EEVEE always shades on a GPU; the CPU loads the scene
  and draws the 2D ink lines. Cycles, Blender's CPU renderer, cannot draw these looks.
* **File**: the **format** — PNG (8/16-bit), JPEG, TIFF (8/16-bit), OpenEXR (16-bit half or 32-bit float, linear
  light for compositing) or WebP — with quality or compression where the format has it. EXR frames get a PNG
  preview in `frames/preview/` for the panel. JPEG has no transparency: a transparent background becomes the
  background colour.
* **Save to**: next to the scene (`toon_bridge/<scene>/`), the Maya project's images folder
  (`images/toon_bridge/<scene>/`) or a folder you choose. A frame range goes into `frames/`, a single frame into
  `current_frame/frames/`. The panel shows the folder (*Open*), and after a render the file it wrote (*Copy path*).

### Print effects

In *Lines, print and output* of step 3, kept with the scene:

* **Colour offset** shifts the red and blue plates. **Offset grows with depth** keeps the subject sharp and splits
  what is nearer or farther. With Depth of Field on, the camera's Focus Distance sets the sharp spot.
* **Dots**: *On the picture* is the printed look. *On the surfaces* makes dots and hatching move with the objects.
* **Paper** adds fibres, and flecks where dark ink missed the paper.

* **Save layers for compositing** writes a `layers` folder next to the frames: colour without ink, the ink lines,
  distance (EXR, in metres) and a flat colour for every object, listed in `mattes.json`.

### When something stops or goes wrong

* After **Cancel**, or if Blender stops, **Continue the last render** makes only the missing frames. It uses the
  scene as it was when the render started.
* **Log → Save a problem report…** writes a zip with versions, the scene check, settings, the log and `shot.json`.
  It holds object and texture names, but no geometry or pictures.

### Style strength, light level and shared scenes

- **Style strength** (step 1): 100% is the full style, 0% plain two-tone cel. It fades dots, hatching, rim light, colour offset and shadow tint together. *Its style strength* sets it for the selected objects, or for a whole group; it multiplies the scene's value.
- **Light intensity**: the light's direction places the shadow edge, its intensity sets how bright the colours print. *Set as normal light* makes the current lights the level at which looks print their own colours. Scenes with point, spot or area lights keep the older behaviour, where intensity only moves the shadow edge.
- **Match an earlier render…** copies the lights, background, image size and line settings from any earlier `shot.json`. The scene's own lights are hidden, not deleted.
- **Character + vehicle…** references both files into a new scene, scales the vehicle to the character from their real sizes, puts both on one ground and keeps one light setup.

Tests: `mayapy tests/scene_setup_smoke.py`, `python3 tests/test_styles.py`.

![Character and vehicle in one scene, style strength 60%](docs/images/shared_scene.jpg)

### Languages: English, 简体中文, Español

Click the small **🌐** button at the top right of the panel (next to the Blender badge) or of the
Look Editor and pick **English**, **简体中文** or **Español**, or use **Toon Bridge ▸ Language**.
The menu, the panel, the pre-flight messages and the Look Editor switch right away. The panel keeps
your settings and the Look Editor keeps unsaved edits. Until you choose, Toon Bridge follows Maya's
own interface language, and it remembers your choice (the `toonBridgeLanguage` preference).
Blender's own node and socket names stay as Blender shows them.

<p>
<img src="docs/images/panel_zh_CN.png" width="300" alt="The panel in Simplified Chinese">
<img src="docs/images/panel_es.png" width="300" alt="The panel in Spanish">
</p>

![The Look Editor in Spanish](docs/images/look_editor_es.png)

The translations live in `toon_bridge/locales/zh_CN.json` and `es.json`, keyed by the English text.
Anything missing stays in English. To add a language, add a file there and one line to
`LANGUAGES` in `toon_bridge/i18n.py`. `python3 tests/test_i18n.py --missing` lists what still needs
translating.

## How this project came about

Toon Bridge began as a research project at SVA. The rest of this page covers how it was
designed, how it works, how it was tested and what it can't do yet.

### What I set out to do

My proposal ([docs/PROPOSAL.md](docs/PROPOSAL.md)) had two ideas: a
**Maya–Blender Toon Bridge** and a **Maya Scene Pre-flight** checker. I asked
whether to pick one or combine them. I picked the **Toon Bridge** as the
research goal and kept a small **Pre-flight** as a gate before sending
anything to Blender, which was the "combine" option.

The idea: toon shading in Maya/Arnold (`aiToon`) is rigid and does not preview
as toon. In Blender, the look is a few nodes (Shader to RGB → Constant Color
Ramp), but those nodes only exist in EEVEE, so the look can't be *translated*
to Arnold. Instead, Blender becomes Maya's stylized renderer.

**Smallest version that still counts** (from the proposal): one button that
renders the current frame in Blender with my toon materials and shows it in
Maya. ✅ Done: **Render Current Frame** does this, and **Render Shot**
renders the whole animation.

## How it changed, and why

| Proposal | What I built | Why |
|---|---|---|
| Geometry via Alembic **or USD** | **Alembic** for geometry + **shot.json** for camera, lights, looks | Alembic bakes skinned/deformed meshes per frame and Blender imports it reliably. Camera and lights go as raw Maya numbers so the conversion lives in *one tested file* instead of inside two importers. |
| Look library in a hand-made .blend | Looks are **data** (`looks.json`); a script builds `look_library.blend` | Reproducible and easy to diff. You can still edit the materials by hand in Blender: render.py appends them from the .blend by name. |
| Cel-shaded (3D-to-2D) looks | **Pop-art comic** look as the main style; cel looks kept | After testing the cel looks I wanted a stronger graphic, printed-comic style: screen-space halftone, hatching, misregistration and animating on twos. |
| Outlines with **Line Art** or inverted hull | **Two line styles**: 2D ink lines (Freestyle, the default) and 3D inverted-hull outlines | The hull is a 3D shell, so lines thin out with distance and read as 3D. For a real 3D-to-2D look I added Freestyle strokes with a constant pixel width, plus inner crease lines. |
| Pre-flight as a separate tool | Pre-flight **inside** the bridge (7 checks, 3 with one-click fixes) | The "combine" option from the proposal: checks what the bridge needs (unique names, looks, lights...). |
| Viewport shows a Maya preview | Viewport preview with **rampShader** stand-ins | Not in the proposal: added so artists see bands in Maya before rendering. |
| Live-link ("preview current frame" fast button) | Not built; current frame renders in **~1.6 s** anyway | Blender starts headless fast enough that a persistent server wasn't needed for this shot. |

## The pop-art comic look

| Effect | How it's made |
|---|---|
| **Halftone (Ben-Day) dots** that grow in shadow | Shader to RGB gives the light value; a 45° dot grid in **screen space** (Texture Coordinate → Window) draws dots whose radius grows as the light gets darker |
| **Hatching** in the darkest shadow | diagonal screen-space stripes where the light value is below a threshold |
| **Flat, punchy colour** | lit/shadow posterize + a saturation boost; shadows tinted purple, not grey |
| **Coloured rim light** | Layer Weight (facing) above a threshold mixes in a cyan/magenta edge colour |
| **Ink lines** | Freestyle strokes with a constant pixel width (silhouette + creases) |
| **Misregistration** | after each frame, the red plate shifts right/down and the blue plate left/up by N px (numpy in Blender) |
| **Animate on twos** | render every other frame and hold it for two frames, which gives a hand-drawn rhythm |

Looks: `pop_comic` (keeps the Maya colour), `pop_skin`, `pop_ground`. Panel options: *Print effects* (misregistration px, on twos).

## What I made

* **Maya panel** (`toon_bridge/ui.py`), dockable, in three steps plus the result:
  1. **Choose a style**: style cards, style strength, and a list of objects with their looks
  2. **Check the scene**: traffic-light checks, with a **Fix** button where a fix is safe
  3. **Render**: this frame, playback or custom range; Maya stays usable while Blender renders
  4. **Result**: frames appear as they render; playback, Show in viewport, Render View, Export MP4, **Open in Blender**
* **31 looks** (`blender/looks.json`): 5 for characters, 14 for vehicles and these 12 general ones: **Pop comic, Pop skin, Pop ground** (halftone),
  Cel 2D (anime two-tone with cool shadow), Ground 2D, Toon (keep Maya colour), Anime skin, Comic cel, Cel metal
  (bands + specular + rim), Painted ground, Flat 2D, Manga.
* **Two line styles**: *2D ink lines* (Freestyle; constant width on screen,
  silhouette + crease) or *3D hull outlines* (per-look width), or both.

  ![Look sheet](docs/images/look_sheet.png)

* **Exact conversion** of axes (Y-up → Z-up), units (cm → m), camera film back
  and fit, and directional-light intensity, in `toon_bridge/convert.py`, with tests.
* **A demo shot** (`demo/toon_demo.ma`, rebuilt by `demo/make_demo_scene.py`):
  a skinned character that bends and hops, a floating drone, trees, rocks, a
  signpost, a moving camera with a zoom, and a sun that sweeps across the shot.

How every part works, and why: **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)**.

```
 MAYA                                          BLENDER (headless: blender -b)
 Looks panel: toonLook tag per mesh            look_library.blend (from looks.json)
 Pre-flight checks                              render.py:
 Export: scene.abc  (geometry + animation) ──►   import Alembic (cm→m, Y→Z up)
         shot.json  (camera, lights, looks) ──►   append looks, assign by name, outlines
 QProcess runs Blender, reads progress     ◄──   camera + lights from shot.json (convert.py)
 Frames in flipbook / Render View          ◄──   EEVEE → frames/toon.####.png + toon_shot.blend
```

## Command line and scripting

```bash
mayapy toon_bridge/batch.py shotA.ma shotB.ma --out renders --frames 1-48 --fix     # several scenes, no Maya window
mayapy tests/run_end_to_end.py --all --pop     # demo: build, check, export, render all frames, verify
mayapy tests/stress_scenes.py                  # Maya example scenes through the bridge (+ GIFs, video)
blender -b --factory-startup --python blender/render.py -- path/to/shot.json [--frame 12] [--preview]
blender -b --python blender/build_library.py -- --sheet docs/images/look_sheet.png   # rebuild looks
```
`batch.py` also takes `--camera`, `--style`, `--preview`, `--layers` and `--resume`. It never saves your scenes, and
its exit code is 0 only if every scene rendered.

From Python in Maya: `toon_bridge.exporter.export_shot(camera, start, end, folder)` writes
the shot; `toon_bridge.launcher.build_command(shot_json)` gives the Blender command.

## How I verified it

| Check | Result |
|---|---|
| `python3 -m unittest discover tests` (conversion maths, graph model, looks, styles, i18n) | 45/45 pass |
| `mayapy tests/camera_cases.py`: film offset, film translate, lens squeeze, camera scale, post scale, overscan fit, orthographic, non-square pixels, a mirrored instance; Maya Software vs Blender | 9/9: 98–99% of pixels agree, centres within 1.1 px |
| `blender -b --factory-startup --python tests/light_match_blender.py` | Maya intensity 1.0/0.5/1.5 → Blender 0.500/0.400/0.600, the same as Maya's Lambert result to 3 decimals |
| `mayapy tests/camera_match.py 36`: Maya Software vs Blender, same frame | **99.20%** of pixels agree on object vs background; the rest are 1-px antialiased edges ([image](docs/images/camera_match_36.png)) |
| `mayapy tests/run_end_to_end.py --all` | 72/72 frames, 1280×720, rendered in 35 s; PASS |
| Pre-flight test with planted problems (duplicate name, unknown look, mirrored mesh) | all found; fixes resolved name/look errors |
| `mayapy tests/look_editor_smoke.py`: drives the Look Editor | 45/45: on-node scrub / type / settings, groups (Ctrl+G, Tab in/out, edit inside, ungroup), frames, reroutes, image path, auto-layout without overlaps, plus simple graph, ramp edits, previews; full graph: Blender's real 54-node tree, value edits, add a Mix node, Blender hides/shows its sockets when switched to Float, connect, undo/redo, save, a shot renders from the edited graph |
| `blender -b --python tests/graph_roundtrip_blender.py` | every library look, plus a graph with a frame, a reroute and a node group: node tree → JSON → rebuilt → identical JSON |
| `python3 -m unittest tests.test_graph_model` | node-graph editing rules: unique names, connect replaces, removing a node drops its links |
| `python3 -m unittest tests.test_lookdefs` | every library look fits the template; old formats convert; save/load round-trips |
| `mayapy tests/ui_smoke.py`: loads the plug-in and drives the real panel | 57/57: plug-in load/unload, style cards assign looks by name, per-object looks, Fix all, render a frame and a range through the background Blender job, viewer follows the timeline, image plane on the camera, Export MP4, render settings (size, scale, swap, reset, formats, save location kept after a refresh) |
| `mayapy tests/scene_setup_smoke.py` | 19/19: match an earlier render, character + vehicle scene (scale, ground, one light setup), strength per scene and per group, normal light level, line choice and strength survive refresh, save and reopen |
| `python3 tests/test_styles.py` | looks guessed from names use whole words: `Door_Rear` is not an ear, `Headlight` not a head |
| Live test in Maya 2026 on a 510-mesh car, through the real panel (2026-12-16, [image](docs/images/vehicle_test.jpg)) | strength 40% and 100%, key light halved with live sync, and *Match an earlier render* all render, about 10–15 s per 1920×1080 frame. Render View shows the file's exact pixel values (background 192, 114, 206); before the fix it showed 208, 153, 199 |
| `mayapy tests/light_types.py`: point, spot and area lights at two distances and three decay rates, Maya Software vs Blender | 19/19 within 0.05 of Maya's brightness at the subject |
| `blender -b --factory-startup --python tests/print_smoke_blender.py` | 15/15: the picture plus the ink layer equals Freestyle's own render, line width, ink reused, colour offset by depth, paper, dots that follow a moving object |
| `python3 tests/batch_smoke.py` | 9/9: the command line on real scene files: a bad scene does not stop the rest, layers, resume, clear errors, scene files unchanged |
| `mayapy tests/limits_smoke.py` | UDIM tiles, two materials on one mesh, a mirrored mesh (identical to its twin), the colour offset at the frame edge, Arnold lights (stand-in nodes) |
| `python3 tests/test_i18n.py` | all 392 interface strings translated into Chinese and Spanish, with the same `%d`/`%s` placeholders in the same order |
| `mayapy tests/i18n_smoke.py --shots docs/images` | 34/34: panel and Look Editor built in each language with no English left on buttons; a rebuilt panel keeps the frame range, quality and advanced settings; the Look Editor keeps unsaved edits |
| `mayapy demo/make_video.py` | renders the shot 3 ways (Maya Software, hull, ink) and builds the demo video |

![Camera match](docs/images/camera_match_36.png)

### Stress test: real characters and an environment (`mayapy tests/stress_scenes.py`)

The demo is my own simple scene, so I also ran the example scenes that ship
with Maya 2026 through the whole tool: open → pre-flight + fixes → orbiting
test camera → export 48 frames → render in the pop-art look.
**▶ [Stress-test video](docs/video/stress_test.mp4)**

| Character: rigged scanned human | Character: robot rig |
|---|---|
| ![](docs/images/stress_eric.gif) | ![](docs/images/stress_robot.gif) |
| **Character: 100k-polygon scan** | **Environment: town** |
| ![](docs/images/stress_sophia.gif) | ![](docs/images/stress_room.gif) |

| Scene | What makes it hard | Result (48 frames) |
|---|---|---|
| `rp_eric_rigged_HIK_arnold` | scanned human, HumanIK rig (142 joints, skinned), Arnold shader without Arnold installed, colour map behind a composite node | OK, 7.5 s. Texture found by searching upstream of the unknown shader |
| `M4Y4-B07` robot rig | 23 meshes, 10 skin clusters, expression control meshes, standardSurface + textures | OK, 7.1 s. Pre-flight fixed **10 duplicate names**; control shapes left out |
| `rp_sophia_posed_100k_arnold` | 100,002-polygon scan, textured | OK, 14.6 s |
| `Interactive_LightingAndShading` (town) | environment: 63 meshes, 39,803 polys, `houses:` namespace, 30 textured, 4 non-directional lights | OK, 20.6 s. Pre-flight fixed **40 duplicate names** created by stripping the namespace |
| `TutorialBuildingDemo` | tutorial scene with UI scripts that run on open | OK after opening with script nodes off (the scripts crashed headless Maya, not the bridge) |

**What the stress test changed in the tool:** texture support (colour maps are sent
and posterized under the halftone), finding colour maps behind unknown/Arnold
shaders, an "Only selected objects" option, and a better pre-flight texture check.

**What it showed still needs work:** photo textures + the pop look's saturation
boost go garish (cyan/purple streets); my joint-rotation test did nothing on the
HumanIK rig (the rig drives the joints), so deformation on these rigs was only
tested on my own skinned demo character.

## What I learned

* **Bisecting a crash.** The panel crashed headless Maya in about half the runs.
  Turning suspects off one at a time showed it was a `processEvents()` call
  during export (pumping Qt events while Maya was mid-command). Removed: 5/5 passes.
* **3D-to-2D needs screen-space lines.** World-space outlines (inverted hull)
  get thinner with distance, so the image still reads as 3D. Freestyle strokes
  have a constant pixel width and also draw inner creases, which reads as drawn.
* **Freestyle has a weak spot where objects intersect.** The character's rounded
  bottom was buried in the ground, and Freestyle drew a ghost line there and dropped
  the real silhouette. Resting the mesh on the ground fixed it; it's listed under limits.

* **Coordinate systems are the whole game.** Y-up vs Z-up, cm vs m, row vs
  column matrices, inches vs mm, four film-fit modes vs two. Writing one
  conversion file with tests, then checking it against a Maya render pixel by
  pixel, was faster than guessing in either program.
* **Light units have a reason.** Blender's sun is irradiance and its diffuse
  BSDF divides by π, so the sun strength is π × Maya's intensity. I could only
  trust that after rendering a test patch and reading the pixel value.
* **Toon shading magnifies noise.** Shader to RGB posterizes everything it
  sees, including EEVEE's ray-traced GI and soft-shadow jitter, which made
  speckled band edges. Turning those off gave clean bands.
* **The inverted-hull outline casts a shadow on its own object.** It made
  blocky patches on the lit side. The fix: the outline is transparent to
  shadow rays (Light Path → Is Shadow Ray).
* **Driving one app from another**: run Blender headless, keep Maya responsive
  with QProcess, and talk through a simple line protocol (`TOONBRIDGE FRAME …`).
  Maya's `PYTHONHOME` has to be removed so Blender doesn't load Maya's Python.

## What doesn't work yet

* **Textures**: only the colour map is used (no bump, normal or opacity maps).
* **Dots on surfaces** are laid flat on each face from the first frame's shape, so on round objects the pattern
  can show a seam where it changes direction.
* **Lights without quadratic decay** match Maya at the subject; much nearer or farther they differ, because
  Blender's lights always fall off with distance.
* **Arnold lights**: area and skydome lights are converted, but their brightness has not been compared with an
  Arnold render. Other Arnold lights, and a skydome's image, are not converted.
* **Freestyle lines near intersections**: geometry pushed through other geometry
  (e.g. feet sunk into the ground) can get a stray line; use hull outlines for such shots. Very sharp tips
  (a cone's) lose the last few pixels of their outline.
* **Viewport preview** is a rough rampShader stand-in, not the EEVEE look.
* Used with Maya and Blender on macOS and Windows 11 (Maya 2027.2, Blender 5.3.1). On Linux, only the unit
  tests run.

## What I'd do next

* **Hand-painted inner ink lines**, drawn on the model and kept with it.
* **Line Art outlines** as a second outline style (creases, intersections).
* **Faster ink**: Freestyle takes about 60% of a frame's time on a big scene. (A Blender that stays open was the
  earlier idea; measuring showed it would save only about a second.)

Round by round, with test results: [docs/ITERATIONS.md](docs/ITERATIONS.md). What changed: [CHANGELOG.md](CHANGELOG.md).

## Repo map

```
plug-ins/      toonBridge.py: the Maya plug-in (menu, toonBridge command)
toon_bridge/   Maya package: ui.py (panel), look_editor.py (Look Editor), graph_editor.py (full node
               editor), graph_model.py, node_catalog.json, lookdefs.py (the look template), menu.py,
               styles.py, looks.py, preflight.py, scene_setup.py,
               exporter.py, launcher.py, convert.py, icons/,
               i18n.py + locales/ (interface text in 简体中文 and Español)
blender/       render.py, finish.py (ink, print plates, paper), toon_materials.py, build_library.py, looks.json, look_library.blend,
               encode_video.py (MP4), style_thumbs.py (style-card images), preview_look.py,
               node_graph.py (node tree <-> JSON), graph_sync.py, preview_scene.py, make_node_catalog.py
demo/          make_demo_scene.py, toon_demo.ma, make_video.py,
               make_presentation_scene.py, presentation.ma, prerender_presentation.py, textures/
tests/         test_convert.py, light_match_blender.py, camera_match.py, run_end_to_end.py, ui_smoke.py, stress_scenes.py,
               test_i18n.py, i18n_smoke.py, scene_setup_smoke.py, test_styles.py
docs/          HOW_IT_WORKS.md, PROPOSAL.md (original), images/, video/
drag_into_maya.py   installer
```

## License

[MIT](LICENSE) © 2026 Jianrui (Jerry) Xu. The license covers the code, looks and demo scenes in this
repo. The stress-test pictures and video show example content that ships with Maya, which belongs to its owners.
