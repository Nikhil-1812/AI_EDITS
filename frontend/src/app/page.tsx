"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  Cpu,
  Database,
  HardDrive,
  Palette,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import { API_BASE_URL, fetchHealth } from "@/lib/api";
import type { CostTier, HealthResponse, ProviderSummary } from "@/lib/types";

const TIER_STYLES: Record<CostTier, { label: string; cls: string }> = {
  free_local: {
    label: "FREE · LOCAL",
    cls: "border-[#22e58b]/30 bg-[#22e58b]/10 text-[#66f0b0]",
  },
  free_daily_quota: {
    label: "FREE DAILY QUOTA",
    cls: "border-[#00d4ff]/30 bg-[#00d4ff]/10 text-[#72e6ff]",
  },
  free_rate_limited: {
    label: "FREE · RATE-LIMIT",
    cls: "border-[#38bdf8]/30 bg-[#38bdf8]/10 text-[#7dd3fc]",
  },
  freemium_key_required: {
    label: "FREEMIUM · KEY",
    cls: "border-white/15 bg-white/[0.06] text-[#d4d4dc]",
  },
  trial_then_paid: {
    label: "TRIAL → PAID",
    cls: "border-[#ffbe0b]/30 bg-[#ffbe0b]/10 text-[#ffd166]",
  },
  pay_as_you_go: {
    label: "PAY-AS-YOU-GO",
    cls: "border-[#ff5c1a]/30 bg-[#ff5c1a]/10 text-[#ff9366]",
  },
};

function ProviderGroup({
  label,
  items,
}: {
  label: string;
  items: ProviderSummary[];
}) {
  return (
    <div className="space-y-3">
      <h4 className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#8e8e98]">
        {label}
      </h4>
      <div className="grid gap-3 md:grid-cols-2">
        {items.map((p) => {
          const badge = TIER_STYLES[p.cost_tier];
          return (
            <div
              key={`${p.kind}-${p.id}`}
              className="studio-card studio-card-hover rounded-2xl p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-display text-[15px] font-semibold text-white">
                      {p.name}
                    </span>
                    {p.is_default && (
                      <span className="rounded-sm bg-[#00d4ff]/15 px-1.5 py-0.5 font-mono-tech text-[9px] uppercase tracking-[0.14em] text-[#00d4ff]">
                        Active
                      </span>
                    )}
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#8e8e98]">
                    {p.notes}
                  </p>
                </div>
                <span
                  className={`shrink-0 rounded-full border px-2.5 py-0.5 font-mono-tech text-[9px] font-medium tracking-[0.1em] ${badge.cls}`}
                >
                  {badge.label}
                </span>
              </div>

              <div className="mt-3 flex items-center gap-1.5 text-xs">
                {p.configured ? (
                  <span className="inline-flex items-center gap-1.5 text-[#58eaad]">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Ready
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-[#6e6e78]">
                    <XCircle className="h-3.5 w-3.5" />
                    Add key in backend/.env when needed
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadHealth = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setHealth(await fetchHealth());
    } catch (err) {
      setHealth(null);
      setError(
        err instanceof Error ? err.message : "Could not connect to backend."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  const styleCount = health?.database.table_counts.styles ?? 30;
  const tableCount = health
    ? Object.keys(health.database.table_counts).length
    : 0;

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader backendOnline={Boolean(health && health.status === "ok")} />

      <main className="mx-auto max-w-[1380px] space-y-10 px-5 py-10 md:px-8 md:py-14">
        {/* Bold Creator Hero */}
        <section className="relative overflow-hidden rounded-3xl border border-white/[0.08] bg-[#0c0c10]/90 p-7 md:p-12">
          <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-[#00d4ff]/15 blur-[90px]" />
          <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-[#ff5c1a]/12 blur-[90px]" />

          <div className="relative z-10 flex flex-col justify-between gap-8 lg:flex-row lg:items-end">
            <div className="max-w-2xl">
              <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-[#22e58b]/30 bg-[#22e58b]/[0.08] px-3 py-1 font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#7df2bc]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#22e58b]" />
                Complete Studio · All 6 Phases Live
              </div>

              <h1 className="font-display text-4xl font-bold leading-[0.98] tracking-[-0.04em] text-white sm:text-5xl md:text-6xl">
                Direct your video.{" "}
                <span className="text-[#00d4ff]">Pick your look</span> before a
                single frame renders.
              </h1>

              <p className="mt-5 max-w-xl text-sm leading-relaxed text-[#9e9ea8] md:text-base">
                Your personal, local-first creator suite combining{" "}
                <span className="text-white">30+ art-directed styles</span>,
                interchangeable AI adapters, HyperFrames motion graphics, Edge
                TTS voiceovers, and FFmpeg exports — built to run light on your
                laptop.
              </p>

              <div className="mt-7 flex flex-wrap items-center gap-3">
                <Link
                  href="/styles"
                  className="inline-flex items-center gap-2 rounded-full bg-[#f5f5f7] px-6 py-3 text-sm font-semibold text-[#070709] transition hover:bg-[#00d4ff]"
                >
                  <Palette className="h-4 w-4" />
                  Open Style Library
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/previews"
                  className="inline-flex items-center gap-2 rounded-full border border-[#00d4ff]/40 bg-[#00d4ff]/10 px-5 py-3 text-sm font-semibold text-[#8aeaff] transition hover:bg-[#00d4ff]/20"
                >
                  Compare Previews
                </Link>
                <button
                  onClick={() => void loadHealth()}
                  disabled={loading}
                  className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.03] px-5 py-3 text-sm font-medium text-[#e4e4ec] transition hover:bg-white/[0.08] disabled:opacity-60"
                >
                  <RefreshCw
                    className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
                  />
                  Refresh System Check
                </button>
              </div>
            </div>

            {/* Compact telemetry strip */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:w-[380px] lg:grid-cols-2">
              <Link
                href="/styles"
                className="studio-card studio-card-hover group rounded-2xl p-4"
              >
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                  Styles
                </span>
                <div className="mt-1.5 flex items-baseline justify-between">
                  <span className="font-display text-3xl font-bold text-white">
                    {styleCount}
                  </span>
                  <ArrowUpRight className="h-4 w-4 text-[#00d4ff] transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </div>
                <span className="text-[11px] text-[#7c7c88]">
                  + unlimited custom
                </span>
              </Link>

              <div className="studio-card rounded-2xl p-4">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                  Originals
                </span>
                <div className="mt-1.5 flex items-center gap-2">
                  <ShieldCheck className="h-6 w-6 text-[#22e58b]" />
                  <span className="font-display text-xl font-bold text-white">
                    Locked
                  </span>
                </div>
                <span className="text-[11px] text-[#7c7c88]">
                  Never overwritten
                </span>
              </div>

              <div className="studio-card col-span-2 rounded-2xl p-4">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
                  Active Pipeline Mode
                </span>
                <p className="mt-1 font-display text-base font-semibold text-white">
                  Zero-Cost Safe{" "}
                  <span className="font-normal text-[#8e8e98]">
                    · Mock Image + Motion Fallback
                  </span>
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Backend Offline Banner */}
        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 p-5 text-sm text-[#ffc2a8]">
            <div className="flex items-start gap-3">
              <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-[#ff5c1a]" />
              <div className="min-w-0 flex-1">
                <p className="font-semibold text-white">
                  Backend offline at {API_BASE_URL}
                </p>
                <p className="mt-1 text-xs opacity-90">{error}</p>
                <pre className="mt-3 overflow-x-auto rounded-xl border border-white/10 bg-[#070709] p-3 font-mono-tech text-xs text-[#e4e4ec]">
                  powershell -ExecutionPolicy Bypass -File
                  e:\AI_video_generator\scripts\start_dev.ps1
                </pre>
              </div>
            </div>
          </div>
        )}

        {/* Warnings */}
        {health && health.warnings.length > 0 && (
          <div className="rounded-2xl border border-[#ffbe0b]/30 bg-[#ffbe0b]/[0.07] p-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#ffd166]" />
              <div className="space-y-1 text-xs text-[#ffe8a6]">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#ffd166]">
                  System Notes
                </span>
                <ul className="list-disc space-y-0.5 pl-4 text-[#f5e3b0]/90">
                  {health.warnings.map((w) => (
                    <li key={w}>{w}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        )}

        {/* System Status Grid */}
        {health && (
          <>
            <section className="grid gap-4 md:grid-cols-3">
              <div className="studio-card rounded-2xl p-5">
                <div className="flex items-center justify-between text-[#8e8e98]">
                  <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em]">
                    Database
                  </span>
                  <Database className="h-4 w-4 text-[#00d4ff]" />
                </div>
                <p className="mt-3 font-display text-2xl font-bold text-white">
                  {health.database.ready ? "SQLite Ready" : "Check Error"}
                </p>
                <p className="mt-1 font-mono-tech text-[11px] text-[#8e8e98]">
                  {tableCount} core tables · {styleCount} styles loaded
                </p>
              </div>

              <div className="studio-card rounded-2xl p-5">
                <div className="flex items-center justify-between text-[#8e8e98]">
                  <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em]">
                    Runtime
                  </span>
                  <Cpu className="h-4 w-4 text-[#22e58b]" />
                </div>
                <p className="mt-3 font-display text-2xl font-bold text-white">
                  Python {health.python_version}
                </p>
                <p className="mt-1 font-mono-tech text-[11px] text-[#8e8e98]">
                  FastAPI · Local CPU-friendly mode
                </p>
              </div>

              <div className="studio-card rounded-2xl p-5">
                <div className="flex items-center justify-between text-[#8e8e98]">
                  <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em]">
                    Storage Drives
                  </span>
                  <HardDrive className="h-4 w-4 text-[#ff5c1a]" />
                </div>
                <div className="mt-3 space-y-1.5">
                  {health.disks.map((d) => (
                    <div
                      key={d.drive}
                      className="flex items-center justify-between text-sm"
                    >
                      <span className="font-mono-tech text-xs text-[#d4d4dc]">
                        {d.drive}
                      </span>
                      <span
                        className={`font-mono-tech text-xs font-medium ${
                          d.low_space_warning
                            ? "text-[#ffd166]"
                            : "text-[#58eaad]"
                        }`}
                      >
                        {d.free_gb} GB free / {d.total_gb} GB
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </section>

            {/* Local Media Tools */}
            <section className="studio-card rounded-3xl p-6 md:p-8">
              <div className="flex flex-wrap items-end justify-between gap-4 border-b border-white/[0.07] pb-5">
                <div>
                  <span className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#00d4ff]">
                    Editing Room
                  </span>
                  <h2 className="mt-1 font-display text-2xl font-bold tracking-[-0.03em] text-white">
                    Local Media Tools
                  </h2>
                </div>
                <span className="font-mono-tech text-[11px] text-[#8e8e98]">
                  Audio, captions &amp; HyperFrames install in Phase 5
                </span>
              </div>

              <div className="divide-y divide-white/[0.06]">
                {health.tools.map((tool) => (
                  <div
                    key={tool.name}
                    className="flex flex-wrap items-center justify-between gap-4 py-4"
                  >
                    <div>
                      <p className="font-display text-base font-semibold text-white">
                        {tool.name}
                      </p>
                      <p className="mt-0.5 text-xs text-[#8e8e98]">
                        {tool.note}
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-3 py-1 font-mono-tech text-[10px] uppercase tracking-[0.14em] ${
                        tool.installed
                          ? "border-[#22e58b]/30 bg-[#22e58b]/10 text-[#66f0b0]"
                          : "border-white/10 bg-white/[0.04] text-[#9e9ea8]"
                      }`}
                    >
                      {tool.installed ? "Ready" : "Pending"}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            {/* AI Provider Matrix */}
            <section className="space-y-6">
              <div>
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-[#ff5c1a]">
                  Plug-and-Play Adapters
                </span>
                <h2 className="mt-1 font-display text-2xl font-bold tracking-[-0.03em] text-white">
                  AI Providers — Free vs. Quota vs. Paid
                </h2>
              </div>

              <ProviderGroup
                label="Image Generation"
                items={health.providers.filter((p) => p.kind === "image")}
              />
              <ProviderGroup
                label="Video Generation"
                items={health.providers.filter((p) => p.kind === "video")}
              />
              <ProviderGroup
                label="Script-to-Video (LLM)"
                items={health.providers.filter((p) => p.kind === "llm")}
              />
            </section>
          </>
        )}
      </main>
    </div>
  );
}
