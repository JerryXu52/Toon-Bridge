# Iteration log

Each round: pick the gaps, build, test several ways, compare with what a commercial tool would do, then choose
the next round from that list. Every round ends with a tag, a GitHub release commit and a local zip and git bundle.

## Round 1: accuracy (1.1.0, 2026-12-16)

**Question:** which of the README's "What doesn't work yet" items are true? Each was tested, not assumed.

| README said | Test showed | Done |
|---|---|---|
| No UDIMs | Both tiles load | Already worked. Test added |
| One look per multi-material mesh | Export and render supported it, but the panel had no way to set it | Material rows in the object list |
| Colour offset wraps at the frame edge | It does not | Already fixed. Test added |
| Mirrored meshes: outlines inside out | 0.00% of pixels differ from the unmirrored twin | Warning removed. Test added |
| Photo textures garish | True. The setting that flattened them was lost whenever a look was saved | Now part of the look, with a control and a test |
| Point/spot/area lights approximate | True, and worse than "approximate": 0.06 where Maya gives 0.60 | Formulas measured against Maya Software |
| Arnold lights not converted | True | aiAreaLight and aiSkyDomeLight |

**Tests:** all unit tests; panel, Look Editor, language and scene-setup suites; end to end; camera match 99.16%;
19 light cases (kind x distance x decay) within 0.05 of Maya at the subject; the 538-object car scene renders
pixel-identical to 1.0.0.

**Not proven:** Arnold is not installed on the test computer. Its lights are tested with stand-in nodes, so reading
them is proven, but their brightness follows Arnold's documentation and has not been compared with an Arnold render.

**Seen, left alone:** `pop_comic` covers more of a figure in cyan than in the older images in this repository,
because its rim light was set from 0.66 to 0.2 in the Look Editor. That is a look choice, not a fault.

**Compared with a commercial tool, still missing:**
1. Every render starts Blender again: about 10 s before the first frame.
2. Dots cannot stick to a surface.
3. One flat PNG per frame: no line, colour or matte layers for compositing.
4. A stopped render starts again from the first frame.
5. No command line for several shots, and no report to send when something fails.
6. Tests only run by hand.

Round 2 takes 1 and 2; round 3 takes 3 to 6.
