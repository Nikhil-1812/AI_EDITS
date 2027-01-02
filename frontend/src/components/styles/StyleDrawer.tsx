"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Check,
  Copy,
  ExternalLink,
  Eye,
  Pencil,
  Sparkles,
  Star,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { previewMediaUrl, previewStylePrompt } from "@/lib/api";
import type { StyleItem } from "@/lib/types";
import { StylePoster } from "./StylePoster";

const SAMPLE_SUBJECTS = [
  "a lone astronaut standing on a neon rooftop in the rain",
  "a cozy coffee shop street corner at golden hour",
  "a retro sports car speeding down a desert highway",
];

export function StyleDrawer({
  styleItem,
  onClose,
  onToggleFavorite,
  onRemix,
  onEdit,
  onDelete,
  onUploadRefVideo,
}: {
  styleItem: StyleItem | null;
  onClose: () => void;
  onToggleFavorite: (style: StyleItem) => void;
  onRemix: (style: StyleItem) => void;
  onEdit: (style: StyleItem) => void;
  onDelete: (style: StyleItem) => void;
  onUploadRefVideo?: (style: StyleItem, file: File) => Promise<void>;
}) {
  const [subject, setSubject] = useState(SAMPLE_SUBJECTS[0]);
  const [renderedPrompt, setRenderedPrompt] = useState("");
  const [previewLoading, setPreviewLoading] = useState(false);
  const [uploadingRef, setUploadingRef] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  useEffect(() => {
    if (!styleItem) return;
    setRenderedPrompt(
      styleItem.prompt_template.replace("{subject}", subject.trim() || "{subject}")
    );
  }, [styleItem, subject]);

  useEffect(() => {
    if (!styleItem) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [styleItem, onClose]);

  if (!styleItem) return null;

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1500);
    } catch {
      // Clipboard blocked in some contexts
    }
  };

  const handleServerRender = async () => {
    if (!subject.trim()) return;
    setPreviewLoading(true);
    try {
      const res = await previewStylePrompt(styleItem.id, subject);
      setRenderedPrompt(res.rendered_prompt);
    } finally {
      setPreviewLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Panel */}
      <aside className="relative z-10 flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-white/[0.1] bg-[#0b0b0f] shadow-2xl">
        {/* Header */}
        <div className="sticky top-0 z-20 flex items-center justify-between border-b border-white/[0.08] bg-[#0b0b0f]/90 px-6 py-4 backdrop-blur-xl">
          <div className="flex items-center gap-2.5 min-w-0">
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#00d4ff]">
              {styleItem.is_custom ? "CUSTOM RECIPE" : "CORE PRESET"}
            </span>
            <span className="text-white/20">/</span>
            <span className="truncate font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#8e8e98]">
              {styleItem.category}
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-full border border-white/10 text-[#b6b6c0] transition hover:bg-white/10 hover:text-white"
            aria-label="Close inspector"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-6 p-6">
          {/* Reference Video Clip Player (or fallback Poster) */}
          <div className="space-y-2.5">
            {styleItem.has_reference_video && styleItem.reference_video_url ? (
              <div className="overflow-hidden rounded-2xl border border-white/[0.1] bg-[#070709]">
                <video
                  src={previewMediaUrl(styleItem.reference_video_url)}
                  autoPlay
                  loop
                  muted
                  playsInline
                  controls
                  className="aspect-[16/10] w-full object-cover"
                />
              </div>
            ) : (
              <StylePoster
                name={styleItem.name}
                category={styleItem.category}
                palette={styleItem.palette}
                textureHint={styleItem.texture_hint}
                className="rounded-2xl border border-white/[0.08]"
              />
            )}

            {onUploadRefVideo && (
              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-1.5 text-[11px] font-medium text-[#d4d4dc] transition hover:border-[#00d4ff]/50 hover:text-white">
                <Upload className="h-3.5 w-3.5 text-[#00d4ff]" />
                {uploadingRef ? "Uploading clip..." : "Replace with your own .MP4 reference clip"}
                <input
                  type="file"
                  accept=".mp4,.webm,.mov"
                  className="hidden"
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    setUploadingRef(true);
                    try {
                      await onUploadRefVideo(styleItem, file);
                    } finally {
                      setUploadingRef(false);
                      e.target.value = "";
                    }
                  }}
                />
              </label>
            )}
          </div>

          {/* Social Media Reference Sources */}
          {styleItem.reference_links && styleItem.reference_links.length > 0 && (
            <div>
              <p className="mb-2.5 font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
                Live Social &amp; Creative References
              </p>
              <div className="grid grid-cols-2 gap-2">
                {styleItem.reference_links.map((ref) => (
                  <a
                    key={ref.platform}
                    href={ref.url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between gap-2 rounded-xl border border-white/[0.08] bg-[#121218] px-3 py-2.5 text-xs font-medium text-[#e4e4ec] transition hover:border-[#00d4ff]/50 hover:bg-[#00d4ff]/10 hover:text-white"
                  >
                    <span className="truncate">{ref.label}</span>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-[#00d4ff]" />
                  </a>
                ))}
              </div>
            </div>
          )}

          {/* Title & actions */}
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 className="font-display text-3xl font-bold tracking-[-0.03em] text-white">
                {styleItem.name}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#a1a1aa]">
                {styleItem.description}
              </p>
            </div>
            <button
              type="button"
              onClick={() => onToggleFavorite(styleItem)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
                styleItem.is_favorite
                  ? "border-[#ffbe0b]/50 bg-[#ffbe0b]/15 text-[#ffd166]"
                  : "border-white/10 bg-white/[0.03] text-[#c4c4cc] hover:border-white/25"
              }`}
            >
              <Star
                className="h-3.5 w-3.5"
                fill={styleItem.is_favorite ? "currentColor" : "none"}
              />
              {styleItem.is_favorite ? "Pinned" : "Pin"}
            </button>
          </div>

          {/* Color Palette Chips */}
          <div>
            <p className="mb-2.5 font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#8e8e98]">
              Color Palette (click to copy)
            </p>
            <div className="grid grid-cols-3 gap-2.5">
              {styleItem.palette.map((hex, idx) => (
                <button
                  key={`${hex}-${idx}`}
                  type="button"
                  onClick={() => void copyText(`hex-${idx}`, hex)}
                  className="flex items-center gap-2.5 rounded-xl border border-white/[0.08] bg-[#121218] p-2.5 text-left transition hover:border-white/25"
                >
                  <span
                    className="h-6 w-6 shrink-0 rounded-lg border border-white/20"
                    style={{ backgroundColor: hex }}
                  />
                  <span className="font-mono-tech text-[11px] uppercase text-[#d4d4dc]">
                    {copiedKey === `hex-${idx}` ? "COPIED" : hex}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Live Prompt Builder */}
          <div className="rounded-2xl border border-white/[0.08] bg-[#111117] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#00d4ff]" />
                <h3 className="text-sm font-semibold text-white">
                  Live Prompt Test
                </h3>
              </div>
              <span className="font-mono-tech text-[10px] text-[#8e8e98]">
                injects {"{subject}"}
              </span>
            </div>

            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Type any subject to test this style..."
              className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white placeholder:text-[#5c5c66] focus:border-[#00d4ff] focus:outline-none"
            />

            <div className="flex flex-wrap gap-1.5">
              {SAMPLE_SUBJECTS.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setSubject(sample)}
                  className="rounded-full border border-white/[0.07] bg-white/[0.03] px-2.5 py-1 text-[10px] text-[#9e9ea8] transition hover:border-[#00d4ff]/40 hover:text-white"
                >
                  {sample.slice(0, 26)}...
                </button>
              ))}
            </div>

            <div className="rounded-xl border border-white/[0.06] bg-[#070709] p-3.5">
              <div className="mb-1.5 flex items-center justify-between">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#8e8e98]">
                  Rendered Prompt
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleServerRender()}
                    disabled={previewLoading}
                    className="font-mono-tech text-[10px] text-[#00d4ff] hover:underline disabled:opacity-50"
                  >
                    {previewLoading ? "Testing..." : "Verify via API"}
                  </button>
                  <button
                    type="button"
                    onClick={() => void copyText("prompt", renderedPrompt)}
                    className="inline-flex items-center gap-1 rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] text-[#d4d4dc] hover:bg-white/10"
                  >
                    {copiedKey === "prompt" ? (
                      <>
                        <Check className="h-3 w-3 text-[#22e58b]" /> Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3 w-3" /> Copy
                      </>
                    )}
                  </button>
                </div>
              </div>
              <p className="text-xs leading-relaxed text-[#e4e4ec]">
                {renderedPrompt}
              </p>
            </div>

            {styleItem.negative_prompt && (
              <div className="rounded-xl border border-white/[0.05] bg-[#09090d] p-3">
                <span className="block font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#7a7a85]">
                  Negative Prompt (Avoid)
                </span>
                <p className="mt-1 text-xs text-[#9e9ea8]">
                  {styleItem.negative_prompt}
                </p>
              </div>
            )}
          </div>

          {/* Tags */}
          {styleItem.tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {styleItem.tags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-white/[0.08] bg-white/[0.03] px-3 py-1 font-mono-tech text-[11px] text-[#b4b4bf]"
                >
                  #{tag}
                </span>
              ))}
            </div>
          )}

          {/* Phase 3 Preview Action */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#00d4ff]/25 bg-[#00d4ff]/[0.06] p-4">
            <div className="text-xs text-[#c7f3ff]">
              <p className="font-semibold text-white">Compare Side by Side</p>
              <p className="mt-0.5 text-[#a4e7fa]/85">
                Generate cached image &amp; animated loop previews before approving.
              </p>
            </div>
            <Link
              href={`/previews?style=${encodeURIComponent(styleItem.id)}`}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-[#00d4ff] px-3.5 py-2 text-xs font-semibold text-[#070709] transition hover:bg-[#4ee2ff]"
            >
              <Eye className="h-3.5 w-3.5" />
              Open Previews
            </Link>
          </div>
        </div>

        {/* Sticky Footer Actions */}
        <div className="sticky bottom-0 flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.08] bg-[#0b0b0f]/95 px-6 py-4 backdrop-blur-xl">
          <button
            type="button"
            onClick={() => onRemix(styleItem)}
            className="inline-flex items-center gap-2 rounded-full bg-[#f5f5f7] px-4 py-2 text-xs font-semibold text-[#070709] transition hover:bg-[#00d4ff]"
          >
            <Copy className="h-3.5 w-3.5" />
            Remix as Custom
          </button>

          {styleItem.is_custom ? (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onEdit(styleItem)}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.04] px-4 py-2 text-xs font-medium text-white transition hover:bg-white/10"
              >
                <Pencil className="h-3.5 w-3.5" />
                Edit
              </button>
              <button
                type="button"
                onClick={() => onDelete(styleItem)}
                className="inline-flex items-center gap-1.5 rounded-full border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 px-4 py-2 text-xs font-medium text-[#ff9366] transition hover:bg-[#ff5c1a]/25"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete
              </button>
            </div>
          ) : (
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#787882]">
              Built-in styles are protected
            </span>
          )}
        </div>
      </aside>
    </div>
  );
}
