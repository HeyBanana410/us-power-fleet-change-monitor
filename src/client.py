"""Small async HTTP client with bounded retries and backoff."""
import asyncio
import random

import httpx


class AsyncRetryClient:
    def __init__(self, *, attempts: int = 4, timeout=None, client=None):
        self.attempts = attempts
        timeout = timeout or httpx.Timeout(connect=15.0, read=60.0, write=15.0, pool=15.0)
        self._client = client or httpx.AsyncClient(
            timeout=timeout, follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"},
        )
        self._owns_client = client is None

    async def _get(self, url: str, decode):
        for attempt in range(self.attempts):
            try:
                response = await self._client.get(url)
                response.raise_for_status()
                return decode(response)
            except (httpx.HTTPError, ValueError):
                if attempt + 1 == self.attempts:
                    raise
                await asyncio.sleep(min(8.0, 2.0 * (2 ** attempt)) + random.random() * 0.1)

    async def get_json(self, url: str):
        return await self._get(url, lambda response: response.json())

    async def get_bytes(self, url: str):
        return await self._get(url, lambda response: response.content)

    async def close(self):
        if self._owns_client:
            await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        await self.close()
