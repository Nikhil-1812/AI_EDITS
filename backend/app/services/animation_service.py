"""Creates lightweight short animated preview loops (Ken Burns GIF) using Pillow — no GPU needed."""

from __future__ import annotations

import io
import math

from PIL import Image


def create_animated_preview_gif(
    image_bytes: bytes,
    *,
    num_frames: int = 18,
    duration_ms: int = 90,
    max_dimension: int = 440,
) -> bytes:
    """Turn a static preview image into a smooth looping pan-and-zoom GIF."""
    source = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    sw, sh = source.size

    # Keep animated previews snappy & lightweight for side-by-side grids
    scale = min(1.0, max_dimension / max(sw, sh))
    out_w = max(120, int(sw * scale))
    out_h = max(120, int(sh * scale))

    frames: list[Image.Image] = []
    for i in range(num_frames):
        # Smooth ease-in-out ping-pong loop (0 -> 1 -> 0) so the GIF loops seamlessly
        phase = i / num_frames
        wave = 0.5 - 0.5 * math.cos(2 * math.pi * phase)

        zoom = 1.0 + 0.12 * wave
        crop_w = int(sw / zoom)
        crop_h = int(sh / zoom)

        max_dx = max(0, sw - crop_w)
        max_dy = max(0, sh - crop_h)
        left = int(max_dx * (0.2 + 0.6 * wave))
        top = int(max_dy * (0.35 + 0.3 * math.sin(phase * math.pi)))

        cropped = source.crop((left, top, left + crop_w, top + crop_h))
        resized = cropped.resize((out_w, out_h), Image.Resampling.LANCZOS)
        # Convert to adaptive palette so GIF stays crisp and compact
        frames.append(resized.quantize(colors=128, method=Image.Quantize.MEDIANCUT))

    out = io.BytesIO()
    frames[0].save(
        out,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )
    return out.getvalue()
