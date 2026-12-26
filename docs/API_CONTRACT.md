# API contract

## Process health

GET /health is public and returns {"status":"ok"}. It checks only the API process.

## Authentication and profile

External clients use `Authorization: Bearer <token>`. Browser clients use same-origin `/api` requests with `X-Twiggy-Client: web` and an HttpOnly, SameSite=Strict cookie scoped to `/api`. HTTPS deployments set Secure. Browser requests with an Origin must match FRONTEND_ORIGIN. Access tokens expire after one hour. Use HTTPS in deployment. API responses use Cache-Control: no-store.

| Route | Input | Success |
|---|---|---|
| POST /api/eval/token | JSON diet, allergens, city, budget. No API key required | 200 with a single token field |
| POST /api/auth/signup | city, allergens, email, password (12–128 characters), address, lat, lng | 202 with the same message for both new and existing addresses. Sign in separately |
| POST /api/auth/login | email, password | 200 with token for external clients, or a cookie and signed_in for web |
| POST /api/auth/logout | active session | 200 with signed_out. Revokes this token for REST and MCP |
| GET /api/profile | bearer token | caller's city, diet, allergens, budget, address, lat, lng |
| PATCH /api/profile | bearer token and changed profile fields | updated profile |

Each eval request creates a fresh independent user and empty cart. Supported diets are veg, jain, eggetarian and nonveg. Use one of the six catalogue cities. Eval users start at documented city centers in app/profile_types.py. Budget is a nonnegative INR amount with up to two decimal places. Coordinates must be updated together. Profile edits increment the profile version and expire existing previews.

Malformed bodies return 422 without echoing their contents. Missing or invalid credentials return 401. The judge can send `{"diet":"veg","allergens":["peanut"],"city":"Pune","budget":500}` without credentials. The returned `{"token":"..."}` works as the MCP bearer token. Public evaluator accounts can use commerce and MCP, receive only cached dish images and cannot run Gemini chat. Trusted chat tests can include `X-Eval-Key`. Supplying a key returns 403 if trusted access is disabled and 401 if the configured key does not match. Rate limits return 429 with Retry-After. Database windows are 10 signups, 15 logins and 60 eval-token requests per minute per peer IP. Login also allows six attempts per peer and email pair per minute. Configure trusted proxies carefully so peer IPs are accurate.

## Commerce

All commerce routes require authentication. Amounts are INR. Item prices come from the stored catalogue and totals have no added fees.

| Method and route | Request and behavior |
|---|---|
| GET /api/restaurants | Search the profile city and open restaurants. Supports tokenized multi-word query, optional cuisine, diet, max_price, min_rating, min_spice, max_eta_minutes and limit. Returns restaurants and up to five variant-grouped dishes per result. |
| GET /api/restaurants/{restaurant_id}/menu | Same filters, with limit applied to dishes. Can browse menus outside the delivery city. Profile dietary and allergen restrictions apply. |
| GET /api/cart | Current version, items, total, ETA, cap and validation warnings. |
| POST /api/cart/items | dish_id, optional positive quantity (default 1), optional max_total to tighten the cap. |
| PATCH /api/cart/items/{dish_id} | Set quantity (1–999). |
| DELETE /api/cart/items/{dish_id} | Remove the line. |
| POST /api/cart/items/{dish_id}/swap | replacement_dish_id; moves the entire quantity atomically. |
| PATCH /api/cart/preferences | diet and max_total (integer INR or null). Saves choices for this and future orders and invalidates previews. |
| PATCH /api/cart/budget | Set max_total, or null to clear it. Also updates a previously saved order budget. |
| POST /api/combos | first_dish_id, second_dish_id, quantity_each, max_total; add both dishes atomically. |
| POST /api/orders/preview | Optional max_total. Returns itemized cart, total, ETA, confirmation_id, expiry and stage. |
| POST /api/orders | Required confirmation_id. Returns order_id and order_ids (one order per restaurant) or CONFIRM_AGAIN with a new ID when total exceeds INR 2,000. A fresh explicit yes is required for each confirmation. |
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
| get_contextual_suggestions | No arguments. Returns the suggestions response below |
| create_group_order | name, restaurant_id, optional budget. Returns a new empty group |
| view_group_cart | group_id (UUID). Returns a member-specific group view |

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

Gemini can request a cancellation review. The server checks the owned order with track_order and asks for the exact reply "confirm cancellation" on the next turn in that conversation within 45 seconds. Any intervening turn clears the request. The commerce cancellation window still applies. User-directed REST and external MCP cancellation keep their existing signatures.

POST /api/images/dishes accepts up to 60 catalogue names of at most 120 characters each in a 32 KiB body. Unknown normalized keys return 422. Each user has 30 batches per minute. Unsplash lookups share 50 requests per hour including fallbacks. Memory entries expire in 15 minutes and database entries age out of reads after 7 days.

GET /api/orders/{order_id}/stream requires authentication and emits order_status events containing the current order while its status changes. It stops at DELIVERED or CANCELLED. Orders are owner-scoped.

GET /api/chat/{conversation_id}/messages requires authentication and returns up to the latest 40 persisted messages (role, content, tool events) for an owned conversation.

## Gemini and deployment limits

Chat allows 30 turns per user per minute. Each Gemini generation, including tool follow-ups, counts toward GEMINI_USER_RPM (24), GEMINI_GLOBAL_RPM (120) and GEMINI_GLOBAL_DAILY (1500 per 24 hours). Limits are shared across workers through PostgreSQL. Exhaustion returns 429 before streaming or an error event during a stream. Confirmation turns do not require a model generation.

GEMINI_API_KEY and LLM_MODEL are private backend settings. Missing settings return 503. Provider errors return a generic error event; HTTP 429 is reported as a request-limit message. The application does not guarantee provider quota or free-tier availability; those limits depend on the selected Google project, model and current Google account terms. Check the Google AI Studio / Gemini API quota page for the active project. Deployment checks require the configured public Render and Vercel URLs; local checks do not establish public availability.

## Order preferences

The dashboard asks for diet and budget before browsing or chatting. These choices persist across checkout and sign-in until explicitly changed. A tighter max_total supplied on an add or preview applies only to the active cart. Checkout restores the saved budget. Account profiles retain delivery details and allergens. Account users must set order preferences before searching or adding dishes. The MCP set_order_preferences tool provides the same choice. Older clients may still supply diet and budget at signup, but must choose again when ordering. Catalogue results group variants of a dish within each restaurant. Restaurant choices retain their own price and ETA.

## Dashboard extensions

All routes below require the existing web session or bearer token. `GET /api/suggestions` returns city, time_period (IST), weather and up to five distinct dishes with restaurant, ETA, price, reason and usual. Suggestions respect the remaining personal cart budget across restaurants. `GET /api/context/weather` returns condition and temperature in Celsius or null. Only city center coordinates go to [Open-Meteo](https://open-meteo.com/en/docs). Weather is optional and cached for 15 minutes. Failures retry after 90 seconds.

| Method and path | Input and behavior |
|---|---|
| GET /api/groups | Up to 30 summaries with member_count and totals, open groups first |
| POST /api/groups | name (1–60 characters), restaurant_id, optional nonnegative integer budget in INR |
| GET /api/groups/{id} | Group, version, total, member labels, subtotals, own-line flags and status |
| GET /api/groups/{id}/menu | Dishes compatible with the host and the requesting member |
| POST /api/groups/{id}/invite | Host gets the same token and expires_at on repeat requests. After expiry the same URL is reactivated for two hours |
| POST /api/groups/invitation | Authenticated preview with token. Returns name and restaurant without joining |
| POST /api/groups/join | token from invitation. Already joined members keep their seat |
| GET /api/groups/{id}/stream | SSE group events with a member-specific group view. Reconnect while active |
| POST /api/groups/{id}/items | dish_id, quantity, version |
| PATCH /api/groups/{id}/items/{line} | Absolute quantity and version, own line only |
| DELETE /api/groups/{id}/items/{line}?version=N | Remove own line |
| POST /api/groups/{id}/preview | Host supplies version and receives the checkout summary and confirmation_id |
| POST /api/groups/{id}/checkout | Host supplies confirmation_id. Above ₹2,000, CONFIRM_AGAIN requires a second approval using the new ID |
| POST /api/groups/{id}/close | Host closes an unplaced cart and revokes its invitation |

Use the latest version after a 409 conflict. Each member orders their own dishes subject to their saved diet, allergens and budget. Each dish must also respect the host’s diet and allergens. The host controls the group budget and delivery address. Groups use one restaurant, up to 20 signed-in members and a two-hour invitation. The host owns the resulting simulated order. The group view shares status without addresses, emails or private profile data. Personal carts keep their items.

### Personal carts across restaurants

Personal cart items may come from multiple open restaurants in the delivery city. A preview shows the combined total and maximum ETA. Confirmation creates a separate simulated order for each restaurant in one transaction. The response retains `order_id` for the first order and includes `order_ids` for all orders. Group orders and meal combos remain single-restaurant.

Allergen labels come from the catalogue. A conservative check also flags explicit allergen words in dish names or egg dish types. These checks cannot verify recipes or cross-contact.

### Google OpenID Connect

`GET /api/auth/google/start` redirects the browser to Google. Register the public frontend origin plus `/api/auth/google/callback` as the OAuth redirect URI. The callback validates the OpenID response and redirects to `/login?google=complete`. The browser then posts to `/api/auth/google/session` with `X-Twiggy-Client: web`. A new user receives 409 `ONBOARDING_REQUIRED` and submits city, address, lat, lng and allergens. Success sets the existing Twiggy HttpOnly session cookie. No Google tokens are exposed to the frontend.
