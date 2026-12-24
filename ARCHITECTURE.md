# Twiggy Genie architecture

## Current foundation

React and Tailwind render the connection check. Vite builds the browser assets. FastAPI reads backend settings through Pydantic, permits the configured browser origin and serves GET /health. No external service is needed to start it.

## Planned ordering flow

Genie will run in the FastAPI application. Gemini will interpret requests and propose typed calls. An authenticated MCP client will discover and invoke the same /mcp tools used by external assistants. REST and MCP will share commerce services backed by Neon PostgreSQL.

The service will derive ownership from validated bearer tokens, enforce diet, allergy and budget constraints and consume a single-use preview in a transaction. Genie will wait for explicit confirmation. The browser will receive chat and tracking updates through SSE.
