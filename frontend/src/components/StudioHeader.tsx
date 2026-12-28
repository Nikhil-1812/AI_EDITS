"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight } from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  phase?: string;
  enabled: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", href: "/", enabled: true },
  { label: "Style Library", href: "/styles", enabled: true },
  { label: "Previews", href: "/previews", enabled: true },
  { label: "Generator", href: "/generator", enabled: true },
  { label: "Editor", href: "/editor", enabled: true },
  { label: "Exports", href: "/exports", enabled: true },
];

export function StudioHeader({
  backendOnline,
  rightAction,
}: {
  backendOnline?: boolean;
  rightAction?: React.ReactNode;
}) {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.07] bg-[#070709]/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-[1380px] items-center justify-between gap-4 px-5 py-3.5 md:px-8">
        {/* Wordmark */}
        <Link href="/" className="group flex items-center gap-2.5 shrink-0">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#f5f5f7] text-[#070709] font-display text-sm font-bold tracking-tight transition group-hover:bg-[#00d4ff]">
            AI
          </span>
          <div className="leading-none">
            <span className="font-display text-[17px] font-bold tracking-[-0.04em] text-[#f5f5f7]">
              STUDIO<span className="text-[#00d4ff]">//</span>
            </span>
            <span className="mt-0.5 block font-mono-tech text-[9px] uppercase tracking-[0.22em] text-[#8e8e98]">
              Creator Suite v0.2
            </span>
          </div>
        </Link>

        {/* Center Navigation Pill */}
        <nav className="hidden items-center gap-1 rounded-full border border-white/[0.08] bg-[#0e0e12]/90 p-1 lg:flex">
          {NAV_ITEMS.map((item) => {
            const isActive = item.enabled && pathname === item.href;
            if (!item.enabled) {
              return (
                <span
                  key={item.label}
                  className="flex cursor-not-allowed items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium text-[#5e5e68]"
                  title={`Unlocks in ${item.phase?.replace("P", "Phase ")}`}
                >
                  {item.label}
                  <span className="font-mono-tech text-[9px] uppercase text-[#484852]">
                    {item.phase}
                  </span>
                </span>
              );
            }
            return (
              <Link
                key={item.label}
                href={item.href}
                className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${
                  isActive
                    ? "bg-[#f5f5f7] text-[#070709] shadow-sm"
                    : "text-[#b6b6c0] hover:bg-white/[0.06] hover:text-white"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        {/* Right Controls */}
        <div className="flex items-center gap-3 shrink-0">
          {typeof backendOnline === "boolean" && (
            <div className="hidden items-center gap-2 rounded-full border border-white/[0.08] bg-[#0e0e12] px-3 py-1.5 sm:flex">
              <span
                className={`h-2 w-2 rounded-full ${
                  backendOnline
                    ? "bg-[#22e58b] shadow-[0_0_10px_#22e58b]"
                    : "bg-[#ff5c1a]"
                }`}
              />
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.14em] text-[#b6b6c0]">
                {backendOnline ? "API LIVE" : "OFFLINE"}
              </span>
            </div>
          )}

          {rightAction ?? (
            <Link
              href="/styles"
              className="inline-flex items-center gap-1.5 rounded-full bg-[#00d4ff] px-4 py-1.5 text-xs font-semibold text-[#070709] transition hover:bg-[#3ee0ff]"
            >
              Explore Styles
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>

      {/* Mobile quick nav */}
      <div className="flex items-center gap-2 overflow-x-auto border-t border-white/[0.05] px-5 py-2 lg:hidden">
        <Link
          href="/"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/" ? "bg-[#f5f5f7] text-[#070709]" : "text-[#a0a0aa]"
          }`}
        >
          Overview
        </Link>
        <Link
          href="/styles"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/styles"
              ? "bg-[#f5f5f7] text-[#070709]"
              : "text-[#a0a0aa]"
          }`}
        >
          Style Library
        </Link>
        <Link
          href="/previews"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/previews"
              ? "bg-[#f5f5f7] text-[#070709]"
              : "text-[#a0a0aa]"
          }`}
        >
          Previews
        </Link>
        <Link
          href="/generator"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/generator"
              ? "bg-[#f5f5f7] text-[#070709]"
              : "text-[#a0a0aa]"
          }`}
        >
          Generator
        </Link>
        <Link
          href="/editor"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/editor"
              ? "bg-[#f5f5f7] text-[#070709]"
              : "text-[#a0a0aa]"
          }`}
        >
          Editor
        </Link>
        <Link
          href="/exports"
          className={`shrink-0 rounded-full px-3 py-1 text-xs font-medium ${
            pathname === "/exports"
              ? "bg-[#f5f5f7] text-[#070709]"
              : "text-[#a0a0aa]"
          }`}
        >
          Exports
        </Link>
      </div>
    </header>
  );
}
