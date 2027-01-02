import type {
  AspectRatio,
  AudioAssetOut,
  CaptionSegment,
  CategoryCount,
  ExportHistoryItem,
  ExportJobOut,
  FinalGenerationGateResponse,
  GeneratedAssetOut,
  GenerationProvidersResponse,
  HealthResponse,
  HyperFramesResult,
  ImageProviderId,
  ImageProviderInfo,
  LLMProviderId,
  PreviewCompareResponse,
  PreviewPromptResponse,
  PreviewResult,
  ProjectItem,
  ProjectWorkspace,
  SceneItem,
  StyleCreatePayload,
  StyleItem,
  StyleListResponse,
  TargetResolution,
  TimelineItem,
  TransitionType,
  VideoProviderId,
  VoiceOption,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Backend returned HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as {
        detail?: string | Array<{ loc?: Array<string | number>; msg?: string }>;
      };
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody.detail) && errBody.detail.length > 0) {
        const first = errBody.detail[0];
        const field = first.loc?.filter((p) => p !== "body").join(".") || "input";
        detail = `Invalid ${field}: ${first.msg || "Please check your input."}`;
      }
    } catch {
      // Keep default status message
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/health");
}

export async function fetchStyles(params?: {
  search?: string;
  category?: string;
  source?: "all" | "builtin" | "custom";
  favorites?: boolean;
}): Promise<StyleListResponse> {
  const qs = new URLSearchParams();
  if (params?.search?.trim()) qs.set("search", params.search.trim());
  if (params?.category && params.category !== "all") qs.set("category", params.category);
  if (params?.source && params.source !== "all") qs.set("source", params.source);
  if (params?.favorites) qs.set("favorites", "true");
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return requestJson<StyleListResponse>(`/api/styles${suffix}`);
}

export async function fetchStyleCategories(): Promise<CategoryCount[]> {
  return requestJson<CategoryCount[]>("/api/styles/categories");
}

export async function createStyle(payload: StyleCreatePayload): Promise<StyleItem> {
  return requestJson<StyleItem>("/api/styles", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateStyle(
  styleId: string,
  payload: Partial<StyleCreatePayload> & { is_favorite?: boolean }
): Promise<StyleItem> {
  return requestJson<StyleItem>(`/api/styles/${encodeURIComponent(styleId)}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function toggleStyleFavorite(styleId: string): Promise<StyleItem> {
  return requestJson<StyleItem>(`/api/styles/${encodeURIComponent(styleId)}/favorite`, {
    method: "PATCH",
  });
}

export async function duplicateStyle(styleId: string, name?: string): Promise<StyleItem> {
  return requestJson<StyleItem>(`/api/styles/${encodeURIComponent(styleId)}/duplicate`, {
    method: "POST",
    body: JSON.stringify(name ? { name } : {}),
  });
}

export async function deleteStyle(styleId: string): Promise<void> {
  return requestJson<void>(`/api/styles/${encodeURIComponent(styleId)}`, {
    method: "DELETE",
  });
}

export async function uploadStyleReferenceVideo(
  styleId: string,
  file: File
): Promise<StyleItem> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(
    `${API_BASE_URL}/api/styles/${encodeURIComponent(styleId)}/reference-video`,
    { method: "POST", body: form }
  );
  if (!res.ok) {
    let detail = `Upload failed (HTTP ${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (typeof err.detail === "string") detail = err.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<StyleItem>;
}

export async function previewStylePrompt(
  styleId: string,
  subject: string
): Promise<PreviewPromptResponse> {
  return requestJson<PreviewPromptResponse>(
    `/api/styles/${encodeURIComponent(styleId)}/preview-prompt`,
    {
      method: "POST",
      body: JSON.stringify({ subject }),
    }
  );
}

// --- Phase 3: Style Previews, Side-by-Side Comparison & Approval Gate ---

export function previewMediaUrl(relativePath: string): string {
  if (relativePath.startsWith("http")) return relativePath;
  return `${API_BASE_URL}${relativePath}`;
}

export async function fetchImageProviders(): Promise<ImageProviderInfo[]> {
  return requestJson<ImageProviderInfo[]>("/api/previews/providers");
}

export async function generatePreview(payload: {
  style_id: string;
  subject: string;
  provider: ImageProviderId;
  aspect_ratio: AspectRatio;
  force_regenerate?: boolean;
  animate?: boolean;
}): Promise<PreviewResult> {
  return requestJson<PreviewResult>("/api/previews/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function comparePreviews(payload: {
  style_ids: string[];
  subject: string;
  provider: ImageProviderId;
  aspect_ratio: AspectRatio;
  force_regenerate?: boolean;
  animate?: boolean;
}): Promise<PreviewCompareResponse> {
  return requestJson<PreviewCompareResponse>("/api/previews/compare", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchProjects(): Promise<ProjectItem[]> {
  return requestJson<ProjectItem[]>("/api/projects");
}

export async function createProject(payload: {
  title: string;
  prompt?: string;
  aspect_ratio?: AspectRatio;
}): Promise<ProjectItem> {
  return requestJson<ProjectItem>("/api/projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function approveProjectStyle(
  projectId: string,
  styleId: string
): Promise<ProjectItem> {
  return requestJson<ProjectItem>(
    `/api/projects/${encodeURIComponent(projectId)}/approve-style`,
    {
      method: "POST",
      body: JSON.stringify({ style_id: styleId }),
    }
  );
}

export async function revokeProjectStyle(projectId: string): Promise<ProjectItem> {
  return requestJson<ProjectItem>(
    `/api/projects/${encodeURIComponent(projectId)}/revoke-style`,
    {
      method: "POST",
    }
  );
}

export async function testFinalGenerationGate(
  projectId: string
): Promise<FinalGenerationGateResponse> {
  return requestJson<FinalGenerationGateResponse>(
    `/api/projects/${encodeURIComponent(projectId)}/generate-final`,
    {
      method: "POST",
    }
  );
}

// --- Phase 4: AI Generation Studio ---

export async function fetchGenerationProviders(): Promise<GenerationProvidersResponse> {
  return requestJson<GenerationProvidersResponse>("/api/generate/providers");
}

export async function generateTextToImage(payload: {
  prompt: string;
  style_id?: string | null;
  provider: ImageProviderId;
  aspect_ratio: AspectRatio;
  project_id?: string;
}): Promise<GeneratedAssetOut> {
  return requestJson<GeneratedAssetOut>("/api/generate/text-to-image", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchRecentGallery(): Promise<GeneratedAssetOut[]> {
  return requestJson<GeneratedAssetOut[]>("/api/generate/gallery");
}

export async function fetchProjectWorkspace(projectId: string): Promise<ProjectWorkspace> {
  return requestJson<ProjectWorkspace>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/workspace`
  );
}

export async function planProjectScript(
  projectId: string,
  payload: {
    idea: string;
    num_scenes: number;
    llm_provider: LLMProviderId;
    replace_existing?: boolean;
  }
): Promise<ProjectWorkspace> {
  return requestJson<ProjectWorkspace>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/plan-script`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export async function generateSceneImage(
  projectId: string,
  sceneId: string,
  provider: ImageProviderId
): Promise<SceneItem> {
  return requestJson<SceneItem>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/scenes/${encodeURIComponent(sceneId)}/image`,
    { method: "POST", body: JSON.stringify({ provider }) }
  );
}

export async function generateSceneVideo(
  projectId: string,
  sceneId: string,
  video_provider: VideoProviderId,
  image_provider: ImageProviderId
): Promise<SceneItem> {
  return requestJson<SceneItem>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/scenes/${encodeURIComponent(sceneId)}/video`,
    {
      method: "POST",
      body: JSON.stringify({ video_provider, image_provider }),
    }
  );
}

export async function generateAllProjectScenes(
  projectId: string,
  payload: {
    image_provider: ImageProviderId;
    video_provider: VideoProviderId;
    regenerate_existing?: boolean;
  }
): Promise<ProjectWorkspace> {
  return requestJson<ProjectWorkspace>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/generate-all`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export async function updateProjectScene(
  projectId: string,
  sceneId: string,
  payload: Partial<Pick<SceneItem, "title" | "narration_text" | "visual_prompt" | "duration_seconds">>
): Promise<SceneItem> {
  return requestJson<SceneItem>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/scenes/${encodeURIComponent(sceneId)}`,
    { method: "PUT", body: JSON.stringify(payload) }
  );
}

export async function deleteProjectScene(projectId: string, sceneId: string): Promise<void> {
  return requestJson<void>(
    `/api/generate/projects/${encodeURIComponent(projectId)}/scenes/${encodeURIComponent(sceneId)}`,
    { method: "DELETE" }
  );
}

// --- Phase 5: Audio, Captions, HyperFrames & Timeline Editor ---

export async function fetchVoices(): Promise<VoiceOption[]> {
  return requestJson<VoiceOption[]>("/api/edit/voices");
}

export async function generateVoiceover(
  projectId: string,
  payload: { scene_id?: string | null; voice: string; rate?: string; pitch?: string }
): Promise<AudioAssetOut[]> {
  return requestJson<AudioAssetOut[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/voiceover`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export async function fetchProjectAudio(projectId: string): Promise<AudioAssetOut[]> {
  return requestJson<AudioAssetOut[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/audio`
  );
}

export async function uploadAudioTrack(
  projectId: string,
  file: File,
  kind: "background_music" | "sfx_audio"
): Promise<AudioAssetOut> {
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  const res = await fetch(
    `${API_BASE_URL}/api/edit/projects/${encodeURIComponent(projectId)}/audio/upload`,
    { method: "POST", body: form }
  );
  if (!res.ok) {
    let detail = `Upload failed (HTTP ${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return res.json() as Promise<AudioAssetOut>;
}

export async function fetchCaptions(projectId: string): Promise<CaptionSegment[]> {
  return requestJson<CaptionSegment[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/captions`
  );
}

export async function saveCaptions(
  projectId: string,
  segments: CaptionSegment[]
): Promise<CaptionSegment[]> {
  return requestJson<CaptionSegment[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/captions`,
    { method: "PUT", body: JSON.stringify({ segments }) }
  );
}

export async function generateCaptionsFromScript(projectId: string): Promise<CaptionSegment[]> {
  return requestJson<CaptionSegment[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/captions/from-script`,
    { method: "POST" }
  );
}

export async function transcribeWithWhisper(
  projectId: string,
  assetId: string,
  modelSize: "tiny" | "base" = "tiny"
): Promise<CaptionSegment[]> {
  return requestJson<CaptionSegment[]>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/captions/transcribe`,
    {
      method: "POST",
      body: JSON.stringify({ asset_id: assetId, model_size: modelSize }),
    }
  );
}

export function srtDownloadUrl(projectId: string): string {
  return `${API_BASE_URL}/api/edit/projects/${encodeURIComponent(projectId)}/captions/srt`;
}

export async function fetchTimeline(projectId: string): Promise<TimelineItem> {
  return requestJson<TimelineItem>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/timeline`
  );
}

export async function saveTimeline(
  projectId: string,
  payload: Partial<TimelineItem>
): Promise<TimelineItem> {
  return requestJson<TimelineItem>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/timeline`,
    { method: "PUT", body: JSON.stringify(payload) }
  );
}

export async function buildHyperFrames(projectId: string): Promise<HyperFramesResult> {
  return requestJson<HyperFramesResult>(
    `/api/edit/projects/${encodeURIComponent(projectId)}/hyperframes`,
    { method: "POST" }
  );
}

// --- Phase 6: MP4 Export Studio ---

export async function startExportJob(
  projectId: string,
  payload: {
    resolution: TargetResolution;
    transition_type: TransitionType;
    burn_captions: boolean;
    include_title: boolean;
    fps: number;
  }
): Promise<ExportJobOut> {
  return requestJson<ExportJobOut>(
    `/api/export/projects/${encodeURIComponent(projectId)}`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}

export async function fetchExportJob(jobId: string): Promise<ExportJobOut> {
  return requestJson<ExportJobOut>(`/api/export/jobs/${encodeURIComponent(jobId)}`);
}

export async function fetchExportHistory(): Promise<ExportHistoryItem[]> {
  return requestJson<ExportHistoryItem[]>("/api/export/history");
}
