"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Bone, Check, Copy, Loader2, Upload, User, Wand2, X } from "lucide-react";
import Image from "next/image";
import { cn } from "@/lib/utils";
import {
  getCharacterInfo,
  processCharacterPoses,
  processTestCharacterPoses,
  resetSkeletonData,
  updateSkeletonData,
} from "@/lib/api";
import { useCharacterStore } from "@/store/characterStore";
import { useStudioStore } from "@/store/studioStore";
import { PanelHeader, SidebarSection } from "./StudioPrimitives";
import type { AnimationName, CharacterPoseId } from "@/types/character";

const POSE_PROMPTS = [
  {
    id: "front",
    label: "Front",
    prompt: "Create a single full-body front-facing 2D game character pose, neutral standing stance, arms slightly away from body, legs visible, clean plain background, no extra characters, no multiple views.",
  },
  {
    id: "side",
    label: "Side",
    prompt: "Create a single full-body side-view 2D game character pose for walk and run animation, neutral standing stance, both legs and arms readable, clean plain background, no extra characters, no multiple views.",
  },
  {
    id: "back",
    label: "Back",
    prompt: "Create a single full-body back-facing 2D game character pose, neutral standing stance, head to feet visible, arms slightly away from body, clean plain background, no extra characters, no multiple views.",
  },
  {
    id: "attack",
    label: "Attack",
    prompt: "Create a single full-body 2D game character attack-ready pose, dominant hand and arms clearly visible, empty hands, balanced stance, clean plain background, no motion blur, no extra characters, no multiple views.",
  },
  {
    id: "jump",
    label: "Jump",
    prompt: "Create a single full-body 2D game character jump pose, knees bent or airborne stance, arms and legs clearly visible, clean plain background, no extra characters, no multiple views.",
  },
  {
    id: "hurt",
    label: "Hurt",
    prompt: "Create a single full-body 2D game character hurt pose, readable damage reaction, body leaning slightly back, limbs visible, clean plain background, no extra characters, no multiple views.",
  },
  {
    id: "death",
    label: "Death",
    prompt: "Create a single full-body 2D game character death or fallen pose, complete body visible, readable silhouette, clean plain background, no extra characters, no multiple views.",
  },
] as const;

const POSE_DEFAULT_ANIMATION: Record<(typeof POSE_PROMPTS)[number]["id"], AnimationName> = {
  front: "idle",
  side: "walk",
  back: "idle",
  attack: "attack_1",
  jump: "jump",
  hurt: "hurt",
  death: "death",
};

const POSE_MOVEMENTS: Record<CharacterPoseId, string> = {
  front: "Idle",
  side: "Walk, Run, Dash",
  back: "Back idle",
  attack: "Attack 1, Attack 2",
  jump: "Jump",
  hurt: "Hurt",
  death: "Death",
};

export function LeftPanel() {
  const {
    uploadStatus, previewUrl,
    characterId, showSkeleton, manualSkeleton, skeletonSaving,
    setUploadStatus, setPreviewFile, setProcessResult,
    setCharacterInfo, setManualSkeleton, setSelectedJoint,
    setSkeletonSaving, bumpRigRevision, toggleSkeleton, reset,
    setActiveAnimation, setUploadedPoseIds,
  } = useCharacterStore();
  const {
    activeMode,
    showAdvancedJoints,
    setActiveMode,
    setPlaying,
    setZoom,
    setShowAdvancedJoints,
  } = useStudioStore();

  const inputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pendingUploadPoseRef = useRef<CharacterPoseId>("front");
  const [selectedPoseId, setSelectedPoseId] = useState<CharacterPoseId>("front");
  const [poseFiles, setPoseFiles] = useState<Partial<Record<CharacterPoseId, File>>>({});
  const [posePreviewUrls, setPosePreviewUrls] = useState<Partial<Record<CharacterPoseId, string>>>({});
  const [copiedPrompt, setCopiedPrompt] = useState(false);
  const isProcessing = uploadStatus === "uploading" || uploadStatus === "processing";
  const selectedPose = POSE_PROMPTS.find((pose) => pose.id === selectedPoseId) ?? POSE_PROMPTS[0];
  const skeletonVisible = showSkeleton;
  const isEditingRig = activeMode === "skeleton";
  const stagedPoseCount = Object.keys(poseFiles).length;

  const resetPosePanelScroll = useCallback(() => {
    window.requestAnimationFrame(() => {
      if (scrollRef.current) {
        scrollRef.current.scrollTop = 0;
      }
    });
  }, []);

  const handleCopyPrompt = useCallback(async () => {
    await navigator.clipboard.writeText(selectedPose.prompt);
    setCopiedPrompt(true);
    window.setTimeout(() => setCopiedPrompt(false), 1500);
  }, [selectedPose.prompt]);

  const stagePoseFile = useCallback(
    (file: File, poseId: CharacterPoseId) => {
      if (!file.type.startsWith("image/")) {
        setUploadStatus("error", "Please upload a PNG or image file.");
        return;
      }

      setPoseFiles((current) => ({ ...current, [poseId]: file }));
      setPosePreviewUrls((current) => {
        const previous = current[poseId];
        if (previous) URL.revokeObjectURL(previous);
        return { ...current, [poseId]: URL.createObjectURL(file) };
      });
      setSelectedPoseId(poseId);
      setUploadStatus("idle");
    },
    [setUploadStatus],
  );

  const openPoseUpload = useCallback((poseId: CharacterPoseId) => {
    pendingUploadPoseRef.current = poseId;
    setSelectedPoseId(poseId);
    inputRef.current?.click();
  }, []);

  const removeStagedPose = useCallback((poseId: CharacterPoseId) => {
    setPoseFiles((current) => {
      const next = { ...current };
      delete next[poseId];
      return next;
    });
    setPosePreviewUrls((current) => {
      const previous = current[poseId];
      if (previous) URL.revokeObjectURL(previous);
      const next = { ...current };
      delete next[poseId];
      return next;
    });
  }, []);

  const clearStagedPoses = useCallback(() => {
    Object.values(posePreviewUrls).forEach((url) => {
      if (url) URL.revokeObjectURL(url);
    });
    setPoseFiles({});
    setPosePreviewUrls({});
  }, [posePreviewUrls]);

  const handleProcessPoses = useCallback(
    async () => {
      const entries = POSE_PROMPTS
        .map((pose) => ({ poseId: pose.id, file: poseFiles[pose.id] }))
        .filter((entry): entry is { poseId: CharacterPoseId; file: File } => !!entry.file);

      if (entries.length === 0) {
        setUploadStatus("error", "Add at least one pose image before processing.");
        return;
      }

      reset();
      setPreviewFile(entries[0].file);
      setUploadStatus("uploading");
      try {
        setUploadStatus("processing");
        const result = await processCharacterPoses(entries);
        setProcessResult(result);
        const poseIds = result.available_poses.length > 0
          ? result.available_poses
          : entries.map((entry) => entry.poseId);
        setUploadedPoseIds(poseIds);
        setActiveAnimation(POSE_DEFAULT_ANIMATION[poseIds[0] ?? "front"]);
        setPlaying(true);
        setCharacterInfo(await getCharacterInfo(result.character_id));
        setUploadStatus("ready");
        clearStagedPoses();
      } catch (e: unknown) {
        const message = e instanceof Error ? e.message : "Processing failed. Is the server running?";
        reset();
        setUploadStatus(
          "error",
          message,
        );
      }
    },
    [clearStagedPoses, poseFiles, reset, setActiveAnimation, setCharacterInfo, setPlaying, setPreviewFile, setProcessResult, setUploadedPoseIds, setUploadStatus],
  );

  const handleProcessTestPoses = useCallback(
    async () => {
      reset();
      setUploadStatus("processing");
      try {
        const result = await processTestCharacterPoses();
        setProcessResult(result);
        const poseIds: CharacterPoseId[] = result.available_poses.length > 0 ? result.available_poses : ["front"];
        setUploadedPoseIds(poseIds);
        setActiveAnimation(POSE_DEFAULT_ANIMATION[poseIds[0] ?? "front"]);
        setPlaying(true);
        setCharacterInfo(await getCharacterInfo(result.character_id));
        setUploadStatus("ready");
        clearStagedPoses();
      } catch (e: unknown) {
        const message = e instanceof Error ? e.message : "Test processing failed. Is the server running?";
        reset();
        setUploadStatus("error", message);
      }
    },
    [clearStagedPoses, reset, setActiveAnimation, setCharacterInfo, setPlaying, setProcessResult, setUploadedPoseIds, setUploadStatus],
  );

  useEffect(() => {
    resetPosePanelScroll();
  }, [resetPosePanelScroll]);

  const handleToggleSkeleton = useCallback(() => {
    const nextVisible = !showSkeleton;
    toggleSkeleton();
    setActiveMode(nextVisible ? "skeleton" : "character");
    setPlaying(!nextVisible);
    setZoom(nextVisible ? 3 : 1);
  }, [setActiveMode, setPlaying, setZoom, showSkeleton, toggleSkeleton]);

  const handleSaveSkeleton = useCallback(async () => {
    if (!characterId || !manualSkeleton) return;
    setSkeletonSaving(true);
    try {
      const response = await updateSkeletonData(characterId, manualSkeleton);
      setManualSkeleton(response.skeleton);
      setCharacterInfo(await getCharacterInfo(characterId));
      setSelectedJoint(null);
      bumpRigRevision();
      if (useCharacterStore.getState().showSkeleton) {
        toggleSkeleton();
      }
      setPlaying(true);
      setActiveMode("character");
      setZoom(1);
    } finally {
      setSkeletonSaving(false);
    }
  }, [
    bumpRigRevision,
    characterId,
    manualSkeleton,
    setActiveMode,
    setCharacterInfo,
    setManualSkeleton,
    setSelectedJoint,
    setSkeletonSaving,
    setPlaying,
    setZoom,
    toggleSkeleton,
  ]);

  const handleResetSkeleton = useCallback(async () => {
    if (!characterId) return;
    setSkeletonSaving(true);
    try {
      const response = await resetSkeletonData(characterId);
      setManualSkeleton(response.skeleton);
      setCharacterInfo(await getCharacterInfo(characterId));
      setSelectedJoint(null);
      bumpRigRevision();
      if (useCharacterStore.getState().showSkeleton) {
        toggleSkeleton();
      }
      setPlaying(true);
      setActiveMode("character");
      setZoom(1);
    } finally {
      setSkeletonSaving(false);
    }
  }, [
    bumpRigRevision,
    characterId,
    setActiveMode,
    setCharacterInfo,
    setManualSkeleton,
    setSelectedJoint,
    setSkeletonSaving,
    setPlaying,
    setZoom,
    toggleSkeleton,
  ]);

  return (
    <aside className="flex h-full min-h-0 flex-col border-r border-[#E5E7EB] bg-white">
      <PanelHeader icon={<User size={17} />} title="Character" />

      <div ref={scrollRef} className="studio-scrollbar min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
        {!previewUrl && uploadStatus !== "ready" && (
          <SidebarSection className="p-0">
            <div className="sticky top-0 z-10 flex items-center justify-between border-b border-[#E5E7EB] bg-white px-3 py-3">
              <div>
                <h3 className="text-[11px] font-black uppercase tracking-[0.16em] text-[#6B7280]">Pose library</h3>
                <p className="mt-1 text-xs font-bold text-[#111827]">{stagedPoseCount}/{POSE_PROMPTS.length} uploaded</p>
              </div>
              <button
                type="button"
                onClick={handleCopyPrompt}
                title={`Copy ${selectedPose.label} prompt`}
                className={cn(
                  "flex h-9 w-9 items-center justify-center rounded-lg border text-[#4B5563] transition-colors",
                  copiedPrompt
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-[#E5E7EB] bg-white hover:border-[#CBD5E1] hover:text-[#111827]",
                )}
              >
                {copiedPrompt ? <Check size={16} /> : <Copy size={16} />}
              </button>
              <button
                type="button"
                onClick={handleProcessTestPoses}
                disabled={isProcessing}
                title="Load hardcoded test pose"
                className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#4B5563] transition-colors hover:border-[#2563EB] hover:text-[#2563EB] disabled:cursor-not-allowed disabled:opacity-45"
              >
                {isProcessing ? <Loader2 size={15} className="animate-spin" /> : <Wand2 size={15} />}
              </button>
            </div>
            <div className="divide-y divide-[#F1F5F9]">
              {POSE_PROMPTS.map((pose) => (
                <div
                  key={pose.id}
                  onClick={() => setSelectedPoseId(pose.id)}
                  className={cn(
                    "flex w-full cursor-pointer items-center gap-3 px-3 py-2.5 transition-colors",
                    selectedPoseId === pose.id
                      ? "bg-[#EFF6FF]"
                      : poseFiles[pose.id]
                        ? "bg-white hover:bg-emerald-50/50"
                        : "bg-white hover:bg-[#F8FAFC]",
                  )}
                >
                  <button
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      if (poseFiles[pose.id]) {
                        removeStagedPose(pose.id);
                      } else {
                        openPoseUpload(pose.id);
                      }
                    }}
                    title={poseFiles[pose.id] ? `Remove ${pose.label} pose` : `Upload ${pose.label} pose`}
                    className={cn(
                      "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border transition-colors",
                      poseFiles[pose.id]
                        ? "border-emerald-200 bg-emerald-50 text-emerald-700 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                        : selectedPoseId === pose.id
                          ? "border-[#2563EB] bg-white text-[#2563EB] hover:bg-[#EFF6FF]"
                          : "border-[#E5E7EB] bg-[#F8FAFC] text-[#6B7280] hover:border-[#2563EB] hover:text-[#2563EB]",
                    )}
                  >
                    {poseFiles[pose.id] ? <Check size={14} /> : <Upload size={14} />}
                  </button>
                  {posePreviewUrls[pose.id] && (
                    <span className="relative h-10 w-8 shrink-0 overflow-hidden rounded-md border border-[#E5E7EB] bg-white">
                      <Image
                        src={posePreviewUrls[pose.id]!}
                        alt={`${pose.label} pose`}
                        fill
                        sizes="32px"
                        className="object-contain"
                        unoptimized
                      />
                    </span>
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-black text-[#111827]">{pose.label}</span>
                    <span className="mt-0.5 block truncate text-[11px] font-semibold text-[#6B7280]">
                      {POSE_MOVEMENTS[pose.id]}
                    </span>
                  </span>
                  {selectedPoseId === pose.id && (
                    <span className="rounded-md border border-[#BFDBFE] bg-white px-2 py-1 text-[10px] font-black uppercase tracking-wide text-[#2563EB]">
                      Active
                    </span>
                  )}
                </div>
              ))}
            </div>
          </SidebarSection>
        )}

        {previewUrl && (
          <SidebarSection className="p-0">
            <div className="relative flex min-h-48 flex-col items-center justify-center rounded-xl p-4 text-center">
              <div className="relative flex h-40 w-full items-center justify-center overflow-hidden rounded-lg border border-[#E5E7EB] bg-white">
                <Image
                  src={previewUrl}
                  alt="Character preview"
                  width={220}
                  height={220}
                  className="max-h-36 w-auto max-w-full object-contain"
                  unoptimized
                />
                {!isProcessing && (
                  <button
                    onClick={(e) => { e.stopPropagation(); reset(); }}
                    title="Remove image"
                    className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#6B7280] shadow-sm hover:text-[#111827]"
                  >
                    <X size={14} />
                  </button>
                )}
              </div>

              {isProcessing && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 rounded-xl bg-white/90">
                  <Loader2 size={22} className="animate-spin text-[#2563EB]" />
                  <span className="text-sm font-semibold text-[#374151]">
                    {uploadStatus === "uploading" ? "Uploading..." : "Processing..."}
                  </span>
                </div>
              )}
            </div>
          </SidebarSection>
        )}

        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) stagePoseFile(f, pendingUploadPoseRef.current);
            e.currentTarget.value = "";
          }}
        />

        {uploadStatus === "ready" && characterId && (
          <SidebarSection title="Modular rig">
            <button
              onClick={handleToggleSkeleton}
              className={cn(
                "flex w-full items-center justify-between rounded-lg border px-3 py-2.5 text-sm font-bold",
                skeletonVisible
                  ? "border-[#2563EB] bg-[#EFF6FF] text-[#1D4ED8]"
                  : "border-[#E5E7EB] bg-white text-[#374151] hover:border-[#CBD5E1]",
              )}
            >
              <span className="flex items-center gap-2">
                <Bone size={15} />
                Edit Modular Skeleton
              </span>
              <span className={cn("relative h-5 w-9 rounded-full", skeletonVisible ? "bg-[#2563EB]" : "bg-[#D1D5DB]")}>
                <span className={cn("absolute top-1 h-3 w-3 rounded-full bg-white transition-all", skeletonVisible ? "left-5" : "left-1")} />
              </span>
            </button>

            <div className={cn("mt-2 grid gap-2", showSkeleton ? "grid-cols-1" : "hidden")}>
              {showSkeleton && (
                <label
                  className={cn(
                    "flex h-9 items-center gap-2 rounded-lg border border-[#E5E7EB] bg-white px-2 text-xs font-bold text-[#374151]",
                    "justify-center",
                  )}
                >
                  Advanced
                  <input
                    type="checkbox"
                    checked={showAdvancedJoints}
                    onChange={(event) => setShowAdvancedJoints(event.target.checked)}
                    className="h-4 w-4 accent-[#2563EB]"
                  />
                </label>
              )}
            </div>

            {isEditingRig && (
              <div className="mt-2 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={handleSaveSkeleton}
                  disabled={skeletonSaving || !manualSkeleton}
                  className="flex h-10 items-center justify-center rounded-lg bg-[#111827] px-3 text-sm font-black text-white transition-colors hover:bg-black disabled:opacity-55"
                >
                  {skeletonSaving ? <Loader2 size={16} className="animate-spin" /> : "Save Rig"}
                </button>
                <button
                  type="button"
                  onClick={handleResetSkeleton}
                  disabled={skeletonSaving}
                  className="h-10 rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm font-bold text-[#374151] transition-colors hover:bg-[#F8FAFC] disabled:opacity-55"
                >
                  Reset Auto
                </button>
              </div>
            )}
          </SidebarSection>
        )}
      </div>

      {!previewUrl && uploadStatus !== "ready" && (
        <div className="shrink-0 border-t border-[#E5E7EB] bg-white p-4">
          <button
            type="button"
            onClick={handleProcessPoses}
            disabled={stagedPoseCount === 0 || isProcessing}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-[#111827] px-3 text-sm font-black text-white transition-colors hover:bg-black disabled:cursor-not-allowed disabled:opacity-45"
          >
            {isProcessing ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />}
            Process {stagedPoseCount || ""} Pose{stagedPoseCount === 1 ? "" : "s"}
          </button>
        </div>
      )}
    </aside>
  );
}
