# Twiggy Genie

A food ordering assistant that will share authenticated MCP tools with external clients.

Step 0 provides a FastAPI health endpoint and a React connection check. All ordering features are pending. The local demo runs without credentials.

## Local setup on Windows

From the repository root, start the backend in PowerShell.

```powershell
Set-Location backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In a second PowerShell window at the repository root, start the browser app with Node 22.23.3 and npm.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173 and look for **API connected**. The page calls http://localhost:8000/health. Use **Check again** after restarting the backend. Run `npm.cmd run build` in frontend to create a production bundle.

## Configuration

Defaults support local development. For overrides, copy each .env.example to .env in the same directory. Keep database credentials, signing secrets and the Gemini key in backend/.env only. Never put secrets in VITE_ variables. Match FRONTEND_ORIGIN to the browser origin exactly.

See [architecture](ARCHITECTURE.md), [milestones](docs/IMPLEMENTATION_PLAN.md) and [API contract](docs/API_CONTRACT.md).

Database setup and seed verification are available in [database instructions](docs/DATABASE.md). Neon schema and official catalogue are now initialized. Ordering and authentication remain pending.

Signup, login, profiles and evaluator tokens are now implemented. Set JWT_SECRET in the private backend environment to a random value generated from at least 32 random bytes. See docs/API_CONTRACT.md for requests. Run the backend tests from backend with RUN_DB_TESTS=1 for the database integration suite. The remote MCP transport follows in Step 4.
