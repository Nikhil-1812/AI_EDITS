"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  CheckCircle2,
  Database,
  Film,
  Lock,
  Play,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Unlock,
  Zap,
} from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import {
  approveProjectStyle,
  comparePreviews,
  createProject,
  fetchImageProviders,
  fetchProjects,
  fetchStyles,
  generatePreview,
  previewMediaUrl,
  revokeProjectStyle,
  testFinalGenerationGate,
} from "@/lib/api";
import type {
  AspectRatio,
  ImageProviderId,
  ImageProviderInfo,
  PreviewCompareResponse,
  PreviewResult,
  ProjectItem,
  StyleItem,
} from "@/lib/types";

const SAMPLE_SUBJECTS = [
  "a samurai cat on a rainy neon rooftop",
  "a cozy coffee shop corner at golden hour",
  "a retro sports car speeding through the desert",
  "an astronaut discovering a glowing forest",
];

const QUICK_PACKS: { label: string; ids: string[] }[] = [
  { label: "Animation Clash", ids: ["claymation", "anime", "3d-animation", "cartoon"] },
  { label: "Cinematic Showdown", ids: ["cyberpunk", "cinematic", "film-noir", "vintage-film"] },
  { label: "Art & Craft", ids: ["watercolor", "oil-painting", "pencil-sketch", "paper-cutout"] },
  { label: "Retro Icons", ids: ["pixel-art", "synthwave", "vaporwave", "retro-low-poly"] },
];

function PreviewsWorkspace() {
  const searchParams = useSearchParams();
  const initialStyle = searchParams.get("style");

  const [styles, setStyles] = useState<StyleItem[]>([]);
  const [providers, setProviders] = useState<ImageProviderInfo[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string>("");

  const [newProjectTitle, setNewProjectTitle] = useState("");
  const [showNewProject, setShowNewProject] = useState(false);

  const [subject, setSubject] = useState(SAMPLE_SUBJECTS[0]);
  const [provider, setProvider] = useState<ImageProviderId>("mock");
  const [aspectRatio, setAspectRatio] = useState<AspectRatio>("1:1");
  const [animateLoop, setAnimateLoop] = useState(true);
  const [selectedIds, setSelectedIds] = useState<string[]>([
    "claymation",
    "anime",
    "cyberpunk",
    "film-noir",
  ]);

  const [compareResult, setCompareResult] = useState<PreviewCompareResponse | null>(null);
  const [cardMode, setCardMode] = useState<Record<string, "image" | "animation">>({});
  const [busyCard, setBusyCard] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const [gateNotice, setGateNotice] = useState<{
    ok: boolean;
    message: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [bootLoading, setBootLoading] = useState(true);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  };

  const activeProject = useMemo(
    () => projects.find((p) => p.id === activeProjectId) ?? null,
    [projects, activeProjectId]
  );

  const loadInitial = useCallback(async () => {
    setBootLoading(true);
    setError(null);
    try {
      const [stylesRes, provRes, projRes] = await Promise.all([
        fetchStyles(),
        fetchImageProviders(),
        fetchProjects(),
      ]);
      setStyles(stylesRes.styles);
      setProviders(provRes);
      setProjects(projRes);
      if (projRes.length > 0 && !activeProjectId) {
        setActiveProjectId(projRes[0].id);
      }
      if (initialStyle && stylesRes.styles.some((s) => s.id === initialStyle)) {
        setSelectedIds((prev) =>
          prev.includes(initialStyle)
            ? prev
            : [initialStyle, ...prev.slice(0, 3)]
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load Preview Studio. Make sure backend is running."
      );
    } finally {
      setBootLoading(false);
    }
  }, [activeProjectId, initialStyle]);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  const toggleStyleChip = (styleId: string) => {
    setSelectedIds((prev) => {
      if (prev.includes(styleId)) {
        return prev.length <= 2 ? prev : prev.filter((id) => id !== styleId);
      }
      if (prev.length >= 6) {
        notify("You can compare up to 6 styles side by side.");
        return prev;
      }
      return [...prev, styleId];
    });
  };

  const handleRunCompare = async (forceRegenerate = false) => {
    if (!subject.trim()) {
      setError("Please enter a subject to compare.");
      return;
    }
    if (selectedIds.length < 2) {
      setError("Pick at least 2 styles to compare side by side.");
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const res = await comparePreviews({
        style_ids: selectedIds,
        subject: subject.trim(),
        provider,
        aspect_ratio: aspectRatio,
        force_regenerate: forceRegenerate,
        animate: animateLoop,
      });
      setCompareResult(res);
      const modes: Record<string, "image" | "animation"> = {};
      for (const p of res.previews) {
        modes[p.style_id] = animateLoop && p.animation_url ? "animation" : "image";
      }
      setCardMode(modes);
      notify(
        `${res.cache_hits} cached · ${res.fresh_generations} freshly generated`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate previews.");
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerateOne = async (preview: PreviewResult) => {
    setBusyCard(preview.style_id);
    setError(null);
    try {
      const updated = await generatePreview({
        style_id: preview.style_id,
        subject: preview.subject,
        provider: preview.provider as ImageProviderId,
        aspect_ratio: preview.aspect_ratio,
        force_regenerate: true,
        animate: animateLoop || Boolean(preview.animation_url),
      });
      setCompareResult((prev) =>
        prev
          ? {
              ...prev,
              previews: prev.previews.map((item) =>
                item.style_id === preview.style_id ? updated : item
              ),
            }
          : prev
      );
      notify(`Regenerated ${preview.style_name} (new seed #${updated.seed % 10000})`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not regenerate preview.");
    } finally {
      setBusyCard(null);
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newProjectTitle.trim()) return;
    try {
      const created = await createProject({
        title: newProjectTitle.trim(),
        prompt: subject.trim(),
        aspect_ratio: aspectRatio,
      });
      setProjects((prev) => [created, ...prev]);
      setActiveProjectId(created.id);
      setNewProjectTitle("");
      setShowNewProject(false);
      setGateNotice(null);
      notify(`Created project "${created.title}"`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create project.");
    }
  };

  const handleApproveStyle = async (styleId: string, styleName: string) => {
    let targetId = activeProjectId;
    try {
      if (!targetId) {
        const autoProject = await createProject({
          title: subject.trim().slice(0, 40) || "Untitled Studio Video",
          prompt: subject.trim(),
          aspect_ratio: aspectRatio,
        });
        setProjects((prev) => [autoProject, ...prev]);
        targetId = autoProject.id;
        setActiveProjectId(autoProject.id);
      }
      const updated = await approveProjectStyle(targetId, styleId);
      setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setGateNotice(null);
      notify(`Approved "${styleName}" — Final video gate unlocked!`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not approve style.");
    }
  };

  const handleRevokeApproval = async () => {
    if (!activeProject) return;
    try {
      const updated = await revokeProjectStyle(activeProject.id);
      setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setGateNotice(null);
      notify("Style approval revoked — final video locked again.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not revoke approval.");
    }
  };

  const handleTestGate = async () => {
    if (!activeProject) {
      setGateNotice({
        ok: false,
        message: "Create or pick a project first to test the approval lock.",
      });
      return;
    }
    try {
      const res = await testFinalGenerationGate(activeProject.id);
      setGateNotice({ ok: true, message: res.message });
    } catch (err) {
      setGateNotice({
        ok: false,
        message:
          err instanceof Error
            ? err.message
            : "Blocked until a style preview is approved.",
      });
    }
  };

  const selectedProviderMeta = providers.find((p) => p.id === provider);

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader backendOnline={!bootLoading || providers.length > 0} />

      <main className="mx-auto max-w-[1380px] space-y-8 px-5 py-10 md:px-8">
        {/* Hero */}
        <section className="flex flex-col justify-between gap-6 border-b border-white/[0.08] pb-8 lg:flex-row lg:items-end">
          <div>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.24em] text-[#00d4ff]">
              Module 03 · Same-Subject Comparison &amp; Approval Gate
            </span>
            <h1 className="mt-2 font-display text-4xl font-bold tracking-[-0.04em] text-white md:text-5xl">
              Style Previews<span className="text-[#ff5c1a]">.</span>
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#9e9ea8]">
              Test multiple styles side by side on the{" "}
              <span className="text-white">exact same subject</span>. Previews
              are cached automatically so you don&apos;t burn AI quota — and final
              video generation stays locked until you approve a look.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void handleTestGate()}
            className="inline-flex shrink-0 items-center gap-2 rounded-full border border-white/15 bg-white/[0.03] px-4 py-2.5 text-xs font-semibold text-white transition hover:border-[#00d4ff]/50 hover:bg-[#00d4ff]/10"
          >
            <Film className="h-3.5 w-3.5 text-[#00d4ff]" />
            Test Final Video Gate
          </button>
        </section>

        {/* Active Project Approval Gate Bar */}
        <section className="studio-card rounded-2xl p-5">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Active Project
              </span>
              {projects.length > 0 ? (
                <select
                  value={activeProjectId}
                  onChange={(e) => {
                    setActiveProjectId(e.target.value);
                    setGateNotice(null);
                  }}
                  className="rounded-full border border-white/15 bg-[#070709] px-4 py-1.5 text-xs font-medium text-white focus:border-[#00d4ff] focus:outline-none"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                      {p.title}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="text-xs text-[#8e8e98]">
                  No project yet (one auto-creates when you approve a style)
                </span>
              )}
              <button
                type="button"
                onClick={() => setShowNewProject((v) => !v)}
                className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[11px] font-medium text-[#d4d4dc] hover:bg-white/10"
              >
                <Plus className="h-3 w-3" />
                New Project
              </button>
            </div>

            {/* Lock / Approved Status Pill */}
            <div className="flex flex-wrap items-center gap-3">
              {activeProject?.style_approved ? (
                <>
                  <span className="inline-flex items-center gap-2 rounded-full border border-[#22e58b]/40 bg-[#22e58b]/15 px-3.5 py-1.5 font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#6ef0b4]">
                    <Unlock className="h-3.5 w-3.5" />
                    Approved: {activeProject.selected_style_name}
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleRevokeApproval()}
                    className="text-xs text-[#9e9ea8] underline hover:text-white"
                  >
                    Change Style
                  </button>
                </>
              ) : (
                <span className="inline-flex items-center gap-2 rounded-full border border-[#ffbe0b]/35 bg-[#ffbe0b]/10 px-3.5 py-1.5 font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#ffd166]">
                  <Lock className="h-3.5 w-3.5" />
                  Final Video Locked — Approve a Style Below
                </span>
              )}
            </div>
          </div>

          {showNewProject && (
            <form
              onSubmit={(e) => void handleCreateProject(e)}
              className="mt-4 flex flex-wrap items-center gap-2.5 border-t border-white/[0.07] pt-4"
            >
              <input
                type="text"
                value={newProjectTitle}
                onChange={(e) => setNewProjectTitle(e.target.value)}
                placeholder="Project title (e.g. Rainy Rooftop Reel)"
                className="flex-1 min-w-[220px] rounded-full border border-white/10 bg-[#070709] px-4 py-2 text-xs text-white placeholder:text-[#5c5c66] focus:border-[#00d4ff] focus:outline-none"
                required
              />
              <button
                type="submit"
                className="rounded-full bg-[#00d4ff] px-4 py-2 text-xs font-semibold text-[#070709]"
              >
                Create Project
              </button>
            </form>
          )}

          {gateNotice && (
            <div
              className={`mt-4 flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs ${
                gateNotice.ok
                  ? "border-[#22e58b]/35 bg-[#22e58b]/10 text-[#9bf5ca]"
                  : "border-[#ff5c1a]/40 bg-[#ff5c1a]/10 text-[#ffbe9f]"
              }`}
            >
              {gateNotice.ok ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#22e58b]" />
              ) : (
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#ff5c1a]" />
              )}
              <span>{gateNotice.message}</span>
            </div>
          )}
        </section>

        {/* Controls Studio */}
        <section className="studio-card space-y-5 rounded-3xl p-6">
          <div className="grid gap-5 lg:grid-cols-12">
            {/* Shared Subject */}
            <div className="lg:col-span-6 space-y-2">
              <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Shared Comparison Subject
              </label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Describe one scene to test across all selected styles..."
                className="w-full rounded-xl border border-white/10 bg-[#070709] px-4 py-3 text-sm text-white placeholder:text-[#5c5c66] focus:border-[#00d4ff] focus:outline-none"
              />
              <div className="flex flex-wrap gap-1.5 pt-1">
                {SAMPLE_SUBJECTS.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setSubject(s)}
                    className="rounded-full border border-white/[0.08] bg-white/[0.02] px-2.5 py-1 text-[10px] text-[#9e9ea8] transition hover:border-[#00d4ff]/40 hover:text-white"
                  >
                    {s.slice(0, 28)}...
                  </button>
                ))}
              </div>
            </div>

            {/* Provider */}
            <div className="lg:col-span-3 space-y-2">
              <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                AI Image Provider
              </label>
              <select
                value={provider}
                onChange={(e) => setProvider(e.target.value as ImageProviderId)}
                className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-3 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
              >
                {providers.map((p) => (
                  <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                    {p.name} {p.configured ? "✓" : "(needs key)"}
                  </option>
                ))}
              </select>
              {selectedProviderMeta && (
                <p className="text-[11px] leading-relaxed text-[#7c7c88]">
                  {selectedProviderMeta.notes}
                </p>
              )}
            </div>

            {/* Ratio & Loop */}
            <div className="lg:col-span-3 space-y-2">
              <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Format &amp; Motion
              </label>
              <div className="flex gap-1.5 rounded-xl border border-white/10 bg-[#070709] p-1">
                {(["1:1", "9:16", "16:9"] as AspectRatio[]).map((r) => (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setAspectRatio(r)}
                    className={`flex-1 rounded-lg py-2 font-mono-tech text-xs font-medium transition ${
                      aspectRatio === r
                        ? "bg-[#f5f5f7] text-[#070709]"
                        : "text-[#8e8e98] hover:text-white"
                    }`}
                  >
                    {r}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => setAnimateLoop((v) => !v)}
                className={`flex w-full items-center justify-center gap-2 rounded-xl border py-2 text-xs font-medium transition ${
                  animateLoop
                    ? "border-[#00d4ff]/50 bg-[#00d4ff]/15 text-[#7de8ff]"
                    : "border-white/10 bg-white/[0.02] text-[#9e9ea8]"
                }`}
              >
                <Play className="h-3.5 w-3.5" />
                {animateLoop
                  ? "Animated Preview Loops ON"
                  : "Static Images Only"}
              </button>
            </div>
          </div>

          {/* Style Picker */}
          <div className="space-y-3 border-t border-white/[0.07] pt-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Select Styles to Compare ({selectedIds.length} / 6)
              </span>
              <div className="flex flex-wrap gap-1.5">
                {QUICK_PACKS.map((pack) => (
                  <button
                    key={pack.label}
                    type="button"
                    onClick={() => setSelectedIds(pack.ids)}
                    className="rounded-full border border-white/[0.08] bg-white/[0.03] px-2.5 py-1 text-[10px] font-medium text-[#b6b6c0] transition hover:border-[#00d4ff]/40 hover:text-white"
                  >
                    {pack.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto pr-1">
              {styles.map((s) => {
                const active = selectedIds.includes(s.id);
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => toggleStyleChip(s.id)}
                    className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                      active
                        ? "border-[#00d4ff] bg-[#00d4ff]/20 text-white"
                        : "border-white/[0.08] bg-[#09090d] text-[#8e8e98] hover:border-white/25 hover:text-white"
                    }`}
                  >
                    {s.name}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Primary Actions */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] pt-5">
            <div className="flex items-center gap-2 text-xs text-[#8e8e98]">
              <Database className="h-3.5 w-3.5 text-[#00d4ff]" />
              <span>
                Repeated runs reuse cached previews automatically.
              </span>
            </div>
            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={() => void handleRunCompare(true)}
                disabled={generating}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.03] px-4 py-2.5 text-xs font-medium text-[#e4e4ec] transition hover:bg-white/10 disabled:opacity-50"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${generating ? "animate-spin" : ""}`}
                />
                Force Regenerate All
              </button>
              <button
                type="button"
                onClick={() => void handleRunCompare(false)}
                disabled={generating}
                className="inline-flex items-center gap-2 rounded-full bg-[#00d4ff] px-6 py-2.5 text-xs font-bold text-[#070709] transition hover:bg-[#4ae0ff] disabled:opacity-60"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {generating ? "Generating Previews..." : "Generate Side-by-Side"}
              </button>
            </div>
          </div>
        </section>

        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 p-4 text-xs text-[#ffc2a8]">
            {error}
          </div>
        )}

        {/* Comparison Results Grid */}
        {compareResult ? (
          <section className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-display text-2xl font-bold tracking-[-0.03em] text-white">
                  Side-by-Side Results
                </h2>
                <p className="mt-0.5 text-xs text-[#8e8e98]">
                  Subject: &ldquo;{compareResult.subject}&rdquo; ·{" "}
                  <span className="text-[#00d4ff]">
                    {compareResult.cache_hits} cache hit(s)
                  </span>{" "}
                  ·{" "}
                  <span className="text-[#6ef0b4]">
                    {compareResult.fresh_generations} fresh
                  </span>
                </p>
              </div>
            </div>

            <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
              {compareResult.previews.map((item) => {
                const mode = cardMode[item.style_id] ?? "image";
                const src =
                  mode === "animation" && item.animation_url
                    ? previewMediaUrl(item.animation_url)
                    : previewMediaUrl(item.image_url);
                const isApproved =
                  activeProject?.style_approved &&
                  activeProject.selected_style_id === item.style_id;
                const isBusy = busyCard === item.style_id;

                return (
                  <article
                    key={item.style_id}
                    className={`studio-card overflow-hidden rounded-2xl transition ${
                      isApproved
                        ? "border-[#22e58b]/60 ring-1 ring-[#22e58b]/30"
                        : "hover:border-white/20"
                    }`}
                  >
                    <div className="relative bg-[#070709]">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={src}
                        alt={`${item.style_name} preview for ${item.subject}`}
                        className="w-full object-cover"
                      />

                      {/* Cache vs Fresh Badge */}
                      <span
                        className={`absolute left-3 top-3 inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono-tech text-[9px] font-semibold uppercase tracking-[0.12em] backdrop-blur-md ${
                          item.cache_hit
                            ? "border-[#00d4ff]/50 bg-[#00d4ff]/20 text-[#9df0ff]"
                            : "border-[#22e58b]/50 bg-[#22e58b]/20 text-[#8ef7c7]"
                        }`}
                      >
                        <Zap className="h-2.5 w-2.5" />
                        {item.cache_hit ? "Cache Hit" : "Fresh"}
                      </span>

                      {item.animation_url && (
                        <button
                          type="button"
                          onClick={() =>
                            setCardMode((prev) => ({
                              ...prev,
                              [item.style_id]:
                                mode === "animation" ? "image" : "animation",
                            }))
                          }
                          className="absolute right-3 top-3 rounded-full border border-white/20 bg-black/65 px-2.5 py-0.5 font-mono-tech text-[9px] uppercase tracking-[0.12em] text-white backdrop-blur-md hover:bg-black"
                        >
                          {mode === "animation" ? "Loop ●" : "Static"}
                        </button>
                      )}
                    </div>

                    <div className="space-y-3 p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="font-display text-lg font-semibold text-white">
                            {item.style_name}
                          </h3>
                          <p className="font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#787885]">
                            {item.provider} · seed #{item.seed % 10000}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void handleApproveStyle(item.style_id, item.style_name)
                          }
                          className={`flex-1 inline-flex items-center justify-center gap-1.5 rounded-full py-2 text-xs font-semibold transition ${
                            isApproved
                              ? "bg-[#22e58b] text-[#070709]"
                              : "bg-[#f5f5f7] text-[#070709] hover:bg-[#00d4ff]"
                          }`}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          {isApproved ? "Approved" : "Approve Style"}
                        </button>

                        <button
                          type="button"
                          onClick={() => void handleRegenerateOne(item)}
                          disabled={isBusy}
                          title="Regenerate this preview with a new seed"
                          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/[0.04] text-[#d4d4dc] transition hover:bg-white/15 disabled:opacity-50"
                        >
                          <RefreshCw
                            className={`h-3.5 w-3.5 ${isBusy ? "animate-spin" : ""}`}
                          />
                        </button>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        ) : (
          <section className="studio-card rounded-3xl p-12 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-[#00d4ff]/30 bg-[#00d4ff]/10 text-[#00d4ff]">
              <Sparkles className="h-6 w-6" />
            </div>
            <h2 className="mt-4 font-display text-xl font-bold text-white">
              Ready to compare {selectedIds.length} styles side by side
            </h2>
            <p className="mx-auto mt-2 max-w-md text-xs leading-relaxed text-[#8e8e98]">
              Click <span className="text-white">Generate Side-by-Side</span>{" "}
              above to create cached sample images &amp; looping motion previews
              using the free Local Mock Provider (or connect Cloudflare Workers
              AI in <code className="text-[#00d4ff]">backend/.env</code>).
            </p>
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

export default function PreviewsPage() {
  return (
    <Suspense
      fallback={
        <div className="studio-canvas flex min-h-screen items-center justify-center text-sm text-[#8e8e98]">
          Loading Preview Studio...
        </div>
      }
    >
      <PreviewsWorkspace />
    </Suspense>
  );
}
