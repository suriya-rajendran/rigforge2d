"use client";

import { useCallback, useState } from "react";
import Image from "next/image";
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Bone, ChevronDown, Clapperboard, Download,
  Droplets, FileJson, Flame, Ghost, ImageDown, Layers, Loader2, Moon, RotateCcw,
  Save, Settings2, Snowflake, Sparkles, Sun, Wand2, Wind, Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  applyEffect,
  exportGif,
  exportMetadata,
  exportSpritesheet,
  getCharacterInfo,
  getPreviewGifUrl,
  resetSkeletonData,
  updateLayerData,
  updateSkeletonData,
  removeEffect,
} from "@/lib/api";
import { useCharacterStore } from "@/store/characterStore";
import { useStudioStore } from "@/store/studioStore";
import { AnimationButton, PanelHeader, SidebarSection } from "./StudioPrimitives";
import type { AnimationName, EffectName, SkeletonJoint } from "@/types/character";

const ANIMATIONS: { name: AnimationName; label: string }[] = [
  { name: "idle", label: "Idle" },
  { name: "walk", label: "Walk" },
  { name: "run", label: "Run" },
  { name: "jump", label: "Jump" },
  { name: "dash", label: "Dash" },
  { name: "attack_1", label: "Attack 1" },
  { name: "attack_2", label: "Attack 2" },
  { name: "hurt", label: "Hurt" },
  { name: "death", label: "Death" },
];

const EFFECTS: { name: EffectName; label: string; icon: React.ElementType }[] = [
  { name: "aura", label: "Aura", icon: Sparkles },
  { name: "fire", label: "Fire", icon: Flame },
  { name: "ice", label: "Ice", icon: Snowflake },
  { name: "electric", label: "Electric", icon: Zap },
  { name: "dark", label: "Dark", icon: Moon },
  { name: "holy", label: "Holy", icon: Sun },
  { name: "ghost", label: "Ghost", icon: Ghost },
  { name: "blood", label: "Blood", icon: Droplets },
  { name: "smoke", label: "Smoke", icon: Wind },
];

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

function Section({
  title, icon: Icon, children, defaultOpen = true,
}: {
  title: string;
  icon: React.ElementType;
  children: React.ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="border-b border-[#E5E7EB] last:border-b-0">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex h-11 w-full items-center justify-between px-4 hover:bg-[#F8FAFC]"
      >
        <span className="flex items-center gap-2 text-xs font-black uppercase tracking-[0.16em] text-[#111827]">
          <Icon size={15} />
          {title}
        </span>
        <ChevronDown size={15} className={cn("text-[#6B7280] transition-transform", open && "rotate-180")} />
      </button>
      {open && <div className="px-4 pb-4">{children}</div>}
    </div>
  );
}

export function RightPanel() {
  const {
    uploadStatus, characterId, characterInfo,
    activeAnimation, activeEffects, manualSkeleton, selectedJointId,
    setActiveAnimation, toggleEffect, setSelectedJoint,
    updateManualJoint, bumpRigRevision, setCharacterLayers,
    setManualSkeleton, setCharacterInfo, setSkeletonSaving,
    skeletonSaving, rigRevision,
  } = useCharacterStore();
  const { activeMode, showAdvancedJoints } = useStudioStore();

  const ready = uploadStatus === "ready" && !!characterId;
  const [effectLoading, setEffectLoading] = useState<EffectName | null>(null);
  const [exportLoading, setExportLoading] = useState<string | null>(null);
  const [layerLoading, setLayerLoading] = useState<string | null>(null);
  const activeAnimationInfo = characterInfo?.animations[activeAnimation];
  const activeAnimationMethod = activeAnimationInfo?.method
    ? ANIMATION_METHOD_LABELS[activeAnimationInfo.method] ?? activeAnimationInfo.method.replaceAll("_", " ")
    : "-";
  const modularRig = characterInfo?.modular_rig;
  const modularPoses = modularRig?.poses ? Object.values(modularRig.poses) : [];
  const modularParts = modularRig?.parts ?? modularPoses.flatMap((pose) => pose.parts ?? []);
  const modularSources = modularRig?.animation_sources ?? {};
  const modularMissing = Object.entries(modularRig?.missing_requirements ?? {});
  const plainGifSrc = ready ? getPreviewGifUrl(characterId!, activeAnimation, false, rigRevision) : null;
  const skeletonGifSrc = ready ? getPreviewGifUrl(characterId!, activeAnimation, true, rigRevision) : null;

  const handleEffectToggle = useCallback(
    async (effect: EffectName) => {
      if (!characterId || !ready) return;
      setEffectLoading(effect);
      try {
        if (activeEffects.includes(effect)) {
          await removeEffect(characterId, effect);
        } else {
          await applyEffect(characterId, effect);
        }
        toggleEffect(effect);
      } finally {
        setEffectLoading(null);
      }
    },
    [characterId, ready, activeEffects, toggleEffect],
  );

  const handleExport = useCallback(
    async (type: "gif" | "sheet" | "meta") => {
      if (!characterId) return;
      setExportLoading(type);
      try {
        if (type === "gif") await exportGif(characterId, activeAnimation);
        if (type === "sheet") await exportSpritesheet(characterId);
        if (type === "meta") await exportMetadata(characterId);
      } finally {
        setExportLoading(null);
      }
    },
    [characterId, activeAnimation],
  );

  const handleLayerUpdate = useCallback(
    async (
      layerId: string,
      payload: {
        visible?: boolean;
        locked?: boolean;
        order?: number;
        bone?: string;
        anchor_joint?: string;
      },
    ) => {
      if (!characterId || !ready) return;
      setLayerLoading(layerId);
      try {
        const response = await updateLayerData(characterId, layerId, {
          ...payload,
          regenerate: true,
        });
        setCharacterLayers(response.layers);
        bumpRigRevision();
      } finally {
        setLayerLoading(null);
      }
    },
    [characterId, ready, setCharacterLayers, bumpRigRevision],
  );

  const handleSaveSkeleton = useCallback(async () => {
    if (!characterId || !manualSkeleton) return;
    setSkeletonSaving(true);
    try {
      const response = await updateSkeletonData(characterId, manualSkeleton);
      setManualSkeleton(response.skeleton);
      setCharacterInfo(await getCharacterInfo(characterId));
      bumpRigRevision();
    } finally {
      setSkeletonSaving(false);
    }
  }, [
    bumpRigRevision,
    characterId,
    manualSkeleton,
    setCharacterInfo,
    setManualSkeleton,
    setSkeletonSaving,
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
    } finally {
      setSkeletonSaving(false);
    }
  }, [
    bumpRigRevision,
    characterId,
    setCharacterInfo,
    setManualSkeleton,
    setSelectedJoint,
    setSkeletonSaving,
  ]);

  const handleNudgeJoint = useCallback((dx: number, dy: number) => {
    if (!manualSkeleton) return;
    const jointId = selectedJointId ?? "nose";
    const joint = manualSkeleton.joints[jointId];
    if (!joint || joint.x == null || joint.y == null) return;
    const width = manualSkeleton.image_size.width;
    const height = manualSkeleton.image_size.height;
    updateManualJoint(jointId, {
      x: Math.round(Math.min(width, Math.max(0, joint.x + dx))),
      y: Math.round(Math.min(height, Math.max(0, joint.y + dy))),
      visible: true,
    });
  }, [manualSkeleton, selectedJointId, updateManualJoint]);

  return (
    <aside className="flex h-full flex-col border-l border-[#E5E7EB] bg-white">
      <PanelHeader icon={<Wand2 size={17} />} title="Controls" />

      <div className="studio-scrollbar flex-1 overflow-y-auto">
        {activeMode === "skeleton" && (
          <Section title="Manual Skeleton" icon={Bone}>
            {!ready || !manualSkeleton ? (
              <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">Upload a character first.</p>
            ) : (
              <div className="space-y-3">
                <SidebarSection title="Selected joint">
                  <JointInspector
                    joint={manualSkeleton.joints[selectedJointId ?? "nose"] ?? null}
                    onChange={(payload) => {
                      const id = selectedJointId ?? "nose";
                      updateManualJoint(id, payload);
                    }}
                    onNudge={handleNudgeJoint}
                  />
                </SidebarSection>

                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={handleSaveSkeleton}
                    disabled={skeletonSaving || !manualSkeleton}
                    className="flex h-10 items-center justify-center gap-2 rounded-lg bg-[#111827] px-3 text-sm font-black text-white transition-colors hover:bg-black disabled:opacity-55"
                  >
                    {skeletonSaving ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={handleResetSkeleton}
                    disabled={skeletonSaving}
                    className="flex h-10 items-center justify-center gap-2 rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm font-bold text-[#374151] transition-colors hover:bg-[#F8FAFC] disabled:opacity-55"
                  >
                    <RotateCcw size={15} />
                    Reset
                  </button>
                </div>

                <SidebarSection title="Joints">
                  <div className="grid max-h-64 gap-1 overflow-y-auto pr-1">
                    {Object.values(manualSkeleton.joints)
                      .filter((joint) => showAdvancedJoints || MAIN_JOINT_IDS.has(joint.id))
                      .map((joint) => (
                      <button
                        key={joint.id}
                        type="button"
                        onClick={() => setSelectedJoint(joint.id)}
                        className={cn(
                          "flex h-9 items-center justify-between rounded-lg px-2 text-left text-xs transition-colors",
                          selectedJointId === joint.id
                            ? "bg-[#EFF6FF] font-black text-[#1D4ED8]"
                            : "text-[#4B5563] hover:bg-[#F8FAFC]",
                        )}
                      >
                        <span className="truncate">{joint.label}</span>
                        <span className="font-mono text-[11px] text-[#6B7280]">
                          {joint.x ?? "-"}, {joint.y ?? "-"}
                        </span>
                      </button>
                    ))}
                  </div>
                </SidebarSection>

                <SidebarSection title="Auto layers">
                  <div className="grid gap-1.5">
                    {(characterInfo?.layers ?? []).map((layer) => (
                      <div
                        key={layer.id}
                        className="flex items-center justify-between rounded-lg bg-[#F8FAFC] px-2 py-1.5 text-xs"
                      >
                        <span className="truncate font-bold text-[#374151]">{layer.name}</span>
                        <span className="font-mono text-[#6B7280]">{layer.bone}</span>
                      </div>
                    ))}
                  </div>
                </SidebarSection>

                <SidebarSection title="Modular parts">
                  <div className="grid max-h-56 gap-1.5 overflow-y-auto pr-1">
                    {modularParts.map((part) => (
                      <div
                        key={`${part.source_pose}-${part.id}`}
                        className="grid grid-cols-[1fr_auto] gap-2 rounded-lg bg-[#F8FAFC] px-2 py-1.5 text-xs"
                      >
                        <span className="truncate font-bold text-[#374151]">{part.name}</span>
                        <span className="font-mono text-[#6B7280]">{part.source_pose}</span>
                      </div>
                    ))}
                  </div>
                </SidebarSection>
              </div>
            )}
          </Section>
        )}

        {(activeMode === "studio" || activeMode === "character") && (
          <Section title={activeMode === "character" ? "Character Data" : "Project Status"} icon={Settings2}>
            {!ready || !characterInfo ? (
              <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">Upload a character to inspect the generated rig.</p>
            ) : (
              <SidebarSection>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <Info label="Size" value={`${characterInfo.image_size.width}x${characterInfo.image_size.height}`} />
                  <Info label="Joints" value={String(Object.values(characterInfo.skeleton).filter(Boolean).length)} />
                  <Info label="Parts" value={String(modularParts.length || characterInfo.layers?.length || 0)} />
                  <Info label="Animations" value={String(Object.keys(characterInfo.animations).length)} />
                  <Info label="Poses" value={String(modularRig?.available_poses?.length ?? characterInfo.available_poses.length)} />
                  <Info label="Rig" value={modularRig?.type ? "modular" : "classic"} />
                </div>
              </SidebarSection>
            )}
          </Section>
        )}

        {(activeMode === "studio" || activeMode === "character") && ready && characterInfo && modularRig && (
          <Section title="Modular Rig" icon={Bone}>
            <div className="space-y-3">
              <SidebarSection title="Pose Sources">
                <div className="grid gap-1.5">
                  {ANIMATIONS.map((animation) => (
                    <div key={animation.name} className="flex items-center justify-between rounded-lg bg-[#F8FAFC] px-2 py-1.5 text-xs">
                      <span className="font-bold text-[#374151]">{animation.label}</span>
                      <span className="font-mono text-[#6B7280]">{modularSources[animation.name] ?? "-"}</span>
                    </div>
                  ))}
                </div>
              </SidebarSection>

              {modularMissing.length > 0 && (
                <SidebarSection title="Missing">
                  <div className="grid gap-1.5">
                    {modularMissing.map(([name, message]) => (
                      <div key={name} className="rounded-lg bg-[#FEF2F2] px-2 py-1.5 text-xs">
                        <div className="font-black uppercase text-[#991B1B]">{name.replaceAll("_", " ")}</div>
                        <div className="mt-0.5 text-[#7F1D1D]">{message}</div>
                      </div>
                    ))}
                  </div>
                </SidebarSection>
              )}
            </div>
          </Section>
        )}

        {activeMode === "layers" && (
          <Section title="Layers" icon={Layers}>
            {!ready || !characterInfo ? (
              <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">Upload a character first.</p>
            ) : (
              <div className="space-y-2">
                {(characterInfo.layers ?? []).map((layer) => (
                  <div key={layer.id} className="rounded-xl border border-[#E5E7EB] bg-white p-3 shadow-sm">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-black text-[#111827]">{layer.name}</p>
                        <p className="mt-0.5 truncate text-xs text-[#6B7280]">{layer.bone} - {layer.anchor_joint}</p>
                      </div>
                      {layerLoading === layer.id ? (
                        <Loader2 size={15} className="mt-1 animate-spin text-[#2563EB]" />
                      ) : (
                        <span className="rounded-lg bg-[#F8FAFC] px-2 py-1 font-mono text-xs font-bold text-[#6B7280]">
                          {layer.order}
                        </span>
                      )}
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => handleLayerUpdate(layer.id, { visible: !layer.visible })}
                        className={cn(
                          "h-8 rounded-lg border px-2 text-xs font-bold transition-colors",
                          layer.visible
                            ? "border-[#2563EB] bg-[#EFF6FF] text-[#1D4ED8]"
                            : "border-[#E5E7EB] bg-white text-[#6B7280]",
                        )}
                      >
                        {layer.visible ? "Visible" : "Hidden"}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleLayerUpdate(layer.id, { locked: !layer.locked })}
                        className={cn(
                          "h-8 rounded-lg border px-2 text-xs font-bold transition-colors",
                          layer.locked
                            ? "border-[#111827] bg-[#111827] text-white"
                            : "border-[#E5E7EB] bg-white text-[#6B7280]",
                        )}
                      >
                        {layer.locked ? "Locked" : "Unlocked"}
                      </button>
                    </div>

                    <div className="mt-2 grid grid-cols-[72px_1fr] items-center gap-2 text-xs">
                      <span className="font-bold uppercase tracking-wide text-[#6B7280]">Order</span>
                      <input
                        type="number"
                        defaultValue={layer.order}
                        onBlur={(event) => {
                          const nextOrder = Number(event.target.value);
                          if (!Number.isNaN(nextOrder) && nextOrder !== layer.order) {
                            handleLayerUpdate(layer.id, { order: nextOrder });
                          }
                        }}
                        className="h-8 rounded-lg border border-[#E5E7EB] px-2 font-mono font-bold outline-none focus:border-[#2563EB]"
                      />
                      <span className="font-bold uppercase tracking-wide text-[#6B7280]">Bone</span>
                      <select
                        value={layer.bone}
                        onChange={(event) => handleLayerUpdate(layer.id, { bone: event.target.value })}
                        className="h-8 rounded-lg border border-[#E5E7EB] bg-white px-2 font-semibold outline-none focus:border-[#2563EB]"
                      >
                        {["root", "spine", "neck", "hips", "left_upper_arm", "right_upper_arm", "left_upper_leg", "right_upper_leg"].map((bone) => (
                          <option key={bone} value={bone}>{bone}</option>
                        ))}
                      </select>
                      <span className="font-bold uppercase tracking-wide text-[#6B7280]">Anchor</span>
                      <select
                        value={layer.anchor_joint}
                        onChange={(event) => handleLayerUpdate(layer.id, { anchor_joint: event.target.value })}
                        className="h-8 rounded-lg border border-[#E5E7EB] bg-white px-2 font-semibold outline-none focus:border-[#2563EB]"
                      >
                        {["root", "nose", "chestSocket", "capeSocket", "effectSocket", "left_shoulder", "right_shoulder", "left_hip", "right_hip", "left_wrist", "right_wrist"].map((anchor) => (
                          <option key={anchor} value={anchor}>{anchor}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Section>
        )}

        {activeMode === "weapons" && (
          <Section title="Weapons" icon={Wand2}>
            <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">
              Weapon attachment is backend-ready for hand anchors. The dedicated upload/offset editor is the next module.
            </p>
          </Section>
        )}

        {activeMode === "animation" && (
          <>
            <Section title="Animations" icon={Clapperboard}>
              <div className="grid gap-1.5">
                {ANIMATIONS.map(({ name, label }) => {
                  const info = characterInfo?.animations[name];
                  return (
                    <AnimationButton
                      key={name}
                      label={label}
                      frameCount={info?.frame_count}
                      selected={activeAnimation === name && ready}
                      disabled={!ready}
                      onClick={() => ready && setActiveAnimation(name)}
                    />
                  );
                })}
              </div>
            </Section>

            <Section title="Frame settings" icon={Settings2}>
              <SidebarSection>
                <div className="grid grid-cols-2 gap-2 text-sm">
                  <Info label="FPS" value={characterInfo?.animations[activeAnimation]?.fps?.toString() ?? "-"} />
                  <Info label="Frames" value={characterInfo?.animations[activeAnimation]?.frame_count?.toString() ?? "-"} />
                  <Info label="Loop" value={characterInfo?.animations[activeAnimation]?.loop ? "On" : "Off"} />
                  <Info label="Engine" value={activeAnimationMethod} />
                </div>
              </SidebarSection>
            </Section>

            {plainGifSrc && skeletonGifSrc && (
              <Section title="Verification GIFs" icon={ImageDown}>
                <div className="grid grid-cols-2 gap-2">
                  {[
                    { label: "Plain", src: plainGifSrc },
                    { label: "Skeleton", src: skeletonGifSrc },
                  ].map((item) => (
                    <div key={item.label} className="overflow-hidden rounded-lg border border-[#E5E7EB] bg-[#F8FAFC]">
                      <div className="relative h-36 w-full bg-white">
                        <Image
                          src={item.src}
                          alt={`${item.label} ${activeAnimation} GIF`}
                          fill
                          sizes="120px"
                          className="object-contain"
                          unoptimized
                        />
                      </div>
                      <div className="border-t border-[#E5E7EB] px-2 py-1.5 text-center text-xs font-black text-[#374151]">
                        {item.label}
                      </div>
                    </div>
                  ))}
                </div>
              </Section>
            )}
          </>
        )}

        {activeMode === "effects" && (
          <Section title="Effects" icon={Sparkles}>
            {!ready ? (
              <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">Upload a character first.</p>
            ) : (
              <div className="grid grid-cols-3 gap-2">
                {EFFECTS.map(({ name, label, icon: Icon }) => {
                  const isActive = activeEffects.includes(name);
                  const isLoading = effectLoading === name;
                  return (
                    <button
                      key={name}
                      onClick={() => handleEffectToggle(name)}
                      disabled={!ready || !!effectLoading}
                      className={cn(
                        "flex h-16 flex-col items-center justify-center gap-1.5 rounded-xl border text-[11px] font-bold transition-colors",
                        isActive
                          ? "border-[#7C3AED] bg-violet-50 text-[#6D28D9]"
                          : "border-[#E5E7EB] bg-white text-[#4B5563] hover:border-[#CBD5E1] hover:bg-[#F8FAFC]",
                        !!effectLoading && !isLoading && "opacity-45",
                      )}
                    >
                      {isLoading ? <Loader2 size={15} className="animate-spin" /> : <Icon size={15} />}
                      {label}
                    </button>
                  );
                })}
              </div>
            )}
          </Section>
        )}

        {activeMode === "export" && (
          <Section title="Export" icon={Download}>
            {!ready ? (
              <p className="rounded-xl bg-[#F8FAFC] p-3 text-sm text-[#6B7280]">Upload a character first.</p>
            ) : (
              <div className="space-y-2">
                {(
                  [
                    { key: "gif", Icon: ImageDown, label: "Export GIF", sub: `${activeAnimation} - animated` },
                    { key: "sheet", Icon: Layers, label: "Spritesheet", sub: "all animations - PNG" },
                    { key: "meta", Icon: FileJson, label: "Metadata", sub: "skeleton + frame data" },
                  ] as const
                ).map(({ key, Icon, label, sub }) => (
                  <button
                    key={key}
                    onClick={() => handleExport(key)}
                    disabled={!!exportLoading}
                    className={cn(
                      "flex h-14 w-full items-center gap-3 rounded-xl border border-[#E5E7EB] bg-white px-3 text-left transition-colors hover:border-[#2563EB] hover:bg-[#F8FAFC]",
                      exportLoading === key && "opacity-55",
                    )}
                  >
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[#F3F4F6] text-[#111827]">
                      {exportLoading === key ? <Loader2 size={15} className="animate-spin" /> : <Icon size={15} />}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-black text-[#111827]">{label}</p>
                      <p className="truncate text-xs text-[#6B7280]">{sub}</p>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Section>
        )}

        {ready && characterInfo && activeMode !== "skeleton" && (
          <div className="p-4">
            <SidebarSection title="Summary">
              <div className="space-y-2.5">
                {[
                  ["Size", `${characterInfo.image_size.width}x${characterInfo.image_size.height}`],
                  ["Animations", String(Object.keys(characterInfo.animations).length)],
                  ["Landmarks", String(Object.values(characterInfo.skeleton).filter(Boolean).length)],
                  ["Effects on", String(activeEffects.length)],
                ].map(([k, v]) => (
                  <div key={k} className="flex justify-between text-sm">
                    <span className="text-[#6B7280]">{k}</span>
                    <span className="font-mono font-bold text-[#111827]">{v}</span>
                  </div>
                ))}
              </div>
            </SidebarSection>
          </div>
        )}
      </div>
    </aside>
  );
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-[#F8FAFC] p-2">
      <div className="text-[10px] font-bold uppercase text-[#6B7280]">{label}</div>
      <div className="mt-0.5 truncate font-mono text-xs font-bold capitalize text-[#111827]">{value}</div>
    </div>
  );
}

function JointInspector({
  joint,
  onChange,
  onNudge,
}: {
  joint: SkeletonJoint | null;
  onChange: (payload: Partial<SkeletonJoint>) => void;
  onNudge: (dx: number, dy: number) => void;
}) {
  if (!joint) {
    return <p className="text-sm text-[#6B7280]">Select a joint on the canvas.</p>;
  }

  return (
    <div className="space-y-3">
      <div>
        <div className="text-sm font-black text-[#111827]">{joint.label}</div>
        <div className="text-xs font-semibold capitalize text-[#6B7280]">{joint.source} joint</div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <label className="space-y-1">
          <span className="text-[10px] font-black uppercase tracking-wide text-[#6B7280]">X</span>
          <input
            type="number"
            value={joint.x ?? 0}
            onChange={(event) => onChange({ x: Number(event.target.value), visible: true })}
            className="h-9 w-full rounded-lg border border-[#E5E7EB] bg-white px-2 font-mono text-sm font-bold outline-none focus:border-[#2563EB]"
          />
        </label>
        <label className="space-y-1">
          <span className="text-[10px] font-black uppercase tracking-wide text-[#6B7280]">Y</span>
          <input
            type="number"
            value={joint.y ?? 0}
            onChange={(event) => onChange({ y: Number(event.target.value), visible: true })}
            className="h-9 w-full rounded-lg border border-[#E5E7EB] bg-white px-2 font-mono text-sm font-bold outline-none focus:border-[#2563EB]"
          />
        </label>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <label className="flex items-center justify-between rounded-lg bg-[#F8FAFC] px-3 py-2 text-sm font-semibold text-[#374151]">
          Visible
          <input
            type="checkbox"
            checked={joint.visible}
            onChange={(event) => onChange({ visible: event.target.checked })}
            className="h-4 w-4 accent-[#2563EB]"
          />
        </label>
        <label className="flex items-center justify-between rounded-lg bg-[#F8FAFC] px-3 py-2 text-sm font-semibold text-[#374151]">
          Locked
          <input
            type="checkbox"
            checked={joint.locked}
            onChange={(event) => onChange({ locked: event.target.checked })}
            className="h-4 w-4 accent-[#2563EB]"
          />
        </label>
      </div>

      <div className="grid grid-cols-3 gap-1.5">
        <span />
        <NudgeButton title="Nudge up" onClick={() => onNudge(0, -1)} icon={<ArrowUp size={14} />} />
        <span />
        <NudgeButton title="Nudge left" onClick={() => onNudge(-1, 0)} icon={<ArrowLeft size={14} />} />
        <NudgeButton title="Nudge down" onClick={() => onNudge(0, 1)} icon={<ArrowDown size={14} />} />
        <NudgeButton title="Nudge right" onClick={() => onNudge(1, 0)} icon={<ArrowRight size={14} />} />
      </div>
    </div>
  );
}

function NudgeButton({
  title,
  icon,
  onClick,
}: {
  title: string;
  icon: React.ReactNode;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      className="flex h-8 items-center justify-center rounded-lg border border-[#E5E7EB] bg-white text-[#374151] transition-colors hover:border-[#CBD5E1] hover:bg-[#F8FAFC]"
    >
      {icon}
    </button>
  );
}
