# API contract

## Available

GET /health is public. HTTP 200 returns `{"status":"ok"}`. It checks only the API process.

## Planned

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

## Step 3 commerce

All routes require the bearer token issued in Step 2. Use the API under /api. Amounts are INR. Item prices come from the stored catalogue and totals have no added fees.

| Method and route | Request and behavior |
|---|---|
| GET /restaurants | Search the profile city and open restaurants. Optional query, cuisine, diet, max_price, min_rating (restaurant), min_spice, max_eta_minutes and limit. Returns restaurants and up to five matching dishes per result. |
| GET /restaurants/{restaurant_id}/menu | Same filters, with limit applied to dishes. Can browse menus outside the delivery city. Profile dietary and allergen restrictions apply. |
| GET /cart | Current version, items, total, ETA, explicit cap and validation warnings. |
| POST /cart/items | dish_id, optional positive quantity (default 1), optional max_total to tighten the cap. |
| PATCH /cart/items/{dish_id} | Set quantity (1–999). |
| DELETE /cart/items/{dish_id} | Remove the line. |
| POST /cart/items/{dish_id}/swap | replacement_dish_id. Moves the entire quantity atomically. |
| PATCH /cart/budget | Explicitly set max_total, or null to clear it. The profile budget still applies. Change the saved budget through the profile API only on user instruction. |
| POST /orders/preview | Optional max_total. Returns itemized cart, total, estimated minutes, confirmation_id, expiry and stage. |
| POST /orders | Required confirmation_id. Returns the order ID or CONFIRM_AGAIN with a new ID when total exceeds INR 2,000. The chat client must await a fresh yes for each confirmation. |
| GET /orders | Most recent orders owned by the caller, optional limit. |
| GET /orders/{order_id} | Current status, timeline, estimated arrival and purchased item snapshots. |
| POST /orders/{order_id}/cancel | Cancel before OUT_FOR_DELIVERY. Repeated cancellation returns the cancelled order. |

Rejected business actions use detail.code, for example ALLERGEN_BLOCKED, DIET_VIOLATION, BUDGET_EXCEEDED, CLOSED_RESTAURANT and INVALID_CONFIRMATION. Unknown allergen labels in a profile prevent safe recommendations until resolved. Safety checks use the provided catalogue labels. Restaurant descriptions are excluded from the commerce responses.
