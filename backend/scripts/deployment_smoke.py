"""Check a deployed frontend, API health, and authenticated public MCP flow."""
import argparse
import asyncio

import httpx

from scripts.mcp_smoke import run as run_mcp


def main(api_url: str, frontend_url: str) -> None:
    api_url = api_url.rstrip("/")
    frontend_url = frontend_url.rstrip("/")
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        health = client.get(api_url + "/health")
        health.raise_for_status()
        assert health.json() == {"status": "ok"}, health.text

        unauthenticated = client.post(api_url + "/mcp")
        assert unauthenticated.status_code == 401, unauthenticated.text

        page = client.get(frontend_url)
        page.raise_for_status()
        assert "Twiggy" in page.text or "Genie" in page.text, "Frontend did not return the Twiggy Genie page."

    asyncio.run(run_mcp(api_url))
    print("Public frontend, API health, MCP authentication, tool schemas, and order flow passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("api_url", help="Public backend origin, for example https://twiggy-api.onrender.com")
    parser.add_argument("frontend_url", help="Public Vercel origin")
    args = parser.parse_args()
    main(args.api_url, args.frontend_url)

