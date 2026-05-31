# CharacterForge Product Roadmap and Architecture Notes

Last updated: 2026-05-26

## Product Direction

CharacterForge should use a studio-based product model.

The top studio selector should switch between large workflows, not small tools.
Small tools stay inside the active studio.

Current primary studio:

- Character Studio

Future studios:

- Weapon Studio
- Motion Studio, premium
- Outfit Studio, later
- Effect Studio, later only if effects become full reusable asset editors

Do not list internal Character Studio tools as top-level studios. For example,
Skeleton, Layers, Animation, and Export are tools or panels inside Character
Studio. They should not appear beside Character Studio as if they are separate
products.

## Studio Model

### Character Studio

Purpose:

Turn one character image into a usable 2D animated game character.

Current responsibilities:

- Pose upload
- Prompt copy for pose generation
- Transparent character preview
- Skeleton overlay
- Manual rig edit
- Basic animation preview
- Timeline playback and frame scrub
- Effects quick buttons
- Export GIF, spritesheet, metadata

Basic movement belongs here:

- idle
- walk
- run
- jump
- simple attack preview
- hurt/death preview

Character Studio should remain the default enabled studio.

### Weapon Studio

Purpose:

Build weapon assets and attach them to character hand anchors.

Future responsibilities:

- Upload weapon PNG
- Choose weapon type
- Choose left or right hand
- Set scale, rotation, and offset
- Preview weapon on character
- Save weapon preset
- Export weapon metadata

Weapon Studio is a good next separate studio because weapon creation has a
different workflow from character rigging.

### Motion Studio

Purpose:

Premium advanced movement editor.

This should not be called Animation Studio because basic animation preview
already exists inside Character Studio. Motion Studio should mean advanced
movement authoring.

Future premium responsibilities:

- Custom keyframe editing
- Pose-per-frame editing
- Attack combo creation
- Dash/dodge variants
- Frame timing controls
- Motion presets
- Multi-direction movement
- Advanced rig/IK controls
- Premium export options

Motion Studio should be locked or hidden until premium features are planned.

### Outfit Studio

Purpose:

Reusable clothing and gear asset workflow.

Future responsibilities:

- Upload outfit PNG
- Choose slot: head, chest, legs, cape, boots, gloves
- Attach to body anchors
- Set layer order
- Set scale and offset
- Preview on current character
- Save outfit preset

Outfit Studio is useful only if outfits can be reused across characters.

### Effect Studio

Purpose:

Reusable effect asset workflow.

For now, simple effects can remain inside Character Studio as quick buttons.
Effect Studio is useful only when effects become editable assets.

Future responsibilities:

- Create or upload aura/fire/ice/smoke/slash/hit effects
- Choose anchor: body, hand, weapon, feet
- Edit size, opacity, timing, and color
- Preview effect on motion
- Save effect preset

## Completed So Far

### Backend

- FastAPI character upload and processing flow exists.
- In-memory character sessions exist.
- Character info endpoint returns image size, animations, skeleton, rig, layers,
  effects, dress slots, and weapon status.
- Single-frame preview endpoint exists:
  - `GET /api/character/{id}/preview/{animation}?frame=N`
- Animated GIF preview endpoint exists.
- Rig preview endpoint exists:
  - `GET /api/character/{id}/rig/preview`
- Base transparent preview endpoint exists.
- Editable skeleton data endpoint exists.
- Skeleton update and reset endpoints exist.
- Layer update endpoint exists.
- Export endpoints exist:
  - GIF
  - spritesheet
  - metadata
- Backend frame endpoint now returns:
  - `X-Frame-Index`
  - `X-Frame-Count`
  - short cache header
- Backend compile validation passes.

### Frontend

- Studio page uses a three-panel layout:
  - Left panel: upload and rig controls
  - Center canvas: preview, view controls, playback
  - Right panel: contextual controls
- Left/right sidebar toggles were moved into the Studio header.
- Pose upload dropdown supports multiple pose prompts.
- Copy prompt button exists.
- Long prompt text was removed from visible UI.
- Uploaded original image preview stays in the left panel.
- Center preview uses transparent PNG over selected background.
- White preview card behind transparent PNG was removed.
- Canvas supports:
  - checker, white, gray, dark background
  - adaptive grid
  - zoom controls
  - fit/reset zoom
  - internal scrolling
- Browser/page zoom is blocked inside Studio.
- Studio zoom affects image only.
- Skeleton overlay:
  - default is off after upload/reset
  - toggle only shows/hides skeleton points
  - does not automatically enter edit mode
  - can be toggled while editing
  - disables playback while enabled
  - resumes playback when disabled
- Advanced joints:
  - only shown in left panel
  - only shown when skeleton overlay is enabled
- Edit Rig flow:
  - Edit Rig is visible before editing
  - Edit Rig hides while editing
  - Save Rig and Reset Auto show only while editing
  - Save/Reset return to Character preview
- Timeline:
  - uses real backend frame PNGs
  - play/pause advances frames based on FPS
  - scrubber controls current frame
  - frame count is displayed
  - frame images preload before swapping to reduce flicker
- Top selector currently defaults to Character.
- Top selector should be converted into a true studio selector.

## Current Architecture

```text
characterforge-web
  Next.js App Router
  TypeScript
  Zustand stores
  Tailwind UI

character-engine
  FastAPI
  In-memory sessions
  Background removal
  Body/skeleton detection
  Layer generation
  Rig renderer
  Animation generation
  Export system
```

Current data flow:

```text
Upload image
  -> FastAPI /api/character/process
  -> background removal
  -> skeleton detection/estimation
  -> layer build
  -> rig render
  -> animation frames generated
  -> frontend receives character_id
  -> frontend requests character info and previews
```

Current preview flow:

```text
Skeleton overlay off
  -> show animation frame preview

Skeleton overlay on
  -> show rig preview
  -> draw skeleton points in frontend overlay

Edit Rig
  -> update local skeleton while dragging
  -> lightweight backend update on drag commit
  -> full regenerate on Save Rig
```

## Architecture Problems To Fix Later

- Backend is synchronous and in-memory.
- Sessions disappear on restart.
- No project model yet.
- No job queue yet.
- Heavy processing blocks request flow.
- No persistent storage for assets, rigs, frames, or exports.
- No auth/subscription/premium gating yet.
- Weapon, outfit, and effect workflows are not full studios yet.
- Motion Studio premium feature model is not implemented.

## Recommended Next UI Change

Replace the current top dropdown options with studio-level options only:

- Character Studio, enabled
- Weapon Studio, disabled or coming soon
- Motion Studio, locked premium

Optional later:

- Outfit Studio
- Effect Studio

Inside Character Studio, keep current character tools:

- Upload
- Skeleton overlay
- Edit Rig
- Basic movement timeline
- Effects quick buttons
- Export

## Near-Term Roadmap

### Phase A: Clean Character Studio

- Rename top selector item to `Character Studio`.
- Remove internal tools from top selector:
  - Skeleton
  - Layers
  - Animation
  - Export
- Keep Edit Rig as the entry point for rig editing.
- Move animation selection into right panel or compact timeline control.
- Keep export as a button/panel inside Character Studio.

### Phase B: Weapon Studio

- Add disabled `Weapon Studio` option first.
- Build weapon upload UI.
- Add weapon anchor preview.
- Support scale, rotation, x/y offset.
- Attach to left/right hand anchors.
- Save weapon metadata.
- Preview weapon during basic animations.

### Phase C: Motion Studio Premium

- Add locked `Motion Studio` option.
- Define premium gating.
- Add custom motion editor only after basic Character Studio is stable.
- Start with frame timing and motion presets before full keyframe editing.

### Phase D: Production Backend

- Add project model.
- Add async job model.
- Add queue/worker.
- Persist assets and metadata.
- Persist rig and manual edits.
- Persist generated frames.
- Add export history.

## Product Rules Going Forward

- Do not duplicate the same control in multiple places.
- Top selector changes the studio workflow, not small tools.
- Character Studio owns basic character movement.
- Motion Studio is for advanced/premium movement editing.
- Export remains inside the studio that generated the asset.
- Skeleton and layers are rig tools, not separate studios.
- Keep first screen functional, not a landing or explanation page.
- Keep UI dense, clean, and tool-like.
