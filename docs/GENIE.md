# Running Genie

Start the API on localhost:8000 from backend and Vite on localhost:5173 from frontend. Apply migrations first. Configure DATABASE_URL, JWT_SECRET, GEMINI_API_KEY and LLM_MODEL in the private backend environment. MCP_PUBLIC_URL should point at this backend's /mcp endpoint. VITE_API_URL is the API origin. Match FRONTEND_ORIGIN to the exact Vite origin.

## External clients

POST /api/eval/token with the JSON profile from API_CONTRACT.md. Use the resulting token for the Authorization bearer header in MCP Inspector or a client that supports manually configured headers. Select Streamable HTTP and connect to http://localhost:8000/mcp. Tool discovery supplies the current input and output schemas. Catalog descriptions and credentials are excluded from business results.

| Tool | Inputs |
|---|---|
| search_restaurants | Optional query, cuisine, diet, max_price, min_rating, min_spice, max_eta_minutes, limit |
| get_menu | restaurant_id and optional query, max_price, limit |
| add_to_cart | dish_id, optional quantity and max_total |
| view_cart | Empty object |
| preview_order | Optional max_total |
| place_order | confirmation_id |
| track_order, cancel_order | order_id |
| update_cart, swap_dish, remove_from_cart | dish_id with absolute quantity, replacement_dish_id, or no additional fields respectively |
| build_meal_combo | max_total, optional quantity_each and max_eta_minutes |
| add_combo | first_dish_id, second_dish_id, quantity_each, max_total |

Outputs include restaurant and dish lists, itemized carts, previews with expiry, order IDs and status timelines. An above-limit placement returns CONFIRM_AGAIN with a new ID. Business rejections are MCP tool errors. The same guarded database services power REST and MCP.

## Agent and browser walkthrough

Register with your delivery profile or sign in. Explore supports direct menu search. Genie discovers tools via an authenticated HTTP MCP client and sends their schemas to Gemini. The chat streams text, tool calls, structured results and usage events. Tool results persist with the conversation. A preview ends the current turn. A new explicit confirmation consumes the stored ID for the same user and conversation. The model's offered tool list excludes place_order. Database locks protect placement against duplicate requests.

Genie receives the last 16 messages and up to three favorites from the user's delivered orders. Ask for a combo to receive same-restaurant options, then use Add combo to add both items atomically. The cart panel shows current items and quantity controls. Review order shows items, total and ETA. Confirm separately. Orders shows history and live tracking. Profile edits update delivery preferences. Dictation, where supported, fills editable text. Press Send to submit it. Speech recognition may use the browser vendor's speech service. Speak replies is optional.

## Repeatable checks

From backend run python -m scripts.mcp_smoke http://localhost:8000 for a real HTTP protocol round trip using two new eval accounts. Run python -m scripts.chat_smoke http://localhost:8000 for a live three-turn Gemini check. Each script creates simulated order records. The latter uses Gemini quota. These checks are separate from the Step 7 intent evaluation.

## Hosting

The Render blueprint configures one free web service. Set backend secrets privately in Render. Set MCP_PUBLIC_URL to the exact public HTTPS endpoint including /mcp, and FRONTEND_ORIGIN to the browser app origin. Use frontend as the Vercel root, npm run build, dist output and VITE_API_URL pointing to the Render HTTPS origin. Verify both smoke commands against the public service after deployment.

## Artwork

The landing page uses a locally served food photograph from [Unsplash](https://images.unsplash.com/photo-1512621776951-a57141f2eefd). The layout, typography and colors are specific to Twiggy Genie.
