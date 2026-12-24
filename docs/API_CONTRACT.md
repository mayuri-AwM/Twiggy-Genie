# API contract

## Available

GET /health is public. HTTP 200 returns `{"status":"ok"}`. It checks only the API process.

## Planned

POST /api/eval/token will accept diet, allergens, city and budget and return a fresh user's bearer token in the token field. Supported diets are veg, jain, eggetarian and nonveg.

Streamable HTTP at /mcp will require bearer authentication. Required tools are search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order and cancel_order. Detailed schemas will follow implementation.
