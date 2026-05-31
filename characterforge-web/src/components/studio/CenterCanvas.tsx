"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Image from "next/image";
import {
  Download, Grid3X3, Maximize2, PanelLeft, PanelRight, Pause, Play, RotateCcw,
  Upload, Wand2, ZoomIn, ZoomOut,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { getBasePreviewUrl, getPreviewFrameUrl, getRigPreviewUrl, updateSkeletonData } from "@/lib/api";
import { useCharacterStore } from "@/store/characterStore";
import { useStudioStore, type StudioMode } from "@/store/studioStore";
import { ToolbarButton } from "./StudioPrimitives";
import type { AnimationName, CharacterPoseId, SkeletonRig } from "@/types/character";

const BG_OPTIONS = [
  { value: "checker", label: "Checker" },
  { value: "#ffffff", label: "White" },
  { value: "#F8FAFC", label: "Gray" },
  { value: "#111827", label: "Dark" },
];

const GRID_STYLES: Record<string, { minor: string; major: string }> = {
  checker: {
    minor: "rgba(37, 99, 235, 0.18)",
    major: "rgba(37, 99, 235, 0.32)",
  },
  "#ffffff": {
    minor: "rgba(17, 24, 39, 0.12)",
    major: "rgba(17, 24, 39, 0.22)",
  },
  "#F8FAFC": {
    minor: "rgba(17, 24, 39, 0.14)",
    major: "rgba(17, 24, 39, 0.26)",
  },
  "#111827": {
    minor: "rgba(255, 255, 255, 0.16)",
    major: "rgba(255, 255, 255, 0.30)",
  },
};

const MODE_TITLES = {
  studio: "Studio Preview",
  character: "Character Preview",
  skeleton: "Manual Skeleton",
  layers: "Layer Preview",
  weapons: "Weapon Preview",
  effects: "Effect Preview",
  animation: "Animation Preview",
  export: "Export Preview",
};

const STUDIO_MODES = [
  { label: "Character", mode: "character" },
  { label: "Skeleton", mode: "skeleton" },
  { label: "Layers", mode: "layers" },
  { label: "Weapons", mode: "weapons" },
  { label: "Effects", mode: "effects" },
  { label: "Animation", mode: "animation" },
  { label: "Export", mode: "export" },
] satisfies { label: string; mode: StudioMode }[];

const ANIMATION_OPTIONS = [
  { value: "idle", label: "Idle" },
  { value: "walk", label: "Walk" },
  { value: "run", label: "Run" },
  { value: "jump", label: "Jump" },
  { value: "dash", label: "Dash" },
  { value: "attack_1", label: "Attack 1" },
  { value: "attack_2", label: "Attack 2" },
  { value: "hurt", label: "Hurt" },
  { value: "death", label: "Death" },
] as const;

const POSE_ANIMATION_OPTIONS: Record<CharacterPoseId, AnimationName[]> = {
  front: ["idle"],
  side: ["walk", "run", "dash"],
  back: ["idle"],
  attack: ["attack_1", "attack_2"],
  jump: ["jump"],
  hurt: ["hurt"],
  death: ["death"],
};

const ANIMATION_METHOD_LABELS: Record<string, string> = {
  keyframe_puppet: "Puppet",
  pose_keyframes: "Pose",
  base_keyframes: "Base",
};

const MAIN_JOINT_IDS = new Set([
  "nose",
  "left_shoulder",
  "right_shoulder",
  "left_elbow",
  "right_elbow",
  "left_wrist",
  "right_wrist",
  "left_hip",
  "right_hip",
  "left_knee",
  "right_knee",
  "left_ankle",
  "right_ankle",
]);

function boneColor(boneId: string, from: string, to: string) {
  const key = `${boneId} ${from} ${to}`;
  if (key.includes("left_upper_arm")) return "#22C55E";
  if (key.includes("left_lower_arm") || key.includes("left_hand")) return "#F97316";
  if (key.includes("right_upper_arm")) return "#14B8A6";
  if (key.includes("right_lower_arm") || key.includes("right_hand")) return "#2563EB";
  if (key.includes("left_upper_leg") || key.includes("left_lower_leg") || key.includes("left_heel") || key.includes("left_toe")) return "#38BDF8";
  if (key.includes("right_upper_leg") || key.includes("right_lower_leg") || key.includes("right_heel") || key.includes("right_toe")) return "#84CC16";
  if (key.includes("torso") || key.includes("shoulder") || key.includes("hips")) return "#EAB308";
  if (key.includes("neck") || key.includes("head") || key.includes("face") || key.includes("eye") || key.includes("ear")) return "#EF4444";
  return "#A855F7";
}

function SkeletonOverlay({
  rig,
  selectedJointId,
  editable,
  showAdvancedJoints,
  zoom,
  onSelect,
  onMove,
  onCommit,
}: {
  rig: SkeletonRig;
  selectedJointId: string | null;
  editable: boolean;
  showAdvancedJoints: boolean;
  zoom: number;
  onSelect: (id: string) => void;
  onMove: (id: string, x: number, y: number) => void;
  onCommit: (id: string, x: number, y: number) => void;
}) {
  const overlayRef = useRef<HTMLDivElement>(null);
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const lastPointRef = useRef<{ id: string; x: number; y: number } | null>(null);
  const width = rig.image_size.width;
  const height = rig.image_size.height;
  const inverseZoom = 1 / Math.max(0.35, zoom);
  const jointSize = Math.min(34, Math.max(5, 14 * inverseZoom));
  const selectedRingSize = Math.min(7, Math.max(2, 2 * inverseZoom));
  const boneStroke = Math.min(5, Math.max(1.35, 2.2 * inverseZoom));

  const moveJoint = useCallback(
    (event: React.PointerEvent, jointId: string) => {
      const rect = overlayRef.current?.getBoundingClientRect();
      if (!rect) return;
      const x = ((event.clientX - rect.left) / rect.width) * width;
      const y = ((event.clientY - rect.top) / rect.height) * height;
      onMove(
        jointId,
        Math.round(Math.min(width, Math.max(0, x))),
        Math.round(Math.min(height, Math.max(0, y))),
      );
      lastPointRef.current = {
        id: jointId,
        x: Math.round(Math.min(width, Math.max(0, x))),
        y: Math.round(Math.min(height, Math.max(0, y))),
      };
    },
    [height, onMove, width],
  );

  return (
    <div
      ref={overlayRef}
      data-skeleton-overlay
      className={cn("absolute inset-0 z-20", editable ? "touch-none" : "pointer-events-none")}
      onPointerMove={(event) => {
        if (editable && draggingId) moveJoint(event, draggingId);
      }}
      onPointerUp={(event) => {
        if (editable && draggingId) {
          overlayRef.current?.releasePointerCapture(event.pointerId);
          const lastPoint = lastPointRef.current;
          if (lastPoint?.id === draggingId) {
            onCommit(lastPoint.id, lastPoint.x, lastPoint.y);
          }
          lastPointRef.current = null;
          setDraggingId(null);
        }
      }}
      onPointerCancel={() => {
        lastPointRef.current = null;
        setDraggingId(null);
      }}
    >
      <svg className="absolute inset-0 h-full w-full" viewBox={`0 0 ${width} ${height}`}>
        {rig.bones.map((bone) => {
          if (!showAdvancedJoints && (!MAIN_JOINT_IDS.has(bone.from) || !MAIN_JOINT_IDS.has(bone.to))) {
            return null;
          }
          const start = rig.joints[bone.from];
          const end = rig.joints[bone.to];
          if (!start?.visible || !end?.visible || start.x == null || start.y == null || end.x == null || end.y == null) {
            return null;
          }
          const color = boneColor(bone.id, bone.from, bone.to);
          return (
            <g key={bone.id}>
              <line
                x1={start.x}
                y1={start.y}
                x2={end.x}
                y2={end.y}
                stroke="rgba(17,24,39,0.72)"
                strokeWidth={boneStroke + 2.5}
                strokeLinecap="round"
                opacity="0.72"
              />
              <line
                x1={start.x}
                y1={start.y}
                x2={end.x}
                y2={end.y}
                stroke={color}
                strokeWidth={boneStroke}
                strokeLinecap="round"
                opacity="0.96"
              />
            </g>
          );
        })}
      </svg>

      {Object.values(rig.joints).map((joint) => {
        if (!showAdvancedJoints && !MAIN_JOINT_IDS.has(joint.id)) return null;
        if (!joint.visible || joint.x == null || joint.y == null) return null;
        const selected = selectedJointId === joint.id;
        return (
          <button
            key={joint.id}
            type="button"
            title={joint.label}
            onPointerDown={(event) => {
              if (!editable) return;
              event.preventDefault();
              overlayRef.current?.setPointerCapture(event.pointerId);
              setDraggingId(joint.id);
              onSelect(joint.id);
              moveJoint(event, joint.id);
            }}
            className={cn(
              "absolute rounded-full border-2 shadow-sm transition-[background-color,width,height] duration-100",
              selected
                ? "border-white bg-[#EF4444] ring-2 ring-[#EF4444]"
                : cn("border-white bg-[#111827]", editable && "hover:bg-[#EF4444]"),
            )}
            style={{
              width: jointSize,
              height: jointSize,
              borderWidth: Math.min(4, Math.max(1.5, 2 * inverseZoom)),
              ["--tw-ring-offset-width" as string]: "0px",
              ["--tw-ring-width" as string]: selected ? `${selectedRingSize}px` : undefined,
              boxShadow: "0 0 0 1px rgba(17,24,39,0.55), 0 4px 10px rgba(15,23,42,0.22)",
              left: `${(joint.x / width) * 100}%`,
              top: `${(joint.y / height) * 100}%`,
              transform: "translate(-50%, -50%)",
            }}
          />
        );
      })}
    </div>
  );
}

export function CenterCanvas({
  leftPanelOpen,
  rightPanelOpen,
  onToggleLeftPanel,
  onToggleRightPanel,
}: {
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;
  onToggleLeftPanel: () => void;
  onToggleRightPanel: () => void;
}) {
  const {
    characterId, activeAnimation, uploadStatus, characterInfo, uploadedPoseId, uploadedPoseIds,
    showSkeleton, manualSkeleton, selectedJointId, rigRevision,
    setManualSkeleton, setSelectedJoint, updateManualJoint, bumpRigRevision,
    setActiveAnimation, toggleSkeleton,
  } = useCharacterStore();

  const {
    activeMode, isPlaying, zoom, canvasBackground, showGrid, previewSize,
    showAdvancedJoints, currentFrame, playbackFps,
    setActiveMode, setPlaying, setZoom, setCanvasBackground, setShowGrid, setPreviewSize,
    setCurrentFrame, setPlaybackFps,
  } = useStudioStore();

  const ready = uploadStatus === "ready" && !!characterId;
  const rigPreviewSrc = ready ? getRigPreviewUrl(characterId!, rigRevision) : null;
  const basePreviewSrc = ready ? getBasePreviewUrl(characterId!, rigRevision) : null;
  const animationInfo = characterInfo?.animations[activeAnimation];
  const animationMethodLabel = animationInfo?.method
    ? ANIMATION_METHOD_LABELS[animationInfo.method] ?? animationInfo.method.replaceAll("_", " ")
    : null;
  const imageSize = characterInfo?.image_size ?? { width: 200, height: 300 };
  const frameCount = animationInfo?.frame_count ?? 0;
  const fps = animationInfo?.fps ?? 12;
  const previewFps = Math.min(fps, playbackFps);
  const availablePoseIds = uploadedPoseIds.length > 0 ? uploadedPoseIds : uploadedPoseId ? [uploadedPoseId] : [];
  const availableAnimations = new Set(
    availablePoseIds.flatMap((poseId) => POSE_ANIMATION_OPTIONS[poseId]),
  );
  const movementOptions = availableAnimations.size > 0
    ? ANIMATION_OPTIONS.filter((item) => availableAnimations.has(item.value))
    : ANIMATION_OPTIONS;
  const safeFrame = frameCount > 0 ? Math.min(currentFrame, frameCount - 1) : 0;
  const frameSrc = ready && frameCount > 0
    ? getPreviewFrameUrl(characterId!, activeAnimation, safeFrame, rigRevision)
    : null;
  const [failedFrameSrc, setFailedFrameSrc] = useState<string | null>(null);
  const framePreviewFailed = !!frameSrc && failedFrameSrc === frameSrc;
  const shouldUseBasePreview = activeMode === "skeleton" || showSkeleton;
  const shouldUseRigPreview = activeMode === "layers" || framePreviewFailed;
  const previewSrc = shouldUseBasePreview
    ? basePreviewSrc ?? rigPreviewSrc ?? frameSrc
    : shouldUseRigPreview
    ? rigPreviewSrc ?? frameSrc
    : frameSrc ?? rigPreviewSrc;
  const [loadedPreviewSrc, setLoadedPreviewSrc] = useState<string | null>(null);
  const stablePreviewSrc = loadedPreviewSrc ?? previewSrc;
  const canEditSkeleton = showSkeleton;
  const playbackBlocked = showSkeleton;
  const shouldShowSkeletonOverlay = showSkeleton;
  const gridStyle = GRID_STYLES[canvasBackground] ?? GRID_STYLES.checker;
  const solidCanvasBackground = canvasBackground === "checker" ? "#F3F4F6" : canvasBackground;
  const checkerBackground = `
    linear-gradient(45deg, #E5E7EB 25%, transparent 25%),
    linear-gradient(-45deg, #E5E7EB 25%, transparent 25%),
    linear-gradient(45deg, transparent 75%, #E5E7EB 75%),
    linear-gradient(-45deg, transparent 75%, #E5E7EB 75%)
  `;
  const gridBackground = `
    linear-gradient(${gridStyle.minor} 1px, transparent 1px),
    linear-gradient(90deg, ${gridStyle.minor} 1px, transparent 1px),
    linear-gradient(${gridStyle.major} 1px, transparent 1px),
    linear-gradient(90deg, ${gridStyle.major} 1px, transparent 1px)
  `;
  const canvasBackgroundImage = [
    showGrid ? gridBackground : null,
    canvasBackground === "checker" ? checkerBackground : null,
  ].filter(Boolean).join(",");
  const canvasBackgroundSize = [
    showGrid ? "32px 32px, 32px 32px, 128px 128px, 128px 128px" : null,
    canvasBackground === "checker" ? "24px 24px, 24px 24px, 24px 24px, 24px 24px" : null,
  ].filter(Boolean).join(",");
  const canvasBackgroundPosition = [
    showGrid ? "0 0, 0 0, 0 0, 0 0" : null,
    canvasBackground === "checker" ? "0 0, 0 12px, 12px -12px, -12px 0px" : null,
  ].filter(Boolean).join(",");

  useEffect(() => {
    setCurrentFrame(0);
  }, [activeAnimation, characterId, rigRevision, setCurrentFrame]);

  useEffect(() => {
    if (!ready || movementOptions.some((item) => item.value === activeAnimation)) return;
    const nextAnimation = movementOptions[0]?.value;
    if (nextAnimation) {
      setActiveAnimation(nextAnimation);
      setPlaying(true);
    }
  }, [activeAnimation, movementOptions, ready, setActiveAnimation, setPlaying]);

  useEffect(() => {
    if (!previewSrc) return;

    let cancelled = false;
    const image = new window.Image();
    image.onload = () => {
      if (!cancelled) setLoadedPreviewSrc(previewSrc);
    };
    image.onerror = () => {
      if (!cancelled && previewSrc === frameSrc && frameSrc) {
        setFailedFrameSrc(frameSrc);
      }
    };
    image.src = previewSrc;

    return () => {
      cancelled = true;
    };
  }, [frameSrc, previewSrc]);

  useEffect(() => {
    if (!isPlaying || playbackBlocked || frameCount <= 1) return;
    const interval = window.setInterval(() => {
      const { currentFrame: latestFrame } = useStudioStore.getState();
      const nextFrame = latestFrame + 1;
      if (nextFrame >= frameCount) {
        if (animationInfo?.loop) {
          setCurrentFrame(0);
        } else {
          setCurrentFrame(frameCount - 1);
          setPlaying(false);
        }
        return;
      }
      setCurrentFrame(nextFrame);
    }, Math.max(40, Math.round(1000 / previewFps)));

    return () => window.clearInterval(interval);
  }, [animationInfo?.loop, frameCount, isPlaying, playbackBlocked, previewFps, setCurrentFrame, setPlaying]);

  const handleWheel = useCallback((e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      setZoom(zoom + (e.deltaY < 0 ? 0.08 : -0.08));
    }
  }, [setZoom, zoom]);

  const handleModeChange = useCallback(
    (mode: StudioMode) => {
      setActiveMode(mode);
      if (mode === "skeleton") {
        if (!useCharacterStore.getState().showSkeleton) {
          toggleSkeleton();
        }
        setPlaying(false);
        setZoom(3);
        return;
      }
      if (useCharacterStore.getState().showSkeleton) {
        toggleSkeleton();
      }
      setPlaying(true);
      setZoom(1);
    },
    [setActiveMode, setPlaying, setZoom, toggleSkeleton],
  );

  const commitManualJoint = useCallback(
    async (id: string, x: number, y: number) => {
      if (!characterId) return;
      const currentRig = useCharacterStore.getState().manualSkeleton;
      if (!currentRig?.joints[id]) return;

      const nextRig: SkeletonRig = {
        ...currentRig,
        source: "manual",
        joints: {
          ...currentRig.joints,
          [id]: {
            ...currentRig.joints[id],
            x,
            y,
            visible: true,
            source: "manual",
          },
        },
      };

      setManualSkeleton(nextRig);
      try {
        const response = await updateSkeletonData(characterId, nextRig, false);
        setManualSkeleton(response.skeleton);
        bumpRigRevision();
      } catch {
        // Keep the local edit visible; Save Rig will report backend errors.
      }
    },
    [bumpRigRevision, characterId, setManualSkeleton],
  );

  return (
    <div className="flex h-full min-h-0 flex-col overflow-hidden bg-[#F8FAFC]">
      <div className="flex h-10 shrink-0 items-center justify-between border-b border-[#E5E7EB] bg-white px-4">
        <div className="flex min-w-0 items-center gap-2">
          <ToolbarButton
            title={leftPanelOpen ? "Hide character panel" : "Show character panel"}
            onClick={onToggleLeftPanel}
            active={leftPanelOpen}
            icon={<PanelLeft size={15} />}
          />
          <p className="truncate text-sm font-black text-[#111827]">{MODE_TITLES[activeMode]}</p>
        </div>
        <div className="flex items-center gap-3 text-xs font-semibold text-[#6B7280]">
          <label className="flex h-8 items-center gap-2 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2">
            <Wand2 size={14} className="text-[#6B7280]" />
            <select
              value={activeMode}
              onChange={(event) => handleModeChange(event.target.value as StudioMode)}
              className="bg-transparent text-xs font-black text-[#111827] outline-none"
              aria-label="Studio mode"
            >
              {STUDIO_MODES.map((item) => (
                <option key={item.mode} value={item.mode}>{item.label}</option>
              ))}
            </select>
          </label>
          {ready ? (
            <>
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              <span>Ready</span>
            </>
          ) : (
            <span>No character loaded</span>
          )}
          <ToolbarButton
            title={rightPanelOpen ? "Hide controls panel" : "Show controls panel"}
            onClick={onToggleRightPanel}
            active={rightPanelOpen}
            icon={<PanelRight size={15} />}
          />
        </div>
      </div>

      <div className="flex h-12 shrink-0 items-center justify-end border-b border-[#E5E7EB] bg-white px-4">
        <div className="flex shrink-0 items-center gap-1 rounded-xl border border-[#E5E7EB] bg-white p-1">
          <ToolbarButton title="Zoom out" onClick={() => setZoom(zoom - 0.15)} icon={<ZoomOut size={15} />} />
          <span className="w-12 text-center font-mono text-xs font-bold text-[#374151]">
            {Math.round(zoom * 100)}%
          </span>
          <ToolbarButton title="Zoom in" onClick={() => setZoom(zoom + 0.15)} icon={<ZoomIn size={15} />} />
          <ToolbarButton title="Fit to screen" label="Fit" onClick={() => setPreviewSize("fit")} active={previewSize === "fit"} icon={<Maximize2 size={15} />} />
          <ToolbarButton title="Reset zoom" onClick={() => setZoom(1)} icon={<RotateCcw size={15} />} />
          <div className="mx-1 h-5 w-px bg-[#E5E7EB]" />
          <ToolbarButton title="Show grid" label="Grid" onClick={() => setShowGrid(!showGrid)} active={showGrid} icon={<Grid3X3 size={15} />} />
          <select
            value={canvasBackground}
            onChange={(e) => setCanvasBackground(e.target.value)}
            aria-label="Canvas background"
            className="h-8 rounded-lg border-0 bg-[#F8FAFC] px-2 text-xs font-bold text-[#374151] outline-none"
          >
            {BG_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <ToolbarButton title="Export" disabled={!ready} icon={<Download size={15} />} />
        </div>
      </div>

      <div
        className="studio-scrollbar relative min-h-0 flex-1 overflow-auto"
        style={{
          backgroundColor: solidCanvasBackground,
          backgroundImage: canvasBackgroundImage || undefined,
          backgroundSize: canvasBackgroundSize || undefined,
          backgroundPosition: canvasBackgroundPosition || undefined,
        }}
        onWheel={handleWheel}
      >
        {ready && stablePreviewSrc ? (
          <div className="relative z-10 flex min-h-full min-w-full items-center justify-center p-8">
            <div
              className="flex shrink-0 items-center justify-center transition-[width,height] duration-150"
              style={{
                width: imageSize.width * zoom,
                height: imageSize.height * zoom,
              }}
            >
              <div
                className={cn(
                  "relative overflow-hidden",
                  previewSize === "fit" ? "max-h-[min(70vh,680px)] max-w-[min(62vw,820px)]" : "max-h-none max-w-none",
                )}
                style={{
                  width: imageSize.width,
                  height: imageSize.height,
                  transform: `scale(${zoom})`,
                  transformOrigin: "center",
                }}
              >
                <Image
                  key={`${characterId}-${activeMode}-${rigRevision}`}
                  src={stablePreviewSrc}
                  alt={activeMode === "skeleton" ? "Rig preview" : `${activeAnimation} animation`}
                  fill
                  unoptimized
                  onError={() => {
                    if (stablePreviewSrc === frameSrc && frameSrc) {
                      setFailedFrameSrc(frameSrc);
                    }
                  }}
                  className="object-contain"
                  style={{ imageRendering: "pixelated" }}
                />
                {shouldShowSkeletonOverlay && manualSkeleton && (
                  <SkeletonOverlay
                    rig={manualSkeleton}
                    selectedJointId={selectedJointId}
                    editable={canEditSkeleton}
                    showAdvancedJoints={showAdvancedJoints}
                    zoom={zoom}
                    onSelect={setSelectedJoint}
                    onMove={(id, x, y) => updateManualJoint(id, { x, y, visible: true })}
                    onCommit={commitManualJoint}
                  />
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="relative z-10 flex min-h-full flex-col items-center justify-center gap-4 px-8 text-center">
            {uploadStatus === "processing" || uploadStatus === "uploading" ? (
              <>
                <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white shadow-sm">
                  <div className="h-6 w-6 animate-spin rounded-full border-2 border-[#DBEAFE] border-t-[#2563EB]" />
                </div>
                <div>
                  <p className="text-lg font-black text-[#111827]">Processing...</p>
                  <p className="mt-1 text-sm text-[#6B7280]">Building transparent frames and animation previews</p>
                </div>
              </>
            ) : (
              <>
                <div className="flex h-14 w-14 items-center justify-center rounded-xl border border-[#E5E7EB] bg-white shadow-sm">
                  <Upload size={23} className="text-[#4B5563]" />
                </div>
                <div>
                  <p className="text-lg font-black text-[#111827]">No character loaded</p>
                  <p className="mt-1 text-sm text-[#6B7280]">Use the left sidebar upload to start</p>
                </div>
              </>
            )}
          </div>
        )}
      </div>

      {activeMode !== "skeleton" && (
        <div
          className={cn(
            "flex h-[72px] shrink-0 items-center gap-4 border-t border-[#E5E7EB] bg-white px-4",
            playbackBlocked && "opacity-45",
          )}
        >
          <ToolbarButton
            title={isPlaying ? "Pause" : "Play"}
            onClick={() => !playbackBlocked && setPlaying(!isPlaying)}
            disabled={playbackBlocked}
            icon={isPlaying ? <Pause size={15} /> : <Play size={15} />}
          />
          {animationInfo ? (
            <div className="flex items-center gap-3 font-mono text-xs font-bold text-[#4B5563]">
              <span>{animationInfo.frame_count} frames</span>
              <span>{animationInfo.fps} fps</span>
              {animationMethodLabel && <span className="capitalize">{animationMethodLabel}</span>}
              <button
                type="button"
                className={cn(
                  "rounded-lg border px-2 py-1",
                  animationInfo.loop
                    ? "border-[#2563EB] bg-[#EFF6FF] text-[#1D4ED8]"
                    : "border-[#E5E7EB] text-[#6B7280]",
                )}
              >
                {animationInfo.loop ? "loop" : "one-shot"}
              </button>
              <label className="flex items-center gap-1">
                <span>preview</span>
                <select
                  value={playbackFps}
                  onChange={(event) => setPlaybackFps(Number(event.target.value))}
                  className="h-7 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2 text-xs font-black text-[#111827] outline-none"
                  aria-label="Preview speed"
                >
                  <option value={1}>1 fps</option>
                  <option value={2}>2 fps</option>
                  <option value={4}>4 fps</option>
                  <option value={8}>8 fps</option>
                  <option value={12}>12 fps</option>
                  <option value={16}>16 fps</option>
                  <option value={24}>24 fps</option>
                </select>
              </label>
            </div>
          ) : (
            <span className="text-xs font-semibold text-[#9CA3AF]">Timeline appears after upload</span>
          )}
          <input
            type="range"
            min={0}
            max={Math.max(0, (animationInfo?.frame_count ?? 1) - 1)}
            value={safeFrame}
            disabled={!animationInfo || playbackBlocked}
            onChange={(event) => {
              setPlaying(false);
              setCurrentFrame(Number(event.target.value));
            }}
            className="h-1.5 flex-1 cursor-pointer accent-[#2563EB] disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Animation frame"
          />
          <span className="w-12 text-right font-mono text-xs font-bold text-[#6B7280]">
            {animationInfo ? `${safeFrame + 1}/${animationInfo.frame_count}` : "-"}
          </span>
          <label className="flex items-center gap-2 text-xs font-bold text-[#6B7280]">
            Movement
            <select
              value={activeAnimation}
              disabled={!ready || playbackBlocked}
              onChange={(event) => {
                setPlaying(true);
                setActiveAnimation(event.target.value as typeof activeAnimation);
              }}
              className="h-8 rounded-lg border border-[#E5E7EB] bg-[#F8FAFC] px-2 text-xs font-black text-[#111827] outline-none disabled:cursor-not-allowed disabled:opacity-45"
              aria-label="Movement animation"
            >
              {movementOptions.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
    </div>
  );
}
