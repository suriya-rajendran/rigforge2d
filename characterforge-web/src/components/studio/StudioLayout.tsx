"use client";

import { useEffect, useRef } from "react";
import { AlertCircle, X } from "lucide-react";
import { useCharacterStore } from "@/store/characterStore";
import { useStudioStore } from "@/store/studioStore";
import { cn } from "@/lib/utils";
import { CenterCanvas } from "./CenterCanvas";
import { LeftPanel } from "./LeftPanel";
import { RightPanel } from "./RightPanel";

export function StudioLayout() {
  const {
    leftPanelOpen, rightPanelOpen,
    toggleLeftPanel, toggleRightPanel, setZoom,
  } = useStudioStore();
  const resetCharacter = useCharacterStore((state) => state.reset);
  const uploadStatus = useCharacterStore((state) => state.uploadStatus);
  const errorMessage = useCharacterStore((state) => state.errorMessage);
  const setUploadStatus = useCharacterStore((state) => state.setUploadStatus);
  const studioRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    resetCharacter();
  }, [resetCharacter]);

  useEffect(() => {
    const studio = studioRef.current;
    if (!studio) return;

    const preventPageZoom = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) {
        event.preventDefault();
      }
    };

    studio.addEventListener("wheel", preventPageZoom, { passive: false });
    return () => studio.removeEventListener("wheel", preventPageZoom);
  }, []);

  useEffect(() => {
    const studio = studioRef.current;
    if (!studio) return;

    const handleStudioZoomKeys = (event: KeyboardEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      if (!studio.contains(document.activeElement)) return;

      if (event.key === "+" || event.key === "=") {
        event.preventDefault();
        setZoom(useStudioStore.getState().zoom + 0.15);
      }
      if (event.key === "-") {
        event.preventDefault();
        setZoom(useStudioStore.getState().zoom - 0.15);
      }
      if (event.key === "0") {
        event.preventDefault();
        setZoom(1);
      }
    };

    window.addEventListener("keydown", handleStudioZoomKeys);
    return () => window.removeEventListener("keydown", handleStudioZoomKeys);
  }, [setZoom]);

  return (
    <div
      ref={studioRef}
      tabIndex={-1}
      onMouseDown={(event) => event.currentTarget.focus()}
      className="relative flex h-full flex-col overflow-hidden bg-[#F8FAFC]"
    >
      {uploadStatus === "error" && errorMessage && (
        <div className="pointer-events-none absolute right-5 top-5 z-50 flex w-[min(420px,calc(100%-40px))] items-start gap-3 rounded-lg border border-red-200 bg-white p-4 text-left shadow-xl shadow-red-950/10">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-red-50 text-red-600">
            <AlertCircle size={18} />
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-black text-[#111827]">Upload failed</p>
            <p className="mt-1 text-sm leading-6 text-[#4B5563]">{errorMessage}</p>
          </div>
          <button
            type="button"
            title="Dismiss"
            aria-label="Dismiss upload error"
            onClick={() => setUploadStatus("idle")}
            className="pointer-events-auto flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-[#6B7280] transition-colors hover:bg-[#F3F4F6] hover:text-[#111827]"
          >
            <X size={16} />
          </button>
        </div>
      )}

      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        <div className={cn("h-full shrink-0 overflow-hidden transition-all", leftPanelOpen ? "w-80" : "w-0")}>
          <div className="h-full w-80">
            <LeftPanel />
          </div>
        </div>

        <main className="h-full min-h-0 min-w-0 flex-1 overflow-hidden">
          <CenterCanvas
            leftPanelOpen={leftPanelOpen}
            rightPanelOpen={rightPanelOpen}
            onToggleLeftPanel={toggleLeftPanel}
            onToggleRightPanel={toggleRightPanel}
          />
        </main>

        <div className={cn("h-full shrink-0 overflow-hidden transition-all", rightPanelOpen ? "w-[340px]" : "w-0")}>
          <div className="h-full w-[340px]">
            <RightPanel />
          </div>
        </div>
      </div>
    </div>
  );
}
