"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Captions,
  Download,
  Film,
  Mic,
  Music,
  Save,
  Sparkles,
  Upload,
  Wand2,
} from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import {
  buildHyperFrames,
  fetchCaptions,
  fetchProjectAudio,
  fetchProjects,
  fetchProjectWorkspace,
  fetchTimeline,
  fetchVoices,
  generateCaptionsFromScript,
  generateVoiceover,
  previewMediaUrl,
  saveCaptions,
  saveTimeline,
  srtDownloadUrl,
  transcribeWithWhisper,
  uploadAudioTrack,
} from "@/lib/api";
import type {
  AudioAssetOut,
  CaptionSegment,
  CaptionStyle,
  HyperFramesResult,
  ProjectItem,
  ProjectWorkspace,
  TargetResolution,
  TimelineItem,
  TransitionType,
  VoiceOption,
} from "@/lib/types";

type InspectorTab = "voice" | "captions" | "audio" | "motion";

export default function EditorPage() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [activeProjectId, setActiveProjectId] = useState("");
  const [workspace, setWorkspace] = useState<ProjectWorkspace | null>(null);
  const [voices, setVoices] = useState<VoiceOption[]>([]);
  const [audioAssets, setAudioAssets] = useState<AudioAssetOut[]>([]);
  const [captions, setCaptions] = useState<CaptionSegment[]>([]);
  const [timeline, setTimeline] = useState<TimelineItem | null>(null);
  const [hfResult, setHfResult] = useState<HyperFramesResult | null>(null);

  const [tab, setTab] = useState<InspectorTab>("voice");
  const [selectedSceneIdx, setSelectedSceneIdx] = useState(0);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2800);
  };

  const loadProjectData = useCallback(async (pid: string) => {
    if (!pid) return;
    setError(null);
    try {
      const [ws, aud, caps, tl] = await Promise.all([
        fetchProjectWorkspace(pid),
        fetchProjectAudio(pid),
        fetchCaptions(pid),
        fetchTimeline(pid),
      ]);
      setWorkspace(ws);
      setAudioAssets(aud);
      setCaptions(caps);
      setTimeline(tl);
      setSelectedSceneIdx(0);
      setHfResult(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load project editor.");
    }
  }, []);

  useEffect(() => {
    const boot = async () => {
      try {
        const [projRes, voiceRes] = await Promise.all([fetchProjects(), fetchVoices()]);
        setProjects(projRes);
        setVoices(voiceRes);
        if (projRes.length > 0) {
          setActiveProjectId(projRes[0].id);
          await loadProjectData(projRes[0].id);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Backend offline.");
      }
    };
    void boot();
  }, [loadProjectData]);

  const activeScene = workspace?.scenes[selectedSceneIdx] ?? null;
  const totalDur = Math.max(1, workspace?.total_duration_seconds || 1);
  const musicTracks = audioAssets.filter((a) => a.asset_type === "background_music");
  const voiceovers = audioAssets.filter((a) => a.asset_type === "voiceover_audio");

  const handleGenerateVoiceover = async (sceneId?: string) => {
    if (!activeProjectId || !timeline) return;
    setBusy(sceneId ? `vo-${sceneId}` : "vo-all");
    setError(null);
    try {
      const created = await generateVoiceover(activeProjectId, {
        scene_id: sceneId ?? null,
        voice: timeline.voice_name,
      });
      notify(`Generated ${created.length} voiceover clip(s) with Edge TTS!`);
      await loadProjectData(activeProjectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Edge TTS failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleScriptCaptions = async () => {
    if (!activeProjectId) return;
    setBusy("cap-script");
    setError(null);
    try {
      const res = await generateCaptionsFromScript(activeProjectId);
      setCaptions(res);
      notify(`Created ${res.length} timed caption segments!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build captions.");
    } finally {
      setBusy(null);
    }
  };

  const handleWhisperTranscribe = async (assetId: string) => {
    if (!activeProjectId) return;
    setBusy("whisper");
    setError(null);
    try {
      const res = await transcribeWithWhisper(activeProjectId, assetId, "tiny");
      setCaptions(res);
      notify(`Whisper synced ${res.length} caption segments!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Whisper transcription failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleSaveCaptions = async () => {
    if (!activeProjectId) return;
    setBusy("cap-save");
    try {
      const saved = await saveCaptions(activeProjectId, captions);
      setCaptions(saved);
      notify("Saved edited captions.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save captions.");
    } finally {
      setBusy(null);
    }
  };

  const handleAudioUpload = async (
    e: React.ChangeEvent<HTMLInputElement>,
    kind: "background_music" | "sfx_audio"
  ) => {
    const file = e.target.files?.[0];
    if (!file || !activeProjectId) return;
    setBusy("upload");
    setError(null);
    try {
      const uploaded = await uploadAudioTrack(activeProjectId, file, kind);
      setAudioAssets((prev) => [uploaded, ...prev]);
      if (kind === "background_music" && timeline) {
        const nextTl = await saveTimeline(activeProjectId, {
          music_asset_id: uploaded.id,
        });
        setTimeline(nextTl);
      } else if (kind === "sfx_audio" && timeline) {
        const nextSfx = [
          ...timeline.sfx_cues,
          {
            id: uploaded.id.slice(0, 8),
            asset_id: uploaded.id,
            label: uploaded.original_filename.slice(0, 24),
            start_seconds: 0.5,
            volume: 0.7,
          },
        ];
        const nextTl = await saveTimeline(activeProjectId, { sfx_cues: nextSfx });
        setTimeline(nextTl);
      }
      notify(`Uploaded ${uploaded.original_filename} (saved as immutable original)`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(null);
      e.target.value = "";
    }
  };

  const handleSaveTimeline = async () => {
    if (!activeProjectId || !timeline) return;
    setBusy("tl-save");
    setError(null);
    try {
      const updated = await saveTimeline(activeProjectId, timeline);
      setTimeline(updated);
      notify("Timeline settings saved!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save timeline.");
    } finally {
      setBusy(null);
    }
  };

  const handleHyperFrames = async () => {
    if (!activeProjectId || !timeline) return;
    setBusy("hf");
    setError(null);
    try {
      await saveTimeline(activeProjectId, timeline);
      const res = await buildHyperFrames(activeProjectId);
      setHfResult(res);
      notify("HyperFrames motion composition built!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build HyperFrames.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader
        backendOnline={projects.length >= 0 && !error}
        rightAction={
          <button
            type="button"
            onClick={() => void handleSaveTimeline()}
            disabled={!timeline || busy === "tl-save"}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#00d4ff] px-4 py-1.5 text-xs font-semibold text-[#070709] transition hover:bg-[#4ae0ff] disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" />
            Save Timeline
          </button>
        }
      />

      <main className="mx-auto max-w-[1380px] space-y-6 px-5 py-8 md:px-8">
        {/* Top bar */}
        <section className="flex flex-wrap items-end justify-between gap-4 border-b border-white/[0.08] pb-6">
          <div>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.24em] text-[#00d4ff]">
              Module 04 · Edge TTS · Whisper · HyperFrames · FFmpeg
            </span>
            <h1 className="mt-1.5 font-display text-4xl font-bold tracking-[-0.04em] text-white">
              Timeline Editor<span className="text-[#ff5c1a]">.</span>
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {projects.length > 0 && (
              <select
                value={activeProjectId}
                onChange={(e) => {
                  setActiveProjectId(e.target.value);
                  void loadProjectData(e.target.value);
                }}
                className="rounded-full border border-white/15 bg-[#070709] px-4 py-2 text-xs font-medium text-white focus:border-[#00d4ff] focus:outline-none"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                    {p.title}
                  </option>
                ))}
              </select>
            )}
            <Link
              href="/generator"
              className="rounded-full border border-white/15 px-4 py-2 text-xs font-medium text-[#d4d4dc] hover:bg-white/10"
            >
              Back to Scenes
            </Link>
          </div>
        </section>

        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 px-4 py-3 text-xs text-[#ffc2a8]">
            {error}
          </div>
        )}

        {!workspace ? (
          <div className="studio-card rounded-3xl p-12 text-center">
            <p className="font-display text-xl font-bold text-white">
              Create a project and plan scenes first
            </p>
            <p className="mt-2 text-xs text-[#8e8e98]">
              Go to Generator to create a project and break your script into scenes.
            </p>
            <Link
              href="/generator"
              className="mt-5 inline-flex rounded-full bg-[#00d4ff] px-5 py-2.5 text-xs font-semibold text-[#070709]"
            >
              Open Generator
            </Link>
          </div>
        ) : (
          <>
            {/* Monitor + Inspector */}
            <section className="grid gap-5 lg:grid-cols-12">
              {/* Left: Preview Monitor */}
              <div className="studio-card lg:col-span-5 rounded-3xl p-5 flex flex-col gap-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                    Scene Monitor
                  </span>
                  <span className="font-mono-tech text-[10px] text-[#00d4ff]">
                    {timeline?.target_resolution} · {timeline?.transition_type}
                  </span>
                </div>

                <div className="relative mx-auto flex w-full max-w-[300px] aspect-[9/14] items-center justify-center overflow-hidden rounded-2xl border border-white/10 bg-[#050507]">
                  {activeScene?.video_url || activeScene?.image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={previewMediaUrl(activeScene.video_url || activeScene.image_url || "")}
                      alt={activeScene.title}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="px-6 text-center text-xs text-[#666672]">
                      No frame generated for this scene yet.
                    </div>
                  )}

                  {timeline?.animated_title && selectedSceneIdx === 0 && (
                    <div className="absolute inset-x-4 top-5 rounded-xl border border-white/20 bg-black/65 px-3 py-2 text-center backdrop-blur-md">
                      <p className="font-display text-sm font-bold text-white">
                        {timeline.animated_title}
                      </p>
                    </div>
                  )}

                  {timeline?.caption_enabled && captions.length > 0 && (
                    <div className="absolute inset-x-4 bottom-6 rounded-lg bg-black/75 px-3 py-1.5 text-center text-xs font-bold text-white shadow-lg">
                      {captions[Math.min(selectedSceneIdx, captions.length - 1)]?.text}
                    </div>
                  )}
                </div>

                <div className="text-center">
                  <p className="font-display text-sm font-semibold text-white">
                    {activeScene?.title || "No scene selected"}
                  </p>
                  <p className="mt-1 text-xs text-[#8e8e98]">
                    {activeScene?.narration_text}
                  </p>
                </div>
              </div>

              {/* Right: Tabbed Studio Inspector */}
              <div className="studio-card lg:col-span-7 rounded-3xl flex flex-col overflow-hidden">
                <div className="flex flex-wrap gap-1 border-b border-white/[0.08] bg-[#0a0a0e] p-2">
                  {(
                    [
                      { id: "voice", label: "Voice (Edge TTS)", icon: Mic },
                      { id: "captions", label: "Captions (Whisper)", icon: Captions },
                      { id: "audio", label: "Music & SFX", icon: Music },
                      { id: "motion", label: "Motion & HyperFrames", icon: Sparkles },
                    ] as const
                  ).map(({ id, label, icon: Icon }) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setTab(id)}
                      className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-medium transition ${
                        tab === id
                          ? "bg-[#f5f5f7] text-[#070709]"
                          : "text-[#9e9ea8] hover:bg-white/[0.06] hover:text-white"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {label}
                    </button>
                  ))}
                </div>

                <div className="flex-1 p-5 space-y-5 overflow-y-auto max-h-[470px]">
                  {tab === "voice" && timeline && (
                    <>
                      <div>
                        <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                          Neural Voice (Free · Microsoft Edge)
                        </label>
                        <select
                          value={timeline.voice_name}
                          onChange={(e) =>
                            setTimeline({ ...timeline, voice_name: e.target.value })
                          }
                          className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
                        >
                          {voices.map((v) => (
                            <option key={v.id} value={v.id} className="bg-[#0e0e12]">
                              {v.name} — {v.vibe}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="flex flex-wrap gap-2.5">
                        <button
                          type="button"
                          onClick={() => void handleGenerateVoiceover(undefined)}
                          disabled={busy === "vo-all" || !workspace.scenes.length}
                          className="inline-flex items-center gap-2 rounded-full bg-[#00d4ff] px-5 py-2.5 text-xs font-bold text-[#070709] hover:bg-[#4ae0ff] disabled:opacity-50"
                        >
                          <Mic className="h-3.5 w-3.5" />
                          {busy === "vo-all" ? "Generating Audio..." : "Generate All Scene Voiceovers"}
                        </button>
                        {activeScene && (
                          <button
                            type="button"
                            onClick={() => void handleGenerateVoiceover(activeScene.id)}
                            disabled={busy === `vo-${activeScene.id}`}
                            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 px-4 py-2.5 text-xs font-medium text-white hover:bg-white/10"
                          >
                            Only Scene {activeScene.scene_order}
                          </button>
                        )}
                      </div>

                      {voiceovers.length > 0 && (
                        <div className="space-y-2.5 pt-2">
                          <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                            Generated Voiceovers (Immutable Originals)
                          </span>
                          {voiceovers.map((vo) => (
                            <div
                              key={vo.id}
                              className="flex flex-col gap-2 rounded-xl border border-white/[0.07] bg-[#070709] p-3"
                            >
                              <span className="font-mono-tech text-[11px] text-[#d4d4dc]">
                                {vo.original_filename}
                              </span>
                              <audio
                                controls
                                src={previewMediaUrl(vo.file_url)}
                                className="h-8 w-full"
                              />
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  )}

                  {tab === "captions" && (
                    <>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => void handleScriptCaptions()}
                          disabled={busy === "cap-script"}
                          className="inline-flex items-center gap-1.5 rounded-full bg-[#f5f5f7] px-4 py-2 text-xs font-semibold text-[#070709] hover:bg-[#00d4ff]"
                        >
                          <Wand2 className="h-3.5 w-3.5" />
                          Auto-Create from Script
                        </button>
                        {voiceovers[0] && (
                          <button
                            type="button"
                            onClick={() => void handleWhisperTranscribe(voiceovers[0].id)}
                            disabled={busy === "whisper"}
                            className="inline-flex items-center gap-1.5 rounded-full border border-[#00d4ff]/40 bg-[#00d4ff]/15 px-4 py-2 text-xs font-semibold text-[#84ebff]"
                          >
                            <Captions className="h-3.5 w-3.5" />
                            {busy === "whisper" ? "Transcribing..." : "Sync Latest VO (Whisper CPU)"}
                          </button>
                        )}
                        <a
                          href={srtDownloadUrl(activeProjectId)}
                          className="inline-flex items-center gap-1.5 rounded-full border border-white/15 px-3.5 py-2 text-xs text-[#d4d4dc] hover:bg-white/10"
                        >
                          <Download className="h-3.5 w-3.5" />
                          .SRT
                        </a>
                      </div>

                      {captions.length > 0 ? (
                        <div className="space-y-2">
                          {captions.map((cap, idx) => (
                            <div
                              key={cap.id ?? idx}
                              className="flex items-center gap-2 rounded-xl border border-white/[0.07] bg-[#070709] p-2.5"
                            >
                              <span className="shrink-0 font-mono-tech text-[10px] text-[#00d4ff]">
                                {cap.start_seconds.toFixed(1)}s–{cap.end_seconds.toFixed(1)}s
                              </span>
                              <input
                                type="text"
                                value={cap.text}
                                onChange={(e) => {
                                  const next = [...captions];
                                  next[idx] = { ...cap, text: e.target.value };
                                  setCaptions(next);
                                }}
                                className="flex-1 bg-transparent text-xs text-white focus:outline-none"
                              />
                            </div>
                          ))}
                          <button
                            type="button"
                            onClick={() => void handleSaveCaptions()}
                            disabled={busy === "cap-save"}
                            className="mt-2 rounded-full bg-[#00d4ff] px-4 py-2 text-xs font-semibold text-[#070709]"
                          >
                            Save Caption Edits
                          </button>
                        </div>
                      ) : (
                        <p className="text-xs text-[#8e8e98]">
                          Click &ldquo;Auto-Create from Script&rdquo; for instant timed captions,
                          or generate a voiceover first and sync with faster-whisper!
                        </p>
                      )}
                    </>
                  )}

                  {tab === "audio" && timeline && (
                    <>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <label className="cursor-pointer rounded-2xl border border-dashed border-white/20 bg-[#070709] p-4 text-center transition hover:border-[#00d4ff]">
                          <Upload className="mx-auto h-5 w-5 text-[#00d4ff]" />
                          <p className="mt-2 text-xs font-semibold text-white">
                            Upload Background Music
                          </p>
                          <p className="mt-0.5 text-[10px] text-[#7c7c88]">
                            MP3, WAV, M4A (saved safely)
                          </p>
                          <input
                            type="file"
                            accept=".mp3,.wav,.m4a,.ogg,.aac"
                            className="hidden"
                            onChange={(e) => void handleAudioUpload(e, "background_music")}
                          />
                        </label>

                        <label className="cursor-pointer rounded-2xl border border-dashed border-white/20 bg-[#070709] p-4 text-center transition hover:border-[#ff5c1a]">
                          <Upload className="mx-auto h-5 w-5 text-[#ff5c1a]" />
                          <p className="mt-2 text-xs font-semibold text-white">
                            Upload Sound Effect (SFX)
                          </p>
                          <p className="mt-0.5 text-[10px] text-[#7c7c88]">
                            Whooshes, clicks, impacts
                          </p>
                          <input
                            type="file"
                            accept=".mp3,.wav,.m4a,.ogg,.aac"
                            className="hidden"
                            onChange={(e) => void handleAudioUpload(e, "sfx_audio")}
                          />
                        </label>
                      </div>

                      <div>
                        <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                          Music Ducking Volume ({Math.round(timeline.music_volume * 100)}%)
                        </label>
                        <input
                          type="range"
                          min={0}
                          max={0.8}
                          step={0.02}
                          value={timeline.music_volume}
                          onChange={(e) =>
                            setTimeline({ ...timeline, music_volume: Number(e.target.value) })
                          }
                          className="w-full accent-[#00d4ff]"
                        />
                      </div>

                      {musicTracks.length > 0 && (
                        <div className="space-y-2">
                          <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                            Uploaded Music Tracks
                          </span>
                          {musicTracks.map((m) => (
                            <div
                              key={m.id}
                              className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-[#070709] px-3 py-2 text-xs"
                            >
                              <span className="truncate text-white">{m.original_filename}</span>
                              <span className="font-mono-tech text-[10px] text-[#22e58b]">
                                {timeline.music_asset_id === m.id ? "ACTIVE" : "SAVED"}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </>
                  )}

                  {tab === "motion" && timeline && (
                    <>
                      <div className="grid gap-4 sm:grid-cols-2">
                        <div>
                          <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                            Output Resolution
                          </label>
                          <select
                            value={timeline.target_resolution}
                            onChange={(e) =>
                              setTimeline({
                                ...timeline,
                                target_resolution: e.target.value as TargetResolution,
                              })
                            }
                            className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white"
                          >
                            <option value="1080x1920">1080×1920 Vertical (Reels/Shorts)</option>
                            <option value="1920x1080">1920×1080 Landscape (YouTube)</option>
                          </select>
                        </div>

                        <div>
                          <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                            Scene Transition
                          </label>
                          <select
                            value={timeline.transition_type}
                            onChange={(e) =>
                              setTimeline({
                                ...timeline,
                                transition_type: e.target.value as TransitionType,
                              })
                            }
                            className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white"
                          >
                            <option value="fade">Crossfade</option>
                            <option value="dissolve">Dissolve</option>
                            <option value="wipeleft">Wipe Left</option>
                            <option value="slideup">Slide Up</option>
                            <option value="cut">Hard Cut</option>
                          </select>
                        </div>
                      </div>

                      <div>
                        <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                          Animated Intro Title
                        </label>
                        <input
                          type="text"
                          value={timeline.animated_title}
                          onChange={(e) =>
                            setTimeline({ ...timeline, animated_title: e.target.value })
                          }
                          className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white"
                        />
                      </div>

                      <div>
                        <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                          Lower-Third Label
                        </label>
                        <input
                          type="text"
                          value={timeline.lower_third_text}
                          onChange={(e) =>
                            setTimeline({ ...timeline, lower_third_text: e.target.value })
                          }
                          className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white"
                        />
                      </div>

                      <div className="flex items-center justify-between">
                        <label className="flex items-center gap-2 text-xs text-[#d4d4dc]">
                          <input
                            type="checkbox"
                            checked={timeline.caption_enabled}
                            onChange={(e) =>
                              setTimeline({ ...timeline, caption_enabled: e.target.checked })
                            }
                            className="accent-[#00d4ff]"
                          />
                          Burn captions into exported MP4
                        </label>

                        <select
                          value={timeline.caption_style}
                          onChange={(e) =>
                            setTimeline({
                              ...timeline,
                              caption_style: e.target.value as CaptionStyle,
                            })
                          }
                          className="rounded-lg border border-white/10 bg-[#070709] px-2.5 py-1 text-xs text-white"
                        >
                          <option value="bold_pop">Bold Pop</option>
                          <option value="clean_bottom">Clean Bottom</option>
                          <option value="editorial_bar">Editorial Bar</option>
                        </select>
                      </div>

                      <button
                        type="button"
                        onClick={() => void handleHyperFrames()}
                        disabled={busy === "hf"}
                        className="inline-flex items-center gap-2 rounded-full bg-[#ff5c1a] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#ff733b] disabled:opacity-50"
                      >
                        <Film className="h-3.5 w-3.5" />
                        {busy === "hf" ? "Building..." : "Build HyperFrames Composition"}
                      </button>

                      {hfResult && (
                        <div className="rounded-xl border border-[#00d4ff]/30 bg-[#00d4ff]/[0.06] p-3.5 text-xs space-y-1.5">
                          <p className="font-semibold text-[#85eaff]">{hfResult.message}</p>
                          <p className="font-mono-tech text-[10px] text-[#c4c4cc] break-all">
                            {hfResult.html_path}
                          </p>
                          <p className="font-mono-tech text-[10px] text-[#8e8e98] break-all">
                            {hfResult.render_command}
                          </p>
                        </div>
                      )}
                    </>
                  )}
                </div>
              </div>
            </section>

            {/* Bottom Multi-Track Visual Timeline */}
            <section className="studio-card rounded-3xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#8e8e98]">
                  Multi-Track Timeline · {workspace.total_duration_seconds.toFixed(1)}s
                </span>
                <span className="font-mono-tech text-[10px] text-[#00d4ff]">
                  Click any scene clip to inspect
                </span>
              </div>

              {/* Video Track */}
              <div className="flex items-center gap-2">
                <span className="w-20 shrink-0 font-mono-tech text-[10px] uppercase text-[#8e8e98]">
                  Video
                </span>
                <div className="flex flex-1 gap-1.5 overflow-x-auto">
                  {workspace.scenes.map((s, idx) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setSelectedSceneIdx(idx)}
                      style={{ flexGrow: Math.max(1, s.duration_seconds) }}
                      className={`min-w-[90px] rounded-xl border px-3 py-2.5 text-left transition ${
                        selectedSceneIdx === idx
                          ? "border-[#00d4ff] bg-[#00d4ff]/20 text-white"
                          : "border-white/10 bg-[#14141b] text-[#b6b6c0] hover:border-white/25"
                      }`}
                    >
                      <span className="block font-mono-tech text-[9px] text-[#00d4ff]">
                        S{s.scene_order} · {s.duration_seconds}s
                      </span>
                      <span className="block truncate text-xs font-medium">{s.title}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Voice Track */}
              <div className="flex items-center gap-2">
                <span className="w-20 shrink-0 font-mono-tech text-[10px] uppercase text-[#8e8e98]">
                  Voice
                </span>
                <div className="flex flex-1 gap-1.5">
                  {workspace.scenes.map((s) => (
                    <div
                      key={`vo-${s.id}`}
                      style={{ flexGrow: Math.max(1, s.duration_seconds) }}
                      className={`min-w-[90px] rounded-lg px-2.5 py-1.5 font-mono-tech text-[9px] ${
                        s.audio_asset_id
                          ? "border border-[#22e58b]/40 bg-[#22e58b]/15 text-[#7ef2bc]"
                          : "border border-white/[0.06] bg-white/[0.02] text-[#5e5e68]"
                      }`}
                    >
                      {s.audio_asset_id ? "MP3 READY" : "NO AUDIO"}
                    </div>
                  ))}
                </div>
              </div>

              {/* Captions Track */}
              <div className="flex items-center gap-2">
                <span className="w-20 shrink-0 font-mono-tech text-[10px] uppercase text-[#8e8e98]">
                  Captions
                </span>
                <div className="flex-1 rounded-lg border border-white/[0.06] bg-white/[0.02] h-7 relative overflow-hidden">
                  {captions.map((c, i) => {
                    const leftPct = Math.min(95, (c.start_seconds / totalDur) * 100);
                    const widthPct = Math.max(
                      4,
                      ((c.end_seconds - c.start_seconds) / totalDur) * 100
                    );
                    return (
                      <span
                        key={c.id ?? i}
                        style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                        className="absolute top-1 bottom-1 truncate rounded bg-[#ff5c1a]/30 border border-[#ff5c1a]/50 px-1.5 text-[9px] leading-5 text-[#ffd1bd]"
                      >
                        {c.text}
                      </span>
                    );
                  })}
                </div>
              </div>

              {/* Music Bed */}
              <div className="flex items-center gap-2">
                <span className="w-20 shrink-0 font-mono-tech text-[10px] uppercase text-[#8e8e98]">
                  Music
                </span>
                <div
                  className={`flex-1 rounded-lg px-3 py-1.5 font-mono-tech text-[9px] ${
                    timeline?.music_asset_id
                      ? "border border-[#00d4ff]/35 bg-[#00d4ff]/10 text-[#91ecff]"
                      : "border border-white/[0.06] bg-white/[0.02] text-[#5e5e68]"
                  }`}
                >
                  {timeline?.music_asset_id
                    ? `MUSIC BED · ${Math.round(timeline.music_volume * 100)}% VOL`
                    : "NO BACKGROUND MUSIC UPLOADED"}
                </div>
              </div>
            </section>
          </>
        )}
      </main>

      {toast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-full border border-[#00d4ff]/40 bg-[#0d1016]/95 px-5 py-2.5 text-xs font-medium text-white shadow-2xl backdrop-blur-xl">
          {toast}
        </div>
      )}
    </div>
  );
}
