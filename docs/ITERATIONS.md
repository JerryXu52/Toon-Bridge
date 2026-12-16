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
1. Changing a light re-renders everything: about 10 s on the car. (This first said "10 s before the first frame,
   because Blender starts again". Round 2 measured it, and that was wrong.)
2. Dots cannot stick to a surface.
3. One flat PNG per frame: no line, colour or matte layers for compositing.
4. A stopped render starts again from the first frame.
5. No command line for several shots, and no report to send when something fails.
6. Tests only run by hand.

Round 2 takes 1 and 2; round 3 takes 3 to 6.

## Round 2: speed and print (1.2.0, 2026-12-16)

**Question:** where does the time go? The plan was a Blender that stays open ("live link"). Measured first, on the
538-object car at 2560x1440:

| Part of one frame | Time |
|---|---|
| Starting Blender and building the scene | about 1 s |
| Ink lines (Freestyle), the same at any resolution | about 6 s |
| The picture | about 2 s |

A second render inside an already open Blender took just as long as the first. So the live link was dropped: it
would save 1 s of 10. Ink depends on shapes and camera, not on lights, so it became a separate layer that is kept.
A light change now takes 2.8 s. The "under a second" in the old plan is not reachable this way: the picture alone
takes 2 s.

**Built:** ink layer, dots on surfaces (this also makes hatching follow the form), depth offset, paper.

**Found by testing, and fixed before release**
- The first ink layer drew lines 1.8 times too heavy (ink coverage 0.0365 against 0.0200).
- Drawing ink larger and scaling it down looked like an improvement, but was based on a misread test picture: 1.0.0
  lines were already smooth, and smoother than the new ones. Removed.
- The panel stamps the time of a light update into the shot, which made the kept ink useless in real use. Only the
  test that drives the panel caught it.
- Quick preview lines were half as heavy as the final's. An old fault, found by measuring coverage.

**Tests:** all suites of round 1; `print_smoke_blender.py` (15 checks: picture + ink layer against Freestyle's own
render, line width, depth offset, paper, dots that follow a moving ball); panel test 35/35; the car renders like
1.0.0 (0.000% of pixels off by more than 0.1).

**Not done:** Line Art as a second outline style. It would add a look, not fix a fault.

**Seen, left alone:** ink cuts across just below very sharp tips, such as a cone's. Freestyle smooths the outline
there. 1.0.0 did the same.

**Compared with a commercial tool, still missing:** layers for compositing apart from ink, resuming a stopped render,
several shots from a command line, a report to send when something fails, automatic tests. All for round 3.
