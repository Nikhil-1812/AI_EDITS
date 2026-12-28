# AI Video Studio (`STUDIO//`) — Complete Beginner Usage Guide

Your personal AI Video Studio is **completely ready to use** on your computer. All 6 phases are built, tested (`20/20` automated backend tests passing + clean production frontend build), and **portable FFmpeg, Edge TTS, and `faster-whisper` are already installed off your `C:\` drive**.

---

## 1. What Works Right Now (Out of the Box, $0 Cost)

| Feature | Status | Notes |
| :--- | :--- | :--- |
| **30+ Style Library & Custom Styles** | Ready | Browse, search, pin favorites, test live prompts, remix, create/edit/delete custom styles |
| **Style Previews, Caching & Side-by-Side Compare** | Ready | Uses free Local Mock Provider by default; loops & caching work offline |
| **Strict Style Approval Gate** | Ready | Blocks final video & MP4 export until you approve a style |
| **Script-to-Video Planner & Scene Generator** | Ready | Works offline via Local Script Planner; animates images locally |
| **Edge TTS Neural Voiceovers** | Ready | Free Microsoft Edge voices (requires internet when generating audio) |
| **Captions (`faster-whisper` CPU + Script SRT)** | Ready | Instant script captions or real speech-synced transcription on CPU |
| **Background Music & SFX Uploads** | Ready | Upload MP3/WAV/M4A/OGG/AAC safely (originals never overwritten) |
| **HyperFrames Motion Compositions** | Ready | Generates styled HTML/CSS animated title/lower-third/caption files |
| **MP4 Export (`1080×1920` & `1920×1080`, H.264 + AAC)** | Ready | Real FFmpeg rendering with transitions, audio mixing, burned captions & download history |

### Optional Upgrades (Whenever You Want)
- **Real AI Images (Free daily quota):** Add a free **Cloudflare Workers AI** account ID + token (`CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`) to `e:\AI_video_generator\backend\.env` for **10,000 free Neurons/day** (`FLUX.1 schnell`, no credit card).
- **Smarter AI Scripts (Free rate-limited):** Add a free **Google AI Studio** key (`GEMINI_API_KEY`) to `e:\AI_video_generator\backend\.env`.
- **Real Cloud AI Video Clips (Trial/Paid):** Runway, fal.ai, and Replicate are optional paid adapters. Until you add them, the built-in **Local Motion Fallback + FFmpeg Ken Burns** gives unlimited free animated video clips.
- **Rendering HyperFrames HTML to MP4:** The app generates `index.html` under `storage/working/hyperframes_<project_id>/` (open it in Chrome to preview immediately). To render it via HyperFrames' CLI later, you can run the `npx.cmd hyperframes render` command printed inside the Editor.

---

## 2. How to Access the App Anytime

### Starting the Studio
1. Open **PowerShell** (Start menu → type `PowerShell`).
2. Paste and press **Enter**:
   ```powershell
   powershell -ExecutionPolicy Bypass -File e:\AI_video_generator\scripts\start_dev.ps1
   ```
3. Wait **5–10 seconds** for two new black/blue PowerShell windows to finish starting (**keep both open while using the studio**).
4. Open your browser to: **http://localhost:3000**

*(Optional API docs for developers: **http://localhost:8000/docs**)*

### Stopping the Studio
- Close both PowerShell windows (or press **`Ctrl + C`** in each).
- All your projects, styles, cached previews, audio, and exported videos stay saved automatically in `e:\AI_video_generator\storage\`.

### If You Ever See `EADDRINUSE: address already in use :::3000`
It just means an old server window is still open. Run this to close old servers, then start again:
```powershell
Get-NetTCPConnection -LocalPort 3000,8000 -ErrorAction SilentlyContinue |
  Select-Object -ExpandProperty OwningProcess -Unique |
  ForEach-Object { Stop-Process -Id $_ -Force }
```

---

## 3. Step-by-Step: How to Make a Video (From Idea → MP4)

### Step 1 — Check Health (`http://localhost:3000`)
Verify **API LIVE** (green dot in top right), **SQLite Ready**, and your drive space.

### Step 2 — Choose or Create a Style (`/styles`)
- Browse the **30 built-in styles** (Claymation, Anime, Cyberpunk, Film Noir, etc.).
- Click **Search** or **Category pills** to filter, and click the **star icon** to pin favorites.
- Click any card to open the **Recipe Inspector** → test a subject in **Live Prompt Test**.
- Click **`+ New Style`** (top right) to invent your own style, or click **`Remix`** on any core preset to customize a copy.

### Step 3 — Compare Previews & Approve a Look (`/previews`)
1. Enter a **Shared Comparison Subject** (e.g., `"a cozy coffee shop at golden hour"`).
2. Pick **2 to 6 styles** (or click a quick pack like *Cinematic Showdown*).
3. Choose Provider (`Local Mock Provider` for free testing, or `Cloudflare Workers AI` after adding keys).
4. Turn **Animated Preview Loops ON** if you want to see gentle motion.
5. Click **`Generate Side-by-Side`**. *(Re-running the same combo uses instant **`CACHE HIT`** results so you don't waste quota!)*
6. Click **`Approve Style`** on your favorite look. This creates/unlocks your project and **unlocks final video & MP4 export**.

### Step 4 — Plan Script & Generate Scenes (`/generator`)
1. Select your approved project at the top (verify the green **`Approved: <Style>`** badge).
2. Type your **Video Idea** (1 sentence or a few short lines) and pick how many scenes (`2–8`).
3. Click **`1. Plan Script Scenes`** — breaks your idea into scenes with narration & visual prompts.
4. Click **`2. Generate All Scenes`** — creates immutable images (`storage/originals/`) and motion clips for every scene.
5. You can also switch to the **Text-to-Image** tab anytime for standalone images!

### Step 5 — Add Voice, Captions, Music & Motion (`/editor`)
1. Select your project.
2. **Voice (Edge TTS) tab:** Choose a neural voice (e.g., *Andrew*, *Aria*, *Prabhat*, *Neerja*) → click **`Generate All Scene Voiceovers`**. Play them right inline!
3. **Captions (Whisper) tab:**
   - Click **`Auto-Create from Script`** for instant timed captions, **OR**
   - Click **`Sync Latest VO (Whisper CPU)`** to run real speech-to-text transcription on CPU.
   - Edit any caption text inline and click **`Save Caption Edits`**, or download **`.SRT`**.
4. **Music & SFX tab:** Upload your own royalty-free MP3/WAV tracks and adjust music ducking volume (`15–25%` is great behind speech).
5. **Motion & HyperFrames tab:** Pick output resolution (`1080×1920` Vertical or `1920×1080` Landscape), transition (`Crossfade`, `Dissolve`, `Wipe Left`, `Slide Up`, or `Hard Cut`), intro title, and click **`Build HyperFrames Composition`** (optional HTML motion overlay).
6. Click **`Save Timeline`** in the top right!

### Step 6 — Export & Download MP4 (`/exports`)
1. Select your project (must have an approved style).
2. Choose **`1080×1920` (Vertical / Reels / Shorts)** or **`1920×1080` (Landscape / YouTube)**.
3. Choose transition, FPS (`24` or `30`), **Burn Captions**, and **Intro Title Card**.
4. Click **`Render & Export MP4`**.
5. Watch the live progress bar reach **`100%`**, preview your video directly on the page, and click **`Download MP4`**!

---

## 4. Where All Your Files Are Stored

- **App code:** `e:\AI_video_generator\`
- **SQLite database:** `e:\AI_video_generator\storage\ai_studio.db`
- **Original images, voiceovers & music (NEVER overwritten):** `e:\AI_video_generator\storage\originals\`
- **Cached style previews:** `e:\AI_video_generator\storage\cache\style_previews\`
- **Temporary working files & HyperFrames compositions:** `e:\AI_video_generator\storage\working\`
- **Final exported MP4 videos:** `e:\AI_video_generator\storage\exports\`
- **API keys (keep private!):** `e:\AI_video_generator\backend\.env`
- **Portable FFmpeg:** `E:\tools\ffmpeg\bin\`
- **Caches (kept off `C:\`):** `e:\AI_video_generator\.cache\`

> **Tip for saving even more space later:** If `E:\` ever fills up from lots of MP4 exports, change `STORAGE_DIR=F:\AI_video_studio_data` inside `e:\AI_video_generator\backend\.env` and restart!
