---
title: ExteriorAI Renovation Backend
emoji: 🏠
colorFrom: yellow
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# ExteriorAI Renovation & Cost Estimation Backend

FastAPI backend serving:
- OpenCV + Gemini 3.8 Flash quality gatekeeper
- Hybrid Gemini + GroundingDINO-Tiny + SAM 2.1 Tiny exterior segmentation
- Depth Anything V2 Small perspective skew compensation & scale calibration
- Deterministic material quantity (BOQ) & cost estimation engine
- Two-tier visualization (instant CIELAB/perspective texture relighting + Cloudflare Workers AI `flux-2-klein` mask-locked rendering)

## Space Secrets (Environment Variables)
Configure in Hugging Face Space Settings -> Variables and secrets:
- `GEMINI_API_KEY` (Google AI Studio Free Tier)
- `CLOUDFLARE_ACCOUNT_ID` & `CLOUDFLARE_API_TOKEN` (Cloudflare Workers AI Free Tier)
- `NEXT_PUBLIC_SUPABASE_URL` & `NEXT_PUBLIC_SUPABASE_ANON_KEY` (Optional Supabase Free Tier)
- `CORS_ORIGINS` (`https://your-vercel-app.vercel.app,http://localhost:3000`)
