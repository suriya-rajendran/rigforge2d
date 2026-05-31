# Character Animation Engine - 8-Direction Pose Rigging Pipeline

## Core Principle

Do not generate side-view walking animation by cutting, warping, or guessing from a front-view image.

A front view does not contain the depth information needed for a proper side-view walk cycle.

The engine must use direction-specific artwork:

- Front pose drives front-facing animations.
- Side-like directions drive side-facing walk/run animations.
- Skeleton and animation curves are shared.
- Image parts are separated per direction.
- Walk and run use bone transforms with phase offsets.

Supported directions:

```text
front
back
left
right
front_left
front_right
back_left
back_right
```

## MVP Scope

Build only:

- Human skeleton
- 8-direction internal model
- Partial direction input
- Front direction support
- Left/right direction support
- Part extraction
- Manual skeleton editor
- Idle animation
- Walk animation
- Run animation
- PNG sequence export
- Sprite sheet export

Do not build yet:

- Marketplace
- Authentication
- Subscriptions
- Multiplayer
- AI generation
- Dress system
- Weapon system
- Wing system
- Tail system
- Advanced attack, hurt, or death generation

## Upload Flow

Required:

Minimum:

1. `views/front.png`
2. `views/left.png` or `views/right.png`

Recommended:

1. `views/front.png`
2. `views/back.png`
3. `views/left.png`
4. `views/right.png`

Professional:

1. all 8 supported directions

## Pose Responsibilities

### Direction Responsibilities

Front and back currently generate idle.

Side-like directions currently generate idle, walk, and run:

```text
left
right
front_left
front_right
back_left
back_right
```

### Front Direction

The front pose is used for:

- Front-facing idle
- Front-facing rig inspection
- Front-facing part extraction
- Shared skeleton normalization

Detect front parts:

- Head
- Neck
- Torso
- Left upper arm
- Left lower arm
- Left hand
- Right upper arm
- Right lower arm
- Right hand
- Left thigh
- Left shin
- Left foot
- Right thigh
- Right shin
- Right foot

Find:

- Center vertical line
- Joint positions
- Limb boundaries

### Side-Like Directions

Side-like directions are used for:

- Walk
- Run
- Side-facing preview
- Side-view part extraction

Detect side parts:

- Head
- Neck
- Torso
- Front arm
- Back arm
- Front hand
- Back hand
- Front thigh
- Back thigh
- Front shin
- Back shin
- Front foot
- Back foot

## Part Separation Contract

Each pose produces transparent PNG layers.

Front pose layers:

```text
front_head.png
front_torso.png
front_left_upper_arm.png
front_left_lower_arm.png
front_left_hand.png
front_right_upper_arm.png
front_right_lower_arm.png
front_right_hand.png
front_left_thigh.png
front_left_shin.png
front_left_foot.png
front_right_thigh.png
front_right_shin.png
front_right_foot.png
```

Side pose layers:

```text
side_head.png
side_torso.png
side_front_arm.png
side_back_arm.png
side_front_hand.png
side_back_hand.png
side_front_thigh.png
side_back_thigh.png
side_front_shin.png
side_back_shin.png
side_front_foot.png
side_back_foot.png
```

## Human Skeleton Contract

Required joints and bones:

```text
Head
Neck
Chest
Spine
Pelvis
Shoulder_L
UpperArm_L
LowerArm_L
Hand_L
Shoulder_R
UpperArm_R
LowerArm_R
Hand_R
Thigh_L
Shin_L
Foot_L
Toe_L
Thigh_R
Shin_R
Foot_R
Toe_R
```

## Manual Skeleton Adjustment

Manual correction is mandatory.

The user must be able to:

- Move joints
- Rotate joints
- Scale bones
- Adjust attachment points
- Correct AI or heuristic mistakes

Automatic rigging is never the source of truth. Armor, capes, robes, long hair, wings, weapons, and unusual silhouettes can confuse automatic detection.

## Walk Animation Rule

Do not reverse limbs.

Do not flip the body.

Do not create side walk from a front image.

Correct walk generation:

```text
front_leg = WalkCurve(t)
back_leg = WalkCurve(t + 0.5)
front_arm = WalkCurve(t + 0.5)
back_arm = WalkCurve(t)
```

The back limb uses the same motion curve with a phase offset. It is not reverse playback.

## Layer Ordering

Side-view render order:

```text
Back Arm
Back Leg
Torso
Front Leg
Front Arm
Weapon
```

Depth must be maintained per animation frame.

## Animation Engine Contract

MVP deterministic animations:

- Idle
- Walk
- Run

Future deterministic animations:

- Jump
- Attack
- Hurt
- Death
- Dash
- Crouch
- Fall
- Landing
- Block
- Cast

The engine must use:

- Bone transforms
- Keyframes
- Interpolation
- Layer ordering
- Exportable metadata

## Rendering Pipeline

```text
Upload direction images
  -> part extraction
  -> skeleton generation
  -> manual skeleton adjustment
  -> animation preset
  -> frame generation
  -> sprite sheet builder
  -> PNG sequence export
  -> ZIP export
  -> Unity-ready output
```

## Future Systems

These are not part of the MVP, but the architecture should leave room for them.

Dress system:

- Helmet
- Armor
- Cape
- Gloves
- Boots
- Shoulder pads
- Masks
- Robes

Weapon system:

- Sword
- Axe
- Bow
- Spear
- Staff
- Gun
- Hammer

Wing system:

- Angel wings
- Dragon wings
- Mechanical wings
- Devil wings

Tail system:

- Wolf tail
- Fox tail
- Dragon tail
- Devil tail

## Future AI Phase

AI is not MVP.

Future options:

- SAM segmentation
- Pose estimation
- Automatic rig generation
- Character completion
- Missing limb reconstruction
- AI walk cycle prediction
- AI attack generation
- AI jump generation
- AI death generation

Possible tools:

- OpenCV
- NumPy
- Pillow
- MediaPipe
- YOLO Pose
- SAM
- ComfyUI
- AnimateDiff
- Custom animation models

## Implementation Rule

Engine first.

Animation first.

Production first.

Configuration driven.

Zero duplicate logic.

Modular architecture.
