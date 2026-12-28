"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Clapperboard,
  Film,
  Image as ImageIcon,
  Lock,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  Unlock,
  Wand2,
} from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import {
  createProject,
  deleteProjectScene,
  fetchGenerationProviders,
  fetchProjects,
  fetchProjectWorkspace,
  fetchRecentGallery,
  fetchStyles,
  generateAllProjectScenes,
  generateSceneImage,
  generateSceneVideo,
  generateTextToImage,
  planProjectScript,
  previewMediaUrl,
} from "@/lib/api";
import type {
  AspectRatio,
  GeneratedAssetOut,
  GenerationProvidersResponse,
  ImageProviderId,
  LLMProviderId,
  ProjectItem,
  ProjectWorkspace,
  StyleItem,
  VideoProviderId,
} from "@/lib/types";

type Tab = "scenes" | "image";

export default function GeneratorPage() {
  const [tab, setTab] = useState<Tab>("scenes");
  const [styles, setStyles] = useState<StyleItem[]>([]);
  const [providers, setProviders] = useState<GenerationProvidersResponse | null>(null);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [activeProjectId, setActiveProjectId] = useState("");
  const [workspace, setWorkspace] = useState<ProjectWorkspace | null>(null);

  // Script-to-video planner state
  const [idea, setIdea] = useState("how a quiet midnight coffee shop sparks bold creative ideas");
  const [numScenes, setNumScenes] = useState(4);
  const [llmProvider, setLlmProvider] = useState<LLMProviderId>("mock");
  const [imageProvider, setImageProvider] = useState<ImageProviderId>("mock");
  const [videoProvider, setVideoProvider] = useState<VideoProviderId>("motion_fallback");

  // Standalone Text-to-Image state
  const [imgPrompt, setImgPrompt] = useState("a futuristic street food stall glowing in monsoon rain");
  const [imgStyleId, setImgStyleId] = useState("cyberpunk");
  const [imgRatio, setImgRatio] = useState<AspectRatio>("9:16");
  const [gallery, setGallery] = useState<GeneratedAssetOut[]>([]);

  const [newProjectTitle, setNewProjectTitle] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  };

  const activeProject = useMemo(
    () => workspace?.project ?? projects.find((p) => p.id === activeProjectId) ?? null,
    [workspace, projects, activeProjectId]
  );

  const loadWorkspace = useCallback(async (pid: string) => {
    if (!pid) {
      setWorkspace(null);
      return;
    }
    try {
      const ws = await fetchProjectWorkspace(pid);
      setWorkspace(ws);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load project scenes.");
    }
  }, []);

  const boot = useCallback(async () => {
    setError(null);
    try {
      const [stylesRes, provRes, projRes, galRes] = await Promise.all([
        fetchStyles(),
        fetchGenerationProviders(),
        fetchProjects(),
        fetchRecentGallery(),
      ]);
      setStyles(stylesRes.styles);
      setProviders(provRes);
      setProjects(projRes);
      setGallery(galRes);
      if (projRes.length > 0 && !activeProjectId) {
        setActiveProjectId(projRes[0].id);
        await loadWorkspace(projRes[0].id);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Backend offline. Start the servers with scripts/start_dev.ps1."
      );
    }
  }, [activeProjectId, loadWorkspace]);

  useEffect(() => {
    void boot();
  }, [boot]);

  const handleCreateProject = async () => {
    const title = newProjectTitle.trim() || idea.trim().slice(0, 38) || "Untitled Video";
    setBusy("project");
    setError(null);
    try {
      const created = await createProject({
        title,
        prompt: idea.trim(),
        aspect_ratio: "9:16",
      });
      setProjects((prev) => [created, ...prev]);
      setActiveProjectId(created.id);
      setNewProjectTitle("");
      await loadWorkspace(created.id);
      notify(`Created project "${created.title}"`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create project.");
    } finally {
      setBusy(null);
    }
  };

  const handlePlanScript = async () => {
    if (!idea.trim()) {
      setError("Please type a video idea or short script first.");
      return;
    }
    let pid = activeProjectId;
    setBusy("plan");
    setError(null);
    try {
      if (!pid) {
        const created = await createProject({
          title: idea.trim().slice(0, 38) || "New Story Project",
          prompt: idea.trim(),
          aspect_ratio: "9:16",
        });
        setProjects((prev) => [created, ...prev]);
        pid = created.id;
        setActiveProjectId(pid);
      }
      const ws = await planProjectScript(pid, {
        idea: idea.trim(),
        num_scenes: numScenes,
        llm_provider: llmProvider,
        replace_existing: true,
      });
      setWorkspace(ws);
      notify(`Planned ${ws.scenes.length} scenes (${ws.total_duration_seconds}s total)`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not plan scenes.");
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateAll = async () => {
    if (!activeProjectId) return;
    setBusy("batch");
    setError(null);
    try {
      const ws = await generateAllProjectScenes(activeProjectId, {
        image_provider: imageProvider,
        video_provider: videoProvider,
        regenerate_existing: false,
      });
      setWorkspace(ws);
      notify("All scenes generated with your approved style!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch generation blocked.");
    } finally {
      setBusy(null);
    }
  };

  const handleSceneImage = async (sceneId: string) => {
    if (!activeProjectId) return;
    setBusy(`img-${sceneId}`);
    setError(null);
    try {
      const updated = await generateSceneImage(activeProjectId, sceneId, imageProvider);
      setWorkspace((prev) =>
        prev
          ? { ...prev, scenes: prev.scenes.map((s) => (s.id === sceneId ? updated : s)) }
          : prev
      );
      notify("Saved new immutable scene image take!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scene image generation failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleSceneVideo = async (sceneId: string) => {
    if (!activeProjectId) return;
    setBusy(`vid-${sceneId}`);
    setError(null);
    try {
      const updated = await generateSceneVideo(
        activeProjectId,
        sceneId,
        videoProvider,
        imageProvider
      );
      setWorkspace((prev) =>
        prev
          ? { ...prev, scenes: prev.scenes.map((s) => (s.id === sceneId ? updated : s)) }
          : prev
      );
      notify("Scene motion clip ready!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scene video generation failed.");
    } finally {
      setBusy(null);
    }
  };

  const handleDeleteScene = async (sceneId: string) => {
    if (!activeProjectId) return;
    try {
      await deleteProjectScene(activeProjectId, sceneId);
      await loadWorkspace(activeProjectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete scene.");
    }
  };

  const handleTextToImage = async () => {
    if (!imgPrompt.trim()) {
      setError("Please enter an image prompt first.");
      return;
    }
    setBusy("t2i");
    setError(null);
    try {
      const asset = await generateTextToImage({
        prompt: imgPrompt.trim(),
        style_id: imgStyleId || null,
        provider: imageProvider,
        aspect_ratio: imgRatio,
      });
      setGallery((prev) => [asset, ...prev]);
      notify("Saved original image in storage/originals/!");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Image generation failed.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader backendOnline={Boolean(providers)} />

      <main className="mx-auto max-w-[1380px] space-y-8 px-5 py-10 md:px-8">
        {/* Header & Mode Switch */}
        <section className="flex flex-col justify-between gap-6 border-b border-white/[0.08] pb-8 lg:flex-row lg:items-end">
          <div>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.24em] text-[#00d4ff]">
              Module 01 · Interchangeable AI Adapters
            </span>
            <h1 className="mt-2 font-display text-4xl font-bold tracking-[-0.04em] text-white md:text-5xl">
              Generator<span className="text-[#ff5c1a]">.</span>
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#9e9ea8]">
              Plan scripts into scenes, generate immutable images, and animate
              scene clips with zero-cost local motion — strictly guarded until
              you approve a style in <span className="text-white">Previews</span>.
            </p>
          </div>

          <div className="flex items-center gap-1 rounded-full border border-white/10 bg-[#0e0e13] p-1">
            <button
              type="button"
              onClick={() => setTab("scenes")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
                tab === "scenes"
                  ? "bg-[#f5f5f7] text-[#070709]"
                  : "text-[#a6a6b2] hover:text-white"
              }`}
            >
              <Clapperboard className="h-3.5 w-3.5" />
              Script &amp; Scenes
            </button>
            <button
              type="button"
              onClick={() => setTab("image")}
              className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold transition ${
                tab === "image"
                  ? "bg-[#f5f5f7] text-[#070709]"
                  : "text-[#a6a6b2] hover:text-white"
              }`}
            >
              <ImageIcon className="h-3.5 w-3.5" />
              Text-to-Image
            </button>
          </div>
        </section>

        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 px-4 py-3 text-xs text-[#ffc2a8]">
            {error}
          </div>
        )}

        {tab === "scenes" ? (
          <>
            {/* Project + Approval Status */}
            <section className="studio-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-5">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                  Project
                </span>
                {projects.length > 0 && (
                  <select
                    value={activeProjectId}
                    onChange={(e) => {
                      const pid = e.target.value;
                      setActiveProjectId(pid);
                      void loadWorkspace(pid);
                    }}
                    className="rounded-full border border-white/15 bg-[#070709] px-4 py-1.5 text-xs font-medium text-white focus:border-[#00d4ff] focus:outline-none"
                  >
                    {projects.map((p) => (
                      <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                        {p.title}
                      </option>
                    ))}
                  </select>
                )}
                <input
                  type="text"
                  value={newProjectTitle}
                  onChange={(e) => setNewProjectTitle(e.target.value)}
                  placeholder="New project name..."
                  className="w-44 rounded-full border border-white/10 bg-[#070709] px-3 py-1.5 text-xs text-white placeholder:text-[#5c5c66] focus:border-[#00d4ff] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => void handleCreateProject()}
                  disabled={busy === "project"}
                  className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/[0.04] px-3 py-1.5 text-xs text-white hover:bg-white/10"
                >
                  <Plus className="h-3.5 w-3.5" /> New
                </button>
              </div>

              <div className="flex items-center gap-3">
                {activeProject?.style_approved ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[#22e58b]/40 bg-[#22e58b]/15 px-3.5 py-1.5 font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#7bf2ba]">
                    <Unlock className="h-3.5 w-3.5" />
                    Approved: {activeProject.selected_style_name}
                  </span>
                ) : (
                  <Link
                    href="/previews"
                    className="inline-flex items-center gap-1.5 rounded-full border border-[#ffbe0b]/40 bg-[#ffbe0b]/10 px-3.5 py-1.5 font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#ffd166] hover:bg-[#ffbe0b]/20"
                  >
                    <Lock className="h-3.5 w-3.5" />
                    Locked — Approve Style in Previews
                  </Link>
                )}
              </div>
            </section>

            {/* Script-to-Video Controls */}
            <section className="studio-card space-y-5 rounded-3xl p-6">
              <div className="grid gap-5 lg:grid-cols-12">
                <div className="lg:col-span-6 space-y-2">
                  <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                    Video Idea / Script Prompt
                  </label>
                  <textarea
                    rows={3}
                    value={idea}
                    onChange={(e) => setIdea(e.target.value)}
                    placeholder="Describe your video idea or paste short lines..."
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-4 py-3 text-sm text-white placeholder:text-[#5c5c66] focus:border-[#00d4ff] focus:outline-none"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2 lg:col-span-6">
                  <div>
                    <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                      Script Writer (LLM)
                    </label>
                    <select
                      value={llmProvider}
                      onChange={(e) => setLlmProvider(e.target.value as LLMProviderId)}
                      className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                    >
                      {providers?.llm.map((p) => (
                        <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                          {p.name} {p.configured ? "✓" : "(needs key)"}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                      Scenes ({numScenes})
                    </label>
                    <input
                      type="range"
                      min={2}
                      max={8}
                      value={numScenes}
                      onChange={(e) => setNumScenes(Number(e.target.value))}
                      className="mt-2 w-full accent-[#00d4ff]"
                    />
                  </div>

                  <div>
                    <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                      Image Adapter
                    </label>
                    <select
                      value={imageProvider}
                      onChange={(e) => setImageProvider(e.target.value as ImageProviderId)}
                      className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                    >
                      {providers?.image.map((p) => (
                        <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                          {p.name} {p.configured ? "✓" : "(needs key)"}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                      Video Adapter
                    </label>
                    <select
                      value={videoProvider}
                      onChange={(e) => setVideoProvider(e.target.value as VideoProviderId)}
                      className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                    >
                      {providers?.video.map((p) => (
                        <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                          {p.name} {p.configured ? "✓" : "(paid/key)"}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] pt-4">
                <span className="text-xs text-[#8e8e98]">
                  Total duration:{" "}
                  <span className="font-mono-tech text-white">
                    {workspace?.total_duration_seconds ?? 0}s
                  </span>{" "}
                  · {workspace?.scenes.length ?? 0} scenes
                </span>
                <div className="flex flex-wrap gap-2.5">
                  <button
                    type="button"
                    onClick={() => void handlePlanScript()}
                    disabled={busy === "plan"}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#f5f5f7] px-5 py-2.5 text-xs font-semibold text-[#070709] transition hover:bg-[#00d4ff] disabled:opacity-50"
                  >
                    <Wand2 className="h-3.5 w-3.5" />
                    {busy === "plan" ? "Planning..." : "1. Plan Script Scenes"}
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleGenerateAll()}
                    disabled={busy === "batch" || !workspace?.scenes.length}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#00d4ff] px-5 py-2.5 text-xs font-bold text-[#070709] transition hover:bg-[#4ae0ff] disabled:opacity-50"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {busy === "batch" ? "Generating All..." : "2. Generate All Scenes"}
                  </button>
                </div>
              </div>
            </section>

            {/* Scene Cards */}
            {workspace && workspace.scenes.length > 0 ? (
              <section className="grid gap-5 md:grid-cols-2">
                {workspace.scenes.map((scene) => {
                  const previewSrc = scene.video_url
                    ? previewMediaUrl(scene.video_url)
                    : scene.image_url
                      ? previewMediaUrl(scene.image_url)
                      : null;
                  return (
                    <article
                      key={scene.id}
                      className="studio-card overflow-hidden rounded-2xl flex flex-col"
                    >
                      <div className="flex items-center justify-between border-b border-white/[0.07] px-4 py-3">
                        <div className="flex items-center gap-2.5">
                          <span className="font-mono-tech text-[10px] font-semibold text-[#00d4ff]">
                            SCENE {String(scene.scene_order).padStart(2, "0")}
                          </span>
                          <h3 className="font-display text-base font-semibold text-white">
                            {scene.title}
                          </h3>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono-tech text-[10px] text-[#8e8e98]">
                            {scene.duration_seconds}s
                          </span>
                          <span className="rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 font-mono-tech text-[9px] uppercase text-[#c4c4cc]">
                            {scene.status.replace("_", " ")}
                          </span>
                        </div>
                      </div>

                      <div className="grid flex-1 gap-4 p-4 sm:grid-cols-12">
                        <div className="sm:col-span-5 overflow-hidden rounded-xl border border-white/[0.08] bg-[#070709] aspect-[9/12] flex items-center justify-center">
                          {previewSrc ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              src={previewSrc}
                              alt={scene.title}
                              className="h-full w-full object-cover"
                            />
                          ) : (
                            <span className="px-3 text-center text-[11px] text-[#5e5e68]">
                              No frame yet
                            </span>
                          )}
                        </div>

                        <div className="sm:col-span-7 flex flex-col gap-3">
                          <div>
                            <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#7c7c88]">
                              Voiceover
                            </span>
                            <p className="mt-1 text-xs leading-relaxed text-[#e4e4ec]">
                              {scene.narration_text}
                            </p>
                          </div>
                          <div>
                            <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#7c7c88]">
                              Visual Prompt
                            </span>
                            <p className="mt-1 text-[11px] leading-relaxed text-[#9e9ea8]">
                              {scene.visual_prompt}
                            </p>
                          </div>

                          <div className="mt-auto flex flex-wrap gap-2 pt-2">
                            <button
                              type="button"
                              onClick={() => void handleSceneImage(scene.id)}
                              disabled={busy === `img-${scene.id}`}
                              className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-white hover:bg-white/10 disabled:opacity-50"
                            >
                              <RefreshCw className={`h-3 w-3 ${busy === `img-${scene.id}` ? "animate-spin" : ""}`} />
                              Image
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleSceneVideo(scene.id)}
                              disabled={busy === `vid-${scene.id}`}
                              className="inline-flex items-center gap-1 rounded-full bg-[#00d4ff]/20 border border-[#00d4ff]/40 px-3 py-1.5 text-[11px] font-semibold text-[#88ecff] hover:bg-[#00d4ff]/30 disabled:opacity-50"
                            >
                              <Film className="h-3 w-3" />
                              {busy === `vid-${scene.id}` ? "Animating..." : "Animate"}
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleDeleteScene(scene.id)}
                              className="ml-auto flex h-7 w-7 items-center justify-center rounded-full border border-white/10 text-[#8e8e98] hover:border-[#ff5c1a]/50 hover:text-[#ff8a5c]"
                              title="Delete scene"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      </div>
                    </article>
                  );
                })}
              </section>
            ) : (
              <div className="studio-card rounded-3xl p-12 text-center">
                <p className="font-display text-xl font-bold text-white">
                  Click &ldquo;1. Plan Script Scenes&rdquo; to break your idea into shots
                </p>
                <p className="mt-2 text-xs text-[#8e8e98]">
                  Uses the free offline Local Script Planner by default (or plug
                  in Google Gemini in <code className="text-[#00d4ff]">backend/.env</code>).
                </p>
              </div>
            )}
          </>
        ) : (
          /* Standalone Text-to-Image Studio */
          <section className="space-y-6">
            <div className="studio-card grid gap-5 rounded-3xl p-6 lg:grid-cols-12">
              <div className="lg:col-span-6 space-y-2">
                <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                  Prompt
                </label>
                <textarea
                  rows={3}
                  value={imgPrompt}
                  onChange={(e) => setImgPrompt(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#070709] px-4 py-3 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-3 lg:col-span-6 items-end">
                <div>
                  <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                    Style
                  </label>
                  <select
                    value={imgStyleId}
                    onChange={(e) => setImgStyleId(e.target.value)}
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                  >
                    <option value="">None (Freeform)</option>
                    {styles.map((s) => (
                      <option key={s.id} value={s.id} className="bg-[#0e0e12]">
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                    Provider
                  </label>
                  <select
                    value={imageProvider}
                    onChange={(e) => setImageProvider(e.target.value as ImageProviderId)}
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                  >
                    {providers?.image.map((p) => (
                      <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                        {p.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1.5 block font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                    Ratio
                  </label>
                  <select
                    value={imgRatio}
                    onChange={(e) => setImgRatio(e.target.value as AspectRatio)}
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2.5 text-xs text-white focus:border-[#00d4ff] focus:outline-none"
                  >
                    <option value="9:16">9:16 Vertical</option>
                    <option value="16:9">16:9 Landscape</option>
                    <option value="1:1">1:1 Square</option>
                  </select>
                </div>
                <div className="sm:col-span-3 flex justify-end pt-2">
                  <button
                    type="button"
                    onClick={() => void handleTextToImage()}
                    disabled={busy === "t2i"}
                    className="inline-flex items-center gap-2 rounded-full bg-[#00d4ff] px-6 py-2.5 text-xs font-bold text-[#070709] hover:bg-[#4ae0ff] disabled:opacity-60"
                  >
                    <ImageIcon className="h-3.5 w-3.5" />
                    {busy === "t2i" ? "Generating..." : "Generate Immutable Original"}
                  </button>
                </div>
              </div>
            </div>

            {gallery.length > 0 && (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {gallery.map((asset) => (
                  <div
                    key={asset.id}
                    className="studio-card overflow-hidden rounded-2xl"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={previewMediaUrl(asset.file_url)}
                      alt={asset.prompt}
                      className="w-full object-cover aspect-[3/4]"
                    />
                    <div className="p-3">
                      <p className="font-mono-tech text-[9px] uppercase tracking-[0.14em] text-[#00d4ff]">
                        {asset.style_name || "Freeform"} · Original Locked
                      </p>
                      <p className="mt-1 line-clamp-2 text-xs text-[#c8c8d2]">
                        {asset.prompt}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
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
