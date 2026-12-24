# Development log

## Step 0

Used the existing checkout and isolated Python 3.13 environment. Added FastAPI settings and health route, a React connection check and setup instructions with AI assistance. Kept credentials optional for local startup. Neon and Gemini checks remain pending.

## Step 1

Connected to Neon and applied versioned SQL migrations. Added schema, reflected SQLAlchemy ORM mappings, repeatable seed and verification commands. Compared every catalogue field to official JSON after two successful seed runs. Dataset spice levels include zero despite README range 1–5. Added migration 002 and preserved source values. Application service behavior remains for later steps.

## Step 2

Added Argon2id login, signed access tokens, profile endpoints and public evaluator provisioning. Provisioning uses one transaction. Added persistent rate limits and two-decimal profile budgets. Authentication settings stay server-side. Integration tests run with temporary users and roll back their writes.
