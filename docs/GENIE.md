# Running Genie

Start the API on localhost:8000 from backend and Vite on localhost:5173 from frontend. Apply migrations first. Configure DATABASE_URL, JWT_SECRET, GEMINI_API_KEY and LLM_MODEL in the private backend environment. MCP_PUBLIC_URL should point at this backend's /mcp endpoint. VITE_API_URL is the API origin. Match FRONTEND_ORIGIN to the exact Vite origin.

## External clients

POST /api/eval/token with the JSON profile from API_CONTRACT.md. Use the resulting token for the Authorization bearer header in MCP Inspector or a client that supports manually configured headers. Select Streamable HTTP and connect to http://localhost:8000/mcp. Tool discovery supplies the current input and output schemas.

The MCP server exposes search_restaurants, get_menu, add_to_cart, update_cart, swap_dish, remove_from_cart, view_cart, preview_order, place_order, track_order, cancel_order, build_meal_combo and add_combo. See API_CONTRACT.md for current inputs and outputs.

## Agent and browser walkthrough

Register with your delivery profile or sign in. Explore supports direct menu search. Genie discovers tools via an authenticated HTTP MCP client and sends their schemas to Gemini. The chat streams text, tool calls, structured results and usage events. Tool results persist with the conversation. A preview ends the current turn. A new explicit confirmation consumes the stored ID for the same user and conversation. The model's offered tool list excludes place_order. Database locks protect placement against duplicate requests.

Genie receives the last 16 messages and up to three favorites from the user's delivered orders. Ask for a combo to receive same-restaurant options, then use Add combo to add both items atomically. The cart panel shows current items and quantity controls. Review order shows items, total and ETA. Confirm separately. Orders shows history and live tracking. Profile edits update delivery preferences. Dictation, where supported, fills editable text. Press Send to submit it. Speech recognition may use the browser vendor's speech service. Speak replies is optional.

## Automated checks

From backend, run `pytest` for unit tests. Set `RUN_DB_TESTS=1` and configure the test Neon DATABASE_URL to include the Neon integration tests, then run `pytest` again. The DB tests wrap test data in a transaction and roll it back. `tests/test_step4_6.py` covers authenticated MCP discovery and typed schemas, chat preview plus explicit confirmation streaming with a mocked Gemini client, and order-status SSE changes.

From frontend, run `npm run test:e2e`. Playwright starts Vite and checks landing-to-register/login navigation, the unauthenticated dashboard redirect, and the mobile layout. Install the browser once with `npx playwright install chromium`.

For a live Gemini check, run `python -m scripts.chat_smoke http://localhost:8000`. It consumes Gemini quota and places a simulated order. The MCP smoke check also creates evaluator users and an order.

## Public deployment check

After Render and Vercel are deployed and their origins are known, run from backend:

```powershell
python -m scripts.deployment_smoke https://YOUR-API.onrender.com https://YOUR-APP.vercel.app
```

This checks public frontend delivery, backend health, unauthenticated MCP rejection, then calls the authenticated MCP smoke flow. It creates evaluator users and a simulated order. For live public Gemini streaming, separately run the chat smoke script against the public API; this consumes Gemini quota. A local passing check does not establish public deployment availability.

## Gemini quotas and project access

Genie's live request code reports 429 as a request-limit response. Google calculates rate limits by model, project and usage tier, and says published limits are not guaranteed; inspect the active project in AI Studio's Rate limits dashboard. A public documentation page cannot reveal the quota or free-tier eligibility of the private project behind GEMINI_API_KEY. Do not record API keys or project secrets in test output. See Google's [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) and [pricing](https://ai.google.dev/gemini-api/docs/pricing) pages for current policy. The API contract intentionally avoids pinning changing RPM, TPM, RPD or pricing values.

## Artwork

The landing page uses a locally served food photograph from [Unsplash](https://images.unsplash.com/photo-1512621776951-a57141f2eefd). The layout, typography and colors are specific to Twiggy Genie.
