# Deployment

The frontend and backend deploy as separate services from this repository.

## Vercel frontend

1. Import the GitHub repository into Vercel.
2. Set **Root Directory** to `frontend` and keep the Next.js framework preset.
3. Set `NEXT_PUBLIC_API_URL` to the public HTTPS URL of the Render API, with no trailing slash (for example, `https://your-api.onrender.com`).
4. Deploy the project.

`frontend/vercel.json` declares the Next.js framework. The API URL is a Vercel environment variable because it depends on the Render service URL. Set it for Production (and Preview if previews should use the API), then redeploy after changing it.

## Render backend

Create a Blueprint from the repository using the root `render.yaml`. It creates a Python web service rooted at `backend`, installs FFmpeg, and mounts a persistent disk at `/var/data` for SQLite and generated media.

When Render asks for `CORS_ORIGINS`, enter the exact Vercel origin, such as `https://your-project.vercel.app`. Add any custom frontend domain as a comma-separated additional origin. Do not include paths or a trailing slash.

Add provider credentials in Render's environment settings if you want real cloud image, video, or script generation. With no keys, the configured providers use the project's mock or local fallback behavior.

## Readiness

The repository has deployment configuration for both services. It is **not production-ready until deployed and smoke-checked**: the frontend needs the actual Render URL, Render needs the actual Vercel origin, and provider credentials are optional for real cloud generation. The app currently uses SQLite and a single local media disk, so the Render Blueprint deliberately uses one paid instance with persistent storage; it is not configured for horizontal scaling. Verify health at `/api/health`, then exercise uploads, generation, playback, and MP4 export on the deployed URLs.
