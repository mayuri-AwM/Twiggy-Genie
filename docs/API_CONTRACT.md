# API contract

## Available

GET /health is public. HTTP 200 returns `{"status":"ok"}`. It checks only the API process.

## Planned

POST /api/eval/token will accept diet, allergens, city and budget and return a fresh user's bearer token in the token field. Supported diets are veg, jain, eggetarian and nonveg.

Streamable HTTP at /mcp will require bearer authentication. Required tools are search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order and cancel_order. Detailed schemas will follow implementation.

## Step 2 authentication

All routes below return JSON. Protected requests use Authorization: Bearer <token>. Each access token expires after one hour. Login again after expiry. Use HTTPS on deployment. API responses use Cache-Control: no-store.

| Route | Input | Success |
|---|---|---|
| POST /api/eval/token | diet, allergens, city, budget | 200 with a single token field |
| POST /api/auth/signup | eval fields plus email, password (12–128 characters), address, lat, lng | 201 with token |
| POST /api/auth/login | email, password | 200 with token |
| GET /api/profile | bearer token | own city, diet, allergens, budget, address, lat, lng |
| PATCH /api/profile | bearer token and changed profile fields | updated profile |

Each eval request creates a fresh independent user and empty cart. Supported diets are veg, jain, eggetarian and nonveg. Use one of the six catalogue cities. Eval users start at the documented city centers in app/profile_types.py. Budget accepts a nonnegative amount in rupees with up to two decimal places and is serialized as a decimal string in profile responses. Coordinates must be updated together. Include them with address or city changes. Profile edits increment the profile version and expire existing previews.

Example evaluator body:

```json
{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}
```

Malformed bodies return 422 without echoing their contents. Missing or invalid credentials return 401. Duplicate signup returns 409. Rate limits return 429 with Retry-After. The database tracks one-minute windows per peer IP (10 signups, 15 logins, 60 eval requests). Login also uses a 15-attempt window per email. Configure trusted proxies carefully at deployment so peer addresses are accurate.
