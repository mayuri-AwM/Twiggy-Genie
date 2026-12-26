# Twiggy Genie architecture

## System Overview

Twiggy Genie is a modular monolith built with **FastAPI**, **React + Vite + Tailwind CSS**, **Neon PostgreSQL**, the **official MCP Python SDK**, and **Google Gemini**. One backend deployment serves:

1. **REST API (`/api/*`)** for authentication, profiles, catalogue search, carts, order lifecycle, dish image lookup, and SSE chat/tracking streams.
2. **Remote MCP Server (`/mcp`)** over authenticated Streamable HTTP (`stateless_http=True`, `json_response=True`).
3. **Genie AI Agent (`app/chat.py`)**, which acts as a real HTTP MCP client against `/mcp` using the caller's bearer token rather than bypassing MCP or touching the database directly with LLM outputs.

## Request & Data Flow

```text
React SPA (Vercel / Vite)
  ├── REST + SSE (/api/*) ──▶ FastAPI Routers ──▶ Shared Python Services
  │                                                   │
  └── Genie Chat (/api/chat/stream)                   ▼
        └── Gemini API (function calling)      Neon PostgreSQL
              └── HTTP MCP Client (/mcp) ──▶ MCPServer (17 typed tools)
```

Both REST handlers (`auth_api.py`, `commerce_api.py`) and MCP tools (`mcp_server.py`) call the exact same Python service layer (`catalogue.py`, `commerce.py`) inside PostgreSQL transactions so business rules cannot drift between the UI and external MCP clients.

## Core Modules & Responsibilities

| Module | Responsibility |
|---|---|
| `app/main.py` | Configures CORS, `/health`, `RequestValidationError` sanitization, `Cache-Control: no-store` on `/api/*`, REST routers, and mounts `authenticated_transport` at root so `/mcp` resolves cleanly with MCP lifespan management. |
| `app/security.py` & `app/auth_api.py` | Argon2id password hashing, 1-hour HS256 JWT creation/verification (`sub`, `iss`, `aud`, `exp`), HttpOnly browser sessions, logout revocation and persistent PostgreSQL fixed-window rate limits (`auth_rate_limits`), signup/login/profile routes, and rate-limited `POST /api/eval/token` with separate public and trusted accounts. |
| `app/catalogue.py` | Tokenized multi-word search across open city restaurants, dietary rules (`veg`, `jain`, `eggetarian`, `nonveg`), normalized allergen checks, spice/price/ETA filtering, Haversine travel time (20 km/h rounded up + dish prep time), variant grouping within each restaurant, and exclusion of untrusted restaurant descriptions. |
| `app/commerce.py` & `app/commerce_api.py` | Transactional `Cart` with row locking (`profiles FOR SHARE` -> `carts FOR UPDATE` -> `order_previews FOR UPDATE`), saved diet and budget preferences (`ORDER_PREFERENCES_REQUIRED`), single-restaurant cart enforcement, atomic swaps, 5-minute single-use `confirmation_id` snapshots, > INR 2,000 `CONFIRM_AGAIN` step-up flow, and timestamp-derived order simulator (`PLACED` -> `ACCEPTED` -> `PREPARING` -> `OUT_FOR_DELIVERY` -> `DELIVERED` at 15 s intervals, cancellable before `OUT_FOR_DELIVERY`). |
| `app/mcp_server.py` & `app/mcp_client.py` | Exposes 17 typed MCP tools validated by Pydantic response models. Extracts `owner` from the `Authorization: Bearer <token>` header into a request-scoped `ContextVar` (`owner_context`) rather than accepting `user_id` from tool arguments. |
| `app/chat.py` | Concurrent-turn lease lock (`conversations.turn_id`, `busy_until`), loads last 16 messages and top 3 delivered favorites, enforces `SAFE_TOOLS` (omitting `place_order` from Gemini declarations), interrupts turns after `preview_order`, and calls `place_order` only on an explicit confirmation turn. |
| `app/images_api.py` | Authenticated `POST /api/images/dishes` endpoint that normalizes variant names to base dish keys (47 unique keys for 3,000 dishes), checks memory + `dish_images` PostgreSQL cache, and fetches missing photos from Unsplash server-side. |
| `frontend/src/*` | Landing page with Indian contact footer, aligned split-card Login/Register pages, and workspace dashboard (`Genie`, `Explore`, `Orders`, `Profile`, sticky `Live cart` + inline `Order placed` / `TrackingTimeline`), plus continuous Web Speech API dictation and speech synthesis. |

## Security & Guardrails

- **Code-enforced invariants**: Diet, allergen, closed-restaurant, ownership (`user_id`), and budget rules live in Python/SQL transactions; Gemini never receives database credentials or raw SQL access.
- **Confirmation gating**: Gemini cannot invoke `place_order` directly; `preview_order` ends the turn and stores `pending_preview_id` on the conversation until the user sends an explicit confirmation (`yes`, `confirm`, etc.).
- **Prompt injection defense**: Restaurant `description` text from the catalogue is stored in PostgreSQL but never included in search/menu tool outputs or Gemini context.
- **Secrets isolation**: `DATABASE_URL`, `JWT_SECRET`, `GEMINI_API_KEY`, and `UNSPLASH_ACCESS_KEY` stay strictly in `backend/.env`.

## Dashboard extensions

`app/groups` holds request models, REST handlers and the shared cart service. Group writes lock the group row and check the submitted revision for item edits. A domain-separated HMAC over the group UUID yields a stable invitation using the existing signing key. Only a digest and expiry are stored. The URL fragment carries the token. Repeat requests preserve the active expiry. A host can reactivate the same URL for two hours after expiry. Closing or placing the order disables the invitation. The browser removes the fragment and preserves a pending invitation across login until explicit acceptance. Group SSE sends changes and periodically reconnects to renew authentication.

The host uses the existing preview and order tables. A group snapshot binds its ID, revision, quantities, member allocations and prices. Checkout recalculates member constraints and compares that snapshot before consuming a confirmation. Personal checkout and group checkout use separate snapshot formats. Group purchases do not change personal favorites.

`app/suggestions` ranks eligible dishes using Indian local time, city weather and personal order history. The sidebar lives in `frontend/src/components`, with Overview and Group Orders in `frontend/src/pages`. The three additional MCP tools reuse these services. Invitation management and final group confirmation stay in the authenticated web flow.
