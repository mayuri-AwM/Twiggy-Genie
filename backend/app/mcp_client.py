from contextlib import asynccontextmanager
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from app.config import Settings


@asynccontextmanager
async def connect(token, url=None):
    async with httpx2.AsyncClient(headers={"Authorization": "Bearer " + token}, timeout=30) as http:
        channel = streamable_http_client(url or Settings().mcp_public_url, http_client=http)
        async with Client(channel, mode="legacy", read_timeout_seconds=35) as client:
            yield client
