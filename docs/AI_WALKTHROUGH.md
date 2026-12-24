# Walkthrough

## Step 0

Start both processes using the README. Open the React page and select Check again. The browser requests GET /health and checks both the response status and JSON. FastAPI allows the configured frontend origin. Stop the backend and retry to demonstrate the unavailable state.

This separates basic connectivity from later database and Gemini checks. Only the API base URL is exposed to the frontend. The server reads private configuration locally.
