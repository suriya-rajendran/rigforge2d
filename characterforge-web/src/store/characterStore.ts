import { create } from "zustand";
import type {
  AnimationName,
  CharacterInfo,
  CharacterPoseId,
  EffectName,
  CharacterProcessResult,
  CharacterLayerMeta,
  SkeletonRig,
} from "@/types/character";

export type UploadStatus = "idle" | "uploading" | "processing" | "ready" | "error";

interface CharacterStore {
  uploadStatus:    UploadStatus;
  uploadProgress:  number;
  errorMessage:    string | null;
  characterId:     string | null;
  characterInfo:   CharacterInfo | null;
  processResult:   CharacterProcessResult | null;
  previewFile:     File | null;
  previewUrl:      string | null;
  uploadedPoseId:  CharacterPoseId | null;
  uploadedPoseIds: CharacterPoseId[];
  activeAnimation: AnimationName;
  activeEffects:   EffectName[];
  showSkeleton:    boolean;
  manualSkeleton:  SkeletonRig | null;
  selectedJointId: string | null;
  skeletonSaving:  boolean;
  rigRevision:     number;

  setUploadStatus:    (s: UploadStatus, error?: string) => void;
  setUploadProgress:  (n: number) => void;
  setPreviewFile:     (file: File) => void;
  setUploadedPoseId:  (poseId: CharacterPoseId) => void;
  setUploadedPoseIds: (poseIds: CharacterPoseId[]) => void;
  setProcessResult:   (r: CharacterProcessResult) => void;
  setCharacterInfo:   (info: CharacterInfo) => void;
  setCharacterLayers: (layers: CharacterLayerMeta[]) => void;
  setActiveAnimation: (a: AnimationName) => void;
  setManualSkeleton:  (rig: SkeletonRig | null) => void;
  updateManualJoint:  (id: string, point: Partial<SkeletonRig["joints"][string]>) => void;
  setSelectedJoint:   (id: string | null) => void;
  setSkeletonSaving:  (saving: boolean) => void;
  bumpRigRevision:    () => void;
  toggleEffect:       (e: EffectName) => void;
  toggleSkeleton:     () => void;
  reset:              () => void;
}

const DEFAULT: Pick<
  CharacterStore,
  | "uploadStatus" | "uploadProgress" | "errorMessage"
  | "characterId" | "characterInfo" | "processResult" | "previewFile" | "previewUrl"
  | "uploadedPoseId" | "uploadedPoseIds" | "activeAnimation" | "activeEffects" | "showSkeleton"
  | "manualSkeleton" | "selectedJointId" | "skeletonSaving" | "rigRevision"
> = {
  uploadStatus:    "idle",
  uploadProgress:  0,
  errorMessage:    null,
  characterId:     null,
  characterInfo:   null,
  processResult:   null,
  previewFile:     null,
  previewUrl:      null,
  uploadedPoseId:  null,
  uploadedPoseIds: [],
  activeAnimation: "idle",
  activeEffects:   [],
  showSkeleton:    false,
  manualSkeleton:  null,
  selectedJointId: null,
  skeletonSaving:  false,
  rigRevision:     1,
};

export const useCharacterStore = create<CharacterStore>((set, get) => ({
  ...DEFAULT,

  setUploadStatus(s, error) {
    set({ uploadStatus: s, errorMessage: error ?? null });
  },

  setUploadProgress(n) {
    set({ uploadProgress: n });
  },

  setPreviewFile(file) {
    const prev = get().previewUrl;
    if (prev) URL.revokeObjectURL(prev);
    set({ previewFile: file, previewUrl: URL.createObjectURL(file) });
  },

  setUploadedPoseId(poseId) {
    set({ uploadedPoseId: poseId, uploadedPoseIds: [poseId] });
  },

  setUploadedPoseIds(poseIds) {
    set({ uploadedPoseId: poseIds[0] ?? null, uploadedPoseIds: poseIds });
  },

  setProcessResult(r) {
    set({ processResult: r, characterId: r.character_id });
  },

  setCharacterInfo(info) {
    set({
      characterInfo: info,
      manualSkeleton: info.rig ?? null,
      selectedJointId: info.rig?.joints?.nose ? "nose" : null,
    });
  },

  setCharacterLayers(layers) {
    const info = get().characterInfo;
    if (!info) return;
    set({ characterInfo: { ...info, layers } });
  },

  setActiveAnimation(a) {
    set({ activeAnimation: a });
  },

  setManualSkeleton(rig) {
    set({ manualSkeleton: rig });
  },

  updateManualJoint(id, point) {
    const rig = get().manualSkeleton;
    if (!rig || !rig.joints[id]) return;
    set({
      manualSkeleton: {
        ...rig,
        source: "manual",
        joints: {
          ...rig.joints,
          [id]: {
            ...rig.joints[id],
            ...point,
            source: "manual",
          },
        },
      },
    });
  },

  setSelectedJoint(id) {
    set({ selectedJointId: id });
  },

  setSkeletonSaving(saving) {
    set({ skeletonSaving: saving });
  },

  bumpRigRevision() {
    set((state) => ({ rigRevision: state.rigRevision + 1 }));
  },

  toggleEffect(e) {
    const { activeEffects } = get();
    set({
      activeEffects: activeEffects.includes(e)
        ? activeEffects.filter((x) => x !== e)
        : [...activeEffects, e],
    });
  },

  toggleSkeleton() {
    set((s) => ({ showSkeleton: !s.showSkeleton }));
  },

  reset() {
    const prev = get().previewUrl;
    if (prev) URL.revokeObjectURL(prev);
    set({ ...DEFAULT });
  },
}));
