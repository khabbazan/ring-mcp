"""Server status."""

import os
import time
from typing import Any

from .. import __version__
from ..registry import tool
from ..services import core, store
from ..services.http import api
from ..services.result import Err, Ok

EXAMPLES = [
    "ارزان‌ترین لپ‌تاپ گیمینگ در تبریز را نشان بده",
    "یک آپارتمان دوخوابه در شیراز زیر ۵ میلیارد تومان پیدا کن",
    "میانه‌ی قیمت پراید ۱۱۱ در کرج چقدر است؟",
]


@tool("Server status")
async def ring_status() -> dict[str, Any]:
    """Is ring.ir reachable and how fast: version, a live latency check, caches and local watch state.

    Call when other tools fail: tells a blocked network from a bad argument.
    """
    started_at = time.monotonic()
    match await api("/posts", [("limit", "1")]):
        case Ok():
            reach: dict[str, Any] = {"ok": True, "latency_ms": round((time.monotonic() - started_at) * 1000)}
        case Err(message):
            reach = {"ok": False, "error": message}
    state = store.load()
    hint: dict[str, Any] = {"example_requests": EXAMPLES} if reach["ok"] else {}
    return {
        **hint,
        "version": __version__,
        "ring": reach,
        "proxy": bool(os.environ.get("RING_MCP_PROXY")),
        "cached": sorted(cache_key.split(":")[0] for cache_key in core._CACHE),
        "state_file": str(store.path()),
        "watches": len(state["watches"]),
        "price_histories": len(state["history"]),
    }
