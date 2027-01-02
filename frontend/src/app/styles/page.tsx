"use client";

import { useCallback, useEffect, useState } from "react";
import { Film, Plus, Search, Star, X } from "lucide-react";
import { StudioHeader } from "@/components/StudioHeader";
import { StyleCard } from "@/components/styles/StyleCard";
import { StyleDrawer } from "@/components/styles/StyleDrawer";
import { StyleFormModal } from "@/components/styles/StyleFormModal";
import {
  createStyle,
  deleteStyle,
  duplicateStyle,
  fetchStyleCategories,
  fetchStyles,
  toggleStyleFavorite,
  updateStyle,
  uploadStyleReferenceVideo,
} from "@/lib/api";
import type {
  CategoryCount,
  StyleCreatePayload,
  StyleItem,
  StyleListResponse,
} from "@/lib/types";

type SourceFilter = "all" | "builtin" | "custom" | "favorites";

export default function StylesPage() {
  const [data, setData] = useState<StyleListResponse | null>(null);
  const [categories, setCategories] = useState<CategoryCount[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [activeCategory, setActiveCategory] = useState("all");
  const [sourceFilter, setSourceFilter] = useState<SourceFilter>("all");
  const [autoPlayClips, setAutoPlayClips] = useState(true);

  const [selectedStyle, setSelectedStyle] = useState<StyleItem | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingStyle, setEditingStyle] = useState<StyleItem | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 2600);
  };

  const loadLibrary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [listRes, catRes] = await Promise.all([
        fetchStyles({
          search,
          category: activeCategory,
          source:
            sourceFilter === "builtin" || sourceFilter === "custom"
              ? sourceFilter
              : "all",
          favorites: sourceFilter === "favorites",
        }),
        fetchStyleCategories(),
      ]);
      setData(listRes);
      setCategories(catRes);
      setSelectedStyle((prev) =>
        prev ? listRes.styles.find((s) => s.id === prev.id) ?? null : null
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load styles. Make sure the backend is running."
      );
    } finally {
      setLoading(false);
    }
  }, [search, activeCategory, sourceFilter]);

  useEffect(() => {
    const timer = setTimeout(() => void loadLibrary(), 120);
    return () => clearTimeout(timer);
  }, [loadLibrary]);

  const handleToggleFavorite = async (style: StyleItem) => {
    const updated = await toggleStyleFavorite(style.id);
    notify(updated.is_favorite ? `Pinned "${updated.name}"` : `Unpinned "${updated.name}"`);
    await loadLibrary();
  };

  const handleRemix = async (style: StyleItem) => {
    const remixed = await duplicateStyle(style.id);
    notify(`Remixed as "${remixed.name}"`);
    await loadLibrary();
    setSelectedStyle(remixed);
  };

  const handleSaveModal = async (payload: StyleCreatePayload, editId?: string) => {
    if (editId) {
      const updated = await updateStyle(editId, payload);
      notify(`Updated "${updated.name}"`);
      setSelectedStyle(updated);
    } else {
      const created = await createStyle(payload);
      notify(`Created "${created.name}"`);
      setSelectedStyle(created);
    }
    await loadLibrary();
  };

  const handleDelete = async (style: StyleItem) => {
    if (!window.confirm(`Delete custom style "${style.name}"?`)) return;
    await deleteStyle(style.id);
    notify(`Deleted "${style.name}"`);
    setSelectedStyle(null);
    await loadLibrary();
  };

  const handleUploadRefVideo = async (style: StyleItem, file: File) => {
    const updated = await uploadStyleReferenceVideo(style.id, file);
    notify(`Attached custom clip to "${updated.name}"!`);
    setSelectedStyle(updated);
    await loadLibrary();
  };

  return (
    <div className="studio-canvas min-h-screen">
      <StudioHeader
        backendOnline={!error}
        rightAction={
          <button
            type="button"
            onClick={() => {
              setEditingStyle(null);
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#00d4ff] px-4 py-1.5 text-xs font-semibold text-[#070709] transition hover:bg-[#4ae0ff]"
          >
            <Plus className="h-3.5 w-3.5" />
            New Style
          </button>
        }
      />

      <main className="mx-auto max-w-[1380px] space-y-8 px-5 py-10 md:px-8">
        {/* Editorial Header */}
        <section className="flex flex-col justify-between gap-6 border-b border-white/[0.08] pb-8 lg:flex-row lg:items-end">
          <div>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.24em] text-[#00d4ff]">
              Module 02 · Expandable Visual Library
            </span>
            <h1 className="mt-2 font-display text-4xl font-bold tracking-[-0.04em] text-white md:text-5xl">
              Style Library<span className="text-[#ff5c1a]">.</span>
            </h1>
            <p className="mt-3 max-w-xl text-sm leading-relaxed text-[#9e9ea8]">
              Pick from 30 core visual aesthetics or remix and craft your own
              custom recipes. Click any card to inspect its palette and test a
              live prompt.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="studio-card rounded-2xl px-4 py-2.5 text-center">
              <span className="block font-display text-2xl font-bold text-white">
                {data?.total ?? "—"}
              </span>
              <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#8e8e98]">
                Total
              </span>
            </div>
            <div className="studio-card rounded-2xl px-4 py-2.5 text-center">
              <span className="block font-display text-2xl font-bold text-[#00d4ff]">
                {data?.custom_count ?? "—"}
              </span>
              <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#8e8e98]">
                Custom
              </span>
            </div>
            <div className="studio-card rounded-2xl px-4 py-2.5 text-center">
              <span className="block font-display text-2xl font-bold text-[#ffd166]">
                {data?.favorite_count ?? "—"}
              </span>
              <span className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#8e8e98]">
                Pinned
              </span>
            </div>
          </div>
        </section>

        {/* Search & Filters */}
        <section className="space-y-4">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            {/* Search box */}
            <div className="relative flex-1 md:max-w-md">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#767682]" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search styles, moods, or tags (e.g. noir, anime, clay)..."
                className="w-full rounded-full border border-white/10 bg-[#0e0e13] py-2.5 pl-10 pr-9 text-sm text-white placeholder:text-[#656570] focus:border-[#00d4ff] focus:outline-none"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#787882] hover:text-white"
                  aria-label="Clear search"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            {/* Motion clips toggle + Source toggle pills */}
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => setAutoPlayClips((v) => !v)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-medium transition ${
                  autoPlayClips
                    ? "border-[#00d4ff]/50 bg-[#00d4ff]/15 text-[#8aeaff]"
                    : "border-white/10 bg-[#0e0e13] text-[#a6a6b2] hover:text-white"
                }`}
              >
                <Film className="h-3.5 w-3.5" />
                {autoPlayClips ? "Video Clips: ON" : "Video Clips: Hover"}
              </button>

              <div className="flex flex-wrap items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e0e13] p-1">
              {(
                [
                  { id: "all", label: "All" },
                  { id: "builtin", label: "Core 30" },
                  { id: "custom", label: "Custom" },
                  { id: "favorites", label: "Pinned" },
                ] as { id: SourceFilter; label: string }[]
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setSourceFilter(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                    sourceFilter === tab.id
                      ? "bg-[#f5f5f7] text-[#070709]"
                      : "text-[#a6a6b2] hover:text-white"
                  }`}
                >
                  {tab.id === "favorites" && <Star className="h-3 w-3" />}
                  {tab.label}
                </button>
              ))}
              </div>
            </div>
          </div>

          {/* Category pills */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setActiveCategory("all")}
              className={`rounded-full border px-3 py-1 font-mono-tech text-[10px] uppercase tracking-[0.14em] transition ${
                activeCategory === "all"
                  ? "border-[#00d4ff] bg-[#00d4ff]/15 text-[#72e6ff]"
                  : "border-white/[0.08] bg-white/[0.02] text-[#9e9ea8] hover:border-white/20 hover:text-white"
              }`}
            >
              All Categories
            </button>
            {categories.map((cat) => (
              <button
                key={cat.name}
                type="button"
                onClick={() => setActiveCategory(cat.name)}
                className={`rounded-full border px-3 py-1 font-mono-tech text-[10px] uppercase tracking-[0.14em] transition ${
                  activeCategory === cat.name
                    ? "border-[#00d4ff] bg-[#00d4ff]/15 text-[#72e6ff]"
                    : "border-white/[0.08] bg-white/[0.02] text-[#9e9ea8] hover:border-white/20 hover:text-white"
                }`}
              >
                {cat.name}{" "}
                <span className="ml-1 opacity-60">{cat.count}</span>
              </button>
            ))}
          </div>
        </section>

        {/* Error state */}
        {error && (
          <div className="rounded-2xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 p-5 text-sm text-[#ffc2a8]">
            {error}
          </div>
        )}

        {/* Style Grid */}
        {loading && !data ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div
                key={i}
                className="h-72 animate-pulse rounded-2xl border border-white/[0.06] bg-white/[0.03]"
              />
            ))}
          </div>
        ) : data && data.styles.length === 0 ? (
          <div className="studio-card rounded-3xl p-12 text-center">
            <p className="font-display text-xl font-semibold text-white">
              No styles match that filter
            </p>
            <p className="mt-2 text-sm text-[#8e8e98]">
              Try clearing your search or create a brand-new custom style.
            </p>
            <div className="mt-6 flex justify-center gap-3">
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setActiveCategory("all");
                  setSourceFilter("all");
                }}
                className="rounded-full border border-white/15 px-4 py-2 text-xs font-medium text-white hover:bg-white/10"
              >
                Reset Filters
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditingStyle(null);
                  setModalOpen(true);
                }}
                className="rounded-full bg-[#00d4ff] px-4 py-2 text-xs font-semibold text-[#070709]"
              >
                + New Custom Style
              </button>
            </div>
          </div>
        ) : (
          <section className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {data?.styles.map((style) => (
              <StyleCard
                key={style.id}
                styleItem={style}
                autoPlayAll={autoPlayClips}
                onInspect={(s) => setSelectedStyle(s)}
                onToggleFavorite={(s) => void handleToggleFavorite(s)}
                onRemix={(s) => void handleRemix(s)}
              />
            ))}
          </section>
        )}
      </main>

      {/* Slide-over Style Inspector */}
      <StyleDrawer
        styleItem={selectedStyle}
        onClose={() => setSelectedStyle(null)}
        onToggleFavorite={(s) => void handleToggleFavorite(s)}
        onRemix={(s) => void handleRemix(s)}
        onEdit={(s) => {
          setEditingStyle(s);
          setModalOpen(true);
        }}
        onDelete={(s) => void handleDelete(s)}
        onUploadRefVideo={handleUploadRefVideo}
      />

      {/* Create / Edit Modal */}
      <StyleFormModal
        open={modalOpen}
        editingStyle={editingStyle}
        onClose={() => setModalOpen(false)}
        onSubmit={handleSaveModal}
      />

      {/* Toast Notification */}
      {toast && (
        <div className="fixed bottom-6 left-1/2 z-[60] -translate-x-1/2 rounded-full border border-[#00d4ff]/40 bg-[#0d1016]/95 px-5 py-2.5 text-xs font-medium text-white shadow-2xl backdrop-blur-xl">
          {toast}
        </div>
      )}
    </div>
  );
}
