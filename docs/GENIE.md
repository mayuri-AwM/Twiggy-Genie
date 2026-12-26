# Running Genie

Start the API on `http://localhost:8000` from `backend/` and Vite on `http://localhost:5173` from `frontend/`. Apply migrations first. Configure `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, `LLM_MODEL`, and optionally `UNSPLASH_ACCESS_KEY` in `backend/.env`. `MCP_PUBLIC_URL` should point at this backend's `/mcp` endpoint (`http://localhost:8000/mcp` locally). `VITE_API_URL` is the local proxy target in `frontend/.env`. Match `FRONTEND_ORIGIN` to the exact Vite or Vercel origin.

## External MCP Clients

1. Call `POST /api/eval/token` with the JSON profile from [API_CONTRACT.md](API_CONTRACT.md).
2. Copy the returned `token` and pass it as `Authorization: Bearer <token>` in MCP Inspector or a client supporting custom headers.
3. Select **Streamable HTTP** and connect to `http://localhost:8000/mcp`.

The MCP server exposes **17 typed tools**: `search_restaurants`, `get_menu`, `set_order_preferences`, `add_to_cart`, `update_cart`, `swap_dish`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`, `build_meal_combo`, `add_combo`, `get_contextual_suggestions`, `create_group_order` and `view_group_cart`. See [API_CONTRACT.md](API_CONTRACT.md) for current inputs and outputs.

## Agent and Browser Walkthrough

1. Open `/` to view the landing page (with hero imagery, 3-step overview, and Indian demo contact footer), or go to `/register` or `/login` (aligned split-card auth forms).
2. After signing in, open **Overview** for local meal suggestions or **Group Orders** to share a restaurant cart. If prompted, set **Order preferences** (diet and optional budget cap) once before browsing **Explore** or chatting with **Genie**.
3. **Genie**: Discovers MCP tools over authenticated HTTP and sends the safe tool subset (`SAFE_TOOLS`, excluding place_order and cancel_order) to Gemini. Streams text deltas, tool start/result traces, dish cards, combo cards, and token usage via SSE. Persists tool traces with the conversation (sending the last 16 messages and up to 3 favorites from delivered orders). A `preview_order` call ends the turn; only an explicit user confirmation (`yes`, `confirm`, etc.) consumes the stored `confirmation_id` (and > ₹2,000 orders require a second confirmation).
4. **Explore**: Auto-loads compatible dishes in your delivery city, supports tokenized multi-word search, quick cuisine chips, partial-keyword fallback suggestions when an exact search misses, and per-restaurant menu browsing.
5. **Voice & Combos**: Clicking **Speak to order** starts continuous browser speech recognition (`en-IN`) with an animated listening panel and appends new dictation to existing composer text so you can pause and resume without losing words. Press **Send** explicitly. Genie automatically reads the final reply to a voice message aloud in supported browsers. Use **Stop speaking** to interrupt. Typed messages stay silent. Ask Genie for a meal combo to get same-restaurant options and add them atomically via **Add combo**.
6. **Cart & Live Tracking**: The sticky right column shows **Live cart** quantity controls, warnings, itemized preview, and an inline **Order placed** / **Order tracking** timeline card (`GET /api/orders/{order_id}/stream`).

## Automated Checks

From `backend/`:

```powershell
# Offline unit tests (11 passed, 9 DB tests skipped)
.\.venv\Scripts\python.exe -m pytest -v

# Full suite including Neon PostgreSQL integration tests (20 tests; writes roll back)
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -v
```

`tests/test_step4_6.py` covers authenticated MCP discovery (using `app.router.lifespan_context` with ASGI transport) and typed schemas, chat preview plus explicit confirmation streaming with a mocked Gemini client, and order-status SSE transitions. `test_images.py`, `test_catalogue_search.py`, and `test_order_preferences.py` cover dish image caching, tokenized search, and saved preferences across checkout.

From `frontend/`:

```powershell
npx.cmd playwright install chromium   # once
npm.cmd run build
npm.cmd run test:e2e
```

Playwright passes **5 tests** across `e2e.spec.js` and `ordering.spec.js`: landing/footer & auth navigation, unauthenticated `/dashboard` redirect, mobile viewport fit, aligned Login/Register cards on desktop & mobile, and the full mocked ordering + tracking timeline flow.

For live smoke checks against a running backend on port `8000`:

```powershell
.\.venv\Scripts\python.exe -m scripts.mcp_smoke http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m scripts.chat_smoke http://127.0.0.1:8000
```

(`chat_smoke` requires EVAL_API_KEY in the shell and on the backend. It consumes Gemini quota and creates one simulated order; `mcp_smoke` creates two evaluator users and one simulated order.)

## Public Deployment Check

After Render and Vercel are deployed, run from `backend/`:

```powershell
.\.venv\Scripts\python.exe -m scripts.deployment_smoke https://YOUR-API.onrender.com https://YOUR-APP.vercel.app
```

This checks public frontend delivery, backend `/health`, unauthenticated `/mcp` rejection (`401`), and the full `mcp_smoke` ordering flow.

## Gemini Quotas and Dish Images

- Genie reports HTTP `429` from Gemini as a rate-limit message. Published free-tier limits vary by model, project, and usage tier; inspect the active project in Google AI Studio.
- Dish thumbnails come from `POST /api/images/dishes`, which strips size/combo suffixes to normalize the 3,000 catalogue dishes into 47 base dish keys, caches results in Neon (`dish_images`), and falls back to `/images/food-illustration.svg` if `UNSPLASH_ACCESS_KEY` is unset or rate-limited.

## Artwork

The landing and auth pages use a locally served food photograph from [Unsplash](https://images.unsplash.com/photo-1512621776951-a57141f2eefd) along with custom Twiggy Genie logo/favicon assets in `frontend/public/images/`.
