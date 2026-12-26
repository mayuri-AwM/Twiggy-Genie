# Twiggy Genie

<p align="center">
  <strong>Order food in natural language through a web dashboard or any authenticated MCP client.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Frontend-React-61DAFB?logo=react&logoColor=black" alt="React">
  <img src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/AI-Gemini-4285F4?logo=googlegemini&logoColor=white" alt="Gemini">
  <img src="https://img.shields.io/badge/MCP-17%20typed%20tools-394B39" alt="17 MCP tools">
</p>

<p align="center">
  <a href="https://twiggy-genie-accio-project.vercel.app"><strong>Open live demo →</strong></a> ·
  <a href="#connecting-an-mcp-client">MCP judge guide</a> ·
  <a href="#security--safety">Security</a>
</p>

## Live Demo Links

- [Web app](https://twiggy-genie-accio-project.vercel.app)
- [API health](https://twiggy-genie-nmrh.onrender.com/health) · [API contract](docs/API_CONTRACT.md)
- MCP endpoint: `https://twiggy-genie-nmrh.onrender.com/mcp` (bearer token required)

Render may take a little longer to respond after inactivity.

## Screenshots

<p align="center">
  <img src="./docs/screenshots/landing.png" alt="Twiggy Genie landing page" width="900">
</p>

| Dashboard overview | Genie chat |
|:---:|:---:|
| <img src="./docs/screenshots/das.png" alt="Dashboard overview" width="440"> | <img src="./docs/screenshots/ginie.png" alt="Genie chat with dish suggestions" width="440"> |

## About the Project

Twiggy Genie combines a food commerce API, a remote MCP server and a Gemini-powered ordering assistant. The web app and external clients share the same catalogue, cart and order rules.

## Key Features

- Register with a password or Google, and set a delivery address on the map.
- Search by cuisine, price, diet, spice and delivery time.
- Chat or speak to Genie, inspect tool calls and confirm an order preview.
- Enforce diet, allergen, budget and restaurant rules in code.
- Track simulated deliveries live and reorder favorites.
- Share a group invite and review the shared cart as the host.
- Get suggestions based on local time, weather and order history.

## Bonus Features

| Feature | How it works |
|---|---|
| **Group ordering** | Share a stable invite link, add items together and let the host confirm the shared cart. |
| **Time and weather suggestions** | The dashboard ranks eligible dishes using local time, city weather and order history. |
| **Voice ordering** | Speak a request using browser speech recognition and hear spoken replies for voice turns. |

## Security & Safety

| Protection | Implementation |
|---|---|
| **Account security** | Argon2id password hashing, signed expiring JWTs and Google OIDC with state, nonce and PKCE. |
| **Browser sessions** | HttpOnly, Secure on HTTPS, SameSite cookies, CSRF checks and server-side token revocation on logout. |
| **User isolation** | Authenticated carts, orders and conversations are scoped to their owner. |
| **Safe ordering** | Code checks diet, catalogue allergens, budget and restaurant availability. Expiring, single-use previews gate checkout; orders over ₹2,000 require another confirmation. |
| **AI safeguards** | Genie cannot place orders directly. Restaurant descriptions are excluded from model context, and cancellation requires explicit confirmation. |
| **Abuse controls** | Database-backed rate limits, shared Gemini budgets and catalogue-only image lookups protect external services. Public evaluator tokens cannot access Gemini chat. |

Allergen checks use catalogue data. Real-world cross-contact must be confirmed with the restaurant.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS, Leaflet |
| Backend | FastAPI, SQLAlchemy, PostgreSQL on Neon |
| AI and tools | Google Gemini, official MCP Python SDK |
| Authentication | Argon2id, JWT, HttpOnly cookies, Authlib Google OIDC |
| Hosting | Vercel and Render |

## System Architecture

The React app calls REST and SSE endpoints. Genie uses the same authenticated MCP tools available to external clients. Both paths share the commerce services and database.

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

### Order flow

~~~mermaid
sequenceDiagram
    actor User
    participant Web as Dashboard
    participant API as FastAPI / Genie
    participant MCP as MCP tools
    participant DB as PostgreSQL
    User->>Web: Ask for a meal
    Web->>API: Stream chat request
    API->>MCP: Search and update cart
    MCP->>DB: Check constraints
    API-->>Web: Stream suggestions and tool trace
    User->>Web: Review and confirm preview
    Web->>API: Explicit confirmation
    API->>MCP: Place with confirmation ID
    MCP->>DB: Validate and place order
    API-->>Web: Stream order status
~~~

See [Architecture](ARCHITECTURE.md), the [API contract](docs/API_CONTRACT.md) and the [Genie guide](docs/GENIE.md) for details.

## Environment Variables

Copy the example files before running locally. Keep secrets in `backend/.env` or Render environment settings. Never commit them.

| Backend variable | Purpose |
|---|---|
| `DATABASE_URL` | Neon or local PostgreSQL connection string |
| `JWT_SECRET` | Random signing secret, at least 32 bytes |
| `GEMINI_API_KEY`, `LLM_MODEL` | Gemini API key and model ID |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Optional Google OAuth web client |
| `FRONTEND_ORIGIN` | Exact browser origin, e.g. `http://localhost:5173` |
| `MCP_PUBLIC_URL` | Backend MCP URL, e.g. `http://localhost:8000/mcp` |
| `UNSPLASH_ACCESS_KEY` | Optional dish photos |
| `EVAL_API_KEY` | Optional private key for trusted Gemini evaluations |
| `GEMINI_USER_RPM`, `GEMINI_GLOBAL_RPM`, `GEMINI_GLOBAL_DAILY` | Optional generation limits |

For Google sign-in, register `http://localhost:5173/api/auth/google/callback` in Google Cloud. For production, use the exact Vercel origin plus `/api/auth/google/callback`.

Frontend `VITE_API_URL` sets the local proxy target. Do not put secrets in `VITE_*` variables.

## Local Setup

From the repository root in PowerShell, with Python 3.13, Node.js and PostgreSQL available.

~~~powershell
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
if (!(Test-Path frontend/.env)) { Copy-Item frontend/.env.example frontend/.env }
# Fill in backend/.env before continuing.
Set-Location backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.database migrate
.\.venv\Scripts\python.exe -m scripts.database seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
~~~

In a second terminal from the repository root

~~~powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
~~~

Open [localhost:5173](http://localhost:5173). See [Database setup](docs/DATABASE.md) for migration details.

## Connecting an MCP Client

Request a fresh evaluator token. Keep it private.

~~~powershell
$api = "https://twiggy-genie-nmrh.onrender.com"
$profile = @{ diet = "veg"; allergens = @("peanut"); city = "Pune"; budget = 500 } | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "$api/api/eval/token" -ContentType "application/json" -Body $profile).token
npx.cmd @modelcontextprotocol/inspector
~~~

1. Select **Streamable HTTP** and enter `$api/mcp` using the actual URL.
2. Add the header **Authorization** with value **Bearer <token>** using the value of `$token`.
3. Connect and list the 17 tools. Use IDs returned for your profile.

| Tool | Example arguments |
|---|---|
| `search_restaurants` | `{"query":"dosa"}` |
| `get_menu` | `{"restaurant_id":"<restaurant ID>"}` |
| `set_order_preferences` | `{"diet":"veg","max_total":500}` |
| `add_to_cart` | `{"dish_id":"<dish ID>","quantity":1}` |
| `update_cart` | `{"dish_id":"<dish ID>","quantity":2}` |
| `swap_dish` | `{"dish_id":"<dish ID>","replacement_dish_id":"<compatible ID>"}` |
| `remove_from_cart` | `{"dish_id":"<dish ID>"}` |
| `view_cart`, `preview_order` | `{}` |
| `place_order` | `{"confirmation_id":"<fresh preview ID>"}` |
| `track_order`, `cancel_order` | `{"order_id":"<order ID>"}` |
| `build_meal_combo` | `{"max_total":500,"quantity_each":1}` |
| `add_combo` | `{"first_dish_id":"<ID>","second_dish_id":"<ID>","quantity_each":1,"max_total":500}` |
| `get_contextual_suggestions` | `{}` |
| `create_group_order` | `{"name":"Lunch","restaurant_id":"<restaurant ID>","budget":500}` |
| `view_group_cart` | `{"group_id":"<group ID>"}` |

Replace placeholders with IDs returned by earlier calls. Place an order only after reviewing its preview.

A preview expires after five minutes. Orders over ₹2,000 require another confirmation. Public evaluator tokens cannot access Gemini chat.

## Testing

From `backend/`

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.mcp_full_check https://twiggy-genie-nmrh.onrender.com
~~~

The MCP check creates an evaluator, a simulated order and a group. For database tests, use a disposable migrated and seeded database and set `RUN_DB_TESTS=1`.

From `frontend/`

~~~powershell
npx.cmd playwright install chromium
npm.cmd run build
npm.cmd run test:e2e
~~~

### Try these Genie prompts

1. “Find something spicy and vegetarian under ₹300, without peanuts.”
2. “Add one of the first option.” Then “Make it two.”
3. “Review my order.” Check the preview, then reply “yes.”
4. “Build a vegetarian combo for two under ₹500.”
5. “Show my usual order” after a delivered order.

### API and evaluation checks

~~~powershell
Invoke-RestMethod "$api/health"
Invoke-RestMethod -Uri "$api/api/restaurants?query=dosa" -Headers @{ Authorization = "Bearer $token" }
~~~

The [API contract](docs/API_CONTRACT.md) lists routes and schemas. The [Genie guide](docs/GENIE.md) covers streaming and smoke tests.

The 25-case [evaluation report](evals/results/summary.json) recorded 0 automatic passes, 24 requiring review and 1 failure. Zero observed cart violations does not establish suggestion safety. Run evaluations only against a disposable backend with a private `EVAL_API_KEY` and sufficient Gemini quota.

~~~powershell
.\backend\.venv\Scripts\python.exe -m evals.run_evals --base http://127.0.0.1:8000 --limit 25
~~~

## Known Limitations

- Orders and delivery progress are simulated.
- Catalogue allergen labels do not establish recipes or cross-contact safety. Confirm real allergies with the restaurant.
- Address text is not geocoded. Users set a map pin or use browser location.
- Render free services can cold start. Gemini, weather, map and image services depend on external availability and limits.
- Google and password accounts are not automatically linked by email.

## Future Improvements

- Improve evaluation coverage and review suggestion quality.
- Add verified ingredient and cross-contact data.
- Support verified account linking and address geocoding.

## License

No license file is currently included. Add a license before granting reuse rights.
