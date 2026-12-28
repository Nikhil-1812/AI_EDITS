"""HyperFrames HTML/CSS motion-graphics composition builder (deterministic animated titles & captions)."""

from __future__ import annotations

import html
import shutil
from pathlib import Path

from app.core.config import PROJECT_ROOT, Settings
from app.models.editor import HyperFramesResult
from app.services import generation_service, style_service, whisper_service

TEMPLATES_DIR = PROJECT_ROOT / "hyperframes_templates"


def ensure_reusable_templates() -> None:
    """Create starter reusable HyperFrames templates inside hyperframes_templates/."""
    title_dir = TEMPLATES_DIR / "title_card"
    cap_dir = TEMPLATES_DIR / "captions_pop"
    lower_dir = TEMPLATES_DIR / "lower_third"
    for d in (title_dir, cap_dir, lower_dir):
        d.mkdir(parents=True, exist_ok=True)

    title_html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>HyperFrames Title Card</title>
  <style>
    body { margin:0; background:#070709; color:#f5f5f7; font-family:'Segoe UI',sans-serif; overflow:hidden; }
    .stage { width:100vw; height:100vh; display:flex; align-items:center; justify-content:center;
             background:radial-gradient(circle at 30% 25%, rgba(0,212,255,.28), transparent 55%), #070709; }
    h1 { font-size:7vw; letter-spacing:-.04em; animation:popIn .8s cubic-bezier(.22,1,.36,1) both; }
    @keyframes popIn { from { opacity:0; transform:translateY(36px) scale(.94); } to { opacity:1; transform:translateY(0) scale(1); } }
  </style>
</head>
<body><div class="stage"><h1>{{TITLE}}</h1></div></body>
</html>
"""
    if not (title_dir / "index.html").exists():
        (title_dir / "index.html").write_text(title_html, encoding="utf-8")


def generate_hyperframes_composition(
    settings: Settings,
    *,
    project_id: str,
    title: str,
    lower_third: str,
    resolution: str,
) -> HyperFramesResult:
    """Build a ready-to-render HyperFrames HTML/CSS motion-graphics project using the project's style palette."""
    ensure_reusable_templates()
    workspace = generation_service.get_workspace(settings.db_path, project_id)
    captions = whisper_service.get_project_captions(settings.db_path, project_id)

    c1, c2 = "#00d4ff", "#ff5c1a"
    if workspace.project.selected_style_id:
        try:
            style = style_service.get_style(settings.db_path, workspace.project.selected_style_id)
            if len(style.palette) >= 2:
                c1, c2 = style.palette[0], style.palette[1]
        except Exception:
            pass

    w, h = (1080, 1920) if resolution == "1080x1920" else (1920, 1080)
    total_dur = max(3.0, workspace.total_duration_seconds or 4.0)

    comp_dir = settings.working_dir / f"hyperframes_{project_id}"
    comp_dir.mkdir(parents=True, exist_ok=True)
    html_path = comp_dir / "index.html"

    cap_items_html = "\n".join(
        f'<div class="caption" style="--start:{c.start_seconds}s;--dur:{max(0.4, c.end_seconds - c.start_seconds):.2f}s">{html.escape(c.text)}</div>'
        for c in captions[:24]
    )

    safe_title = html.escape(title.strip() or workspace.project.title)
    safe_lower = html.escape(lower_third.strip() or f"{workspace.project.selected_style_name or 'AI Video Studio'}")

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width={w}, height={h}" />
  <title>{safe_title} — HyperFrames Composition</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: {w}px; height: {h}px; overflow: hidden;
      background: #070709; color: #f5f5f7;
      font-family: 'Segoe UI', system-ui, sans-serif;
    }}
    .canvas {{
      position: relative; width: {w}px; height: {h}px;
      background:
        radial-gradient(circle at 22% 18%, {c1}44, transparent 52%),
        radial-gradient(circle at 80% 78%, {c2}38, transparent 52%),
        #070709;
    }}
    .title-card {{
      position: absolute; top: 12%; left: 7%; right: 7%;
      animation: titleIn 0.7s cubic-bezier(.22,1,.36,1) both, titleOut 0.5s ease 2.8s forwards;
    }}
    .kicker {{
      display: inline-block; padding: 8px 18px; border-radius: 999px;
      background: {c1}22; border: 1px solid {c1}; color: {c1};
      font-size: 22px; letter-spacing: 0.18em; text-transform: uppercase;
      margin-bottom: 18px;
    }}
    h1 {{
      font-size: {76 if resolution == "1080x1920" else 84}px;
      line-height: 1.02; letter-spacing: -0.04em;
    }}
    .lower-third {{
      position: absolute; left: 7%; bottom: 20%;
      padding: 16px 26px; border-left: 6px solid {c2};
      background: rgba(10,10,14,0.82); backdrop-filter: blur(10px);
      font-size: 32px; font-weight: 600;
      animation: slideUp 0.6s ease 0.4s both;
    }}
    .captions {{
      position: absolute; left: 8%; right: 8%; bottom: 10%;
      text-align: center; height: 110px;
    }}
    .caption {{
      position: absolute; left: 0; right: 0; opacity: 0;
      font-size: 46px; font-weight: 800; line-height: 1.15;
      text-shadow: 0 6px 24px rgba(0,0,0,0.85);
      animation: capShow var(--dur) ease var(--start) forwards;
    }}
    @keyframes titleIn {{ from {{ opacity:0; transform:translateY(38px); }} to {{ opacity:1; transform:translateY(0); }} }}
    @keyframes titleOut {{ to {{ opacity:0; transform:translateY(-24px); }} }}
    @keyframes slideUp {{ from {{ opacity:0; transform:translateX(-28px); }} to {{ opacity:1; transform:translateX(0); }} }}
    @keyframes capShow {{
      0% {{ opacity:0; transform:scale(.94); }}
      10%, 88% {{ opacity:1; transform:scale(1); }}
      100% {{ opacity:0; transform:scale(1.02); }}
    }}
  </style>
</head>
<body>
  <div class="canvas" data-duration="{total_dur:.2f}" data-width="{w}" data-height="{h}">
    <div class="title-card">
      <div class="kicker">AI Video Studio</div>
      <h1>{safe_title}</h1>
    </div>
    <div class="lower-third">{safe_lower}</div>
    <div class="captions">{cap_items_html}</div>
  </div>
</body>
</html>
"""
    html_path.write_text(doc, encoding="utf-8")

    hf_cli = shutil.which("hyperframes") is not None
    ffmpeg_ok = settings.resolve_binary("ffmpeg", settings.ffmpeg_path) is not None
    render_cmd = f'npx.cmd hyperframes render --output "{comp_dir / "motion_overlay.mp4"}"'

    return HyperFramesResult(
        project_id=project_id,
        composition_dir=str(comp_dir),
        html_path=str(html_path),
        hyperframes_cli_found=hf_cli,
        ffmpeg_found=ffmpeg_ok,
        render_command=render_cmd,
        message=(
            "HyperFrames HTML/CSS motion composition generated and styled to your approved palette! "
            "Open index.html in a browser to preview, or render via HyperFrames CLI."
        ),
    )
