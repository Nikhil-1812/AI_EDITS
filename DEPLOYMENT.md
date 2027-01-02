# Free-Tier Deployment Guide (Vercel + Render)

Your app splits cleanly into two **100% free** cloud services:
- **Frontend (Next.js):** Vercel Hobby (Free) — already live at `https://ai-edits-ebon.vercel.app`
- **Backend (FastAPI + FFmpeg + Edge TTS):** Render Free Web Service (Docker)

## Important Free-Tier Limits (Honest Summary)
1. **Sleep on idle:** Render Free puts the backend to sleep after ~15 minutes of inactivity. The first request after sleep takes ~30–60 seconds to wake up.
2. **Temporary storage:** Render Free has **no persistent disk** — `/tmp/ai_studio_data` resets whenever Render restarts/redeploys. All 30 built-in styles and looping MP4 reference clips regenerate automatically on demand, so the app always works cleanly! (For permanent exports and large projects, keep using your local Windows studio.)
3. **512 MB RAM:** `backend/Dockerfile` uses `requirements-render.txt` (skips heavy `faster-whisper` so it fits comfortably under 512 MB). On Render Free, use **Auto-Create from Script** for captions; real Whisper CPU transcription works in your local Windows app.

---

## Step 1 — Deploy the Free Backend on Render (2 minutes)

1. Go to **https://dashboard.render.com** and sign in with GitHub.
2. Click **New +** → **Blueprint**.
3. Pick your repository: **`Nikhil-1812/AI_EDITS`**.
4. Render reads `render.yaml` automatically (`plan: free`, `runtime: docker`, FFmpeg included).
5. Click **Apply** and wait ~3–5 minutes for the Docker build to finish.
6. Copy your new public Render URL (it looks like `https://ai-video-studio-api-xxxx.onrender.com`).
7. Verify it works by opening: `https://<your-render-url>/api/health` (you should see `"status": "ok"`).

*(Optional: in Render → **Environment**, add free `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN` or `GEMINI_API_KEY` for real cloud AI images/scripts.)*

---

## Step 2 — Connect Your Live Vercel Frontend to Render (1 minute)

Right now `https://ai-edits-ebon.vercel.app` is live, **but** it still defaults to `http://localhost:8000` until you set this variable:

1. Go to **https://vercel.com/dashboard** → open your **`ai-edits`** project.
2. Open **Settings** → **Environment Variables**.
3. Add a new variable:
   - **Key:** `NEXT_PUBLIC_API_URL`
   - **Value:** `https://<your-render-url>` *(no trailing slash!)*
   - **Environment:** check **Production** (and Preview if you want).
4. Click **Save**.
5. Open **Deployments** → click the **⋯** menu on the latest deployment → **Redeploy**.

Once redeployed, open **https://ai-edits-ebon.vercel.app** — the top-right status pill will turn green **`API LIVE`**!
