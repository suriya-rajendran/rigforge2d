import { create } from "zustand";

type PreviewSize = "fit" | "100" | "150";
export type StudioMode =
  | "studio"
  | "character"
  | "skeleton"
  | "layers"
  | "weapons"
  | "effects"
  | "animation"
  | "export";

interface StudioStore {
  activeMode: StudioMode;
  isPlaying: boolean;
  playbackFps: number;
  currentFrame: number;
  canvasBackground: string;
  zoom: number;
  showGrid: boolean;
  showAdvancedJoints: boolean;
  previewSize: PreviewSize;
  leftPanelOpen: boolean;
  rightPanelOpen: boolean;

  setActiveMode: (mode: StudioMode) => void;
  setPlaying: (v: boolean) => void;
  setPlaybackFps: (fps: number) => void;
  setCurrentFrame: (f: number) => void;
  nextFrame: (totalFrames: number) => void;
  setCanvasBackground: (bg: string) => void;
  setZoom: (z: number) => void;
  setShowGrid: (v: boolean) => void;
  setShowAdvancedJoints: (v: boolean) => void;
  setPreviewSize: (v: PreviewSize) => void;
  toggleLeftPanel: () => void;
  toggleRightPanel: () => void;
}

export const useStudioStore = create<StudioStore>((set, get) => ({
  activeMode: "character",
  isPlaying: true,
  playbackFps: 12,
  currentFrame: 0,
  canvasBackground: "checker",
  zoom: 1,
  showGrid: true,
  showAdvancedJoints: false,
  previewSize: "fit",
  leftPanelOpen: true,
  rightPanelOpen: true,

  setActiveMode(mode) {
    set({ activeMode: mode });
  },

  setPlaying(v) {
    set({ isPlaying: v });
  },

  setPlaybackFps(fps) {
    set({ playbackFps: Math.min(60, Math.max(1, fps)) });
  },

  setCurrentFrame(f) {
    set({ currentFrame: f });
  },

  nextFrame(totalFrames) {
    const { currentFrame } = get();
    set({ currentFrame: (currentFrame + 1) % totalFrames });
  },

  setCanvasBackground(bg) {
    set({ canvasBackground: bg });
  },

  setZoom(z) {
    set({ zoom: Math.min(3, Math.max(0.35, z)) });
  },

  setShowGrid(v) {
    set({ showGrid: v });
  },

  setShowAdvancedJoints(v) {
    set({ showAdvancedJoints: v });
  },

  setPreviewSize(v) {
    set({ previewSize: v });
    if (v === "100") set({ zoom: 1 });
    if (v === "150") set({ zoom: 1.5 });
    if (v === "fit") set({ zoom: 1 });
  },

  toggleLeftPanel() {
    set((s) => ({ leftPanelOpen: !s.leftPanelOpen }));
  },

  toggleRightPanel() {
    set((s) => ({ rightPanelOpen: !s.rightPanelOpen }));
  },
}));
