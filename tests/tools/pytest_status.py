"""Tests for ring_status."""

import pytest
from ring_mcp.services.result import Err, Ok
from ring_mcp.tools import status


async def test_success_working_status_suggests_example_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    """A reachable Ring comes with example requests the agent offers to the user."""

    async def fine(*_args: object, **_kwargs: object) -> Ok[dict]:
        return Ok({})

    monkeypatch.setattr(status, "api", fine)
    answer = await status.ring_status()
    assert answer["ring"]["ok"] and answer["example_requests"] == status.EXAMPLES


async def test_failed_unreachable_status_has_no_suggestions(monkeypatch: pytest.MonkeyPatch) -> None:
    """When Ring is down nothing is offered, only the error."""

    async def down(*_args: object, **_kwargs: object) -> Err:
        return Err("down")

    monkeypatch.setattr(status, "api", down)
    answer = await status.ring_status()
    assert not answer["ring"]["ok"] and "example_requests" not in answer
