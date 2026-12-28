"""FFmpeg wrapper for resizing, Ken Burns clips, transitions, captions burn-in, audio mixing, and MP4 export."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional

from app.core.config import Settings
from app.models.editor import TargetResolution, TransitionType


class FFmpegNotFoundError(Exception):
    """Raised when FFmpeg is not installed or detected."""


class FFmpegRenderError(Exception):
    """Raised when an FFmpeg encoding command fails."""


RESOLUTION_MAP: dict[TargetResolution, tuple[int, int]] = {
    "1080x1920": (1080, 1920),
    "1920x1080": (1920, 1080),
}


def require_ffmpeg(settings: Settings) -> Path:
    binary = settings.resolve_binary("ffmpeg", settings.ffmpeg_path)
    if not binary:
        raise FFmpegNotFoundError(
            "FFmpeg was not found. Install portable FFmpeg to E:\\tools\\ffmpeg\\bin\\ffmpeg.exe "
            "or run 'winget install Gyan.FFmpeg'."
        )
    return binary


def probe_duration_seconds(settings: Settings, media_path: Path) -> Optional[float]:
    ffprobe = settings.resolve_binary("ffprobe", settings.ffprobe_path)
    if not ffprobe or not media_path.is_file():
        return None
    try:
        res = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return float(res.stdout.strip()) if res.returncode == 0 and res.stdout.strip() else None
    except Exception:
        return None


def _run_ffmpeg(cmd: list[str], timeout: int = 180) -> None:
    completed = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if completed.returncode != 0:
        tail = (completed.stderr or "").strip()[-800:]
        raise FFmpegRenderError(f"FFmpeg failed (code {completed.returncode}): {tail}")


def render_image_to_mp4_clip(
    settings: Settings,
    *,
    image_path: Path,
    output_path: Path,
    duration_seconds: float,
    resolution: TargetResolution = "1080x1920",
    fps: int = 30,
    zoom_in: bool = True,
) -> Path:
    """Turn a static scene image into a smooth zoomed H.264 MP4 clip resized cleanly."""
    ffmpeg = require_ffmpeg(settings)
    width, height = RESOLUTION_MAP[resolution]
    frames = max(fps, int(round(duration_seconds * fps)))

    # Scale image to cover target dimensions, then apply subtle smooth zoompan motion
    zoom_expr = (
        f"min(zoom+0.0012,1.14)" if zoom_in else f"if(eq(on,1),1.12,max(1.0,zoom-0.0012))"
    )
    vf = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},"
        f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={width}x{height}:fps={fps},"
        f"format=yuv420p"
    )
    cmd = [
        str(ffmpeg),
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-vf",
        vf,
        "-t",
        f"{duration_seconds:.3f}",
        "-r",
        str(fps),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-an",
        str(output_path),
    ]
    _run_ffmpeg(cmd)
    return output_path


def concat_clips_with_transition(
    settings: Settings,
    *,
    clip_paths: list[Path],
    clip_durations: list[float],
    output_path: Path,
    transition_type: TransitionType = "fade",
    transition_duration: float = 0.4,
) -> Path:
    """Stitch scene MP4 clips with xfade transitions (or clean concat for 'cut' / 1 clip)."""
    if not clip_paths:
        raise ValueError("No scene clips provided.")
    ffmpeg = require_ffmpeg(settings)

    if len(clip_paths) == 1:
        output_path.write_bytes(clip_paths[0].read_bytes())
        return output_path

    if transition_type == "cut" or transition_duration <= 0.0:
        list_file = output_path.parent / f"{output_path.stem}_concat.txt"
        list_file.write_text(
            "\n".join(f"file '{str(p.resolve()).replace(chr(39), '')}'" for p in clip_paths),
            encoding="utf-8",
        )
        cmd = [
            str(ffmpeg),
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        _run_ffmpeg(cmd)
        return output_path

    # Chain xfade filters smoothly across all clips
    inputs: list[str] = []
    for p in clip_paths:
        inputs.extend(["-i", str(p)])

    filter_parts: list[str] = []
    prev_label = "[0:v]"
    offset = max(0.2, clip_durations[0] - transition_duration)

    for idx in range(1, len(clip_paths)):
        out_label = f"[v{idx}]"
        safe_trans = "fade" if transition_type not in {"fade", "dissolve", "wipeleft", "slideup"} else transition_type
        filter_parts.append(
            f"{prev_label}[{idx}:v]xfade=transition={safe_trans}:duration={transition_duration:.2f}:offset={offset:.2f}{out_label}"
        )
        prev_label = out_label
        if idx < len(clip_durations):
            offset += max(0.2, clip_durations[idx] - transition_duration)

    cmd = [
        str(ffmpeg),
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        prev_label,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        str(output_path),
    ]
    _run_ffmpeg(cmd)
    return output_path


def _escape_ffmpeg_filter_path(path: Path) -> str:
    # Escape Windows drive colon and backslashes for libass/subtitles filter
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:")


def finalize_mp4_export(
    settings: Settings,
    *,
    video_path: Path,
    output_path: Path,
    total_duration: float,
    voiceover_tracks: list[tuple[Path, float]],
    music_path: Optional[Path] = None,
    music_volume: float = 0.18,
    sfx_tracks: Optional[list[tuple[Path, float, float]]] = None,
    srt_path: Optional[Path] = None,
    animated_title: str = "",
    resolution: TargetResolution = "1080x1920",
) -> Path:
    """Mux voiceovers, looped music, SFX, optional captions & title text into final H.264/AAC MP4."""
    ffmpeg = require_ffmpeg(settings)
    width, height = RESOLUTION_MAP[resolution]

    inputs: list[str] = ["-i", str(video_path)]
    audio_filters: list[str] = []
    mix_labels: list[str] = []
    next_idx = 1

    # Voiceover clips placed at scene start offsets
    for vo_path, start_s in voiceover_tracks:
        if not vo_path.is_file():
            continue
        inputs.extend(["-i", str(vo_path)])
        delay_ms = max(0, int(round(start_s * 1000)))
        label = f"[vo{next_idx}]"
        audio_filters.append(f"[{next_idx}:a]adelay={delay_ms}|{delay_ms},volume=1.0{label}")
        mix_labels.append(label)
        next_idx += 1

    # Background music looped softly beneath narration
    if music_path and music_path.is_file():
        inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
        label = f"[mus{next_idx}]"
        audio_filters.append(
            f"[{next_idx}:a]atrim=0:{total_duration:.2f},asetpts=PTS-STARTPTS,volume={music_volume:.2f}{label}"
        )
        mix_labels.append(label)
        next_idx += 1

    # Optional SFX cues: (path, start_seconds, volume)
    for sfx_path, start_s, vol in sfx_tracks or []:
        if not sfx_path.is_file():
            continue
        inputs.extend(["-i", str(sfx_path)])
        delay_ms = max(0, int(round(start_s * 1000)))
        label = f"[sfx{next_idx}]"
        audio_filters.append(f"[{next_idx}:a]adelay={delay_ms}|{delay_ms},volume={vol:.2f}{label}")
        mix_labels.append(label)
        next_idx += 1

    # Silent audio fallback so every exported MP4 ALWAYS has a clean AAC audio track
    if not mix_labels:
        inputs.extend(["-f", "lavfi", "-t", f"{total_duration:.2f}", "-i", "anullsrc=r=44100:cl=stereo"])
        audio_filters.append(f"[{next_idx}:a]anull[aout]")
    else:
        amix_in = "".join(mix_labels)
        audio_filters.append(
            f"{amix_in}amix=inputs={len(mix_labels)}:duration=longest:dropout_transition=0,apad=whole_dur={total_duration:.2f}[aout]"
        )

    # Video filters: subtle burn-in captions + optional intro title
    vfilters: list[str] = []
    if srt_path and srt_path.is_file() and srt_path.read_text(encoding="utf-8").strip():
        esc = _escape_ffmpeg_filter_path(srt_path)
        margin_v = 180 if resolution == "1080x1920" else 68
        font_sz = 18 if resolution == "1080x1920" else 20
        vfilters.append(
            f"subtitles='{esc}':force_style='FontName=Arial,FontSize={font_sz},Bold=1,"
            f"PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Shadow=1,Alignment=2,MarginV={margin_v}'"
        )

    if animated_title.strip():
        safe_title = (
            animated_title.strip()
            .replace("\\", "")
            .replace("'", "")
            .replace(":", " -")
            .replace("%", "")
        )
        font_size = 58 if resolution == "1080x1920" else 64
        vfilters.append(
            f"drawtext=text='{safe_title}':fontcolor=white:fontsize={font_size}:"
            f"x=(w-text_w)/2:y=(h*0.12):box=1:boxcolor=black@0.55:boxborderw=18:"
            f"enable='between(t,0,3.2)'"
        )

    # Combine video + audio filter graphs cleanly
    fc_parts: list[str] = []
    if vfilters:
        fc_parts.append(f"[0:v]{','.join(vfilters)}[vout]")
        vmap = "[vout]"
    else:
        vmap = "0:v"
    fc_parts.extend(audio_filters)

    cmd = [
        str(ffmpeg),
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(fc_parts),
        "-map",
        vmap,
        "-map",
        "[aout]",
        "-t",
        f"{total_duration:.2f}",
        "-s",
        f"{width}x{height}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "22",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-movflags",
        "+faststart",
        str(output_path),
    ]
    _run_ffmpeg(cmd, timeout=240)
    return output_path
