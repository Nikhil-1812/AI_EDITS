"""Curated social-media style reference links & local H.264 MP4 preview clip generator."""

from __future__ import annotations

import math
import random
import re
import subprocess
from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.core.config import Settings
from app.models.style import ReferenceLink
from app.services import ffmpeg_service

WIDTH = 640
HEIGHT = 360
FPS = 24
DURATION_SEC = 3.0
TOTAL_FRAMES = int(FPS * DURATION_SEC)

_TAG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def style_references_dir(settings: Settings) -> Path:
    folder = settings.cache_dir / "style_references"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def generated_clip_path(settings: Settings, style_id: str) -> Path:
    safe = _TAG_CLEAN_RE.sub("-", style_id.lower()).strip("-") or "style"
    return style_references_dir(settings) / f"{safe}.mp4"


def build_social_reference_links(style_name: str, tags: list[str] | None = None) -> list[ReferenceLink]:
    """Build real, working discovery links across major social & creative platforms."""
    query_text = f"{style_name} video style edit"
    q = quote_plus(query_text)
    q_art = quote_plus(f"{style_name} art aesthetic")
    hashtag = _TAG_CLEAN_RE.sub("", style_name.lower()) or "videoedit"
    if tags and len(hashtag) < 4:
        hashtag = f"{hashtag}{_TAG_CLEAN_RE.sub('', tags[0].lower())}"

    return [
        ReferenceLink(
            platform="youtube",
            label="YouTube Shorts & Edits",
            url=f"https://www.youtube.com/results?search_query={q}",
        ),
        ReferenceLink(
            platform="pinterest",
            label="Pinterest Moodboards",
            url=f"https://www.pinterest.com/search/pins/?q={q_art}",
        ),
        ReferenceLink(
            platform="instagram",
            label="Instagram Reels",
            url=f"https://www.instagram.com/explore/tags/{hashtag}/",
        ),
        ReferenceLink(
            platform="tiktok",
            label="TikTok References",
            url=f"https://www.tiktok.com/search?q={q}",
        ),
        ReferenceLink(
            platform="artstation",
            label="ArtStation Showcase",
            url=f"https://www.artstation.com/search?sort_by=relevance&query={q_art}",
        ),
        ReferenceLink(
            platform="behance",
            label="Behance Projects",
            url=f"https://www.behance.net/search/projects?search={q_art}",
        ),
    ]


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


def _render_frame(
    frame_idx: int,
    *,
    style_id: str,
    style_name: str,
    category: str,
    palette: list[str],
    texture_hint: str,
    font_title,
    font_mono,
    seed_points: list[tuple[float, float, float, float]],
) -> bytes:
    """Render one rich animated RGB frame tailored to the style's visual grammar."""
    phase = (frame_idx / TOTAL_FRAMES) * 2.0 * math.pi  # seamless loop!
    t = frame_idx / TOTAL_FRAMES

    c1 = _hex_to_rgb(palette[0] if len(palette) > 0 else "#00d4ff", (0, 212, 255))
    c2 = _hex_to_rgb(palette[1] if len(palette) > 1 else "#ff5c1a", (255, 92, 26))
    c3 = _hex_to_rgb(palette[2] if len(palette) > 2 else "#0e0e14", (14, 14, 20))

    # Rich dark-to-palette gradient background
    img = Image.new("RGBA", (WIDTH, HEIGHT), (*c3, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # Moving dual lighting pools
    lx1 = int(WIDTH * (0.28 + 0.18 * math.sin(phase)))
    ly1 = int(HEIGHT * (0.34 + 0.14 * math.cos(phase)))
    lx2 = int(WIDTH * (0.72 + 0.16 * math.cos(phase + 1.2)))
    ly2 = int(HEIGHT * (0.64 + 0.15 * math.sin(phase + 0.8)))

    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    r1 = int(175 + 22 * math.sin(phase))
    r2 = int(155 + 20 * math.cos(phase))
    gdraw.ellipse((lx1 - r1, ly1 - r1, lx1 + r1, ly1 + r1), fill=(*c1, 175))
    gdraw.ellipse((lx2 - r2, ly2 - r2, lx2 + r2, ly2 + r2), fill=(*c2, 155))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=54))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img, "RGBA")

    # Style-specific kinetic motion artwork
    sid = style_id.lower()
    if sid in {"synthwave", "vaporwave", "cyberpunk"} or texture_hint == "neon":
        horizon = int(HEIGHT * 0.56)
        # Glowing sun / disc
        sun_r = 68 if sid != "cyberpunk" else 48
        sun_y = horizon - int(18 + 10 * math.sin(phase))
        draw.ellipse(
            (WIDTH // 2 - sun_r, sun_y - sun_r, WIDTH // 2 + sun_r, sun_y + sun_r),
            fill=(*c2, 220),
        )
        if sid == "synthwave":
            for k in range(5):
                sy = sun_y + k * 14
                draw.rectangle((WIDTH // 2 - sun_r - 4, sy, WIDTH // 2 + sun_r + 4, sy + 5), fill=(*c3, 235))
        # Scrolling perspective grid floor
        draw.rectangle((0, horizon, WIDTH, HEIGHT), fill=(c3[0] // 2, c3[1] // 2, c3[2] // 2, 175))
        draw.line([(0, horizon), (WIDTH, horizon)], fill=(*c1, 240), width=2)
        for x in range(-WIDTH, WIDTH * 2, 56):
            draw.line([(WIDTH // 2, horizon), (x, HEIGHT)], fill=(*c1, 95), width=1)
        scroll = t * 1.0
        for row in range(8):
            frac = ((row / 8.0) + scroll) % 1.0
            gy = horizon + int((HEIGHT - horizon) * (frac ** 2.1))
            alpha = int(45 + 165 * frac)
            draw.line([(0, gy), (WIDTH, gy)], fill=(*c1, alpha), width=2 if frac > 0.6 else 1)
        if sid == "cyberpunk":
            # Moving neon rain streaks
            for sx, sy, spd, ln in seed_points[:38]:
                rx = int((sx * WIDTH + frame_idx * 4) % WIDTH)
                ry = int((sy * HEIGHT + frame_idx * (10 + spd * 14)) % HEIGHT)
                draw.line([(rx, ry), (rx - 4, ry + int(16 + ln * 18))], fill=(*c1, 130), width=2)

    elif sid == "pixel-art" or texture_hint == "pixel":
        block = 20
        for y in range(0, HEIGHT, block):
            for x in range(0, WIDTH, block):
                wave = math.sin(phase + x * 0.025 + y * 0.03)
                if wave > 0.35:
                    col = c1 if (x + y) % 40 == 0 else c2
                    draw.rectangle((x + 2, y + 2, x + block - 2, y + block - 2), fill=(*col, int(90 + 95 * wave)))
        # Bouncing pixel sprite cube
        px = int(WIDTH * 0.5 + 115 * math.sin(phase))
        py = int(HEIGHT * 0.45 - abs(math.sin(phase * 2)) * 55)
        for ox, oy in ((-20, -20), (0, -20), (20, -20), (-20, 0), (0, 0), (20, 0), (-10, 20), (10, 20)):
            draw.rectangle((px + ox, py + oy, px + ox + 17, py + oy + 17), fill=(*c1, 235), outline=(255, 255, 255, 180))

    elif sid in {"comic-book", "manga"} or texture_hint == "halftone":
        # Kinetic radial speed lines pulsing smoothly
        cx, cy = WIDTH // 2, int(HEIGHT * 0.47)
        for i in range(36):
            ang = (i / 36.0) * 2 * math.pi + phase * 0.25
            inner = 88 + 26 * math.sin(phase * 2 + i)
            outer = 420
            x1, y1 = cx + inner * math.cos(ang), cy + inner * math.sin(ang)
            x2, y2 = cx + outer * math.cos(ang), cy + outer * math.sin(ang)
            col = (255, 255, 255, 120) if sid == "manga" else (*c2, 130) if i % 2 == 0 else (*c1, 125)
            draw.line([(x1, y1), (x2, y2)], fill=col, width=3 if i % 3 == 0 else 1)
        # Halftone dots drifting
        step = 26
        ox = int(10 * math.sin(phase))
        for y in range(0, HEIGHT, step):
            for x in range(-step, WIDTH + step, step):
                r = 2 + int(2.6 * (0.5 + 0.5 * math.sin(phase + (x + y) * 0.015)))
                draw.ellipse((x + ox - r, y - r, x + ox + r, y + r), fill=(255, 255, 255, 50))
        # Central action diamond
        rad = int(58 + 10 * math.sin(phase * 2))
        draw.polygon([(cx, cy - rad), (cx + rad, cy), (cx, cy + rad), (cx - rad, cy)], fill=(*c1, 165), outline=(255, 255, 255, 230))

    elif sid in {"film-noir", "gothic"} or texture_hint == "noir":
        # Sweeping venetian blind shadow slashes
        shift = int(46 * math.sin(phase))
        for y in range(-80, HEIGHT + 80, 42):
            draw.polygon(
                [(0, y + shift), (WIDTH, y - 55 + shift), (WIDTH, y - 33 + shift), (0, y + 22 + shift)],
                fill=(0, 0, 0, 155),
            )
        # Flickering spotlight shaft
        beam_x = int(WIDTH * (0.5 + 0.14 * math.sin(phase)))
        draw.polygon([(beam_x - 36, 0), (beam_x + 36, 0), (beam_x + 170, HEIGHT), (beam_x - 170, HEIGHT)], fill=(255, 255, 255, 42))
        # Subtle rain / dust
        for sx, sy, spd, _ln in seed_points[:30]:
            rx = int(sx * WIDTH)
            ry = int((sy * HEIGHT + frame_idx * (6 + spd * 8)) % HEIGHT)
            draw.line([(rx, ry), (rx - 2, ry + 14)], fill=(255, 255, 255, 70), width=1)

    elif sid in {"pencil-sketch"} or texture_hint == "sketch":
        # Animated cross-hatching + rotating geometric wireframe study
        for i in range(-HEIGHT, WIDTH, 22):
            draw.line([(i, 0), (i + HEIGHT, HEIGHT)], fill=(240, 238, 232, 34), width=1)
        cx, cy = WIDTH // 2, int(HEIGHT * 0.46)
        wobble = int(3 * math.sin(frame_idx * 1.4))
        for k in range(3):
            ang = phase + k * 0.55
            rr = 70 + k * 28
            pts = [
                (cx + wobble + rr * math.cos(ang + j * math.pi / 2), cy + rr * math.sin(ang + j * math.pi / 2))
                for j in range(4)
            ]
            draw.polygon(pts, outline=(255, 255, 255, 165 - k * 35))

    elif sid in {"paper-cutout", "storybook"} or texture_hint == "paper":
        # Parallax layered cardstock waves casting shadows
        for layer in range(4):
            base_y = int(HEIGHT * (0.38 + layer * 0.13))
            amp = 16 + layer * 5
            pts = [(0, HEIGHT)]
            for x in range(0, WIDTH + 24, 24):
                wy = base_y + int(amp * math.sin(x * 0.012 + phase + layer * 1.4))
                pts.append((x, wy))
            pts.append((WIDTH, HEIGHT))
            col = c1 if layer % 2 == 0 else c2
            shadow_pts = [(px, py - 6) for px, py in pts]
            draw.polygon(shadow_pts, fill=(0, 0, 0, 75))
            draw.polygon(pts, fill=(*col, 105 + layer * 28))

    elif sid in {"claymation", "stop-motion", "3d-animation", "cartoon"} or texture_hint in {"clay", "glass"}:
        # Playful bouncing rim-lit sculpted spheres
        for idx in range(3):
            bx = int(WIDTH * (0.28 + idx * 0.22))
            bounce = abs(math.sin(phase + idx * 1.05))
            by = int(HEIGHT * 0.62 - bounce * (90 - idx * 12))
            rx = int(38 + (1 - bounce) * 9)
            ry = int(38 - (1 - bounce) * 7)
            # Soft ground shadow
            sw = int(rx * (0.6 + 0.55 * (1 - bounce)))
            draw.ellipse((bx - sw, int(HEIGHT * 0.66) - 8, bx + sw, int(HEIGHT * 0.66) + 8), fill=(0, 0, 0, 100))
            col = c1 if idx % 2 == 0 else c2
            draw.ellipse((bx - rx, by - ry, bx + rx, by + ry), fill=(*col, 235), outline=(255, 255, 255, 190 if sid == "cartoon" else 90), width=3 if sid == "cartoon" else 1)
            # Glossy specular highlight
            draw.ellipse((bx - rx // 2, by - ry // 2, bx - rx // 6, by - ry // 5), fill=(255, 255, 255, 175))

    elif sid in {"isometric", "retro-low-poly", "toy-bricks"} or texture_hint == "grid":
        # Pulsing isometric grid diamonds
        cx, cy = WIDTH // 2, int(HEIGHT * 0.48)
        for gx in range(-2, 3):
            for gy in range(-1, 2):
                ox = cx + (gx - gy) * 58
                oy = cy + (gx + gy) * 28
                lift = int(22 * math.sin(phase + gx * 0.9 + gy * 1.1))
                top_y = oy - lift
                draw.polygon([(ox, top_y - 22), (ox + 42, top_y), (ox, top_y + 22), (ox - 42, top_y)], fill=(*c1, 185), outline=(255, 255, 255, 130))
                draw.polygon([(ox - 42, top_y), (ox, top_y + 22), (ox, top_y + 52), (ox - 42, top_y + 30)], fill=(*c2, 175))
                draw.polygon([(ox, top_y + 22), (ox + 42, top_y), (ox + 42, top_y + 30), (ox, top_y + 52)], fill=(c3[0] // 2 + 20, c3[1] // 2 + 20, c3[2] // 2 + 28, 220))

    else:
        # Cinematic / Painterly / Vector / Minimalist floating light rings + bokeh
        cx, cy = WIDTH // 2, int(HEIGHT * 0.46)
        for i in range(4):
            rr = int(58 + i * 32 + 12 * math.sin(phase + i * 0.8))
            col = c1 if i % 2 == 0 else c2
            draw.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(*col, 150 - i * 28), width=2)
        for sx, sy, spd, sz in seed_points[:24]:
            bx = int((sx * WIDTH + 24 * math.sin(phase + spd * 5)) % WIDTH)
            by = int((sy * HEIGHT + 18 * math.cos(phase + spd * 4)) % HEIGHT)
            br = int(4 + sz * 14)
            col = c1 if spd > 0.5 else c2
            draw.ellipse((bx - br, by - br, bx + br, by + br), fill=(*col, 72))
        if sid in {"cinematic", "vintage-film", "photorealistic", "documentary"}:
            # Subtle anamorphic letterbox bars
            draw.rectangle((0, 0, WIDTH, 28), fill=(0, 0, 0, 215))
            draw.rectangle((0, HEIGHT - 28, WIDTH, HEIGHT), fill=(0, 0, 0, 215))

    # Crisp dark bottom scrim + editorial label
    for y in range(HEIGHT - 96, HEIGHT):
        alpha = int(200 * ((y - (HEIGHT - 96)) / 96))
        draw.line([(0, y), (WIDTH, y)], fill=(5, 5, 8, alpha))

    # Top-left live reel pill
    draw.rounded_rectangle((18, 16, 158, 38), radius=11, fill=(0, 0, 0, 145), outline=(255, 255, 255, 65))
    draw.ellipse((27, 23, 35, 31), fill=(255, 92, 26, 255))
    draw.text((41, 20), "MOTION REF", font=font_mono, fill=(242, 242, 248))

    # Bottom typography
    draw.text((22, HEIGHT - 66), style_name, font=font_title, fill=(250, 250, 252))
    draw.text((24, HEIGHT - 32), f"{category.upper()} · LOOPING H.264 PREVIEW", font=font_mono, fill=(*c1, 235))

    return img.convert("RGB").tobytes()


def generate_reference_mp4(
    settings: Settings,
    *,
    style_id: str,
    style_name: str,
    category: str,
    palette: list[str],
    texture_hint: str,
    force: bool = False,
) -> Path:
    """Encode a crisp, tiny looping H.264 MP4 preview clip for a style via FFmpeg."""
    out_path = generated_clip_path(settings, style_id)
    if out_path.is_file() and not force:
        return out_path

    ffmpeg = ffmpeg_service.require_ffmpeg(settings)
    rng = random.Random(style_id)
    seed_points = [(rng.random(), rng.random(), rng.random(), rng.random()) for _ in range(48)]
    font_title = _load_font(28, bold=True)
    font_mono = _load_mono(11)

    tmp_path = out_path.with_suffix(".tmp.mp4")
    cmd = [
        str(ffmpeg),
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "27",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-an",
        str(tmp_path),
    ]

    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    assert proc.stdin is not None
    try:
        for frame_idx in range(TOTAL_FRAMES):
            raw = _render_frame(
                frame_idx,
                style_id=style_id,
                style_name=style_name,
                category=category,
                palette=palette,
                texture_hint=texture_hint,
                font_title=font_title,
                font_mono=font_mono,
                seed_points=seed_points,
            )
            proc.stdin.write(raw)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
        ret = proc.wait(timeout=60)
        if ret != 0:
            raise RuntimeError(f"FFmpeg reference render failed for {style_id}: {stderr[-400:]}")
        tmp_path.replace(out_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
    return out_path
