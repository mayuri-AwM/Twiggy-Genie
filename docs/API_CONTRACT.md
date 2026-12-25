# API contract

## Process health

GET /health is public and returns {"status":"ok"}. It checks only the API process.

## Authentication and profile

Protected requests use Authorization: Bearer <token>. Access tokens expire after one hour. Use HTTPS in deployment. API responses use Cache-Control: no-store.

| Route | Input | Success |
|---|---|---|
| POST /api/eval/token | diet, allergens, city, budget | 200 with a single token field |
| POST /api/auth/signup | city, allergens, email, password (12–128 characters), address, lat, lng | 201 with token |
| POST /api/auth/login | email, password | 200 with token |
| GET /api/profile | bearer token | caller's city, diet, allergens, budget, address, lat, lng |
| PATCH /api/profile | bearer token and changed profile fields | updated profile |

Each eval request creates a fresh independent user and empty cart. Supported diets are veg, jain, eggetarian and nonveg. Use one of the six catalogue cities. Eval users start at documented city centers in app/profile_types.py. Budget is a nonnegative INR amount with up to two decimal places. Coordinates must be updated together. Profile edits increment the profile version and expire existing previews.

Malformed bodies return 422 without echoing their contents. Missing or invalid credentials return 401. Duplicate signup returns 409. Rate limits return 429 with Retry-After. Database windows are 10 signups, 15 logins and 60 eval-token requests per minute per peer IP; login also has a 15-attempt per-email window. Configure trusted proxies carefully so peer IPs are accurate.

## Commerce

All routes below require a bearer token. Amounts are INR. Item prices come from the stored catalogue and totals have no added fees.

| Method and route | Request and behavior |
|---|---|
| GET /api/restaurants | Search the profile city and open restaurants. Supports tokenized multi-word query, optional cuisine, diet, max_price, min_rating, min_spice, max_eta_minutes and limit. Returns restaurants and up to five variant-grouped dishes per result. |
| GET /api/restaurants/{restaurant_id}/menu | Same filters, with limit applied to dishes. Can browse menus outside the delivery city. Profile dietary and allergen restrictions apply. |
| GET /api/cart | Current version, items, total, ETA, cap and validation warnings. |
| POST /api/cart/items | dish_id, optional positive quantity (default 1), optional max_total to tighten the cap. |
| PATCH /api/cart/items/{dish_id} | Set quantity (1–999). |
| DELETE /api/cart/items/{dish_id} | Remove the line. |
| POST /api/cart/items/{dish_id}/swap | replacement_dish_id; moves the entire quantity atomically. |
| PATCH /api/cart/preferences | diet and max_total (integer INR or null). Sets preferences for this order and invalidates previews. |
| PATCH /api/cart/budget | Set max_total, or null to clear it. Profile budget still applies. |
| POST /api/combos | first_dish_id, second_dish_id, quantity_each, max_total; add both dishes atomically. |
| POST /api/orders/preview | Optional max_total. Returns itemized cart, total, ETA, confirmation_id, expiry and stage. |
| POST /api/orders | Required confirmation_id. Returns order ID or CONFIRM_AGAIN with a new ID when total exceeds INR 2,000. A fresh explicit yes is required for each confirmation. |
| GET /api/orders | Most recent orders owned by caller, optional limit. |
| GET /api/orders/{order_id} | Current status, timeline, estimated arrival and purchased item snapshots. |
| POST /api/orders/{order_id}/cancel | Cancel before OUT_FOR_DELIVERY. Repeated cancellation returns the cancelled order. |
| POST /api/images/dishes | Batch dish image lookup (`names[]`, max 60). Normalizes variant suffixes, reads memory + `dish_images` PostgreSQL cache, and queries Unsplash server-side when `UNSPLASH_ACCESS_KEY` is configured. |

Rejected business actions use detail.code, for example ALLERGEN_BLOCKED, DIET_VIOLATION, BUDGET_EXCEEDED, CLOSED_RESTAURANT and INVALID_CONFIRMATION. Unknown allergen labels prevent safe recommendations until resolved. Safety checks use catalogue labels. Restaurant descriptions are excluded from commerce responses.

## MCP server

POST and GET /mcp use authenticated MCP Streamable HTTP. Send Authorization: Bearer <token>; missing or invalid credentials return 401. Tool inputs and outputs are typed. Each call uses the authenticated user's profile and data.

| Tool | Inputs |
|---|---|
| search_restaurants | Optional query, cuisine, diet, max_price, min_rating, min_spice, max_eta_minutes, limit |
| get_menu | restaurant_id and optional query, max_price, limit |
| add_to_cart | dish_id, optional quantity, max_total |
| update_cart | dish_id, quantity |
| swap_dish | dish_id, replacement_dish_id |
| remove_from_cart | dish_id |
| view_cart | Empty object |
| set_order_preferences | diet, max_total (integer INR or null) |
| preview_order | Optional max_total |
| place_order | confirmation_id from a valid, unexpired preview belonging to this user |
| track_order, cancel_order | order_id |
| build_meal_combo | max_total, optional quantity_each, max_eta_minutes and min_spice |
| add_combo | first_dish_id, second_dish_id, quantity_each, max_total |

Business rejections are MCP tool errors. The model is not allowed to call place_order; the server places only after the user's explicit confirmation of a preview. Database checks enforce preview ownership, expiry, cart/profile version and replay protection regardless of client behavior.

## Genie and server-sent events

POST /api/chat/stream requires authentication and accepts {"conversation_id": "<optional UUID>", "message": "<1–2500 chars>"}. The response is text/event-stream. Events are JSON in data frames:

| Event type | Payload |
|---|---|
| conversation | conversation_id |
| message_delta | text chunk |
| tool_start | name |
| tool_result | name, result |
| usage | input_tokens, output_tokens (when provided by Gemini) |
| error | user-safe text |
| done | End of turn |

The server discovers MCP tools over authenticated HTTP and provides the safe subset to Gemini. The user must request a fresh preview and explicitly say yes before placement. A bare yes without a pending preview does not place an order. Conversations are user-scoped and reject concurrent turns.

GET /api/orders/{order_id}/stream requires authentication and emits order_status events containing the current order while its status changes. It stops at DELIVERED or CANCELLED. Orders are owner-scoped.

GET /api/chat/{conversation_id}/messages requires authentication and returns up to the latest 40 persisted messages (role, content, tool events) for an owned conversation.

## Gemini and deployment limits

GEMINI_API_KEY and LLM_MODEL are private backend settings. Missing settings return 503. Provider errors return a generic error event; HTTP 429 is reported as a request-limit message. The application does not guarantee provider quota or free-tier availability; those limits depend on the selected Google project, model and current Google account terms. Check the Google AI Studio / Gemini API quota page for the active project. Deployment checks require the configured public Render and Vercel URLs; local checks do not establish public availability.

## Order preferences

The dashboard asks for diet and budget before browsing or chatting. These choices apply to the current cart and reset after placement. Account profiles retain delivery details and allergens. Account users must set order preferences before searching or adding dishes. The MCP set_order_preferences tool provides the same choice. Older clients may still supply diet and budget at signup, but must choose again when ordering. Catalogue results group variants of a dish within each restaurant. Restaurant choices retain their own price and ETA.
