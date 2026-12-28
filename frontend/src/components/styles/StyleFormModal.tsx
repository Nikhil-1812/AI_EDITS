"use client";

import { useEffect, useState } from "react";
import { X } from "lucide-react";
import type { StyleCreatePayload, StyleItem, TextureHint } from "@/lib/types";
import { StylePoster } from "./StylePoster";

const TEXTURE_OPTIONS: TextureHint[] = [
  "clean",
  "grain",
  "halftone",
  "grid",
  "brush",
  "pixel",
  "paper",
  "glass",
  "neon",
  "clay",
  "sketch",
  "noir",
];

const CATEGORY_SUGGESTIONS = [
  "custom",
  "animation",
  "illustration",
  "painting",
  "cinematic",
  "retro",
  "stylized",
];

export function StyleFormModal({
  open,
  editingStyle,
  onClose,
  onSubmit,
}: {
  open: boolean;
  editingStyle: StyleItem | null;
  onClose: () => void;
  onSubmit: (payload: StyleCreatePayload, editId?: string) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("custom");
  const [promptTemplate, setPromptTemplate] = useState("{subject}, ");
  const [negativePrompt, setNegativePrompt] = useState("blurry, low quality, watermark, text");
  const [palette, setPalette] = useState<[string, string, string]>([
    "#00d4ff",
    "#ff5c1a",
    "#0e0e14",
  ]);
  const [textureHint, setTextureHint] = useState<TextureHint>("grain");
  const [tagsInput, setTagsInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError(null);
    if (editingStyle) {
      setName(editingStyle.name);
      setDescription(editingStyle.description);
      setCategory(editingStyle.category);
      setPromptTemplate(editingStyle.prompt_template);
      setNegativePrompt(editingStyle.negative_prompt);
      setPalette([
        editingStyle.palette[0] || "#00d4ff",
        editingStyle.palette[1] || "#ff5c1a",
        editingStyle.palette[2] || "#0e0e14",
      ]);
      setTextureHint((editingStyle.texture_hint as TextureHint) || "clean");
      setTagsInput(editingStyle.tags.join(", "));
    } else {
      setName("");
      setDescription("");
      setCategory("custom");
      setPromptTemplate("{subject}, crisp editorial lighting, bold color grade");
      setNegativePrompt("blurry, low quality, watermark, text");
      setPalette(["#00d4ff", "#ff5c1a", "#0e0e14"]);
      setTextureHint("grain");
      setTagsInput("custom, bold");
    }
  }, [open, editingStyle]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError("Please enter a style name (at least 2 characters).");
      return;
    }
    if (promptTemplate.trim().length < 5) {
      setError("Please write a short prompt recipe.");
      return;
    }

    const tags = tagsInput
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    setSaving(true);
    try {
      await onSubmit(
        {
          name: name.trim(),
          description: description.trim(),
          category: category.trim().toLowerCase() || "custom",
          prompt_template: promptTemplate.trim(),
          negative_prompt: negativePrompt.trim(),
          palette,
          texture_hint: textureHint,
          tags,
        },
        editingStyle?.id
      );
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save style.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="absolute inset-0 bg-black/75 backdrop-blur-sm"
        onClick={onClose}
      />

      <div className="relative z-10 max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-white/[0.12] bg-[#0c0c11] shadow-2xl">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-white/[0.08] bg-[#0c0c11]/95 px-6 py-4 backdrop-blur-xl">
          <div>
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[#00d4ff]">
              {editingStyle ? "EDIT CUSTOM STYLE" : "NEW CUSTOM STYLE"}
            </span>
            <h2 className="font-display text-xl font-bold tracking-[-0.02em] text-white">
              {editingStyle ? editingStyle.name : "Create Your Style Recipe"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-full border border-white/10 text-[#b6b6c0] hover:bg-white/10 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5 p-6">
          {/* Live Poster Preview */}
          <StylePoster
            name={name || "Untitled Style"}
            category={category || "custom"}
            palette={palette}
            textureHint={textureHint}
            compact
            className="border border-white/[0.08]"
          />

          {error && (
            <div className="rounded-xl border border-[#ff5c1a]/40 bg-[#ff5c1a]/10 px-4 py-2.5 text-xs text-[#ffb08f]">
              {error}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
                Style Name *
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Neon Origami"
                className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white placeholder:text-[#55555f] focus:border-[#00d4ff] focus:outline-none"
                required
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
              >
                {CATEGORY_SUGGESTIONS.map((cat) => (
                  <option key={cat} value={cat} className="bg-[#0e0e12]">
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
              Short Description
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Explain the mood, texture, or lighting in one line."
              className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white placeholder:text-[#55555f] focus:border-[#00d4ff] focus:outline-none"
            />
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="text-xs font-medium text-[#c8c8d2]">
                Prompt Recipe *
              </label>
              <button
                type="button"
                onClick={() => {
                  if (!promptTemplate.includes("{subject}")) {
                    setPromptTemplate(`{subject}, ${promptTemplate}`);
                  }
                }}
                className="font-mono-tech text-[10px] text-[#00d4ff] hover:underline"
              >
                + Insert {"{subject}"}
              </button>
            </div>
            <textarea
              rows={3}
              value={promptTemplate}
              onChange={(e) => setPromptTemplate(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white placeholder:text-[#55555f] focus:border-[#00d4ff] focus:outline-none"
              required
            />
            <p className="mt-1 text-[11px] text-[#7c7c88]">
              Tip: <code className="text-[#00d4ff]">{"{subject}"}</code> gets
              replaced automatically with whatever scene you describe.
            </p>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
              Negative Prompt (things to avoid)
            </label>
            <input
              type="text"
              value={negativePrompt}
              onChange={(e) => setNegativePrompt(e.target.value)}
              className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
            />
          </div>

          {/* Colors & Texture */}
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
                Signature Palette
              </label>
              <div className="flex items-center gap-2.5">
                {palette.map((color, idx) => (
                  <label
                    key={idx}
                    className="flex flex-1 cursor-pointer items-center gap-2 rounded-xl border border-white/10 bg-[#070709] p-2"
                  >
                    <input
                      type="color"
                      value={color}
                      onChange={(e) => {
                        const next: [string, string, string] = [...palette] as [
                          string,
                          string,
                          string,
                        ];
                        next[idx] = e.target.value;
                        setPalette(next);
                      }}
                      className="h-6 w-6 cursor-pointer rounded border-0 bg-transparent p-0"
                    />
                    <span className="font-mono-tech text-[10px] uppercase text-[#a8a8b3]">
                      {color}
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
                Visual Texture Overlay
              </label>
              <select
                value={textureHint}
                onChange={(e) => setTextureHint(e.target.value as TextureHint)}
                className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white focus:border-[#00d4ff] focus:outline-none"
              >
                {TEXTURE_OPTIONS.map((tex) => (
                  <option key={tex} value={tex} className="bg-[#0e0e12]">
                    {tex}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#c8c8d2]">
              Tags (comma separated)
            </label>
            <input
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="neon, folded, editorial"
              className="w-full rounded-xl border border-white/10 bg-[#070709] px-3.5 py-2.5 text-sm text-white placeholder:text-[#55555f] focus:border-[#00d4ff] focus:outline-none"
            />
          </div>

          <div className="flex items-center justify-end gap-3 border-t border-white/[0.08] pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-full border border-white/10 px-4 py-2 text-xs font-medium text-[#c4c4cc] hover:bg-white/[0.06]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-full bg-[#00d4ff] px-5 py-2 text-xs font-semibold text-[#070709] transition hover:bg-[#4ae0ff] disabled:opacity-60"
            >
              {saving
                ? "Saving..."
                : editingStyle
                  ? "Save Changes"
                  : "Create Style"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
