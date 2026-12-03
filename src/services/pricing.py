"""Client-side price judgement: bait titles, per-m2 prices, deal scores and price statistics."""

import re
from typing import Any

from .core import distribution, fold, main_price, sane, slim

IMPLAUSIBLE = 0.2  # under this share of the uncapped market median: bait / co-op / a deposit, not a deal


_BAIT = re.compile(
    r"فرصت طلایی|خانه[\s‌]?دار[\s‌]?(?:شو|شدن)|خانه اولی|فاقد مسکن|از دست نده|وامدار|قدر.?السهم|سود.?تضمینی|سرمایه.?گذار|سود.?ماهانه|پیش.?فروش"
)


_INSTALMENT = re.compile(r"اقساط")


_NOT_THE_ITEM = re.compile(r"اطلاعیه|پارکینگ|انباری|تعاونی|واگذاری مساکن")


_AREA = re.compile(r"(\d{2,4})\s*(?:متری|متر|m(?![a-z]))")


CAVEAT = "فقط قیمت درخواستیِ تازه‌ترین آگهی‌ها (`age_h` = ساعت از انتشار). در صفحه‌ی آگهی بررسی کن."


def is_bait(card: dict[str, Any], asked: str = "", real_estate: bool = False) -> bool:
    """Whether the title looks like bait that the search did not ask for.

    Instalment wording ('اقساط') is bait only in real estate; for cars or furniture it is a normal payment term.
    """
    title = card.get("title", "")
    match = _BAIT.search(title) or (_INSTALMENT.search(title) if real_estate else None)
    return bool(match) and fold(match.group(0)) not in fold(asked)


def with_areas(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cards whose title or info states an area ('۱۲۰ متر'): adds `area` and `price_per_m2` (whole thousands)."""
    for card in cards:
        area_match = _AREA.search(fold(f"{card.get('title', '')} {card.get('info', '')}"))
        if area_match and 15 <= int(area_match.group(1)) <= 5000 and card.get("price"):
            card["area"] = int(area_match.group(1))
            card["price_per_m2"] = card["price"] // card["area"] // 1000 * 1000
    return [card for card in cards if card.get("price_per_m2")]


def deal_score(
    card: dict[str, Any], median: int | None, query: str | None = None, per_square_metre: bool = False
) -> dict[str, Any]:
    """An ad with `deal_score` 0-100 and `reasons`: price (or price per m2) vs the peers' median (up to 60), photos,
    freshness and secure payment (up to 40 together), minus penalties for bait-like prices and non-sale titles."""
    scored_card = dict(card)
    score, why = 0, []
    if median:
        percentage_below = round(
            (median - (card["price_per_m2"] if per_square_metre else main_price(card))) / median * 100
        )
        scored_card["below_median_pct"] = percentage_below
        if percentage_below > 70:
            scored_card["too_good"] = True
            score -= 30
            why.append(f"{percentage_below}% under the median: probably bait or a wrong price (-30)")
        elif percentage_below > 0:
            points = min(percentage_below, 30) * 2
            score += points
            why.append(f"{percentage_below}% below the median (+{points})")
        else:
            why.append(f"{'at' if percentage_below == 0 else f'{-percentage_below}% above'} the median (+0)")
    if card.get("photos", 0) >= 3:
        score += 15
        why.append("3+ photos (+15)")
    if card.get("age_h") is not None and card["age_h"] <= 24:
        score += 10
        why.append("published in the last 24 h (+10)")
    if card.get("escrow"):
        score += 10
        why.append("secure payment offered (+10)")
    if _NOT_THE_ITEM.search(f"{card.get('title', '')}") and not _NOT_THE_ITEM.search(query or ""):
        score -= 40
        why.append("looks like a notice, parking, storage or co-op transfer, not a normal sale (-40)")
    scored_card["deal_score"], scored_card["reasons"] = max(0, min(100, score)), why
    return scored_card


def stats_of(cards: list[dict[str, Any]]) -> dict[str, Any]:
    """Price distribution of trustworthy cards: sale price, or deposit and rent for rentals."""
    sale = [card["price"] for card in cards if card.get("price") and not card.get("suspect_price")]
    rent = [card["rent"] for card in cards if card.get("rent")]
    deposit = [card["deposit"] for card in cards if card.get("deposit")]
    return slim(
        {"price": distribution(sane(sale)), "rent": distribution(sane(rent)), "deposit": distribution(sane(deposit))}
    )
