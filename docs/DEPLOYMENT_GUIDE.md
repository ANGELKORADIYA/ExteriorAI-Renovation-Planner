# Zero-Cost Deployment Guide ($0/month)

Follow these steps to take the locally tested prototype live on zero-cost public URLs.

---

## 1. Create Free API Keys (No Credit Card Required)
1. **Google Gemini API (`GEMINI_API_KEY`):**
   - Create a free API key at [Google AI Studio](https://aistudio.google.com/apikey) (uses `gemini-3.8-flash` + `gemini-3.5-flash-lite` free tier).
2. **Cloudflare Workers AI (`CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN`):**
   - Sign in at Cloudflare Dashboard → **AI** → **Workers AI** → **Use REST API** → copy your Account ID and generate a Workers AI Read/Edit token (`10,000 neurons/day` free).
3. **Optional — Supabase (`NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY`):**
   - Create a free project at Supabase and run [supabase_schema.sql](file:///a:/Coding/E2M%20Assesment/docs/supabase_schema.sql) in the SQL Editor. *(App works without Supabase using local JSON + `localStorage`.)*

---

## 2. Deploy Backend to Hugging Face Spaces (Free CPU Docker: 16 GB RAM)
1. Login via Hugging Face CLI:
   ```powershell
   hf auth login
   ```
2. Create a Docker Space (CPU Basic 16 GB RAM, Free) on Hugging Face, e.g. `<username>/exterior-renovation-api`, and push the `backend/` folder (`Dockerfile`, `README.md`, `requirements.txt`, `app/`):
   ```powershell
   hf upload <username>/exterior-renovation-api ./backend . --repo-type=space
   ```
3. In the Space **Settings → Variables and secrets**, add:
   - `GEMINI_API_KEY`
   - `CLOUDFLARE_ACCOUNT_ID`
   - `CLOUDFLARE_API_TOKEN`
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app,http://localhost:3000`
   - *(Optional)* `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`
4. Verify your live backend URL: `https://<username>-exterior-renovation-api.hf.space/api/health`

---

## 3. Deploy Frontend to Vercel Hobby (Free)
1. Login via Vercel CLI:
   ```powershell
   vercel login
   ```
2. Deploy from `frontend/`:
   ```powershell
   cd frontend
   vercel --prod
   ```
3. Set Environment Variable in Vercel Project Settings (and redeploy):
   - `NEXT_PUBLIC_API_URL` = `https://<username>-exterior-renovation-api.hf.space`
