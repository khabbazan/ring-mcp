"""This module provides tests for the HTTP layer: `api` and `page` return a `Result`, never raise.

The following test cases are included:
    - test_success_retries_server_errors_then_returns_the_data
    - test_failed_rate_limit_becomes_an_error_result
    - test_failed_bad_request_becomes_an_error_result
    - test_success_query_values_are_percent_encoded
    - test_failed_redirect_to_another_host_is_refused
    - test_success_redirect_within_ring_is_followed
"""

import httpx
import pytest
from ring_mcp.services import http
from ring_mcp.services.result import ApiError, Err, Ok


async def test_success_retries_server_errors_then_returns_the_data(fake_api) -> None:
    """"""
    calls: list[int] = []

    def flaky(request: httpx.Request) -> httpx.Response:
        """"""
        calls.append(1)
        return httpx.Response(500) if len(calls) < 3 else httpx.Response(200, json={"results": []})

    fake_api["/api/v1/posts"] = flaky
    assert await http.api("/posts") == Ok({"results": []})
    assert len(calls) == 3


async def test_failed_rate_limit_becomes_an_error_result(fake_api) -> None:
    """"""
    fake_api["/api/v1/posts"] = lambda request: httpx.Response(429)
    result = await http.api("/posts")
    assert isinstance(result, Err) and "rate limiting" in result.message and result.status == 429
    with pytest.raises(ApiError, match="rate limiting"):  # the tool layer unwraps an Err into a ToolError
        result.unwrap()


async def test_failed_bad_request_becomes_an_error_result(fake_api) -> None:
    """"""
    fake_api["/api/v1/posts"] = lambda request: httpx.Response(400, json={"message": "x"})
    result = await http.api("/posts")
    assert isinstance(result, Err) and "HTTP 400" in result.message


async def test_success_query_values_are_percent_encoded(reference_api) -> None:
    """"""
    reference_api["/api/v1/posts"] = {"results": [], "next_page": None}
    await http.api("/posts", [("q", "پژو 206&x=1")])
    call = reference_api.calls[-1]
    assert call.url.params["q"] == "پژو 206&x=1" and "%D9%BE" in str(call.url)


async def test_failed_redirect_to_another_host_is_refused(fake_api) -> None:
    """"""
    fake_api["/a/abcdefgh"] = lambda request: httpx.Response(302, headers={"location": "https://evil.example/x"})
    result = await http.page("/a/abcdefgh")
    assert isinstance(result, Err) and "another site" in result.message


async def test_success_redirect_within_ring_is_followed(fake_api) -> None:
    """"""
    fake_api["/a/hop12345"] = lambda request: httpx.Response(301, headers={"location": "/a/final123"})
    fake_api["/a/final123"] = "<html>ok</html>"
    assert await http.page("/a/hop12345") == Ok("<html>ok</html>")
