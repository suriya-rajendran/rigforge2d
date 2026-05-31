export type AnimationName =
  | "idle" | "walk" | "run" | "jump"
  | "dash" | "attack_1" | "attack_2" | "hurt" | "death";

export type CharacterPoseId =
  | "front"
  | "side"
  | "back"
  | "attack"
  | "jump"
  | "hurt"
  | "death";

export type EffectName =
  | "aura" | "fire" | "ice" | "electric"
  | "dark" | "holy" | "ghost" | "blood" | "smoke";

export interface AnimationInfo {
  frame_count: number;
  fps:         number;
  loop:        boolean;
  method?:     string;
}

export interface SkeletonJoint {
  id: string;
  label: string;
  x: number | null;
  y: number | null;
  visible: boolean;
  locked: boolean;
  source: "auto" | "manual" | string;
}

export interface SkeletonBone {
  id: string;
  from: string;
  to: string;
}

export interface SkeletonAnchor {
  id: string;
  label: string;
  x: number | null;
  y: number | null;
  rotation: number;
  scale: number;
  visible: boolean;
}

export interface SkeletonRig {
  type: string;
  version: number;
  source: "auto" | "manual" | string;
  image_size: { width: number; height: number };
  joints: Record<string, SkeletonJoint>;
  bones: SkeletonBone[];
  anchors: Record<string, SkeletonAnchor>;
}

export interface CharacterLayerMeta {
  id: string;
  name: string;
  bone: string;
  anchor_joint: string;
  order: number;
  visible: boolean;
  locked: boolean;
  bbox: [number, number, number, number] | null;
  kind: string;
}

export interface ModularRigPart {
  id: string;
  name: string;
  kind: string;
  source_pose: CharacterPoseId | string;
  parent: string;
  bone: string;
  anchor_joint: string;
  pivot: string;
  depth: number;
  bbox: [number, number, number, number] | null;
  visible: boolean;
  locked: boolean;
}

export interface ModularPoseRig {
  type: string;
  version: number;
  pose_id: CharacterPoseId | string;
  image_size: { width: number; height: number };
  hierarchy: Array<{ id: string; parent: string | null }>;
  parts: ModularRigPart[];
  quality: {
    visible_joints: number;
    part_count: number;
    missing_parts: string[];
    status: string;
  };
}

export interface ModularRig {
  type: string;
  version: number;
  primary_pose?: CharacterPoseId | string;
  available_poses?: Array<CharacterPoseId | string>;
  animation_sources?: Partial<Record<AnimationName, CharacterPoseId | string>>;
  missing_requirements?: Record<string, string>;
  poses?: Record<string, ModularPoseRig>;
  pose_id?: CharacterPoseId | string;
  parts?: ModularRigPart[];
  quality?: ModularPoseRig["quality"];
}

export interface SkeletonResponse {
  character_id: string;
  revision: number;
  image_size: { width: number; height: number };
  skeleton: SkeletonRig;
  layers: CharacterLayerMeta[];
  modular_rig?: ModularRig;
}

export interface LayerResponse {
  character_id: string;
  revision: number;
  layers: CharacterLayerMeta[];
}

export interface LayerUpdatePayload {
  name?: string;
  visible?: boolean;
  locked?: boolean;
  order?: number;
  bone?: string;
  anchor_joint?: string;
  regenerate?: boolean;
}

// Matches backend ProcessResponse
export interface CharacterProcessResult {
  character_id:   string;
  animations:     string[];
  frame_size:     { width: number; height: number };
  landmark_count: number;
  available_poses: CharacterPoseId[];
  animation_pose_sources: Partial<Record<AnimationName, CharacterPoseId>>;
  animation_methods: Partial<Record<AnimationName, string>>;
  modular_rig?: ModularRig;
  message:        string;
}

// Matches backend CharacterInfoResponse
export interface CharacterInfo {
  character_id:   string;
  image_size:     { width: number; height: number };
  animations:     Record<string, AnimationInfo>;
  skeleton:       Record<string, [number, number] | null>;
  rig:            SkeletonRig;
  layers:         CharacterLayerMeta[];
  active_effects: string[];
  dress_slots:    string[];
  has_weapon:     boolean;
  available_poses: CharacterPoseId[];
  animation_pose_sources: Partial<Record<AnimationName, CharacterPoseId>>;
  animation_methods: Partial<Record<AnimationName, string>>;
  modular_rig?: ModularRig;
}
