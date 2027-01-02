export type CostTier =
  | "free_local"
  | "free_daily_quota"
  | "free_rate_limited"
  | "freemium_key_required"
  | "trial_then_paid"
  | "pay_as_you_go";

export interface ToolCheck {
  name: string;
  installed: boolean;
  path: string | null;
  version: string | null;
  note: string;
}

export interface DiskSpaceInfo {
  drive: string;
  total_gb: number;
  free_gb: number;
  low_space_warning: boolean;
}

export interface DatabaseStatus {
  ready: boolean;
  path: string;
  table_counts: Record<string, number>;
}

export interface ProviderSummary {
  id: string;
  name: string;
  kind: "image" | "video" | "llm";
  cost_tier: CostTier;
  requires_key: boolean;
  configured: boolean;
  is_default: boolean;
  notes: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  environment: string;
  python_version: string;
  platform: string;
  storage_dir: string;
  database: DatabaseStatus;
  tools: ToolCheck[];
  disks: DiskSpaceInfo[];
  providers: ProviderSummary[];
  warnings: string[];
}

export type TextureHint =
  | "clean"
  | "grain"
  | "halftone"
  | "grid"
  | "brush"
  | "pixel"
  | "paper"
  | "glass"
  | "neon"
  | "clay"
  | "sketch"
  | "noir";

export interface ReferenceLink {
  platform: string;
  label: string;
  url: string;
}

export interface StyleItem {
  id: string;
  name: string;
  description: string;
  prompt_template: string;
  negative_prompt: string;
  category: string;
  is_custom: boolean;
  is_favorite: boolean;
  palette: string[];
  texture_hint: TextureHint | string;
  tags: string[];
  has_reference_video?: boolean;
  reference_video_url?: string | null;
  reference_links?: ReferenceLink[];
  created_at: string;
  updated_at: string;
}

export interface StyleListResponse {
  total: number;
  builtin_count: number;
  custom_count: number;
  favorite_count: number;
  styles: StyleItem[];
}

export interface CategoryCount {
  name: string;
  count: number;
}

export interface StyleCreatePayload {
  name: string;
  description: string;
  prompt_template: string;
  negative_prompt: string;
  category: string;
  palette: string[];
  texture_hint: TextureHint;
  tags: string[];
}

export interface PreviewPromptResponse {
  style_id: string;
  style_name: string;
  subject: string;
  rendered_prompt: string;
  negative_prompt: string;
}

export type AspectRatio = "1:1" | "9:16" | "16:9";
export type ImageProviderId = "mock" | "cloudflare" | "pollinations";

export interface ImageProviderInfo {
  id: ImageProviderId;
  name: string;
  cost_tier: CostTier | string;
  requires_key: boolean;
  configured: boolean;
  notes: string;
}

export interface PreviewResult {
  id: string;
  cache_key: string;
  style_id: string;
  style_name: string;
  category: string;
  palette: string[];
  texture_hint: string;
  subject: string;
  provider: string;
  aspect_ratio: AspectRatio;
  preview_type: "image" | "animation";
  asset_id: string;
  file_url: string;
  image_url: string;
  animation_url: string | null;
  seed: number;
  cache_hit: boolean;
  rendered_prompt: string;
  created_at: string;
}

export interface PreviewCompareResponse {
  subject: string;
  provider: string;
  aspect_ratio: AspectRatio;
  cache_hits: number;
  fresh_generations: number;
  previews: PreviewResult[];
}

export interface ProjectItem {
  id: string;
  title: string;
  prompt: string;
  aspect_ratio: string;
  selected_style_id: string | null;
  selected_style_name: string | null;
  style_approved: boolean;
  style_approved_at: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface FinalGenerationGateResponse {
  allowed: boolean;
  project_id: string;
  approved_style_id: string;
  approved_style_name: string;
  message: string;
}

// --- Phase 4: AI Generation (Text-to-Image, Script-to-Video, Scenes) ---

export type LLMProviderId = "mock" | "gemini";
export type VideoProviderId = "motion_fallback" | "runway" | "fal" | "replicate";

export interface ProviderOption {
  id: string;
  name: string;
  cost_tier: string;
  requires_key: boolean;
  configured: boolean;
  notes: string;
}

export interface GenerationProvidersResponse {
  image: ProviderOption[];
  video: ProviderOption[];
  llm: ProviderOption[];
}

export interface GeneratedAssetOut {
  id: string;
  asset_type: string;
  storage_zone: string;
  file_url: string;
  mime_type: string;
  provider: string;
  is_immutable: boolean;
  prompt: string;
  style_name: string | null;
  created_at: string;
}

export interface SceneItem {
  id: string;
  project_id: string;
  scene_order: number;
  title: string;
  narration_text: string;
  visual_prompt: string;
  duration_seconds: number;
  image_asset_id: string | null;
  image_url: string | null;
  video_asset_id: string | null;
  video_url: string | null;
  audio_asset_id: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ProjectWorkspace {
  project: ProjectItem;
  scenes: SceneItem[];
  total_duration_seconds: number;
}

// --- Phase 5: Audio, Captions, HyperFrames & Timeline Editor ---

export type TargetResolution = "1080x1920" | "1920x1080";
export type TransitionType = "fade" | "dissolve" | "wipeleft" | "slideup" | "cut";
export type CaptionStyle = "bold_pop" | "clean_bottom" | "editorial_bar";

export interface VoiceOption {
  id: string;
  name: string;
  locale: string;
  gender: string;
  vibe: string;
}

export interface CaptionSegment {
  id?: string;
  segment_order: number;
  start_seconds: number;
  end_seconds: number;
  text: string;
  source: string;
}

export interface AudioAssetOut {
  id: string;
  asset_type: string;
  original_filename: string;
  file_url: string;
  size_bytes: number;
  provider: string;
  created_at: string;
}

export interface SfxCue {
  id: string;
  asset_id: string;
  label: string;
  start_seconds: number;
  volume: number;
}

export interface TimelineItem {
  project_id: string;
  target_resolution: TargetResolution;
  transition_type: TransitionType;
  transition_duration: number;
  animated_title: string;
  lower_third_text: string;
  caption_enabled: boolean;
  caption_style: CaptionStyle;
  music_asset_id: string | null;
  music_volume: number;
  sfx_cues: SfxCue[];
  voice_name: string;
  updated_at: string | null;
}

export interface HyperFramesResult {
  project_id: string;
  composition_dir: string;
  html_path: string;
  hyperframes_cli_found: boolean;
  ffmpeg_found: boolean;
  render_command: string;
  message: string;
}

// --- Phase 6: MP4 Export Engine ---

export interface ExportJobOut {
  id: string;
  project_id: string | null;
  job_type: string;
  status: "queued" | "running" | "completed" | "failed";
  progress: number;
  message: string;
  error_detail: string | null;
  asset_id: string | null;
  download_url: string | null;
  resolution: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExportHistoryItem {
  asset_id: string;
  project_id: string | null;
  project_title: string | null;
  original_filename: string;
  file_url: string;
  download_url: string;
  size_bytes: number;
  resolution: string;
  video_codec: string;
  audio_codec: string;
  duration_seconds: number | null;
  created_at: string;
}
