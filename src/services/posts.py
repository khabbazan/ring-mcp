"""Parse the server-rendered ad page `/a/<id>` and find comparable ads.

Ring has no JSON endpoint for an ad, so the page is parsed: Open Graph meta tags (title, description, images), the
BreadcrumbList JSON-LD (category and place), the spec tiles and rows, and the map point.
The list API ids and the page ids are the same.
"""

import html as htmllib
import json
import re
import time
from typing import Any

from .core import SearchQuery, fetch_cards, main_price, resolve_zone, slim, to_integer
from .http import SITE, page
from .result import Err, Ok, Result
from .seen import recall

_TILE = re.compile(r'<span class="MuiTypography[^"]*">([^<]+)</span></div><p class="MuiTypography[^"]*">([^<]+)</p>')


_ROW = re.compile(
    r'<p class="MuiTypography[^"]*whitespace-pre-wrap[^"]*">([^<]+)</p>.{0,400}?<p class="MuiTypography[^"]*">([^<]+)</p>',
    re.S,
)


_META = re.compile(r'<meta (?:property|name)="([^"]+)" content="([^"]*)"')


_LD = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


_POINT = re.compile(r'"latitude":\s*"?(-?[\d.]+)"?,\s*"longitude":\s*"?(-?[\d.]+)"?(?:,\s*"accurate":\s*(true|false))?')


_NOT_SPECS = ("بیعانه", "اطلاعات هویتی", "در صورت مشاهده", "هشدار")


_SHARED_TOKENS = ("دسته", "قیمت", "ودیعه", "اجاره", "رهن")


_ICON = re.compile("[\ue000-\uf8ff]")


def _lines(document: str) -> list[str]:
    """The visible text lines of the page body (icon glyphs from the private-use area removed)."""
    body = document[document.find("<main") :] if "<main" in document else document
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", body, flags=re.S)
    return [
        text_line
        for text_line in (_ICON.sub("", _text(raw_line)) for raw_line in re.sub(r"<[^>]+>", "\n", body).split("\n"))
        if text_line
    ]


def _description(lines: list[str]) -> str:
    """The seller's text: the lines under «جزئیات» up to the map / contact block (the meta tag can be cut)."""
    try:
        start = lines.index("جزئیات") + 1
    except ValueError:
        return ""
    end = next(
        (
            index
            for index in range(start, len(lines))
            if lines[index] == "موقعیت روی نقشه" or lines[index].startswith("این کاربر")
        ),
        len(lines),
    )
    return "\n".join(lines[start:end]).strip()


def _crumbs_and_place(lines: list[str], title: str) -> tuple[list[str], str | None]:
    """Category names (root first) between the page heading and the ad title, and the place line under the title."""
    start = next((index for index, line in enumerate(lines) if line.endswith("رینگ انتشار رایگان آگهی")), None)
    if start is None:
        return [], None
    path: list[str] = []
    index = start + 1
    while index < len(lines) and lines[index] != title:
        if lines[index] != "/":
            path.append(lines[index])
        index += 1
    place = None
    if index + 2 < len(lines) and lines[index + 1] == title:  # the heading repeats the title, the place line follows
        place = lines[index + 2]
    elif index + 1 < len(lines):
        place = lines[index + 1]
    return path, place


def _text(raw_text: str) -> str:
    """Unescape HTML entities and strip the text."""
    return htmllib.unescape(raw_text).strip()


def parse_post(ad_id: str, document: str, *, max_images: int = 6, full_text: bool = False) -> dict[str, Any]:
    """Parse an ad page into a compact dict (the answer of `ring_post`)."""
    meta: dict[str, list[str]] = {}
    for meta_key, meta_value in _META.findall(document):
        meta.setdefault(meta_key, []).append(_text(meta_value))
    title = (meta.get("og:title") or [""])[0]
    description = (meta.get("og:description") or meta.get("description") or [""])[0]
    images = list(dict.fromkeys(meta.get("og:image", [])))
    specs: dict[str, str] = {}
    for label, value in _TILE.findall(document) + _ROW.findall(document):
        label, value = _text(label), _text(value)
        if not label or not value or any(label.startswith(number) for number in _NOT_SPECS):
            continue
        specs.setdefault(label, value)
    price = deposit = rent = None
    for label, value in list(specs.items()):
        if "تومان" not in value:
            continue
        number = to_integer(value)
        if label.startswith("ودیعه") or label.startswith("رهن"):
            deposit = number
        elif label.startswith("اجاره"):
            rent = number
        elif label == "قیمت" or label.startswith("قیمت کل"):
            price = number  # not "قیمت هر متر": that tile is a spec, not the ad price
        else:
            continue
        specs.pop(label)
    place_slug = category_code = None
    for blob in _LD.findall(document):
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        for element in data.get("itemListElement") or []:
            url = ((element.get("item") or {}).get("@id")) or ""
            match = re.match(rf"{re.escape(SITE)}/s/([^/]+)(?:/([^/]+))?$", url)
            if match:
                place_slug, category_code = match.group(1), match.group(2) or category_code
    lines = _lines(document)
    category_path, location = _crumbs_and_place(lines, title)
    point = _POINT.search(document.replace('\\"', '"'))  # the map point sits in the escaped flight payload
    body_desc = _description(lines)
    if body_desc:
        description = body_desc
    rental = deposit is not None or rent is not None
    out = {
        "id": ad_id,
        "title": title,
        "price": None if rental else price,
        "deposit": deposit,
        "rent": rent,
        "negotiable": not rental and not price,
        "category": category_code,
        "category_path": category_path,
        "place_slug": place_slug,
        "location_text": location,
        "specs": specs,
        "description": description if full_text or len(description) <= 1500 else description[:1500] + "…",
        "photos": len(images),
        "images": images[:max_images],
        "lat": round(float(point.group(1)), 5) if point else None,
        "lon": round(float(point.group(2)), 5) if point else None,
        "approximate_location": (point.group(3) == "false") if point and point.group(3) else None,
        "url": f"{SITE}/a/{ad_id}",
    }
    flags = []
    headline_price = out["price"] or out["rent"]
    if headline_price and headline_price < 10_000:
        flags.append("tiny")
    if headline_price and len(str(headline_price)) >= 5 and len(set(str(headline_price))) == 1:
        flags.append("placeholder")
    out["suspect_price"] = flags
    return slim(out)


# The page answered (HTTP 200) but holds no ad: ring.ir serves a bare shell and loads the data from a guarded endpoint.
NO_AD_DATA = (
    "ring.ir answered with the ad page but without the ad's data (no title or price), so it cannot be read. "
    "The ad can still exist: open its link on ring.ir. A stored copy exists only for ads shown by a search in this "
    "session (run ring_search for it first)."
)
SEARCH_NOTE = (
    "From the search list: ring.ir no longer serves the ad page as readable HTML, so there is no full description, "
    "specs, images or map point. Open `url` on ring.ir for those."
)
_PAGE_PAUSE = 600  # seconds the ad page is not asked again after it came back without data
_page_empty_until = 0.0


def post_from_search(ad_id: str) -> dict[str, Any] | None:
    """The ad as far as a list card tells it (price, place text, condition, photo count), or None when unseen."""
    entry = recall(ad_id)
    if not entry:
        return None
    ad_card = entry["card"]
    rental = "deposit" in ad_card or "rent" in ad_card
    return slim(
        {
            "id": ad_id,
            "title": ad_card.get("title"),
            "price": None if rental else ad_card.get("price"),
            "deposit": ad_card.get("deposit"),
            "rent": ad_card.get("rent"),
            "negotiable": not rental and not ad_card.get("price"),
            "category": entry.get("category"),
            "place_slug": entry.get("place_slug"),
            "location_text": ad_card.get("zone"),
            "specs": {"وضعیت": ad_card["info"]} if ad_card.get("info") else {},
            "photos": ad_card.get("photos"),
            "age_h": ad_card.get("age_h"),
            "seller_type": ad_card.get("seller_type"),
            "escrow": ad_card.get("escrow"),
            "urgent": ad_card.get("urgent"),
            "suspect_price": ad_card.get("suspect_price") or [],
            "url": f"{SITE}/a/{ad_id}",
            "source": "search",
            "note": SEARCH_NOTE,
        }
    )


async def get_post(ad_id: str, *, max_images: int = 6, full_text: bool = False) -> Result[dict[str, Any]]:
    """The ad as a dict: from its page when that holds the data, else from the card a search showed, else `Err`.

    After one data-less page the page is not asked again for a few minutes."""
    global _page_empty_until
    if time.monotonic() >= _page_empty_until:
        match await fetch_post(ad_id):
            case Ok(document):
                return Ok(parse_post(ad_id, document, max_images=max_images, full_text=full_text))
            case Err(message) as error if message != NO_AD_DATA:
                return error
            case _:
                _page_empty_until = time.monotonic() + _PAGE_PAUSE
    if found := post_from_search(ad_id):
        return Ok(found)
    return Err(NO_AD_DATA, 502)


async def fetch_post(ad_id: str) -> Result[str]:
    """The ad page HTML, or `Err` when the ad is gone."""
    match await page(f"/a/{ad_id}"):
        case Err() as error:
            return error
        case Ok(document):
            if "og:title" not in document:
                return Err(NO_AD_DATA, 502)
            return Ok(document)


async def comparables(
    ad_id: str, post: dict[str, Any], *, need: int, pages: int
) -> Result[tuple[list[dict[str, Any]], list[str]]]:
    """Ads like this one, narrowest first: the ad's category in its province with the brand word from its
    «برند و تیپ» spec as text, the same in all Iran, then without the brand word. Stops once `need` priced ads (not
    the ad itself) are found. Returns `Ok((cards, names of the levels used))`."""
    category_code = post.get("category")
    if not category_code:
        return Err("This ad has no known category, so similar ads cannot be searched.")
    brand = (post.get("specs", {}).get("برند و تیپ") or "").split(" ")[0]
    if not brand and post.get("source") == "search":  # no spec tiles: the first word of the title stands in
        words = [word for word in (post.get("title") or "").split() if len(word) >= 3 and not word.isdigit()]
        brand = " ".join(words[:2])  # the first two plain words of the title
    zone = None
    if post.get("place_slug"):
        if isinstance(
            found_zone := await resolve_zone(post["place_slug"]), Ok
        ):  # an unknown slug just widens the search
            zone = found_zone.value
    plan: list[tuple[str, Any, str]] = []
    if brand:
        plan += [
            (f"{category_code} '{brand}' in {zone['slug']}" if zone else "", zone, brand),
            (f"{category_code} '{brand}' in all Iran", None, brand),
        ]
    plan += [
        (f"{category_code} in {zone['slug']}" if zone else "", zone, ""),
        (f"{category_code} in all Iran", None, ""),
    ]
    found: dict[str, dict[str, Any]] = {}
    used: list[str] = []
    for name, level_zone, text in plan:
        if not name:
            continue
        match await fetch_cards(SearchQuery(level_zone, category_code, text, []), pages=pages):
            case Err() as error:
                return error
            case Ok(got):
                pass
        used.append(name)
        found = {card["id"]: card for card in got["cards"] if card["id"] != ad_id}
        if sum(1 for card in found.values() if main_price(card)) >= need:
            break
    return Ok((list(found.values()), used))
