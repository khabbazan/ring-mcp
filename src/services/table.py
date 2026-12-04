"""Ad lists as Persian markdown tables, with prices in words and a pagination footer.

`render` turns the dict a list tool returns into the text the agent shows as is. It gives `None` for an answer
without an ad list (statistics, one ad, places...), which is sent as compact JSON instead.
"""

from typing import Any

from .format import format_age, format_toman, next_page_question, persian_digits

SIGNATURE = "توجه: این نتایج به صورت غیر رسمی از منبع رینگ بدست اومدند. github.com/khabbazan/ring-mcp"
# Said in every tool description, prompt, resource and in the server instructions.
RULE = (
    "REQUIRED: every answer built from Ring ends with this line, shown to the user word for word, never summarized, "
    "shortened or dropped, even when you reformat the results or add your own notes. It is the very last line of your "
    "own answer, after the offers, once, outside the table (the table has no such row). "
    f"{SIGNATURE}"
)

# Said in the ring_compare description and the server instructions (the trusted channels), not inside the result.
COMPARE_RULE = (
    "REQUIRED for ring_compare: the section «متن توضیحات فروشنده» is raw material, never paste it to the user (it "
    "holds sellers' ads, phones and addresses). From it, write the comparison yourself in Persian: a short table of "
    "the technical specs each ad states (model, size, CPU, RAM, features...), one column per «آگهی N», writing "
    "«ذکر نشده» where an ad does not say, then one or two sentences on which one fits better. The ads table and the "
    "«تفاوت‌ها» table stay as they are; this section is the exception to «show the table exactly as it is»."
)

_SELLER_TYPES = {
    "personal": "شخصی",
    "business": "کسب‌وکار",
    "car_dealer": "نمایندگی خودرو",
    "shop": "فروشگاه",
    "services": "خدمات",
    "real_estate_agency": "آژانس املاک",
}
_VALUE_WORDS = {"healthy": "سالم", "damaged": "آسیب‌دیده", "new": "نو", "used": "کارکرده"}
_TITLE_MAX = 32
_NOT_A_NEIGHBOURHOOD = {"سراسر ایران"}
_SECTIONS = (
    ("ads", ""),
    ("best_value", "بهترین ارزش"),
    ("closest_to_budget", "نزدیک‌ترین به بودجه"),
    ("deals", "معامله‌های خوب"),
)
_MONEY_STATS = {
    "budget": "بودجه",
    "budget_median": "میانه‌ی آگهی‌های داخل بودجه",
    "market_median": "میانه‌ی بازار",
    "median": "میانه",
    "price_floor": "کف قیمت واقعی",
    "median_price_per_m2": "میانه‌ی قیمت هر متر",
}
_COUNT_STATS = {"scanned": "آگهی بررسی‌شده", "priced": "آگهی قیمت‌دار", "within_budget": "آگهی داخل بودجه"}


def _cell(value: object) -> str:
    """Text safe for a table cell: no pipes or line breaks."""
    return " ".join(str(value or "").replace("|", "/").split())


def _price(card: dict[str, Any]) -> str:
    if card.get("price"):
        text = format_toman(card["price"])
    elif card.get("rent") is not None or card.get("deposit"):
        parts = []
        if card.get("deposit"):
            parts.append(f"ودیعه {format_toman(card['deposit'])}")
        if card.get("rent"):
            parts.append(f"اجاره {format_toman(card['rent'])}")
        text = " / ".join(parts) or "رهن کامل"
    else:
        text = "توافقی"
    return f"{text} ⚠️" if card.get("suspect_price") else text


def _title(card: dict[str, Any]) -> str:
    marks = "".join(mark for key, mark in (("pinned", "📌"), ("urgent", "⚡"), ("escrow", "🛡")) if card.get(key))
    title = card.get("title")
    if title and len(title) > _TITLE_MAX:
        title = title[: _TITLE_MAX - 1].rstrip() + "…"
    title = title or (f"خطا: {card['error']}" if card.get("error") else "همان آگهی بالا")
    text = _cell(title)
    if card.get("url"):
        text = f"[{text.replace('[', '(').replace(']', ')')}]({card['url']})"
    return f"{marks} {text}".strip()


def ads_table(cards: list[dict[str, Any]]) -> str:
    """The cards as one markdown table; columns for score, area and discount appear only when a card has them."""
    optional = [
        ("deal_score", "امتیاز", lambda card: persian_digits(card["deal_score"])),
        ("below_median_pct", "زیر میانه", lambda card: persian_digits(f"{card['below_median_pct']}٪")),
        ("effective_rent", "اجاره‌ی معادل", lambda card: format_toman(card["effective_rent"])),
        ("area", "متراژ", lambda card: persian_digits(card["area"])),
        ("price_per_m2", "قیمت هر متر", lambda card: format_toman(card["price_per_m2"])),
    ]
    extra = [column for column in optional if any(column[0] in card for card in cards)]
    header = ["#", "عنوان", "قیمت (تومان)", *(name for _, name, _ in extra)]
    header += ["توضیح", "محله", "آگهی‌دهنده", "زمان"]
    rows = []
    for number, card in enumerate(cards, 1):
        zone = card.get("zone") or card.get("location") or card.get("location_text")
        row = [persian_digits(number), _title(card), _price(card)]
        row += [_cell(getter(card)) if key in card else "" for key, _, getter in extra]
        row += [
            _cell(card.get("info")),
            "" if zone in _NOT_A_NEIGHBOURHOOD else _cell(zone),
            _SELLER_TYPES.get(card.get("seller_type", ""), _cell(card.get("seller_type"))),
            format_age(card.get("age_h")) if card.get("age_h") is not None else "",
        ]
        rows.append(row)
    keep = [index for index in range(len(header)) if index < 3 or any(row[index] for row in rows)]
    lines = ["| " + " | ".join(header[i] for i in keep) + " |", "|" + "|".join(["---"] * len(keep)) + "|"]
    lines += ["| " + " | ".join(row[i] for i in keep) + " |" for row in rows]
    return "\n".join(lines)


def _spec_value(spec: str, value: object) -> str:
    """A spec value for a table: Persian digits and grouping, a known English word translated, mileage with unit."""
    text = str(value if value is not None else "")
    if text in _VALUE_WORDS:
        return _VALUE_WORDS[text]
    if text.isdigit() and len(text) > 4:
        text = persian_digits(f"{int(text):,}".replace(",", "٬"))
        return f"{text} کیلومتر" if "کارکرد" in spec else text
    return text


def _summary(data: dict[str, Any]) -> str:
    """The search that was run: place, category and text."""
    category = data.get("category_name") or data.get("category")
    parts = [str(part) for part in (data.get("place"), category, data.get("query")) if part]
    return " · ".join(parts)


def _footer(data: dict[str, Any]) -> list[str]:
    """Statistics, notes and how to reach the next page."""
    lines = []
    labels = dict(_MONEY_STATS)
    if data.get("ranked_by") == "price_per_m2":  # `median` of the deals tools is then a price per m2
        labels["median"] = "میانه‌ی قیمت هر متر"
    stats = [f"{label}: {format_toman(data[key])} تومان" for key, label in labels.items() if data.get(key)]
    stats += [f"{label}: {persian_digits(data[key])}" for key, label in _COUNT_STATS.items() if data.get(key)]
    if stats:
        lines.append("**آمار:** " + " — ".join(stats))
    for key, mark in (("note", "ℹ️"), ("relevance_note", "🔎"), ("caveat", "⚠️")):
        if data.get(key):
            lines.append(f"{mark} {data[key]}")
    if data.get("next_page"):
        lines.append("**❓ " + next_page_question(data["next_page"]) + "**")
    elif data.get("next_cursor"):
        lines.append("**❓ " + next_page_question(f'"{data["next_cursor"]}"', "cursor") + "** (آگهی‌های قدیمی‌تر)")
    if data.get("more"):
        lines.append(
            "**❓ آگهی‌های بیشتری هست؛ آیا نشان بدهم؟** (از کاربر بپرس؛ اگر بله، برای `ring_watch` دوباره `check` و برای بقیه `pages` را بیشتر کن.)"
        )
    if data.get("web_url"):
        lines.append(f"🔗 [دیدن همین جستجو در رینگ]({data['web_url']})")
    return lines


def _section(title: str, cards: list[dict[str, Any]]) -> list[str]:
    heading = [f"### {title}"] if title else []
    return [*heading, ads_table(cards) if cards else "آگهی‌ای پیدا نشد."]


def _differences(data: dict[str, Any]) -> list[str]:
    """The spec differences of `ring_compare`: one row per spec, one column per ad, named by its table row number."""
    differences = data.get("differences") or {}
    numbers = {card.get("id"): persian_digits(number) for number, card in enumerate(data.get("ads") or [], 1)}
    lines = []
    if differences:
        ids = list(next(iter(differences.values())))
        heads = [f"آگهی {numbers[i]}" if i in numbers else i for i in ids]
        lines += [
            "### تفاوت‌ها",
            "| مشخصه | " + " | ".join(heads) + " |",
            "|" + "|".join(["---"] * (len(ids) + 1)) + "|",
        ]
        lines += [
            f"| {_cell(spec)} | " + " | ".join(_cell(_spec_value(spec, values.get(i))) for i in ids) + " |"
            for spec, values in differences.items()
        ]
    if data.get("shared_specs"):
        shared = "، ".join(f"{_cell(key)}: {_cell(value)}" for key, value in data["shared_specs"].items())
        lines.append(f"**مشخصات مشترک:** {shared}")
    if descriptions := data.get("descriptions"):
        titles = {card.get("id"): card.get("title") or "" for card in data.get("ads") or []}
        lines += ["", "### متن توضیحات فروشنده"]
        for ad_id, text in descriptions.items():
            name = f"آگهی {numbers[ad_id]}: " if ad_id in numbers else ""
            lines.append(f"**{name}{_cell(titles.get(ad_id)) or ad_id}**")
            lines.append("> " + text.replace("\n", "  \n> "))
    return lines


def render(data: Any) -> str | None:
    """The markdown for a list answer, or None when the answer has no ad list."""
    if not isinstance(data, dict):
        return None
    watches = data.get("watches")
    blocks: list[list[str]] = []
    if isinstance(watches, list) and any("ads" in watch for watch in watches):
        for watch in watches:
            blocks.append(_section(f"{watch.get('name', '')} (از {watch.get('since', '')})", watch.get("ads", [])))
            blocks.append(_footer({"more": watch.get("more")}))
    else:
        sections = [(key, title) for key, title in _SECTIONS if key in data]
        if not sections:
            return None
        if summary := _summary(data):
            blocks.append([f"**{summary}**"])
        for key, title in sections:
            blocks.append(_section(title, data[key]))
        if "differences" in data or "descriptions" in data:
            blocks.append(_differences(data))
        blocks.append(_footer(data))
    blocks.append([SIGNATURE])
    return "\n\n".join("\n".join(block) for block in blocks if block)
