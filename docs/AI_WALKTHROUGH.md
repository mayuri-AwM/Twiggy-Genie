# Walkthrough

## Step 0

Start the backend (`uvicorn`) and frontend (`vite`) using [README.md](../README.md). `GET /health` checks process liveness (`{"status": "ok"}`), while `/api/*` responses include `Cache-Control: no-store` and CORS restricts browser origins to `FRONTEND_ORIGIN`.

## Step 1

Explain how foreign keys preserve restaurant relationships, unique IDs make seeding repeatable, and transactions roll back a failed import. The first import revealed spice level zero in the actual data; migration `002_allow_zero_spice.sql` corrected the constraint. Seed verification compares every field against JSON rather than relying only on counts.

## Step 2

A signup creates a user, profile, and cart together in one transaction. Argon2id hashes the password before storage. Login verifies that hash and issues a signed one-hour JWT in an HttpOnly browser cookie or an external bearer response (`sub`, `iss`, `aud`, `exp`). Authentication verifies session revocation, the token signature and claims on both REST endpoints and `/mcp`. Trusted evaluators supply X-Eval-Key to `POST /api/eval/token` and receive an isolated profile and empty cart. Profile changes increment `profiles.version` and expire pending previews.

## Step 3

Search uses tokenized multi-word matching, straight-line Haversine travel at 20 km/h (rounded up) plus dish `prep_minutes`, and single-restaurant cart locking. Each cart write locks profile and cart before validating items. Five-minute previews bind owner, cart version, profile version, and exact snapshot hash. Placement locks preview and cart, rechecks prices and constraints, consumes `confirmation_id` once, creates the order, and clears the cart. Totals over INR 2,000 return `CONFIRM_AGAIN` with a stage-2 confirmation ID requiring a fresh explicit confirmation.

Order tracking advances through `PLACED` -> `ACCEPTED` -> `PREPARING` -> `OUT_FOR_DELIVERY` -> `DELIVERED` every 15 seconds using persisted statement timestamps. Cancellation is permitted before `OUT_FOR_DELIVERY` (45 seconds).

## Steps 4–6 (MCP, Genie Agent, and Web App)

- **Why MCP differs from REST**: `/mcp` exposes typed, self-describing tool schemas via Streamable HTTP (`list_tools` / `call_tool`), so both external assistants (MCP Inspector, Cursor) and Genie's own `mcp_client.py` discover and invoke the same 14 commerce tools without duplicating business logic.
- **Per-user isolation**: The ASGI wrapper `authenticated_transport` verifies the bearer token per HTTP request and stores the resolved UUID in a `ContextVar` (`owner_context`). Models never pass `user_id` as a tool parameter.
- **Safety & explicit confirmation**: `chat.py` excludes `place_order` from Gemini's `SAFE_TOOLS` declarations. Calling `preview_order` ends the model loop and stores `pending_preview_id` on the conversation; only a subsequent turn whose text matches an explicit confirmation (`YES`) triggers `place_order` for that owned preview.
- **Dish images & search UX**: `images_api.py` normalizes variant suffixes (`(Regular)`, `(Special)`, `(Combo)`, `(Large)`) to 47 base dish keys cached in Neon (`dish_images`), preventing Unsplash demo rate-limit exhaustion while keeping API keys server-side.
