# Implementation checkpoints

Work in order. Each step depends on the preceding checkpoint.

0. **Foundation (Done)** — FastAPI `/health`, Pydantic config, React + Vite + Tailwind scaffold, Neon connectivity.
1. **Data (Done)** — PostgreSQL schema migrations, repeatable upsert seed, verification of 120 restaurants, 3,000 dishes, 9 closed restaurants, 40 intents, and original IDs (`R001` -> `D0001`).
2. **M1 (Done)** — Argon2id signup/login, signed JWTs, profile reads/edits, persistent rate limits, and isolated `POST /api/eval/token`.
3. **M2 & M5 (Done)** — Tokenized menu search, Haversine ETA, per-order preferences, single-restaurant cart, safe swaps, closed-restaurant/diet/allergen rejections, 5-minute confirmation previews, > INR 2,000 step-up challenge, atomic placement, and order simulator + cancellation.
4. **M3 (Done)** — Remote authenticated Streamable HTTP `/mcp` server exposing 17 typed tools with per-token isolation and live `scripts.mcp_smoke` verification.
5. **M4 (Done)** — Gemini agent loop over `/mcp` (`SAFE_TOOLS` excluding `place_order`), multi-turn edits/clarification, explicit confirmation gate, and live `scripts.chat_smoke` verification.
6. **Web & Extras (Done)** — Streaming SSE chat + tool trace (`G1`), delivered favorites memory (`G2`), live SSE order timeline (`G3`), continuous Web Speech dictation + speech synthesis, atomic Meal Combo Builder, Unsplash cached dish thumbnails, aligned Login/Register cards, TwiggyGenie logo/favicon, and Indian landing footer.
7. **M6 (Implemented, review required)** — Automated batch evaluation script (`evals/run_evals.py`) executing 25+ intents from `data/intents.json` with latency, violation, tool-call, and cost metrics.
8. **Release (Ready for deploy)** — `render.yaml`, `frontend/vercel.json`, and `scripts.deployment_smoke` are ready; verify public Render/Vercel/Neon URLs once deployed.
