"""Art-directed Local Mock image provider (zero cost, offline, deterministic by seed)."""

from __future__ import annotations

import hashlib
import io
import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.providers.base import GeneratedImage, ImageGenerationRequest, ImageProvider


def _hex_to_rgb(value: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    cleaned = value.strip().lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _load_mono(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        bbox = draw.textbbox((0, 0), candidate, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines[:3]


class MockImageProvider(ImageProvider):
    """Generates stylized local preview posters using Pillow so users can test for free."""

    provider_id = "mock"
    display_name = "Local Mock Provider"

    def is_configured(self) -> bool:
        return True

    def generate_image(self, request: ImageGenerationRequest) -> GeneratedImage:
        w, h = request.width, request.height
        rng = random.Random(
            int(hashlib.sha256(f"{request.style_name}|{request.subject}|{request.seed}".encode()).hexdigest()[:12], 16)
        )

        c1 = _hex_to_rgb(request.palette[0], (0, 212, 255))
        c2 = _hex_to_rgb(request.palette[1], (255, 92, 26))
        c3 = _hex_to_rgb(request.palette[2], (14, 14, 20))

        # Base dark gradient backdrop
        base = Image.new("RGB", (w, h), c3)
        draw = ImageDraw.Draw(base, "RGBA")
        for y in range(h):
            t = y / max(1, h - 1)
            r = int(c3[0] * (1 - t * 0.55) + 8 * t)
            g = int(c3[1] * (1 - t * 0.55) + 8 * t)
            b = int(c3[2] * (1 - t * 0.55) + 12 * t)
            draw.line([(0, y), (w, y)], fill=(r, g, b))

        # Glowing atmospheric blobs (shifted by seed so Regenerate visibly changes art!)
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        cx1 = int(w * rng.uniform(0.18, 0.45))
        cy1 = int(h * rng.uniform(0.18, 0.45))
        rad1 = int(min(w, h) * rng.uniform(0.38, 0.52))
        gdraw.ellipse((cx1 - rad1, cy1 - rad1, cx1 + rad1, cy1 + rad1), fill=(*c1, 185))

        cx2 = int(w * rng.uniform(0.55, 0.85))
        cy2 = int(h * rng.uniform(0.52, 0.82))
        rad2 = int(min(w, h) * rng.uniform(0.32, 0.48))
        gdraw.ellipse((cx2 - rad2, cy2 - rad2, cx2 + rad2, cy2 + rad2), fill=(*c2, 165))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=max(24, min(w, h) // 10)))
        base = Image.alpha_composite(base.convert("RGBA"), glow)

        # Texture treatment layer matching the style
        overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        tex = request.texture_hint
        if tex == "halftone":
            step = max(12, min(w, h) // 36)
            for y in range(0, h, step):
                for x in range(0, w, step):
                    dot_r = int(1 + 2.5 * (y / h))
                    odraw.ellipse((x - dot_r, y - dot_r, x + dot_r, y + dot_r), fill=(255, 255, 255, 42))
        elif tex == "pixel":
            step = max(16, min(w, h) // 24)
            for _ in range(90):
                px = rng.randrange(0, w, step)
                py = rng.randrange(0, h, step)
                col = c1 if rng.random() > 0.5 else c2
                odraw.rectangle((px, py, px + step - 2, py + step - 2), fill=(*col, rng.randint(45, 130)))
        elif tex == "grid":
            step = max(28, min(w, h) // 14)
            for x in range(0, w, step):
                odraw.line([(x, 0), (x, h)], fill=(255, 255, 255, 36), width=1)
            for y in range(0, h, step):
                odraw.line([(0, y), (w, y)], fill=(255, 255, 255, 36), width=1)
        elif tex == "sketch":
            for i in range(-h, w, 18):
                odraw.line([(i, 0), (i + h, h)], fill=(255, 255, 255, 30), width=1)
        elif tex == "noir":
            for y in range(-40, h + 40, 32):
                odraw.polygon([(0, y), (w, y + 36), (w, y + 52), (0, y + 16)], fill=(0, 0, 0, 95))
        elif tex == "neon":
            horizon = int(h * 0.58)
            odraw.line([(0, horizon), (w, horizon)], fill=(*c1, 210), width=3)
            for x in range(-w, w * 2, max(40, w // 10)):
                odraw.line([(w // 2, horizon), (x, h)], fill=(*c1, 90), width=1)
            for k in range(1, 6):
                gy = horizon + int(((h - horizon) * (k / 6) ** 1.7))
                odraw.line([(0, gy), (w, gy)], fill=(*c2, 110), width=1)
        elif tex == "paper":
            for i in range(4):
                top = int(h * (0.42 + i * 0.14))
                pts = [(0, h)]
                for x in range(0, w + 40, max(40, w // 8)):
                    pts.append((x, top + rng.randint(-18, 18)))
                pts.append((w, h))
                shade = c1 if i % 2 == 0 else c2
                odraw.polygon(pts, fill=(*shade, 55 + i * 18))
        else:
            # Fine studio grain speckles
            for _ in range(1400):
                px = rng.randint(0, w - 1)
                py = rng.randint(0, h - 1)
                alpha = rng.randint(12, 34)
                odraw.point((px, py), fill=(255, 255, 255, alpha))

        # Stylized geometric focal motif representing the subject frame
        mx, my = w // 2, int(h * 0.44)
        mr = int(min(w, h) * rng.uniform(0.18, 0.23))
        odraw.ellipse((mx - mr, my - mr, mx + mr, my + mr), outline=(255, 255, 255, 160), width=2)
        inner_r = int(mr * 0.68)
        angle_offset = rng.uniform(0, math.pi)
        poly_sides = 6 if tex in {"grid", "pixel"} else 3 if tex in {"halftone", "sketch"} else 0
        if poly_sides:
            pts = [
                (
                    mx + inner_r * math.cos(angle_offset + 2 * math.pi * i / poly_sides),
                    my + inner_r * math.sin(angle_offset + 2 * math.pi * i / poly_sides),
                )
                for i in range(poly_sides)
            ]
            odraw.polygon(pts, fill=(*c1, 80), outline=(255, 255, 255, 180))
        else:
            odraw.ellipse((mx - inner_r, my - inner_r, mx + inner_r, my + inner_r), fill=(*c1, 75), outline=(255, 255, 255, 175), width=2)

        # Diagonal light accent rule
        odraw.line([(int(w * 0.12), int(h * 0.72)), (int(w * 0.88), int(h * 0.72))], fill=(255, 255, 255, 55), width=1)
        base = Image.alpha_composite(base, overlay)

        # Dark bottom scrim for crisp typography
        scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        for y in range(int(h * 0.56), h):
            t = (y - h * 0.56) / (h * 0.44)
            sdraw.line([(0, y), (w, y)], fill=(7, 7, 11, int(215 * t)))
        base = Image.alpha_composite(base, scrim)

        tdraw = ImageDraw.Draw(base)
        pad = max(20, w // 18)
        mono_sm = _load_mono(max(11, min(w, h) // 34))
        title_font = _load_font(max(24, min(w, h) // 13), bold=True)
        body_font = _load_font(max(13, min(w, h) // 28), bold=False)

        # Top badges
        tdraw.rounded_rectangle((pad, pad, pad + 128, pad + 26), radius=12, fill=(0, 0, 0, 140), outline=(255, 255, 255, 70))
        tdraw.text((pad + 12, pad + 6), "MOCK PREVIEW", font=mono_sm, fill=(0, 212, 255))

        seed_text = f"SEED #{request.seed % 10000:04d}"
        sbox = tdraw.textbbox((0, 0), seed_text, font=mono_sm)
        sw = sbox[2] - sbox[0]
        tdraw.rounded_rectangle((w - pad - sw - 22, pad, w - pad, pad + 26), radius=12, fill=(0, 0, 0, 140), outline=(255, 255, 255, 65))
        tdraw.text((w - pad - sw - 11, pad + 6), seed_text, font=mono_sm, fill=(235, 235, 242))

        # Bottom editorial labels
        subject_lines = _wrap_text(tdraw, request.subject, body_font, w - pad * 2)
        line_h = max(18, min(w, h) // 22)
        bottom_y = h - pad - len(subject_lines) * line_h
        tdraw.text((pad, bottom_y - max(34, min(w, h) // 11)), request.style_name, font=title_font, fill=(250, 250, 252))
        for i, line in enumerate(subject_lines):
            tdraw.text((pad, bottom_y + i * line_h), line, font=body_font, fill=(210, 210, 220))

        # Palette swatch dots above style title
        swatch_y = bottom_y - max(52, min(w, h) // 8)
        for idx, col in enumerate((c1, c2, c3)):
            sx = pad + idx * 28
            tdraw.rounded_rectangle((sx, swatch_y, sx + 22, swatch_y + 8), radius=4, fill=(*col, 255), outline=(255, 255, 255, 110))

        # Export PNG bytes
        buf = io.BytesIO()
        base.convert("RGB").save(buf, format="PNG", optimize=True)
        return GeneratedImage(
            data=buf.getvalue(),
            mime_type="image/png",
            extension=".png",
            provider=self.provider_id,
            seed=request.seed,
            width=w,
            height=h,
        )
