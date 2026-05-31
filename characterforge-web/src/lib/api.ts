import type {
  AnimationName,
  CharacterProcessResult,
  CharacterInfo,
  CharacterPoseId,
  EffectName,
  LayerResponse,
  LayerUpdatePayload,
  SkeletonRig,
  SkeletonResponse,
} from "@/types/character";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function readDetail(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") return null;
  const detail = (payload as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const msg = (item as { msg?: unknown }).msg;
          if (typeof msg === "string") return msg;
        }
        return null;
      })
      .filter(Boolean)
      .join(" ");
  }
  return null;
}

async function errorMessageFromResponse(res: Response): Promise<string> {
  const contentType = res.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      const payload = await res.json();
      return readDetail(payload) ?? `Request failed with status ${res.status}`;
    } catch {
      return `Request failed with status ${res.status}`;
    }
  }

  const text = await res.text().catch(() => "");
  return text || `Request failed with status ${res.status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { ...init, headers: { ...init?.headers } });
  if (!res.ok) {
    throw new Error(await errorMessageFromResponse(res));
  }
  return res.json() as Promise<T>;
}

async function requestBlob(path: string, init?: RequestInit): Promise<Blob> {
  const res = await fetch(`${BASE}${path}`, { ...init, headers: { ...init?.headers } });
  if (!res.ok) {
    throw new Error(await errorMessageFromResponse(res));
  }
  return res.blob();
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

// ── Character ──────────────────────────────────────────────────────────────

export async function processCharacter(
  file: File,
  spriteWidth  = 200,
  spriteHeight = 300,
): Promise<CharacterProcessResult> {
  const form = new FormData();
  form.append("file", file);
  return request<CharacterProcessResult>(
    `/api/character/process?sprite_width=${spriteWidth}&sprite_height=${spriteHeight}`,
    { method: "POST", body: form },
  );
}

export async function processCharacterPoses(
  entries: { poseId: CharacterPoseId; file: File }[],
  spriteWidth = 200,
  spriteHeight = 300,
): Promise<CharacterProcessResult> {
  const form = new FormData();
  entries.forEach((entry) => {
    form.append("files", entry.file);
    form.append("poses", entry.poseId);
  });
  return request<CharacterProcessResult>(
    `/api/character/process-poses?sprite_width=${spriteWidth}&sprite_height=${spriteHeight}`,
    { method: "POST", body: form },
  );
}

export async function processTestCharacterPoses(
  spriteWidth = 200,
  spriteHeight = 300,
): Promise<CharacterProcessResult> {
  return request<CharacterProcessResult>(
    `/api/character/process-test-poses?sprite_width=${spriteWidth}&sprite_height=${spriteHeight}`,
    { method: "POST" },
  );
}

export async function getTestPoseManifest(): Promise<{
  poses: { pose: CharacterPoseId; filename: string; available: boolean; size: number }[];
}> {
  return request(`/api/character/test-poses`);
}

export async function getTestPoseFile(poseId: CharacterPoseId, filename: string): Promise<File> {
  const blob = await requestBlob(`/api/character/test-poses/${poseId}`);
  return new File([blob], filename, { type: blob.type || "image/png" });
}

export async function getCharacterInfo(id: string): Promise<CharacterInfo> {
  return request<CharacterInfo>(`/api/character/${id}/info`);
}

export function getPreviewGifUrl(id: string, anim: AnimationName, debugJoints = false, revision = 0) {
  const params = new URLSearchParams();
  if (debugJoints) params.set("debug_joints", "true");
  if (revision > 0) params.set("rev", String(revision));
  const query = params.toString();
  return `${BASE}/api/character/${id}/preview/${anim}/gif${query ? `?${query}` : ""}`;
}

export function getPreviewFrameUrl(id: string, anim: AnimationName, frame: number, revision = 0) {
  return `${BASE}/api/character/${id}/preview/${anim}?frame=${frame}&rev=${revision}`;
}

export function getSkeletonUrl(id: string) {
  return `${BASE}/api/character/${id}/skeleton`;
}

export function getRigPreviewUrl(id: string, revision = 0) {
  return `${BASE}/api/character/${id}/rig/preview?rev=${revision}`;
}

export function getBasePreviewUrl(id: string, revision = 0) {
  return `${BASE}/api/character/${id}/base/preview?rev=${revision}`;
}

export async function getSkeletonData(id: string): Promise<SkeletonResponse> {
  return request<SkeletonResponse>(`/api/character/${id}/skeleton/data`);
}

export async function updateSkeletonData(
  id: string,
  rig: SkeletonRig,
  regenerate = true,
): Promise<SkeletonResponse> {
  return request<SkeletonResponse>(`/api/character/${id}/skeleton`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ joints: rig.joints, regenerate }),
  });
}

export async function resetSkeletonData(id: string): Promise<SkeletonResponse> {
  return request<SkeletonResponse>(`/api/character/${id}/skeleton/reset`, {
    method: "POST",
  });
}

export async function updateLayerData(
  id: string,
  layerId: string,
  payload: LayerUpdatePayload,
): Promise<LayerResponse> {
  return request<LayerResponse>(`/api/character/${id}/layers/${layerId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function deleteCharacter(id: string): Promise<void> {
  await fetch(`${BASE}/api/character/${id}`, { method: "DELETE" });
}

// ── Effects ────────────────────────────────────────────────────────────────

export async function applyEffect(id: string, name: EffectName, intensity = 1.0): Promise<void> {
  await request(`/api/effects/${id}`, {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ name, intensity }),
  });
}

export async function removeEffect(id: string, name: EffectName): Promise<void> {
  await fetch(`${BASE}/api/effects/${id}/${name}`, { method: "DELETE" });
}

// ── Export (all POST per backend schema) ──────────────────────────────────

export async function exportGif(id: string, anim: AnimationName): Promise<void> {
  const blob = await requestBlob("/api/export/gif", {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ character_id: id, animation_name: anim }),
  });
  triggerDownload(blob, `${id}_${anim}.gif`);
}

export async function exportSpritesheet(id: string, framesPerRow = 8): Promise<void> {
  const blob = await requestBlob("/api/export/spritesheet", {
    method:  "POST",
    headers: { "Content-Type": "application/json" },
    body:    JSON.stringify({ character_id: id, frames_per_row: framesPerRow }),
  });
  triggerDownload(blob, `${id}_spritesheet.png`);
}

export async function exportMetadata(id: string): Promise<void> {
  const blob = await requestBlob(`/api/export/metadata/${id}`);
  triggerDownload(blob, `${id}_metadata.json`);
}
