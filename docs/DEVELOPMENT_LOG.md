# Development log

## Step 0

Used the existing checkout and isolated Python 3.13 environment. Added FastAPI settings and health route, a React connection check and setup instructions. Kept credentials optional for local startup.

## Step 1

Connected to Neon and applied versioned SQL migrations. Added schema, reflected SQLAlchemy ORM mappings, repeatable seed and verification commands. Compared every catalogue field to official JSON after two successful seed runs. Dataset spice levels include zero despite README range 1–5. Added migration `002_allow_zero_spice.sql` and preserved source values.

## Step 2

Added Argon2id login, signed access tokens, profile endpoints, and public evaluator provisioning. Provisioning uses one transaction. Added persistent rate limits (`auth_rate_limits`) and two-decimal profile budgets. Integration tests run with temporary users and roll back their writes.

## Step 3

Added catalogue search and menus, single-restaurant carts, safe edits, caps, snapshots, high-value confirmation, order history, tracking, and cancellation. Database locks and transactions cover confirmation consumption and order creation. The simulator test uses the database wall clock and order creation uses the placement statement timestamp.

## Steps 4–6

Implemented the authenticated remote MCP server at `/mcp` (`mcp_server.py`, `mcp_models.py`, `mcp_client.py`) with 14 typed tools, the Gemini streaming agent loop (`chat.py`) with SSE tool traces and explicit confirmation gating, live order-status SSE tracking, delivered-order favorites memory, continuous Web Speech dictation, and the atomic Meal Combo Builder. Added migrations `004` (`chat_turn`), `006` (`order_preferences`), and `007` (`require_order_preferences`).

## UI, Search, and Dish Images Polish

- Fixed ASGI lifespan initialization in `tests/test_step4_6.py` (`app.router.lifespan_context`) and isolated the offline SSE tracking unit test from live DB calls.
- Fixed UTF-8 mojibake in `dashboard.jsx`, switched body font to Poppins (keeping Georgia serif headings), bumped root font size to `17px`, added card borders across dashboard panels, and moved order-placed confirmation + live timeline into the sticky sidebar.
- Improved voice dictation to use `continuous = true` and append to existing textarea content across repeated clicks, accompanied by an animated listening panel.
- Added authenticated Unsplash dish image proxy (`images_api.py`, migration `005_image_cache.sql`) normalizing 3,000 dishes to 47 cached base dish keys with fallback queries.
- Updated `catalogue.py` to support tokenized multi-word search and enhanced Explore with auto-browsing, cuisine filter chips, and partial-keyword fallback suggestions.
- Added the Indian contact footer to the landing page, replaced the header/footer brand mark and favicon with cropped transparent `logo.png` / `favicon.png` assets, and styled Login/Register as aligned split cards.
