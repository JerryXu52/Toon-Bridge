# Changelog

Versions follow [semantic versioning](https://semver.org). How each round was tested and judged is in
[docs/ITERATIONS.md](docs/ITERATIONS.md).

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
