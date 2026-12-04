"""Shared helpers: Persian text folding, price parsing and statistics, cached reference data (categories, zones, filter
schemas), query building and the paged search loop. Tool modules import from here; nothing here is a tool."""

import difflib
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any
from urllib.parse import parse_qs, urlencode, urlparse

from pydantic import Field

from .http import SITE, api
from .result import Err, Ok, Result
from .seen import remember

# ---------------------------------------------------------------- text and numbers

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_FOLD = str.maketrans(
    {"ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "ہ": "ه", "أ": "ا", "إ": "ا", "آ": "ا", "‌": " "}
)
_MARKS = re.compile("[ً-ٰٟ‏‎‪-‮]")


def fold(text: Any) -> str:
    """Normalise Persian/Arabic letter variants, digits, ZWNJ and case so 'كيا' == 'کیا' and '۱۴۰۰' == '1400'."""
    folded = _MARKS.sub("", str(text or "")).translate(_DIGITS).translate(_FOLD).lower()
    return re.sub(r"\s+", " ", folded).strip()


def to_integer(text: Any) -> int | None:
    """'۳٬۵۰۰٬۰۰۰ تومان' -> 3500000; None when there are no digits."""
    digits = "".join(character for character in str(text or "").translate(_DIGITS) if character.isdigit())
    return int(digits) if digits else None


_CACHE: dict[str, tuple[float, Any]] = {}
HOUR = 3600


async def cached[T](key: str, time_to_live: float, make: Callable[[], Awaitable[Result[T]]]) -> Result[T]:
    """Cache the `Ok` value of `make` for `time_to_live` seconds; an `Err` is returned as is and never cached."""
    hit = _CACHE.get(key)
    if hit and time.monotonic() - hit[0] < time_to_live:
        return Ok(hit[1])
    result = await make()
    if isinstance(result, Ok):
        _CACHE[key] = (time.monotonic(), result.value)
    return result


def now() -> datetime:
    """The current time; tests replace it with a frozen clock."""
    return datetime.now(UTC)


def parse_time(text: Any) -> datetime | None:
    """Ring's ISO stamps carry an offset ('2026-12-02T17:45:13+03:30'); returns an aware datetime."""
    try:
        return datetime.fromisoformat(str(text))
    except ValueError:
        return None


_KEEP_EMPTY = {"ads", "best_value", "closest_to_budget", "deals"}


def slim(data: dict[str, Any]) -> dict[str, Any]:
    """Drop None, False, empty strings and empty containers (0 stays: a free price is real)."""
    return {
        key: value
        for key, value in data.items()
        if value is not None
        and value is not False
        and value != ""
        and value != {}
        and (value != [] or key in _KEEP_EMPTY)
    }


def percentile(sorted_values: list[int], fraction: float) -> int:
    """The value at `fraction` (0-1) of the sorted values, interpolated."""
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * fraction
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    return round(
        sorted_values[lower_index]
        + (sorted_values[upper_index] - sorted_values[lower_index]) * (position - lower_index)
    )


def sane(values: list[int]) -> list[int]:
    """Drop prices under a tenth of the median (deposits, parts, bait) so one junk ad cannot skew statistics."""
    sorted_values = sorted(values)
    return (
        [price for price in sorted_values if price * 10 >= sorted_values[len(sorted_values) // 2]]
        if sorted_values
        else []
    )


def distribution(values: list[int]) -> dict[str, int] | None:
    """Count, min, p10, p25, median, p75, p90, max, mean of a list of prices."""
    sorted_values = sorted(values)
    if not sorted_values:
        return None
    return {
        "n": len(sorted_values),
        "min": sorted_values[0],
        "p10": percentile(sorted_values, 0.1),
        "p25": percentile(sorted_values, 0.25),
        "median": percentile(sorted_values, 0.5),
        "p75": percentile(sorted_values, 0.75),
        "p90": percentile(sorted_values, 0.9),
        "max": sorted_values[-1],
        "mean": round(sum(sorted_values) / len(sorted_values)),
    }


def rank(query: str, names: list[str]) -> int:
    """0 exact, 1 prefix, 2 contains, 9 no match (all folded)."""
    best = 9
    for name in names:
        if not name:
            continue
        if name == query:
            return 0
        if name.startswith(query):
            best = min(best, 1)
        elif query in name:
            best = min(best, 2)
    return best


# ---------------------------------------------------------------- reference data: zones and categories


async def zones() -> Result[list[dict[str, Any]]]:
    """Provinces and cities (1,204): id, title, slug, parent_id (province id for a city), level."""

    async def load() -> Result[list[dict[str, Any]]]:
        """"""
        match await api("/zones", [("level", "city"), ("level", "province")]):
            case Err() as error:
                return error
            case Ok(data):
                rows = data.get("results") or []
        return Ok(
            [
                {
                    "id": zone["id"],
                    "title": zone.get("title", ""),
                    "slug": zone.get("slug", ""),
                    "parent_id": zone.get("parent_id"),
                    "level": zone.get("level") or "country",
                }
                for zone in rows
                if zone.get("id")
            ]
        )

    return await cached("zones", HOUR, load)


_NATIONWIDE = {"", "iran", "ایران", "سراسر ایران", "همه", "all"}


async def resolve_zone(text: str | None) -> Result[dict[str, Any] | None]:
    """'تهران' (the city), 'استان تهران' (the province), a slug ('tehran-province') or a zone id -> zone dict.
    `Ok(None)` means all of Iran. Unknown names give an `Err` with close suggestions."""
    folded_text = fold(text)
    if folded_text in _NATIONWIDE:
        return Ok(None)
    match await zones():
        case Err() as error:
            return error
        case Ok(all_zones):
            rows = [zone for zone in all_zones if zone["level"] in ("city", "province")]
    by_id = next((zone for zone in rows if zone["id"] == (text or "").strip()), None)
    if by_id:
        return Ok(by_id)
    by_slug = next((zone for zone in rows if zone["slug"] == folded_text), None)
    if by_slug:
        return Ok(by_slug)
    province = re.match(r"استان\s+(.+)", folded_text)
    if province:
        pool, province_query = (
            [zone for zone in rows if zone["level"] == "province"],
            fold("استان " + province.group(1)),
        )
    else:
        pool, province_query = rows, folded_text
    scored = sorted(
        (
            (
                rank(province_query, [fold(zone["title"]), zone["slug"]]),
                0 if zone["level"] == "city" else 1,
                len(zone["title"]),
                zone,
            )
            for zone in pool
        ),
        key=lambda scored_item: scored_item[:3],
    )
    scored = [scored_item for scored_item in scored if scored_item[0] < 9]
    if scored:
        return Ok(scored[0][3])
    close = difflib.get_close_matches(text or "", [zone["title"] for zone in rows], n=5, cutoff=0.5)
    return Err(f"Unknown place '{text}'. Close matches: {close or 'none'}. Search names with ring_places.")


async def categories() -> Result[list[dict[str, Any]]]:
    """Flat category tree (240 nodes): code, name, parent, level, path, leaf."""

    async def load() -> Result[list[dict[str, Any]]]:
        """"""
        match await api("/categories"):
            case Err() as error:
                return error
            case Ok(data):
                rows = data.get("results") or []
        by_code = {category["code"]: category for category in rows}
        children: dict[str | None, list[str]] = {}
        for category in rows:
            children.setdefault(category.get("parent_code"), []).append(category["code"])

        def path(code: str) -> list[str]:
            """"""
            out, seen = [], set()
            while code in by_code and code not in seen:
                seen.add(code)
                out.append(by_code[code]["name"])
                code = by_code[code].get("parent_code") or ""
            return out[::-1]

        flat = []
        for category in rows:
            category_path = path(category["code"])
            flat.append(
                {
                    "code": category["code"],
                    "name": category.get("name", ""),
                    "parent": category.get("parent_code") or None,
                    "level": len(category_path),
                    "path": category_path,
                    "leaf": category["code"] not in children,
                    "keywords": category.get("search_keywords") or "",
                }
            )
        return Ok(flat)

    return await cached("categories", HOUR, load)


def match_categories(text: str, flat: list[dict[str, Any]], limit: int = 10) -> list[dict[str, Any]]:
    """Categories whose code, name or keywords match the text, best first."""
    folded_text = fold(text)
    scored = []
    for category in flat:
        match_rank = rank(folded_text, [fold(category["code"]), fold(category["name"])])
        if match_rank == 9 and folded_text in fold(category["keywords"]):
            match_rank = 3
        if match_rank < 9:
            scored.append((match_rank, -category["level"], category))
    if not scored and len(words := folded_text.split()) > 1:
        for category in flat:
            haystack = " ".join([fold(category["code"]), fold(category["name"]), fold(category["keywords"])])
            matched = sum(word in haystack for word in words)
            if matched:
                scored.append((4 + len(words) - matched, -category["level"], category))
    scored.sort(key=lambda scored_item: scored_item[:2])
    return [category for _, _, category in scored[:limit]]


async def resolve_category(text: str | None) -> Result[str | None]:
    """Category code or Persian name -> code. `Ok(None)` (None/empty input) means all categories."""
    if not text or text.strip().lower() in ("root", "all"):
        return Ok(None)
    match await categories():
        case Err() as error:
            return error
        case Ok(flat):
            pass
    code = text.strip()
    if any(category["code"] == code for category in flat):
        return Ok(code)
    found = match_categories(text, flat, 1)
    if found and rank(fold(text), [fold(found[0]["name"]), fold(found[0]["code"])]) <= 1:
        return Ok(found[0]["code"])
    close = [f"{category['code']} ({category['name']})" for category in match_categories(text, flat, 5)]
    return Err(f"Unknown category '{text}'. Candidates: {close or 'none'}. List them with ring_categories.")


async def is_under(code: str | None, roots: tuple[str, ...]) -> Result[bool]:
    """Whether the category, or one of its parents, is one of the `roots` codes."""
    match await categories():
        case Err() as error:
            return error
        case Ok(rows):
            flat = {category["code"]: category for category in rows}
    while code in flat:
        if code in roots:
            return Ok(True)
        code = flat[code]["parent"]
    return Ok(False)


async def is_property_sale(code: str | None) -> Result[bool]:
    """Whether the category, or one of its parents, is property for sale."""
    return await is_under(code, ("buy-residential", "buy-commercial-property"))


async def is_long_rent(code: str | None) -> Result[bool]:
    """Whether the category is a residential or commercial rental (deposit and monthly rent)."""
    return await is_under(code, ("rent-residential", "rent-commercial-property"))


async def is_vehicle(code: str | None) -> Result[bool]:
    """Whether the category is under the vehicles top level."""
    return await is_under(code, ("vehicles",))


async def is_real_estate(code: str | None) -> Result[bool]:
    """Whether the category is under the real estate top level."""
    return await is_under(code, ("real-estate",))


# ---------------------------------------------------------------- filter schemas


@dataclass
class Spec:
    """One filter input of a category: key, kind, label, unit and options."""

    key: str
    kind: str  # range | select | switch | location
    label: str = ""
    unit: str = ""
    options: list[tuple[str, str]] = field(default_factory=list)  # (value, label)
    steps: list[str] = field(default_factory=list)


def parse_filters(data: dict[str, Any]) -> list[Spec]:
    """The `ui/filter` component tree -> one Spec per input `model`."""
    specs: list[Spec] = []

    def walk(node: Any) -> None:
        """Collect every filter input of the component tree."""
        if isinstance(node, list):
            for child in node:
                walk(child)
        elif isinstance(node, dict):
            key, node_type = node.get("model"), node.get("type", "")
            if key and node_type:
                attributes = node.get("attributes") or {}
                title = attributes.get("title") or attributes.get("range_title") or ""
                unit_match = re.search(r"\(([^)]+)\)", title)
                spec = Spec(
                    key=key,
                    kind={
                        "RangeInput": "range",
                        "FilterSwitchRow": "switch",
                        "MultipleSelectLocationList": "location",
                    }.get(node_type, "select"),
                    label=re.sub(r"\s*\([^)]*\)", "", title).strip(),
                    unit=unit_match.group(1) if unit_match else "",
                )
                for option in node.get("options") or []:
                    if option.get("data") not in (None, "") and option.get("display") != "Root":
                        spec.options.append((str(option["data"]), str(option.get("display") or option["data"])))
                for suggestion in attributes.get("suggestions") or []:
                    if suggestion.get("label"):
                        spec.steps.append(suggestion["label"])
                specs.append(spec)
            for child in node.values():
                walk(child)

    walk(data)
    seen: set[str] = set()
    return [spec for spec in specs if not (spec.key in seen or seen.add(spec.key))]


async def filter_specs(category: str) -> Result[dict[str, Spec]]:
    """The filter inputs of a category by key, cached for an hour."""

    async def load() -> Result[dict[str, Spec]]:
        """"""
        match await api(f"/categories/{category}/ui/filter", [("hasCityLevel", "false")]):
            case Err() as error:
                return error
            case Ok(data):
                return Ok({spec.key: spec for spec in parse_filters(data)})

    return await cached(f"filters:{category}", HOUR, load)


# ---------------------------------------------------------------- query building

LIMIT = 50  # the API accepts up to 50 ads per page (100 is a 400)
_SWITCHES = {"has_image": "has_image", "is_urgent": "is_urgent", "has_escrow_payment": "has_escrow_payment"}


@dataclass
class SearchQuery:
    """A resolved Ring search: zone, category, text and encoded filters."""

    zone: dict[str, Any] | None
    category: str | None
    query: str
    filters: list[tuple[str, str]]
    applied: dict[str, Any] = field(default_factory=dict)
    ignored: list[str] = field(default_factory=list)
    category_name: str | None = None

    def params(self, cursor: str | None = None, limit: int = LIMIT) -> list[tuple[str, str]]:
        """The query parameters of a `/posts` request."""
        parameters: list[tuple[str, str]] = []
        if self.category:
            parameters.append(("category_code", self.category))
        if self.zone:
            parameters.append(("zone", self.zone["id"]))
        if self.query:
            parameters.append(("q", self.query))
        parameters += self.filters
        parameters.append(("limit", str(limit)))
        if cursor:
            parameters.append(("cursor", cursor))
        return parameters

    def web_url(self) -> str | None:
        """A ring.ir address for the same place and category (filters are not expressible), else None."""
        if self.query:
            return f"{SITE}/posts?" + urlencode(
                [("q", self.query), *([("category_code", self.category)] if self.category else [])]
            )
        place = self.zone["slug"] if self.zone else "iran"
        return f"{SITE}/s/{place}" + (f"/{self.category}" if self.category else "")

    def head(self) -> dict[str, Any]:
        """The summary of this search that tool answers echo."""
        return slim(
            {
                "place": self.zone["title"] if self.zone else "سراسر ایران",
                "category": self.category,
                "category_name": self.category_name,
                "query": self.query,
                "applied": self.applied,
                "ignored": self.ignored,
            }
        )


def _range(value: Any) -> str | None:
    """Encode a range value as Ring's `min-max` text, or None when it is empty."""
    if isinstance(value, dict):
        low, high = value.get("min"), value.get("max")
    elif isinstance(value, (list, tuple)) and len(value) == 2:
        low, high = value
    else:
        low = high = value
    low_text = "" if low in (None, "") else str(int(float(low)))
    high_text = "" if high in (None, "") else str(int(float(high)))
    return f"{low_text}-{high_text}" if low_text or high_text else None


async def build_query(
    place: str | None = None,
    category: str | None = None,
    query: str | None = None,
    *,
    min_price: int | None = None,
    max_price: int | None = None,
    min_deposit: int | None = None,
    max_deposit: int | None = None,
    has_image: bool | None = None,
    urgent: bool | None = None,
    filters: dict[str, Any] | None = None,
) -> Result[SearchQuery]:
    """Turn friendly arguments into a Ring search. Filters the category does not have are listed in `ignored`
    (Ring silently drops unknown keys), never sent."""
    match await resolve_zone(place):
        case Err() as error:
            return error
        case Ok(zone):
            pass
    match await resolve_category(category):
        case Err() as error:
            return error
        case Ok(category_code):
            pass
    specs: dict[str, Spec] = {}
    if category_code:
        match await filter_specs(category_code):
            case Err() as error:
                return error
            case Ok(specs):
                pass
    search_query = SearchQuery(zone, category_code, (query or "").strip(), [])
    if category_code:
        match await categories():
            case Ok(flat):
                search_query.category_name = next((c["name"] for c in flat if c["code"] == category_code), None)
            case Err():
                pass
    want: dict[str, Any] = {}
    price_key = next((option_key for option_key in ("price__buy", "price__rent") if option_key in specs), "price__buy")
    if min_price is not None or max_price is not None:
        want[price_key] = {"min": min_price, "max": max_price}
    if min_deposit is not None or max_deposit is not None:
        want["price__deposit"] = {"min": min_deposit, "max": max_deposit}
    if has_image is not None:
        want["has_image"] = has_image
    if urgent is not None:
        want["is_urgent"] = urgent
    want.update(filters or {})
    for key, value in want.items():
        spec = specs.get(key)
        if spec is None and not category_code and key in ("price__buy", "has_image", "is_urgent"):
            spec = Spec(key, "range" if key.startswith("price") else "switch")  # no category: only generic keys
        if spec is None:
            near = [option_key for option_key in specs if key in option_key or option_key in key]
            search_query.ignored.append(
                f"{key} (not a filter of {category_code or 'all ads'}; {'did you mean ' + ', '.join(near) if near else 'see ring_filters'})"
            )
            continue
        if spec.kind == "range":
            encoded_range = _range(value)
            if encoded_range:
                search_query.filters.append((key, encoded_range))
        elif spec.kind == "switch":
            if value:
                search_query.filters.append((key, "true"))
        elif spec.kind == "select":
            values = [str(option_value) for option_value in (value if isinstance(value, (list, tuple)) else [value])]
            known = {option_value for option_value, _ in spec.options}
            bad = [option_value for option_value in values if spec.options and option_value not in known]
            if bad:
                search_query.ignored.append(f"{key}={bad} (not an option; see ring_filter_options)")
            search_query.filters += [
                (key, option_value) for option_value in values if option_value in known or not spec.options
            ]
        else:
            search_query.ignored.append(f"{key} (neighbourhood filters are not supported; use `place`)")
            continue
        if any(option_key == key for option_key, _ in search_query.filters):
            search_query.applied[key] = (
                {option_key: option_value for option_key, option_value in value.items() if option_value is not None}
                if isinstance(value, dict)
                else value
            )
    return Ok(search_query)


# ---------------------------------------------------------------- ad cards


def price_flags(price: int | None) -> list[str]:
    """Why a price should not be trusted: token prices and seller placeholders (1111111, 12345678)."""
    if not price:
        return []
    digits = str(price)
    flags = []
    if price < 10_000:
        flags.append("tiny")
    if (len(digits) >= 5 and len(set(digits)) == 1) or digits in ("123456", "1234567", "12345678", "123456789"):
        flags.append("placeholder")
    if price > 1_000_000_000_000:
        flags.append("absurd")
    return flags


def card(row: dict[str, Any], reference_time: datetime | None = None) -> dict[str, Any]:
    """One `/posts` result -> a compact ad card. Analytics payloads and signed image URLs are dropped."""
    out: dict[str, Any] = {"id": row.get("id", ""), "title": (row.get("title") or "").strip()}
    extra = []
    for price_entry in row.get("prices") or []:
        label, amount = price_entry.get("label") or "", to_integer(price_entry.get("amount"))
        if amount is None:
            continue
        if "ودیعه" in label or "رهن" in label:
            out["deposit"] = amount
        elif "اجاره" in label:
            out["rent"] = amount
        elif label in ("", "قیمت") and "price" not in out:
            out["price"] = amount
        else:
            extra.append({"label": label, "amount": amount})
    if extra:
        out["other_prices"] = extra
    if out.get("price") == 0:
        out.pop("price")
        out["negotiable"] = True
    flags = price_flags(out.get("price"))
    if out.get("rent") and out["rent"] < 100_000:
        flags.append("tiny_rent")
    if flags:
        out["suspect_price"] = flags
    when = parse_time(row.get("published_at"))
    out.update(
        info=(row.get("content") or "").strip(),
        zone=row.get("zone") or "",
        published_at=row.get("published_at") or "",
        age_h=round(((reference_time or now()) - when).total_seconds() / 3600, 1) if when else None,
        photos=row.get("media_count") or 0,
        video=bool(row.get("has_video")),
        pinned=bool(row.get("is_pinned")),
        urgent=bool(row.get("is_urgent")),
        escrow=bool(row.get("has_escrow_payment")),
        seller_type=row.get("business_type") or "",
        url=f"{SITE}/a/{out['id']}",
    )
    return slim(out)


def main_price(card: dict[str, Any]) -> int | None:
    """The number a card is ranked by: a trustworthy sale price, else the monthly rent."""
    if card.get("suspect_price"):
        return None
    return card.get("price") or card.get("effective_rent") or card.get("rent") or None


def flag_outliers(cards: list[dict[str, Any]], min_sample: int = 5) -> None:
    """Mark cards priced at or under a tenth, or at 25x or more, of the sample's median as suspect ('outlier'), in
    place: a Pride at 300 billion or at 1,000 Toman among 500-900 million ones is a typo or bait."""
    prices = sorted(price for card in cards if (price := main_price(card)))
    if len(prices) < min_sample:
        return
    median_price = prices[len(prices) // 2]
    floor, ceiling = median_price // 10, median_price * 25
    for card in cards:
        if (price := main_price(card)) and (price <= floor or price >= ceiling):
            card["suspect_price"] = [*card.get("suspect_price", []), "outlier"]


type Keep = Callable[[dict[str, Any]], bool]


def make_keep(
    max_age_hours: float | None = None,
    keywords: list[str] | None = None,
    exclude: list[str] | None = None,
    neighbourhoods: list[str] | None = None,
) -> Keep:
    """Client-side filters Ring lacks: ad age, words that must / must not appear in the title, and neighbourhoods
    (matched on the ad's `zone` text; pinned ads keep their own zone, so they are filtered like the rest)."""
    must = [fold(word) for word in keywords or [] if word.strip()]
    never = [fold(word) for word in exclude or [] if word.strip()]
    where = [fold(neighbourhood_text) for neighbourhood_text in neighbourhoods or [] if neighbourhood_text.strip()]

    def keep(card: dict[str, Any]) -> bool:
        """"""
        if max_age_hours is not None and (card.get("age_h") is None or card["age_h"] > max_age_hours):
            return False
        if where and not any(
            f" {neighbourhood} " in f" {fold(card.get('zone', ''))} " for neighbourhood in where
        ):  # whole words: ونک is not پونک
            return False
        folded_title = fold(card.get("title", ""))
        return all(word in folded_title for word in must) and not any(word in folded_title for word in never)

    return keep


def _cursor(next_page: str | None) -> str | None:
    """The `cursor` query value of a `next_page` URL."""
    if not next_page:
        return None
    values = parse_qs(urlparse(next_page).query).get("cursor")
    return values[0] if values else None


async def fetch_cards(
    search_query: SearchQuery,
    *,
    pages: int = 1,
    cursor: str | None = None,
    want: int | None = None,
    keep: Keep | None = None,
    stop_before: datetime | None = None,
    flag: bool = True,
) -> Result[dict[str, Any]]:
    """Walk up to `pages` pages (50 ads each) by cursor, dedupe by id, apply `keep`. Stops early when `want` ads
    passed or a whole page of unpinned ads is older than `stop_before` (pinned ads lead every page and may be old)."""
    cards: list[dict[str, Any]] = []
    seen: set[str] = set()
    current_cursor, has_next, pages_fetched, stopped = cursor, False, 0, False
    reference_time = now()
    for _ in range(pages):
        match await api("/posts", search_query.params(current_cursor)):
            case Err() as error:
                return error
            case Ok(data):
                rows = data.get("results") or []
        pages_fetched += 1
        times = []
        for row in rows:
            ad_card = card(row, reference_time)
            if not ad_card["id"] or ad_card["id"] in seen:
                continue
            remember(ad_card, row, search_query.category, search_query.zone)
            seen.add(ad_card["id"])
            if not ad_card.get("pinned"):
                times.append(parse_time(ad_card.get("published_at")))
            if keep is None or keep(ad_card):
                cards.append(ad_card)
        following_cursor = _cursor(data.get("next_page"))
        has_next = following_cursor is not None
        current_cursor = following_cursor
        if stop_before and times and all(published_time and published_time < stop_before for published_time in times):
            stopped = True
            break
        if not rows or not has_next or (want and len(cards) >= want):
            break
    if flag:
        flag_outliers(cards)
    return Ok(
        {
            "cards": cards,
            "next_cursor": current_cursor if has_next else None,
            "pages": pages_fetched,
            "stopped": stopped,
        }
    )


# ---------------------------------------------------------------- shared tool parameter types

# Plain assignments, not `type` statements: pydantic inlines these into each tool schema (a `type` alias becomes a $ref).
Place = Annotated[
    str, Field(description="City, 'استان <name>' for a province, or 'سراسر ایران' (all Iran).", max_length=80)
]
Category = Annotated[
    str | None, Field(description="Category code or Persian name, e.g. 'car', 'rent-apartment', 'خودرو'.")
]
QueryText = Annotated[str | None, Field(description="Free text in title or description, e.g. 'پراید'.", max_length=200)]
MinPrice = Annotated[int | None, Field(ge=0, description="Toman; monthly rent in rent categories.")]
MaxPrice = Annotated[int | None, Field(ge=0, description="Toman; monthly rent in rent categories.")]
MinDeposit = Annotated[int | None, Field(ge=0, description="Rent deposit, Toman.")]
MaxDeposit = Annotated[int | None, Field(ge=0, description="Rent deposit, Toman.")]
HasImage = Annotated[bool | None, Field(description="Only ads with photos.")]
Urgent = Annotated[bool | None, Field(description="Only urgent (فوری) ads.")]
Filters = Annotated[
    dict[str, Any] | None,
    Field(
        description=(
            "Category filters (keys from ring_filters): range {'mileage': {'min': 0, 'max': 50000}}, select "
            "{'gearbox_type': ['automatic']} (values from ring_filter_options), switch {'has_escrow_payment': true}. "
            "Unknown keys are returned in `ignored`."
        )
    ),
]
Pages = Annotated[int, Field(ge=1, le=6, description="Result pages to merge, up to 50 ads each.")]
Cursor = Annotated[str | None, Field(description="`next_cursor` of the previous call, for older ads.")]
MaxAge = Annotated[float | None, Field(gt=0, le=24 * 60, description="Only ads published within this many hours.")]
Keywords = Annotated[list[str] | None, Field(description="Words that must all be in the title.")]
Exclude = Annotated[list[str] | None, Field(description="Drop ads whose title has any of these words.")]
Neighbourhoods = Annotated[
    list[str] | None,
    Field(
        description=(
            "Neighbourhood names (محله) to keep, e.g. ['ونک', 'ولنجک']: matched on each ad's `zone` text among the "
            "ads fetched only (Ring has no neighbourhood filter), so raise `pages` for a wider scan."
        ),
        max_length=20,
    ),
]
AdId = Annotated[
    str,
    Field(min_length=6, max_length=16, pattern=r"^[A-Za-z0-9_-]+$", description="Ad id, e.g. 'vlvx8zyr1jWW'."),
]

Limit = Annotated[int, Field(ge=1, le=10, description="Ads per page, at most 10.")]
Page = Annotated[
    int,
    Field(ge=1, le=20, description="Page of the ranked results, `limit` ads each; the same scan is ranked again."),
]


def relevance_note(cards: list[dict[str, Any]], query: str | None) -> str | None:
    """A Persian note when many shown ads share no word with the search text, else None.

    Ring's text search also looks inside descriptions, so some results can be unrelated. They stay in the answer;
    the note only says so. Needs 3+ titled ads and at least 30% unrelated.
    """
    words = [word for word in fold(query).split() if len(word) >= (3 if word.isdigit() else 2)]  # '206' counts, '15' no
    titled = list({card["id"]: card for card in cards if card.get("title") and card.get("id")}.values())
    if not words or len(titled) < 3:
        return None
    unrelated = [
        card for card in titled if not any(word in fold(f"{card['title']} {card.get('info', '')}") for word in words)
    ]
    if len(unrelated) * 10 < len(titled) * 3:
        return None
    return (
        f"به نظر من {len(unrelated)} از {len(titled)} نتیجه‌ی بالا به «{query}» ربط ندارد "
        "(جست‌وجوی Ring در توضیحات آگهی هم می‌گردد). نتایج حذف نشده‌اند؛ برای سخت‌گیرانه‌تر شدن "
        "`keywords` بده."
    )


def page_of[T](items: list[T], page: int, limit: int) -> tuple[list[T], int | None]:
    """The `page` (1-based) of `limit` items, and the number of the next page, or None on the last page."""
    start = (page - 1) * limit
    return items[start : start + limit], page + 1 if len(items) > start + limit else None


def stamp() -> str:
    """UTC time as `2026-12-03T10:00:00Z`: ids and per-day keys of the local state file."""
    return now().strftime("%Y-%m-%dT%H:%M:%SZ")
