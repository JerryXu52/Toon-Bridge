# Changelog

Versions follow [semantic versioning](https://semver.org). How each round was tested and judged is in
[docs/ITERATIONS.md](docs/ITERATIONS.md).

## 1.4.0 (2026-12-19): Windows, scale models, every camera

Tested on Windows 11 with Maya 2027.2 and Blender 5.3.1, on a 438-mesh scale-model car.

**Fixed**
- *3D hull outlines* are as thick on screen as in the demo, whatever the scene's scale. On a 24 cm car they were
  14x too thick: dark copies of panels stood off the car, and small parts such as emblems became black blobs.
  A hull is also never thicker than a small share of its own object.
- *The panel no longer freezes Maya* when the object list refreshes. Each row had its own look dropdown: 7 s per
  refresh on the 438-mesh car. Looks are now text, and a dropdown opens on the row you click (rebuild 1.35 s →
  0.17 s on 426 meshes, headless).
- *Instanced meshes* reach Blender. Only the first copy was exported, so a car half mirrored as an instance was
  missing.
- *Camera settings* that move or stretch the picture now match Maya: film offset, film translate, lens squeeze,
  camera scale, post scale, orthographic cameras and non-square pixels (`tests/camera_cases.py`, each within
  about 1 px of Maya Software).
- On Windows the result player stayed empty after a render: Blender's `\r\n` line endings left a `\r` on every
  frame path.
- `batch.py` finds the Blender chosen in the panel; mayapy does not load Maya's preferences, so it looked only in
  the default install folders.

## 1.3.0 (2026-12-16): production

**Added**
- *Continue the last render*: after Cancel or a crash, only the missing frames are rendered.
- *Save layers for compositing*: colour without ink, ink, distance (EXR) and a flat colour per object, with a list
  of which colour is which object (`layers/mattes.json`).
- `toon_bridge/batch.py`: render several scene files from a terminal.
- *Save a problem report* in the Log window. Every render also writes `render.log`.
- The unit tests run on GitHub for Windows, Linux and macOS at every push.

**Fixed**
- A file in `frames/` is now always a finished frame. Before, Cancel could leave one without ink or print effects.
- Cancel says how many frames are finished, instead of "Blender failed".
- On Windows and macOS, Blender 5.10 would have counted as older than 5.3.

## 1.2.0 (2026-12-16): speed and print

**Added**
- Ink lines are drawn as their own layer (`lines/ink.####.png` next to the frames, ready for compositing) and used
  again when only lights change: 2.8 s instead of 10 s on a 538-object car at 2560x1440.
- *Dots: On the surfaces*: dots and hatching move, turn and bend with the objects.
- *Offset grows with depth*: no colour offset at the subject, more in front of it and behind it.
- *Paper*: fibres, and flecks where dark ink missed the paper.

**Fixed**
- Quick preview drew ink lines at about half the weight of the final render.

**Faster**
- The object list fills about 20-30% faster.

## 1.1.0 (2026-12-16): accuracy

**Added**
- Looks per material: a mesh that mixes materials opens up in the object list, one look menu per material.
- Arnold area and skydome lights are converted, exposure included.
- *Texture steps* on a look's Base Colour: prints photo textures in flat steps.

**Fixed**
- Point and spot lights without quadratic decay were up to 10x too dim or 2.8x too bright. They now match Maya
  at the subject.
- Area lights ignored *Normalize*, their size and their falloff. They now match Maya Software.
- Saving any look in the Look Editor switched off the flat print colours on photo textures (the cause of the
  garish photos).
- Faint lights were cut off at a distance.
- The scene check warned about mirrored meshes, which render correctly.

## 1.0.0 (2026-12-16)

First public release.
