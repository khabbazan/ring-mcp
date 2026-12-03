"""The only HTTP code: one shared client for ring.ir.

Ring serves a public JSON API under `https://ring.ir/api/v1` (no token or cookie for reads) and server-rendered ad
pages under `/a/<id>`. Every call is a GET. Concurrency is capped, calls are retried on timeouts, dropped
connections, 429 and 5xx with jittered backoff, and HTTP failures become `Err` results whose message the model can act on.
Never call `/api/v1/events` (analytics beacons), chat or contact endpoints from here.
"""

import asyncio
import os
import random
from collections.abc import Sequence
from typing import Any

import httpx

from .result import Err, Ok, Result

SITE = "https://ring.ir"
API = f"{SITE}/api/v1"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
}
MAX_CONCURRENCY = 2
JITTER = (0.1, 0.4)
RETRY_DELAY = 0.6
MAX_RETRIES = 2
MAX_RETRY_WAIT = 10

type Params = Sequence[tuple[str, str]]

_transport: httpx.AsyncBaseTransport | None = None
_client: httpx.AsyncClient | None = None
_limit: asyncio.Semaphore | None = None


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Swap the transport (tests use httpx.MockTransport) and drop the current client."""
    global _transport, _client, _limit
    _transport, _client, _limit = transport, None, None


def _get_client() -> tuple[httpx.AsyncClient, asyncio.Semaphore]:
    """The shared client and its concurrency limit, created on first use."""
    global _client, _limit
    if _client is None:
        proxy = os.environ.get("RING_MCP_PROXY") or None
        _client = httpx.AsyncClient(
            transport=_transport,
            proxy=proxy if _transport is None else None,
            headers=HEADERS,
            timeout=30,
            follow_redirects=False,
            trust_env=False,
        )
        _limit = asyncio.Semaphore(MAX_CONCURRENCY)
    assert _limit is not None
    return _client, _limit


def _message(response: httpx.Response) -> str:
    """A message the model can act on for a failed HTTP status."""
    code = response.status_code
    if code == 400:
        return "ring.ir rejected the parameters (HTTP 400). Check the category code, zone id and filter keys."
    if code == 403:
        return "ring.ir refused the request (HTTP 403). Turn off VPN/proxy or set RING_MCP_PROXY."
    if code == 404:
        return "Not found on ring.ir (HTTP 404). The ad may have been removed."
    if code == 429:
        return "ring.ir is rate limiting requests (HTTP 429). Wait a minute before retrying."
    if code >= 500:
        return f"ring.ir had a server error (HTTP {code}). Try again later."
    return f"ring.ir rejected the request (HTTP {code})."


async def _send(
    path: str, params: Params | None, *, follow: bool = False, accepted_statuses: tuple[int, ...] = ()
) -> Result[httpx.Response]:
    """GET with a concurrency cap and retries; `Err` once the retries are spent."""
    client, limit = _get_client()
    url = path if path.startswith("http") else f"{SITE}{path}"
    for attempt in range(MAX_RETRIES + 1):
        try:
            async with limit:
                await asyncio.sleep(random.uniform(*JITTER))
                response = await client.get(url, params=list(params) if params else None, follow_redirects=follow)
        except httpx.TimeoutException:
            failure = Err("ring.ir did not answer in time. Try again in a moment.")
        except httpx.RequestError as error:
            failure = Err(f"Could not reach ring.ir ({type(error).__name__}). Check the internet connection.")
        else:
            if response.status_code < 400 or response.status_code in accepted_statuses:
                return Ok(response)
            failure = Err(_message(response), response.status_code)
        retry = failure.status is None or failure.status == 429 or failure.status >= 500
        if attempt == MAX_RETRIES or not retry:
            return failure
        await asyncio.sleep(min(RETRY_DELAY * 2**attempt * random.uniform(1, 1.5), MAX_RETRY_WAIT))
    raise AssertionError("unreachable")


async def api(path: str, params: Params | None = None) -> Result[dict[str, Any]]:
    """GET `/api/v1<path>` and return the parsed JSON object. Query values are percent-encoded by httpx."""
    match await _send(f"/api/v1{path}", params):
        case Err() as error:
            return error
        case Ok(response):
            try:
                data = response.json()
            except ValueError:
                return Err(f"ring.ir returned a non-JSON response for {path}.", response.status_code)
            return Ok(data if isinstance(data, dict) else {})


async def page(path: str) -> Result[str]:
    """GET a server-rendered page (an ad) and return its HTML. Redirects are followed by hand and only within ring.ir."""
    url = path
    for _ in range(4):
        match await _send(url, None, follow=False, accepted_statuses=(200, 301, 302, 307, 308)):
            case Err() as error:
                return error
            case Ok(response):
                if response.status_code == 200:
                    return Ok(response.text)
                url = str(response.url.join(response.headers.get("location", "")))
                if httpx.URL(url).host not in ("ring.ir", "www.ring.ir"):
                    return Err("ring.ir redirected to another site; refusing to follow.")
    return Err("ring.ir redirected too many times.")
