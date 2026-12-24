# Walkthrough

## Step 0

Start both processes using the README. Open the React page and select Check again. The browser requests GET /health and checks both the response status and JSON. FastAPI allows the configured frontend origin. Stop the backend and retry to demonstrate the unavailable state.

This separates basic connectivity from later database and Gemini checks. Only the API base URL is exposed to the frontend. The server reads private configuration locally.

## Step 1

Explain how foreign keys preserve restaurant relationships, unique IDs make seeding repeatable, and transactions roll back a failed import. The first import revealed spice level zero in the actual data. A new migration corrected the database constraint. Seed verification compares every field rather than relying only on counts. ORM mappings omit automatic relationships to keep ownership joins explicit where composite foreign keys overlap.

## Step 2

A signup creates a user, profile and cart together. Argon2id hashes the password before storage. Login verifies that hash and returns a signed one-hour token containing the user ID. Authentication checks the signing algorithm, issuer, audience and expiry. Profile queries use the verified subject as owner. Eval users enter through the public token route and receive the same kind of token, with their own profile and empty cart. Profile changes expire pending previews so future order confirmation must use current preferences.

## Step 3

Search uses maximum dish prep time for a cart plus straight-line travel at 20 km/h, rounded up. A single-restaurant cart keeps that estimate meaningful. Each cart write locks the cart and checks the resulting lines before commit. A failed swap rolls back the removal and replacement together.

The five-minute preview binds an owner, cart version, profile version and exact contents. Placement locks the cart and preview, rechecks current dish prices and constraints, consumes the ID and creates the order in one transaction. After a successful placement the cart is empty. A total over INR 2,000 returns a fresh challenge on the first placement call. Client-side explicit yes belongs to the later agent step.

Order tracking derives progress from persisted timestamps. For demonstrations it advances every 15 seconds and reaches DELIVERED at 60 seconds. The ETA shown for the meal is the separate prep-plus-travel estimate. Cancellation freezes the timeline and is allowed before the 45-second out-for-delivery point.
