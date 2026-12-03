"""Synthetic `/posts` results for tests that need exact publication times."""

from typing import Any


def build_ad_results(count: int, *, first_hour: int = 8) -> list[dict[str, Any]]:
    """`count` ads published one hour apart on 2026-12-03, oldest first."""
    return [
        {
            "id": f"ad{index:07d}",
            "title": f"title {index}",
            "published_at": f"2026-12-03T{first_hour + index:02d}:00:00+03:30",
            "prices": [],
        }
        for index in range(count)
    ]
