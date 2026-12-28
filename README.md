# AI Video Studio (`STUDIO//`)

Your complete personal AI Video Studio — built to run light on Windows 11 with Intel UHD integrated graphics, keeping **all tools, caches, `.venv`, and exports off `C:\`**.

## What's Inside (All 6 Phases Complete)

| Page | Module | What You Can Do |
| :--- | :--- | :--- |
| **`/`** | Overview & System Health | Check FastAPI, SQLite, FFmpeg, disk space, and free vs. paid AI provider readiness |
| **`/styles`** | Style Library (30+ & Custom) | Browse 30 built-in art styles, pin favorites, test live prompts, remix presets, add/edit/delete custom styles |
| **`/previews`** | Style Previews & Approval Gate | Compare 2–6 styles side-by-side on the same subject, cache previews automatically, toggle animated loops, regenerate with fresh seeds, and **approve a style to unlock video generation** |
| **`/generator`** | AI Generation Studio | Plan scripts into scenes (`Local Script Planner` or Gemini), generate immutable Text-to-Image originals, and animate scene-by-scene clips (`Local Motion Fallback` or plug-in paid APIs) |
| **`/editor`** | Multi-Track Timeline Editor | Generate free **Edge TTS** voiceovers, auto-create or **faster-whisper** CPU captions (`.SRT` export), upload background music/SFX, pick transitions, and build **HyperFrames** HTML/CSS motion compositions |
| **`/exports`** | MP4 Export Studio | Render real **MP4 (`1080×1920` vertical or `1920×1080` landscape, H.264 + AAC)** via FFmpeg with live progress tracking, inline video playback, and download history |

## How to Run

```powershell
powershell -ExecutionPolicy Bypass -File e:\AI_video_generator\scripts\start_dev.ps1
```

Then open **http://localhost:3000** (API docs: **http://localhost:8000/docs**).

*(If port 3000 or 8000 is already in use, stop old servers first:)*
```powershell
Get-NetTCPConnection -LocalPort 3000,8000 -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }
```

## Optional: Plug In Free Cloud AI Keys

Open `e:\AI_video_generator\backend\.env` (never share or commit it!) and fill in whichever free accounts you want:
- **Cloudflare Workers AI** (`CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`) — **10,000 free Neurons/day** for real FLUX.1 schnell images (no credit card).
- **Google AI Studio / Gemini** (`GEMINI_API_KEY`) — free rate-limited tier for smarter script-to-video planning.
- **Pollinations.ai** (`POLLINATIONS_API_KEY`) — optional image adapter.
- **Runway / fal.ai / Replicate** — optional trial/pay-as-you-go video adapters.

## Safety Rules Built In
- Original images, uploads, and voiceovers live in `storage/originals/` and are **never overwritten**.
- Final video generation and MP4 export stay **locked (`HTTP 409`)** until you explicitly approve a style preview.
- Portable FFmpeg lives at `E:\tools\ffmpeg\bin\` and caches stay under `E:\AI_video_generator\.cache\`.

## Run All Tests

```powershell
cd e:\AI_video_generator\backend
.\.venv\Scripts\python.exe -m pytest -v
```
