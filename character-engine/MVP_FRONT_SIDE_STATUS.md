# MVP 8-Direction Rigging Status

## Decision

Stop improving one-image walk generation.

The engine will move to an 8-direction-ready pose pipeline.

Phase 1 accepts partial direction input and generates only for directions that exist.

## Current Useful Pieces

- Multi-pose upload flow exists.
- Pose preference map already routes walk/run to `side`.
- Skeleton editor exists.
- Manual skeleton save/reset endpoints exist.
- Frame preview and GIF preview endpoints exist.
- Sprite sheet export exists.
- Modular rig metadata exists in prototype form.
- Basic part/layer metadata exists.
- Direction-based Phase 1 backend exists:
  - `views/{direction}.png`
  - `metadata/character.json`
  - per-direction output under `directions/{direction}`
- Side-view walk/run renderer exists:
  - `engine/animation/side_view_walk.py`
  - uses side pose layers
  - uses side skeleton
  - uses front/back phase offsets
  - uses explicit side-view layer order

## Current Legacy / Experimental Pieces

These can remain temporarily for old demos, but should not define the MVP:

- Connected full-image deformation for walk/run.
- One-image side-walk guessing.
- Heuristic walk fixes from front-only images.
- Simple/generated sample-character motion tuning.
- Attack, hurt, death, jump polish.

## MVP Build Order

1. Require or strongly guide front + left/right pose upload for walk/run.
2. Add side-specific part extraction:
   - `side_front_arm`
   - `side_back_arm`
   - `side_front_thigh`
   - `side_back_thigh`
   - `side_front_shin`
   - `side_back_shin`
   - `side_front_foot`
   - `side_back_foot`
3. Add a view-specific rig data model:
   - `front` layers
   - `side` layers
   - shared skeleton
   - per-view joint mapping
4. Replace walk/run generation with side-view cutout renderer output:
   - back arm
   - back leg
   - torso
   - front leg
   - front arm
5. Add deterministic walk/run motion curves:
   - root bob
   - torso counter lean
   - front/back leg phase offset
   - front/back arm phase offset
   - foot contact frames
6. Make manual skeleton correction drive regenerated walk/run.
7. Export PNG sequence and sprite sheet from the side renderer.
8. Keep idle from front pose.

## Required Renderer Contract

Walk/run must render from side-view layers only.

Render order:

```text
side_back_arm
side_back_thigh
side_back_shin
side_back_foot
side_torso
side_head
side_front_thigh
side_front_shin
side_front_foot
side_front_arm
side_front_hand
```

## Required Motion Contract

Use the same curve with offsets:

```text
front_leg.phase = t
back_leg.phase = t + 0.5
front_arm.phase = t + 0.5
back_arm.phase = t
```

Do not reverse limbs.

Do not flip the body.

Do not derive side walk from a front image.

## Next Code Step

The side-view renderer now exists. The next code step is not more animation math.

Build a side-specific part extractor:

```text
engine/rigging/side_part_segmenter.py
```

It should accept:

- side pose sprite
- side pose skeleton

It should return:

- stable side torso/head layers
- front/back arm layers
- front/back leg layers
- front/back foot layers
- pivots and depth metadata

Only after side part masks are stable should walk visuals be judged.
