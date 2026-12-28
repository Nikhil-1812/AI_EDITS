"use client";

import type { TextureHint } from "@/lib/types";

const TEXTURE_CLASS: Record<string, string> = {
  clean: "",
  grain: "tex-grain",
  halftone: "tex-halftone",
  grid: "tex-grid",
  brush: "tex-brush",
  pixel: "tex-pixel",
  paper: "tex-paper",
  glass: "tex-glass",
  neon: "tex-neon",
  clay: "tex-clay",
  sketch: "tex-sketch",
  noir: "tex-noir",
};

export function StylePoster({
  name,
  category,
  palette,
  textureHint,
  compact = false,
  className = "",
}: {
  name: string;
  category: string;
  palette: string[];
  textureHint: TextureHint | string;
  compact?: boolean;
  className?: string;
}) {
  const c1 = palette[0] || "#00d4ff";
  const c2 = palette[1] || "#ff5c1a";
  const c3 = palette[2] || "#0d0d12";
  const textureClass = TEXTURE_CLASS[textureHint] ?? "";
  const initials = name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || "")
    .join("");

  return (
    <div
      className={`relative overflow-hidden select-none ${
        compact ? "h-32 rounded-xl" : "aspect-[16/10] rounded-t-[15px]"
      } ${className}`}
      style={{
        background: `radial-gradient(circle at 22% 18%, ${c1}d9 0%, transparent 56%), radial-gradient(circle at 84% 78%, ${c2}cc 0%, transparent 58%), linear-gradient(140deg, ${c3} 0%, #09090d 100%)`,
      }}
    >
      {/* Texture layer */}
      <div className={`pointer-events-none absolute inset-0 opacity-70 ${textureClass}`} />

      {/* Art-directed abstract geometric focal composition */}
      <div
        className="pointer-events-none absolute -right-6 -top-8 h-32 w-32 rounded-full blur-[2px] opacity-40"
        style={{ background: c1 }}
      />
      <div
        className="pointer-events-none absolute -bottom-10 left-8 h-28 w-28 rounded-full border border-white/25 opacity-55"
        style={{
          background: `linear-gradient(135deg, ${c2}55, transparent)`,
        }}
      />

      {/* Diagonal editorial frame rule */}
      <div className="pointer-events-none absolute inset-x-4 top-3 flex items-center justify-between text-[9px] font-mono-tech uppercase tracking-[0.2em] text-white/75">
        <span className="truncate rounded-sm bg-black/35 px-1.5 py-0.5 backdrop-blur-sm">
          {category}
        </span>
        <span className="rounded-sm bg-black/35 px-1.5 py-0.5 backdrop-blur-sm">
          {textureHint}
        </span>
      </div>

      {/* Subtle watermark monogram */}
      <div
        className={`pointer-events-none absolute right-3 bottom-1 font-display font-bold leading-none tracking-[-0.06em] text-white/[0.16] ${
          compact ? "text-5xl" : "text-7xl"
        }`}
      >
        {initials}
      </div>

      {/* Bottom color bar swatches */}
      <div className="pointer-events-none absolute bottom-3 left-4 flex items-center gap-1.5">
        {[c1, c2, c3].map((hex, i) => (
          <span
            key={`${hex}-${i}`}
            className="h-2.5 w-6 rounded-full border border-white/30 shadow-sm"
            style={{ backgroundColor: hex }}
          />
        ))}
      </div>

      {/* Crisp bottom vignette for card separation */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-black/55 to-transparent" />
    </div>
  );
}
