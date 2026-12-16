# Changelog

Versions follow [semantic versioning](https://semver.org). How each round was tested and judged is in
[docs/ITERATIONS.md](docs/ITERATIONS.md).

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
