"""Fixtures shared by every test module: a fake ring.ir, a frozen clock, an isolated state file and an MCP client."""

import inspect
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
from mcp import Client
from ring_mcp.server import mcp
from ring_mcp.services import core, http

from tests.factory import FROZEN_NOW, read_fixture


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Run every coroutine test on the anyio plugin without a per-module marker (like `asyncio_mode = auto`)."""
    for item in items:
        if getattr(item, "function", None) and inspect.iscoroutinefunction(item.function):
            item.add_marker(pytest.mark.anyio)


@pytest.fixture
def anyio_backend() -> str:
    """"""
    return "asyncio"


@pytest.fixture(autouse=True)
def isolated_state(monkeypatch: pytest.MonkeyPatch, tmp_path: Any, request: pytest.FixtureRequest) -> Iterator[None]:
    """Each test gets empty caches, a frozen clock, no jitter, no retry delay and its own state file."""
    http.set_transport(None)
    core._CACHE.clear()
    monkeypatch.setattr(http, "RETRY_DELAY", 0)
    monkeypatch.setattr(http, "JITTER", (0, 0))
    monkeypatch.setenv("RING_MCP_STATE", str(tmp_path / "state.json"))
    if "integration" not in request.keywords:
        monkeypatch.setattr(core, "now", lambda: FROZEN_NOW)
    yield
    http.set_transport(None)


class FakeApi(dict):
    """Route table for a fake ring.ir.

    Keys are URL paths (`/api/v1/posts`); values are a dict or list (JSON), a str (HTML) or a callable
    `(request) -> httpx.Response`. Unknown paths answer 404 like the real site. Every call is recorded in `calls`.
    """

    calls: list[httpx.Request]

    def query(self, call_index: int = -1) -> dict[str, list[str]]:
        """The query parameters of a recorded call."""
        parameters = self.calls[call_index].url.params
        return {key: parameters.get_list(key) for key in set(parameters.keys())}


@pytest.fixture(name="fake_api")
def build_fake_api() -> FakeApi:
    """"""
    routes = FakeApi()
    routes.calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        """"""
        routes.calls.append(request)
        target = routes.get(request.url.path)
        if target is None:
            return httpx.Response(404, json={"message": "Not Found", "title": ""})
        if callable(target):
            return target(request)
        if isinstance(target, str):
            return httpx.Response(200, text=target, headers={"content-type": "text/html"})
        return httpx.Response(200, json=target)

    http.set_transport(httpx.MockTransport(handler))
    return routes


@pytest.fixture(name="reference_api")
def build_reference_api(fake_api: FakeApi) -> FakeApi:
    """The fake ring.ir with the reference data every search needs (zones, categories, filter forms)."""
    fake_api["/api/v1/zones"] = read_fixture("zones.json")
    fake_api["/api/v1/categories"] = read_fixture("categories.json")
    fake_api["/api/v1/categories/car/ui/filter"] = read_fixture("filters_car.json")
    fake_api["/api/v1/categories/rent-apartment/ui/filter"] = read_fixture("filters_rent.json")
    return fake_api


@pytest.fixture(name="posts_api")
def build_posts_api(reference_api: FakeApi) -> FakeApi:
    """The reference fake with a car listing and one car ad page."""
    reference_api["/api/v1/posts"] = read_fixture("posts_car.json")
    reference_api["/a/vlvx8zyr1jWW"] = read_fixture("ad_car.html")
    return reference_api


@pytest.fixture(name="client")
async def build_client() -> AsyncIterator[Client]:
    """An in-memory MCP client whose `call_tool` results carry parsed JSON in `structured_content`, when the answer is JSON."""
    async with Client(mcp, raise_exceptions=True) as client:
        original_call_tool = client.call_tool

        async def call_and_parse(*arguments: Any, **keyword_arguments: Any) -> Any:
            """"""
            result = await original_call_tool(*arguments, **keyword_arguments)
            if not result.is_error:
                try:
                    result.structured_content = json.loads(result.content[0].text)
                except ValueError:  # a table answer is markdown, not JSON: read it from `content`
                    result.structured_content = None
            return result

        client.call_tool = call_and_parse
        yield client
