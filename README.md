# Twiggy Genie

An AI-powered food-ordering web application and authenticated remote MCP server backed by Neon PostgreSQL and Google Gemini. Users can discover dishes, customize carts, build meal combos, dictate requests by voice, review itemized previews, explicitly confirm orders, and track live delivery progress—while external MCP clients invoke the same guarded commerce tools over Streamable HTTP.

## Key Capabilities

- **Authentication & Evaluator Tokens (`M1`)**: Argon2id signup/login with 1-hour HS256 bearer tokens, delivery profiles (city, address, coordinates, diet, normalized allergens, default budget), persistent DB rate limits, and isolated `POST /api/eval/token` provisioning.
- **Guarded Commerce (`M2`, `M5`)**: Tokenized multi-word search across open restaurants in the delivery city, saved diet and budget preferences (`ORDER_PREFERENCES_REQUIRED`), variant-grouped dish cards with restaurant selector, server-calculated totals and Haversine ETAs (20 km/h + max prep time), multi-restaurant personal carts with separate orders per restaurant, atomic swaps, closed-restaurant/diet/allergen rejections, 5-minute single-use `confirmation_id` previews, > ₹2,000 step-up confirmation (`CONFIRM_AGAIN`), and timestamp-derived order tracking + cancellation.
- **Remote MCP Server (`M3`)**: Mounted at `/mcp` using the official MCP Python SDK (`stateless_http=True`, `json_response=True`) with per-request `Authorization: Bearer <token>` isolation and 17 typed Pydantic tools (the 8 mandatory ordering tools plus `set_order_preferences`, `update_cart`, `swap_dish`, `remove_from_cart`, `build_meal_combo`, `add_combo`, `get_contextual_suggestions`, `create_group_order` and `view_group_cart`).
- **Genie AI Agent (`M4`, `G1`–`G3`)**: Streams responses over `POST /api/chat/stream` (`text/event-stream`), discovers tools through the live `/mcp` HTTP client, excludes `place_order` from the LLM tool list until explicit user confirmation (`yes`), reads the last 16 messages + top 3 delivered order favorites, and streams order lifecycle updates via `GET /api/orders/{order_id}/stream`.
- **Voice, Combos & Dish Images**: Continuous browser Web Speech API dictation (`en-IN`) with an interactive listening panel, optional speech synthesis replies, atomic two-dish `build_meal_combo` / `add_combo` builder, and Unsplash dish thumbnails cached in PostgreSQL (`dish_images`).

## Repository Structure

```text
Twiggy-Genie/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app, CORS, health, mounted /mcp transport
│   │   ├── config.py          # Pydantic settings from backend/.env
│   │   ├── db.py              # SQLAlchemy + psycopg engine configuration
│   │   ├── models.py          # Reflected ORM tables
│   │   ├── security.py        # Argon2id hashing and JWT create/verify
│   │   ├── profile_types.py   # Diets, allergens, city centers, request schemas
│   │   ├── auth_api.py        # Signup, login, profile, /api/eval/token, rate limits
│   │   ├── catalogue.py       # Tokenized search, dietary/allergen checks, ETA
│   │   ├── commerce.py        # Transactional Cart, previews, order lifecycle
│   │   ├── commerce_api.py    # REST commerce & order endpoints
│   │   ├── images_api.py      # Authenticated Unsplash dish image proxy + DB cache
│   │   ├── mcp_models.py      # Typed MCP tool output models
│   │   ├── groups/            # Membership, invitations, shared cart and checkout
│   │   ├── suggestions/       # Time, city weather and recommendation ranking
│   │   ├── mcp_server.py      # 17 MCP tools + bearer-token ASGI wrapper
│   │   ├── mcp_client.py      # Streamable HTTP MCP client helper
│   │   └── chat.py            # Gemini streaming loop, SSE tracking, combos
│   ├── migrations/            # 001_initial.sql through 010_groups.sql
│   ├── scripts/
│   │   ├── database.py        # check, migrate, seed, verify CLI
│   │   ├── mcp_smoke.py       # Live /mcp end-to-end smoke test
│   │   ├── chat_smoke.py      # 3-turn live Gemini streaming smoke test
│   │   └── deployment_smoke.py# Public Render + Vercel smoke test
│   ├── tests/                 # 20 pytest unit & Neon integration tests
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/images/         # Logo, favicon, hero bowl, food illustration
│   ├── src/
│   │   ├── main.jsx           # Landing, footer, Login & Register split cards
│   │   ├── components/        # Responsive navigation
│   │   ├── pages/             # Overview and Group Orders
│   │   ├── dashboard.jsx      # Genie chat, Explore, Orders, Profile, Live cart
│   │   ├── shared.jsx         # Brand logo and delivery profile form fields
│   │   ├── api.js             # Fetch wrapper, SSE reader, dish image cache
│   │   └── styles.css         # Poppins + Georgia typography and responsive layout
│   ├── tests/                 # 5 Playwright E2E specs (e2e.spec.js, ordering.spec.js)
│   ├── package.json
│   ├── playwright.config.js
│   ├── vercel.json
│   └── .env.example
├── data/                      # Official 120 restaurants, 3,000 dishes, 40 intents
├── docs/                      # Detailed architecture, API, DB, and walkthrough docs
├── ARCHITECTURE.md
├── render.yaml                # Render deployment blueprint
└── README.md
```

## Configuration

Copy each `.env.example` to `.env` in the same directory and fill in your values. Keep all secrets in `backend/.env` only—never expose keys in `frontend/.env` (`VITE_*`).

### `backend/.env`

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Neon PostgreSQL connection string (`postgresql://...` or `postgresql+psycopg://...`, SSL preserved) |
| `JWT_SECRET` | Signing secret generated from at least 32 random bytes |
| `GEMINI_API_KEY` | Google Gemini API key for tool-calling chat (`POST /api/chat/stream`) |
| `LLM_MODEL` | Gemini model ID (for example `gemini-2.5-flash` or `gemini-3.5-flash-lite`) |
| `FRONTEND_ORIGIN` | Exact frontend origin allowed by CORS and MCP transport security (default `http://localhost:5173`) |
| `MCP_PUBLIC_URL` | Public or local `/mcp` URL used by the backend MCP client (default `http://localhost:8000/mcp`) |
| EVAL_API_KEY | Optional private random secret of at least 32 bytes. Only trusted Gemini chat tests require this value. Judges can request a fresh MCP token with just the JSON profile. |
| GEMINI_USER_RPM, GEMINI_GLOBAL_RPM, GEMINI_GLOBAL_DAILY | Per-user minute, shared minute and shared 24-hour generation budgets. Defaults are 24, 120 and 1500. |
| UNSPLASH_ACCESS_KEY | Optional Unsplash API Access Key for cached dish thumbnails (falls back to food illustration if unset) |

### `frontend/.env`

| Variable | Purpose |
|---|---|
| `VITE_API_URL` | Vite dev and preview proxy target (default `http://localhost:8000`) |

## Local Setup on Windows (PowerShell)

### 1. Backend setup, migrations, and seed

From the repository root:

```powershell
Set-Location backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.database check
.\.venv\Scripts\python.exe -m scripts.database migrate
.\.venv\Scripts\python.exe -m scripts.database seed
.\.venv\Scripts\python.exe -m scripts.database verify
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Backend runs at `http://localhost:8000` (`GET /health`, `POST /api/eval/token`, `POST /mcp`).

### 2. Frontend setup and dev server

In a second PowerShell window from the repository root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open `http://localhost:5173`. Run `npm.cmd run build` in `frontend/` to generate the production bundle (`dist/`).

## Security rollout

Test on staging first. Apply migrations 008 through 010 with the migration command above before updating the API. They add session revocation, pending cancellation fields a saved budget separate from temporary cart limits, shared carts and evaluator access levels. The Render blueprint already runs migrations at startup. Keep migrations in place if rolling back code.

Deploy the API and frontend together. Signup now returns a generic 202 and requires a separate login. Existing browser users must sign back in. External clients still obtain bearer tokens from login. Set FRONTEND_ORIGIN to the exact HTTPS site origin and verify the /api rewrite in frontend/vercel.json points to the intended backend before publishing any preview. The checked-in rewrite targets twiggy-genie-nmrh.onrender.com. Local Vite uses VITE_API_URL. Confirm that the proxy preserves Origin, Set-Cookie, streaming and trusted client IPs. Test login, reload, logout, chat, tracking and MCP on the staging domains.

## Connecting an External MCP Client

1. Provision an isolated evaluator bearer token:

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}'
```

2. Launch MCP Inspector (`npx @modelcontextprotocol/inspector`), select **Streamable HTTP**, enter `http://localhost:8000/mcp` (or your deployed `/mcp` URL), and pass `Authorization: Bearer <token>`.
3. Discover all 17 typed tools (`search_restaurants`, `get_menu`, `set_order_preferences`, `add_to_cart`, `update_cart`, `swap_dish`, `remove_from_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`, `build_meal_combo`, `add_combo`, `get_contextual_suggestions`, `create_group_order`, `view_group_cart`).

## Testing and Verification

### Backend unit & Neon integration tests (`backend/`)

```powershell
# Offline/mocked unit tests
.\.venv\Scripts\python.exe -m pytest -v

# Full suite including isolated PostgreSQL integration tests (use a disposable database)
$env:RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -v
```

The local security regression run passed all 26 backend tests using isolated PostgreSQL. Gemini calls were simulated.

### Live smoke checks (`backend/`, with server running)

```powershell
.\.venv\Scripts\python.exe -m scripts.mcp_smoke http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m scripts.chat_smoke http://127.0.0.1:8000
```

- `scripts.mcp_smoke`: verified auth rejection (`401`), typed tool discovery, search, menu, cart, preview, cross-user isolation, replay protection, and cancellation.
- `scripts.chat_smoke`: checks a 3-turn live Gemini order (`get_menu` → `add_to_cart` + `preview_order` → `place_order` on explicit `yes`).

### Frontend build & Playwright E2E (`frontend/`)

```powershell
npx.cmd playwright install chromium   # once
npm.cmd run build
npm.cmd run test:e2e
```

The default browser tests cover navigation, mobile layout, unauthenticated redirects and mocked ordering with tracking. For the additional session test, run the API against a disposable local database with FRONTEND_ORIGIN set to http://127.0.0.1:4173. Set VITE_API_URL to the local API origin and TWIGGY_LOCAL_API=1 before running the browser tests. This test creates a real test account and verifies login, reload and logout. Override TWIGGY_TEST_PORT and FRONTEND_ORIGIN together if needed.

### Public deployment check (`backend/`)

```powershell
.\.venv\Scripts\python.exe -m scripts.deployment_smoke https://YOUR-API.onrender.com https://YOUR-APP.vercel.app
```

## Deployment Notes & Known Limitations

- **Render (`render.yaml`) + Vercel (`frontend/vercel.json`) + Neon**: Render free web services sleep after ~15 minutes of inactivity and can take ~60 seconds on cold start. Keep `FRONTEND_ORIGIN` and `MCP_PUBLIC_URL` matched exactly to your deployed HTTPS origins.
- **Automated intent evaluation (M6)**: See the evaluation results and limitations below.
- **API quotas**: Gemini and Unsplash rate limits depend on the configured API project keys; dish image queries cache normalized base dish names in Neon (`dish_images`) to minimize Unsplash calls.

## Documentation Index

- [Architecture](ARCHITECTURE.md)
- [API & MCP Contract](docs/API_CONTRACT.md)
- [Database Setup & Migrations](docs/DATABASE.md)
- [Running Genie & Verification](docs/GENIE.md)
- [Implementation Checkpoints](docs/IMPLEMENTATION_PLAN.md)
- [Development Log](docs/DEVELOPMENT_LOG.md)
- [AI Walkthrough Notes](docs/AI_WALKTHROUGH.md)

## Try the new dashboard

Sign in and save your ordering preferences. Overview combines time and city weather suggestions with the live cart and recent orders. Existing links to `/dashboard` still open Genie Chat.

In Group Orders choose a restaurant, create a group and copy its invitation. The host can copy the same URL repeatedly. Reactivating it after two hours also restores access for previous recipients until the next expiry. Closing the group or placing the order ends access through the link. Open it in a second browser session, sign in, join and add a dish. The host sees the change live and can review and confirm. Both sessions can follow the simulated status. See the [API contract](docs/API_CONTRACT.md#dashboard-extensions) for permissions, limits and endpoint details.

## Live judging guide

- Website — https://twiggy-genie-accio-project.vercel.app
- API — https://twiggy-genie-nmrh.onrender.com
- MCP endpoint — https://twiggy-genie-nmrh.onrender.com/mcp
- API reference — [API_CONTRACT.md](docs/API_CONTRACT.md)

Render free instances may take around a minute to wake after inactivity. Open /health first if the first request is slow.

### Test MCP with Inspector

In PowerShell, request a fresh isolated test profile. The returned token is private. Do not paste it into screenshots or commits.

~~~powershell
$api = "https://twiggy-genie-nmrh.onrender.com"
$profile = @{ diet = "veg"; allergens = @("peanut"); city = "Bengaluru"; budget = 1500 } | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$api/api/eval/token" -ContentType "application/json" -Body $profile).token
npx @modelcontextprotocol/inspector
~~~

Choose **Streamable HTTP**, set the URL to the MCP endpoint above, and add the header **Authorization** with value **Bearer <token>** using the value of $token. Connect and list tools. Start with search_restaurants, then use returned IDs for menu and cart actions. Use a fresh token for an independent cart. The example IDs below must be replaced with IDs returned for your profile.

| Tool | Example arguments or check |
|---|---|
| search_restaurants | {"query":"dosa"} |
| get_menu | {"restaurant_id":"R001"} |
| set_order_preferences | {"diet":"veg","max_total":1500} |
| add_to_cart | {"dish_id":"D0001","quantity":1} |
| update_cart | {"dish_id":"D0001","quantity":2} |
| swap_dish | {"dish_id":"D0001","replacement_dish_id":"<compatible same-restaurant ID>"} |
| remove_from_cart | {"dish_id":"<current dish ID>"} |
| view_cart | {} |
| preview_order | {} |
| place_order | {"confirmation_id":"<fresh preview ID>"} after approval |
| track_order | {"order_id":"<placed order ID>"} |
| cancel_order | {"order_id":"<placed order ID>"} while cancellable |
| build_meal_combo | {"max_total":1500,"quantity_each":1} |
| add_combo | {"first_dish_id":"<ID>","second_dish_id":"<ID>","quantity_each":1,"max_total":1500} using a returned combo |
| get_contextual_suggestions | {} |
| create_group_order | {"name":"Lunch","restaurant_id":"<open restaurant ID>","budget":500} |
| view_group_cart | {"group_id":"<created group ID>"} |

For a safe ordering test, preview before placing and confirm only when ready. Over ₹2,000 requires another preview/confirmation. Invalid, reused or other users’ confirmation IDs must fail. Group invitations and group checkout are available in the web dashboard.

### REST and Genie walkthrough

The [API contract](docs/API_CONTRACT.md) lists request bodies, authentication and response behavior. Check the public process with:

~~~powershell
Invoke-RestMethod "$api/health"
Invoke-RestMethod -Uri "$api/api/restaurants?query=dosa" -Headers @{ Authorization = "Bearer $token" }
~~~

In the website, register or sign in, set order preferences, then try these Genie prompts in sequence.

1. “Find something spicy and vegetarian under ₹300 with no peanuts.”
2. “Show me the restaurant and delivery time before adding anything.”
3. “Add one of the first option.” Then “Make it two.”
4. “Review my order.” Check the preview and reply “yes” only if you want to place the simulated order.
5. “Build a vegetarian meal combo for two under ₹500.” Check the total and allergens.
6. “Show my usual order” after a delivered personal order, and try an excluded allergen to verify the guardrail.

Use Track to view simulated status updates. Create a group in Group Orders and join its invitation in a second browser session to test shared contributions.

### Request flow

~~~mermaid
sequenceDiagram
    actor User
    participant Web as React dashboard
    participant API as FastAPI /api
    participant AI as Genie / Gemini
    participant MCP as MCP /mcp
    participant DB as Neon
    User->>Web: Ask for a meal
    Web->>API: Authenticated chat stream
    API->>AI: Request and safe context
    AI->>MCP: Typed tool calls
    MCP->>DB: Apply shared commerce rules
    MCP-->>AI: Tool results
    AI-->>API: Stream text, trace and preview
    API-->>Web: SSE updates
    User->>Web: Explicit confirmation
    Web->>API: Confirm
    API->>MCP: Place with confirmation ID
    MCP->>DB: Validate and place
    Web->>API: Subscribe to order status
    API-->>Web: SSE status updates
~~~

### System architecture

~~~mermaid
flowchart TD
    Web[React on Vercel] -->|REST and SSE| API[FastAPI on Render]
    Client[External MCP client] -->|Bearer /mcp| MCP[MCP server]
    API --> Genie[Genie agent]
    Genie --> Gemini[Google Gemini]
    Genie -->|Authenticated tool calls| MCP
    API --> Services[Shared commerce and auth services]
    MCP --> Services
    Services --> DB[(Neon PostgreSQL)]
~~~

### Performance measurements

Open DevTools Network and compare the first request after idle with subsequent requests. API header timings appear in the console as `[Twiggy timing]` and in Performance measures. Render logs include Gemini first-chunk and generation durations when the Uvicorn info logger is enabled. These timings exclude payloads and credentials. Food photos below the viewport load lazily. Cart, profile and order history update independently as requests finish.

### Step 7 evaluation and production verification

The public MCP check executed all 17 tools successfully against Render. It creates an isolated evaluator, a simulated order that is cancelled, and a group. To repeat from backend/

~~~powershell
.\.venv\Scripts\python.exe -m scripts.mcp_full_check https://twiggy-genie-nmrh.onrender.com
~~~

The M6 runner sends the original intents to the Genie stream, checks cart and order state, and writes JSON, CSV and a summary. It requires a trusted test backend with EVAL_API_KEY configured and the same value in the shell. Public evaluator tokens cannot access Gemini chat. Use a disposable database and check Gemini quota before running. From the repository root

~~~powershell
.\backend\.venv\Scripts\python.exe -m evals.run_evals --base http://127.0.0.1:8000 --limit 25 --model-label YOUR_MODEL
~~~

The recorded local live-Gemini run executed 25 of 40 cases with gemini-3.5-flash-lite. It used the configured database and a temporary trusted evaluator key. The conservative results are 0 automatically passed, 24 requiring response review and 1 execution failure. No cart violations were observed. Empty carts do not establish that suggestions were safe or tasks succeeded. The original run did not retain reply text. The runner now retains it for future manual review. Billing cost is unknown. See [summary](evals/results/summary.json), [case results](evals/results/results.json) and [CSV](evals/results/results.csv).

A separate live three-turn Genie smoke test passed with menu lookup, add and preview, then placement after explicit confirmation. The batch results are local, and the MCP tool check is against production.

### Google sign-in and delivery locations

Google sign-in uses Authlib OpenID Connect in FastAPI. Existing password accounts and Twiggy sessions remain supported. Google users complete their delivery profile on first sign-in. Accounts are not automatically linked by email.

1. In Google Cloud Console, configure the OAuth consent screen and create an OAuth client of type **Web application**.
2. Add the exact authorized redirect URI for each environment. For local development use `http://localhost:5173/api/auth/google/callback`. For production use your public Vercel origin followed by `/api/auth/google/callback`.
3. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in the private backend environment or Render. Set `FRONTEND_ORIGIN` to the exact browser origin. No Google credentials are required in Vercel. Keep the client secret out of Git.
4. Apply database migrations on the intended Neon branch, then restart the backend and frontend. Render's start command runs migrations on deployment. Test both Google and password login.

The OAuth flow uses state, nonce and PKCE through Authlib. Google identity is stored using the verified subject identifier. Migration 012 preserves the previous migration history and any existing Clerk identity columns. Existing Clerk-only accounts require a separately verified account migration to regain access.

Registration and profile editing accept a street address plus a map pin or browser location. No latitude or longitude entry is exposed. To order for someone else, open Cart, choose **Deliver to another address**, enter their address, select the city and pin the location. Set the city before adding dishes if it differs from your saved city. The override is cleared after checkout and does not change your saved home address. Address text is not automatically geocoded. Map tiles are provided by OpenStreetMap and require an internet connection.

### Genie conversational ordering

Genie shows Add buttons for matching catalogue dishes even for informal requests such as “I'm feeling something to eat spicy.” Adding a dish keeps existing cart items. Personal carts may contain multiple restaurants. The preview discloses separate simulated orders, one per restaurant, under one confirmation. Group orders and meal combos remain restricted to one restaurant.

Allergen checks use the catalogue's declared labels and conservative dish-name checks. Genie can explain which check flagged a dish. The dataset does not contain full recipes or cross-contact information. Confirm with the restaurant for a real allergy.
