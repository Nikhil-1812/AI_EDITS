"use client";

import { Copy, SlidersHorizontal, Star } from "lucide-react";
import type { StyleItem } from "@/lib/types";
import { StylePoster } from "./StylePoster";

export function StyleCard({
  styleItem,
  onInspect,
  onToggleFavorite,
  onRemix,
}: {
  styleItem: StyleItem;
  onInspect: (style: StyleItem) => void;
  onToggleFavorite: (style: StyleItem) => void;
  onRemix: (style: StyleItem) => void;
}) {
  return (
    <article
      className="studio-card studio-card-hover group flex flex-col overflow-hidden rounded-2xl cursor-pointer"
      onClick={() => onInspect(styleItem)}
    >
      {/* Visual Artwork Poster */}
      <div className="relative overflow-hidden">
        <StylePoster
          name={styleItem.name}
          category={styleItem.category}
          palette={styleItem.palette}
          textureHint={styleItem.texture_hint}
          className="transition-transform duration-500 ease-out group-hover:scale-[1.04]"
        />

        {/* Top-right favorite star button */}
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onToggleFavorite(styleItem);
          }}
          aria-label={styleItem.is_favorite ? "Remove favorite" : "Add to favorites"}
          className={`absolute bottom-2.5 right-3 flex h-8 w-8 items-center justify-center rounded-full border backdrop-blur-md transition ${
            styleItem.is_favorite
              ? "border-[#ffbe0b]/60 bg-[#ffbe0b]/25 text-[#ffd166]"
              : "border-white/20 bg-black/50 text-white/70 hover:bg-black/80 hover:text-white"
          }`}
        >
          <Star
            className="h-3.5 w-3.5"
            fill={styleItem.is_favorite ? "currentColor" : "none"}
          />
        </button>

        {styleItem.is_custom && (
          <span className="absolute left-3.5 bottom-8 rounded-full border border-[#00d4ff]/50 bg-[#00d4ff]/20 px-2 py-0.5 font-mono-tech text-[9px] font-semibold uppercase tracking-[0.14em] text-[#a5f3ff] backdrop-blur-md">
            Custom
          </span>
        )}
      </div>

      {/* Card Copy */}
      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-start justify-between gap-2">
          <h3 className="font-display text-lg font-semibold tracking-[-0.02em] text-[#f5f5f7] group-hover:text-[#00d4ff] transition-colors">
            {styleItem.name}
          </h3>
        </div>

        <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[#8e8e98]">
          {styleItem.description || "Custom artistic style recipe ready for previewing."}
        </p>

        {/* Tags */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {styleItem.tags.slice(0, 3).map((tag) => (
            <span
              key={tag}
              className="rounded-md border border-white/[0.06] bg-white/[0.03] px-2 py-0.5 font-mono-tech text-[10px] text-[#a8a8b3]"
            >
              #{tag}
            </span>
          ))}
        </div>

        {/* Footer actions */}
        <div className="mt-auto flex items-center justify-between gap-2 border-t border-white/[0.06] pt-3.5 mt-4">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onInspect(styleItem);
            }}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[#d4d4dc] transition hover:text-[#00d4ff]"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Inspect Recipe
          </button>

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onRemix(styleItem);
            }}
            className="inline-flex items-center gap-1 rounded-full border border-white/[0.08] bg-white/[0.03] px-2.5 py-1 text-[11px] font-medium text-[#b6b6c0] transition hover:border-[#00d4ff]/40 hover:bg-[#00d4ff]/10 hover:text-[#00d4ff]"
            title="Duplicate as an editable custom style"
          >
            <Copy className="h-3 w-3" />
            Remix
          </button>
        </div>
      </div>
    </article>
  );
}
