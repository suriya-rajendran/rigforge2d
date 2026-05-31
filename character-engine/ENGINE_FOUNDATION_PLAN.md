# CharacterForge Engine Foundation Plan

## Mission

Build a production-grade modular 2D character rigging, animation, sprite generation, and export engine.

Engine first. Marketplace, subscription, authentication, creator economy, SDKs, and public APIs come later.

## Non-Negotiable Principles

- Manual workflow is the source of truth.
- AI is optional assistance, never source of truth.
- Front-view images must not be warped or guessed into side-view walk cycles.
- The engine is 8-direction-ready from Phase 1: front, back, left, right, front_left, front_right, back_left, back_right.
- Walk/run require a provided side-like direction image and direction-specific parts.
- Direction poses share skeleton and animation curves, but not source pixels.
- API must not block on heavy image or animation work.
- Everything is metadata-driven.
- Weapons, dress, effects, wings, tails, and layers are independent systems.
- No hardcoded character type, weapon, cape, ranger, or effect assumptions.
- Transparent PNG output is mandatory.
- Skeleton, anchors, layers, animations, and exports must be reusable and serializable.

## Target Architecture

```text
Frontend
  Next.js App Router / TypeScript / Tailwind / PixiJS / Zustand / React Query

FastAPI API
  Creates projects, uploads assets, creates jobs, reads status, serves metadata

Redis Queue
  PENDING -> PROCESSING -> RIGGING -> WAITING_MANUAL_ADJUSTMENT
  -> ANIMATING -> FRAME_BUILD -> SPRITESHEET_BUILD -> UPLOADING
  -> COMPLETED / FAILED

GPU Worker
  Segmentation, pose estimation, rig generation, animation generation,
  frame generation, sprite sheet generation, optional AI refinement

Storage
  PostgreSQL for metadata
  Cloudflare R2 for original assets, frames, spritesheets, zips, metadata JSON
```

## Current Backend Gap Summary

The current backend is a synchronous in-memory prototype:

- `POST /api/character/process` blocks until all animations are generated.
- Sessions are stored in memory and disappear on restart.
- No project model, job model, queue, worker, or persistent metadata.
- Skeleton is currently inferred and used directly, without a manual rig editor persistence model.
- Layers, weapons, effects, and dress are not yet a unified metadata-driven render graph.
- GIF export exists, but PNG sequence / ZIP / spritesheet metadata needs production folder contracts.

## Phase 1 MVP Scope

No AI.

Build:

- Folder-based direction input: `views/{direction}.png`
- Partial direction input
- Direction availability/skipped metadata
- Create project
- Create async job
- Human skeleton preset
- Front-view part extraction
- Side-view part extraction
- Manual rig editor metadata
- Manual anchor editor metadata
- Idle animation from front pose
- Walk animation
- Run animation
- Transparent PNG frame generator
- Sprite sheet builder
- ZIP export

Explicitly defer animal presets, wings, tails, weapons, dress, jump, attack, hurt, death, and AI until the direction-based human pipeline is reliable.

## Phase 1 Backend Modules

```text
backend/
  api/
    routes/
      projects.py
      uploads.py
      jobs.py
      rigs.py
      anchors.py
      layers.py
      animations.py
      exports.py
  services/
    project_service.py
    upload_service.py
    job_service.py
    rig_service.py
    anchor_service.py
    layer_service.py
    animation_service.py
    export_service.py
  models/
    project.py
    asset.py
    job.py
    rig.py
    anchor.py
    layer.py
    animation.py
    export.py
  storage/
    local_storage.py
    r2_storage.py
  config/
    settings.py
    animation_presets.py
    skeleton_presets.py
  queue/
    redis_client.py
    jobs.py
  workers/
    gpu_worker.py
```

## Engine Modules

```text
engine/
  segmentation/
  rigging/
  renderer/
  animation/
  frame/
  spritesheet/
  export/
```

## Skeleton Data Model

Skeleton preset defines:

- `id`
- `type`
- `bones`
- `joints`
- `anchors`
- `constraints`
- `mirror_pairs`
- `metadata_version`

Manual rig edits produce a saved rig instance. Animation and export use the saved rig instance, not raw AI output.

## Required Skeleton Families

Human:

- root, spine, chest, neck, head
- leftShoulder, leftUpperArm, leftLowerArm, leftHand
- rightShoulder, rightUpperArm, rightLowerArm, rightHand
- hip, leftUpperLeg, leftLowerLeg, leftFoot
- rightUpperLeg, rightLowerLeg, rightFoot

Animal:

- root, spine, neck, head, jaw
- tailBase, tailMid, tailTip
- frontLeftUpper, frontLeftLower, frontLeftPaw
- frontRightUpper, frontRightLower, frontRightPaw
- backLeftUpper, backLeftLower, backLeftPaw
- backRightUpper, backRightLower, backRightPaw

Bird:

- root, body, neck, head, beak
- leftWingUpper, leftWingMid, leftWingTip
- rightWingUpper, rightWingMid, rightWingTip
- leftLeg, rightLeg, tail

Add-ons:

- wings
- tails
- horns
- claws
- extra limbs

## Anchor Data Model

Anchors are named transform points:

- headSocket
- chestSocket
- backSocket
- leftHandSocket
- rightHandSocket
- weaponSocket
- shieldSocket
- capeSocket
- wingSocket
- tailSocket
- effectSocket

Each anchor stores:

- position
- rotation
- scale
- target bone
- visibility
- metadata

## Layer Data Model

Layer fields:

- id
- name
- image asset id
- render order
- assigned bone
- assigned anchor
- visible
- locked
- blend mode
- opacity

Standard layers:

- cape_back
- legs
- boots
- torso
- left_arm
- right_arm
- head
- hood
- cape_front
- weapon
- effect
- backWing
- frontWing
- tail

## Animation System

Phase 1 uses deterministic motion presets only.

Front-facing animations use front-view layers.

Side-facing walk/run use side-view layers. The engine must not generate walk/run by cutting, flipping, or warping a front-view character into a side-view character.

Walk/run use shared motion curves with phase offsets:

- front leg: `WalkCurve(t)`
- back leg: `WalkCurve(t + 0.5)`
- front arm: `WalkCurve(t + 0.5)`
- back arm: `WalkCurve(t)`

Motion preset shape:

```json
{
  "id": "walk_12fps",
  "fps": 12,
  "frames": 12,
  "loop": true,
  "rootMotion": {},
  "boneTransforms": {}
}
```

Animation service applies motion presets to skeleton + layers and emits transparent PNG frames.

## Export Contract

Output folder:

```text
project/
  original/
  rig/
  animations/
  effects/
  exports/
```

Export formats:

- PNG sequence
- GIF
- sprite sheet PNG
- ZIP
- metadata JSON

Frame rules:

- transparent PNG
- same canvas size
- consistent center
- deterministic filenames: `walk_001.png`, `walk_002.png`
- metadata saved beside output

## Studio UI Modes

Only active mode controls should be visible.

- Import
- Rig
- Layers
- Animation
- Equipment
- Effects
- Preview
- Export

## Immediate Implementation Order

1. Introduce project/job metadata models.
2. Replace synchronous `process_image` API with async job creation.
3. Add local queue abstraction, then Redis queue.
4. Extract engine frame generation into worker-safe service.
5. Persist skeleton/anchor/layer metadata as JSON files first.
6. Add manual rig save/load APIs.
7. Add PNG sequence and ZIP export as first-class outputs.
8. Add sprite sheet builder metadata contract.
9. Add R2 storage adapter after local storage works.
10. Add PostgreSQL only after data model stabilizes.

## Explicitly Deferred

- Authentication
- Subscription
- Marketplace
- Creator upload marketplace
- Public API
- SDKs
- Unity/Unreal export
- ComfyUI
- AnimateDiff
- Custom AI models
