"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Download,
  Film,
  Loader2,
  Lock,
  Monitor,
  Smartphone,
  XCircle,
} from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import {
  fetchExportHistory,
  fetchExportJob,
  fetchProjects,
  previewMediaUrl,
  startExportJob,
} from "@/lib/api";
import type {
  ExportHistoryItem,
  ExportJobOut,
  ProjectItem,
  TargetResolution,
  TransitionType,
} from "@/lib/types";

function formatBytes(bytes: number): string {
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function ExportsPage() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [activeProjectId, setActiveProjectId] = useState("");
  const [history, setHistory] = useState<ExportHistoryItem[]>([]);

  const [resolution, setResolution] = useState<TargetResolution>("1080x1920");
  const [transitionType, setTransitionType] = useState<TransitionType>("fade");
  const [burnCaptions, setBurnCaptions] = useState(true);
  const [includeTitle, setIncludeTitle] = useState(true);
  const [fps, setFps] = useState(30);

  const [job, setJob] = useState<ExportJobOut | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [projRes, histRes] = await Promise.all([
        fetchProjects(),
        fetchExportHistory(),
      ]);
      setProjects(projRes);
      setHistory(histRes);
      if (projRes.length > 0 && !activeProjectId) {
        setActiveProjectId(projRes[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend offline.");
    }
  }, [activeProjectId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Poll running export job automatically
  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "running")) return;
    const timer = setInterval(async () => {
      try {
        const updated = await fetchExportJob(job.id);
        setJob(updated);
        if (updated.status === "completed") {
          clearInterval(timer);
          await loadData();
        } else if (updated.status === "failed") {
          clearInterval(timer);
          setError(updated.error_detail || updated.message);
        }
      } catch {
        clearInterval(timer);
      }
    }, 1200);
    return () => clearInterval(timer);
  }, [job, loadData]);

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? null;

  const handleStartExport = async () => {
    if (!activeProjectId) return;
    setError(null);
    setJob(null);
    try {
      const created = await startExportJob(activeProjectId, {
        resolution,
        transition_type: transitionType,
        burn_captions: burnCaptions,
        include_title: includeTitle,
        fps,
      });
      setJob(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start export.");
    }
  };

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader backendOnline={!error || projects.length > 0} />

      <main className="mx-auto max-w-[1380px] space-y-8 px-5 py-10 md:px-8">
        <section className="border-b border-white/[0.08] pb-8">
          <span className="font-mono-tech text-[10px] uppercase tracking-[0.24em] text-[#00d4ff]">
            Module 05 · FFmpeg H.264 + AAC Export Engine
          </span>
          <h1 className="mt-2 font-display text-4xl font-bold tracking-[-0.04em] text-white md:text-5xl">
            Exports<span className="text-[#ff5c1a]">.</span>
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#9e9ea8]">
            Render crisp, ready-to-post MP4 videos in{" "}
            <span className="text-white">1080×1920 Vertical</span> or{" "}
            <span className="text-white">1920×1080 Landscape</span> with H.264
            video, AAC audio, transitions, voiceovers, music, and captions.
          </p>
        </section>

        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 px-4 py-3 text-xs text-[#ffc2a8]">
            {error}
          </div>
        )}

        {/* Export Configuration Card */}
        <section className="studio-card rounded-3xl p-6 space-y-6">
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Project Picker */}
            <div className="lg:col-span-4 space-y-2">
              <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Project to Export
              </label>
              {projects.length > 0 ? (
                <select
                  value={activeProjectId}
                  onChange={(e) => setActiveProjectId(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-3 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id} className="bg-[#0e0e12]">
                      {p.title} {p.style_approved ? "✓" : "(locked)"}
                    </option>
                  ))}
                </select>
              ) : (
                <Link
                  href="/generator"
                  className="block rounded-xl border border-dashed border-white/20 px-4 py-3 text-center text-xs text-[#00d4ff]"
                >
                  Create a project first →
                </Link>
              )}

              {activeProject && !activeProject.style_approved && (
                <Link
                  href="/previews"
                  className="inline-flex items-center gap-1.5 text-[11px] text-[#ffd166] hover:underline"
                >
                  <Lock className="h-3 w-3" />
                  Approve a style in Previews to unlock export
                </Link>
              )}
            </div>

            {/* Resolution Cards */}
            <div className="lg:col-span-4 space-y-2">
              <label className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Output Preset (MP4 · H.264 + AAC)
              </label>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setResolution("1080x1920")}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition ${
                    resolution === "1080x1920"
                      ? "border-[#00d4ff] bg-[#00d4ff]/15 text-white"
                      : "border-white/10 bg-[#070709] text-[#9e9ea8] hover:border-white/25"
                  }`}
                >
                  <Smartphone className="h-4 w-4 text-[#00d4ff]" />
                  <span className="mt-2 font-mono-tech text-xs font-semibold">
                    1080×1920
                  </span>
                  <span className="text-[10px] opacity-75">Vertical / Reels</span>
                </button>
                <button
                  type="button"
                  onClick={() => setResolution("1920x1080")}
                  className={`flex flex-col items-start rounded-xl border p-3 text-left transition ${
                    resolution === "1920x1080"
                      ? "border-[#00d4ff] bg-[#00d4ff]/15 text-white"
                      : "border-white/10 bg-[#070709] text-[#9e9ea8] hover:border-white/25"
                  }`}
                >
                  <Monitor className="h-4 w-4 text-[#ff5c1a]" />
                  <span className="mt-2 font-mono-tech text-xs font-semibold">
                    1920×1080
                  </span>
                  <span className="text-[10px] opacity-75">Landscape / YT</span>
                </button>
              </div>
            </div>

            {/* Options */}
            <div className="lg:col-span-4 space-y-3">
              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="mb-1 block font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                    Transition
                  </label>
                  <select
                    value={transitionType}
                    onChange={(e) => setTransitionType(e.target.value as TransitionType)}
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2 text-xs text-white"
                  >
                    <option value="fade">Crossfade</option>
                    <option value="dissolve">Dissolve</option>
                    <option value="wipeleft">Wipe Left</option>
                    <option value="slideup">Slide Up</option>
                    <option value="cut">Hard Cut</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                    Frame Rate
                  </label>
                  <select
                    value={fps}
                    onChange={(e) => setFps(Number(e.target.value))}
                    className="w-full rounded-xl border border-white/10 bg-[#070709] px-3 py-2 text-xs text-white"
                  >
                    <option value={24}>24 fps (Film)</option>
                    <option value={30}>30 fps (Standard)</option>
                  </select>
                </div>
              </div>

              <div className="flex flex-wrap gap-4 pt-1 text-xs text-[#d4d4dc]">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={burnCaptions}
                    onChange={(e) => setBurnCaptions(e.target.checked)}
                    className="accent-[#00d4ff]"
                  />
                  Burn Captions
                </label>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={includeTitle}
                    onChange={(e) => setIncludeTitle(e.target.checked)}
                    className="accent-[#00d4ff]"
                  />
                  Intro Title Card
                </label>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 border-t border-white/[0.08] pt-5">
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#8e8e98]">
              Originals in storage/originals/ are never modified
            </span>
            <button
              type="button"
              onClick={() => void handleStartExport()}
              disabled={
                !activeProjectId ||
                Boolean(job && (job.status === "queued" || job.status === "running"))
              }
              className="inline-flex items-center gap-2 rounded-full bg-[#00d4ff] px-7 py-3 text-sm font-bold text-[#070709] transition hover:bg-[#4ae0ff] disabled:opacity-50"
            >
              {job && (job.status === "queued" || job.status === "running") ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Film className="h-4 w-4" />
              )}
              Render &amp; Export MP4
            </button>
          </div>

          {/* Live Job Progress */}
          {job && (
            <div className="rounded-2xl border border-white/[0.1] bg-[#070709] p-4 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-2 font-medium text-white">
                  {job.status === "completed" ? (
                    <CheckCircle2 className="h-4 w-4 text-[#22e58b]" />
                  ) : job.status === "failed" ? (
                    <XCircle className="h-4 w-4 text-[#ff5c1a]" />
                  ) : (
                    <Loader2 className="h-4 w-4 animate-spin text-[#00d4ff]" />
                  )}
                  {job.message}
                </span>
                <span className="font-mono-tech text-[11px] text-[#00d4ff]">
                  {job.progress}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-white/[0.08]">
                <div
                  className={`h-full transition-all duration-500 ${
                    job.status === "completed"
                      ? "bg-[#22e58b]"
                      : job.status === "failed"
                        ? "bg-[#ff5c1a]"
                        : "bg-[#00d4ff]"
                  }`}
                  style={{ width: `${job.progress}%` }}
                />
              </div>
              {job.download_url && job.status === "completed" && (
                <a
                  href={previewMediaUrl(job.download_url)}
                  className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-[#22e58b] px-4 py-1.5 text-xs font-bold text-[#070709]"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Finished MP4
                </a>
              )}
            </div>
          )}
        </section>

        {/* Export History */}
        <section className="space-y-4">
          <h2 className="font-display text-2xl font-bold tracking-[-0.03em] text-white">
            Export History
          </h2>

          {history.length === 0 ? (
            <div className="studio-card rounded-3xl p-12 text-center text-xs text-[#8e8e98]">
              No exported MP4 videos yet. Render your first video above!
            </div>
          ) : (
            <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
              {history.map((item) => (
                <article
                  key={item.asset_id}
                  className="studio-card overflow-hidden rounded-2xl flex flex-col"
                >
                  <video
                    controls
                    src={previewMediaUrl(item.file_url)}
                    className="w-full bg-black aspect-video object-contain"
                  />
                  <div className="flex flex-1 flex-col p-4 gap-3">
                    <div>
                      <h3 className="font-display text-base font-semibold text-white truncate">
                        {item.project_title || item.original_filename}
                      </h3>
                      <p className="mt-1 font-mono-tech text-[10px] uppercase tracking-[0.12em] text-[#8e8e98]">
                        {item.resolution} · {item.video_codec.toUpperCase()} +{" "}
                        {item.audio_codec.toUpperCase()} · {formatBytes(item.size_bytes)}
                        {item.duration_seconds ? ` · ${item.duration_seconds}s` : ""}
                      </p>
                    </div>
                    <a
                      href={previewMediaUrl(item.download_url)}
                      className="mt-auto inline-flex items-center justify-center gap-1.5 rounded-full bg-[#f5f5f7] py-2 text-xs font-semibold text-[#070709] transition hover:bg-[#00d4ff]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download MP4
                    </a>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
