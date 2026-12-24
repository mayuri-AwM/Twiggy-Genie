# Implementation checkpoints

Work in order. Each step depends on the preceding checkpoint. Record verification and walk through changes before continuing.

0. Foundation — run FastAPI health and build React. Verify Neon connectivity and Gemini function calling when configured.
1. Data — migrate PostgreSQL and seed twice. Verify 120 restaurants, 3,000 dishes and original IDs.
2. M1 — implement signup, login, profiles and evaluator tokens. Verify isolated users.
3. M2 and M5 — filter menus, estimate ETA, edit carts and simulate orders. Reject closed restaurants, unsafe dishes, invalid confirmations and duplicate orders.
4. M3 — expose eight authenticated MCP tools and verify a public ordering flow in Inspector.
5. M4 — integrate Gemini through MCP. Verify edits, clarification and explicit confirmation.
6. Web — verify chat, tool traces, cart, memory and tracking. Add voice and combos after the core flow works.
7. M6 — run at least 25 official intents and report observed outcomes, violations, tool calls, latency and costs.
8. Release — verify public services, document setup, limitations and walkthrough.

Step 1 completed locally against Neon. Schema and repeatable seed verified. See DATABASE.md for commands and the dataset discrepancy.

Step 2 implements signup, login, profile reads and edits, isolated evaluator tokens, and a reusable token verifier. Remote MCP token interoperability is a Step 4 checkpoint.

Step 3 implements guarded commerce services and REST routes for catalogue, cart and orders. Next checkpoint is Step 4, the remote MCP server and external client.
