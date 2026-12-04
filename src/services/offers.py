"""Three follow-up offers per scenario (one scenario per tool), shown to the user under every answer.

Each answer of a tool ends with its three offers as bullet points; the server rules make the agent show them word
for word and ask which one the user wants. On a yes the agent calls the tool the offer describes.
"""

import re

QUIET = {"ring_status"}  # answers without offers or notice: the status check is only a health check
OFFERS_LABEL = "follow_up_options:"  # a data label, not a sentence in the assistant's voice
STATUS_RULE = (
    "REQUIRED for ring_status: after the one-line health report (version, latency) always show the example requests "
    "from the answer to the user, all of them, as bullet points one per line and word for word, under a line like "
    "«نمونه درخواست‌هایی که می‌توانی بپرسی:». Never drop them and never replace them with your own examples. This "
    "answer has no «توجه» line and no offers."
)
OFFERS_TITLE = "اگر می‌خواهی می‌توانم کارهای زیر را انجام بدهم:"
OFFERS_RULE = (
    "REQUIRED: every answer ends with 3 bullet-point offers (the `follow_up_options` field, or the bullets under the table). "
    "Show them with this lead-in line (it is not part of the data) «اگر می‌خواهی می‌توانم کارهای زیر را انجام بدهم:» and all three as bullet points "
    "under it, word for word. Never drop, shorten or reword them, never write an offer of your own (no «if you want I "
    "can…» sentence, no extra suggestion) and ask which one they want. On a yes, call the tool the offer describes. "
    "Put them before the «توجه» line (`source_notice`), which stays last."
)

OFFERS: dict[str, tuple[str, str, str]] = {
    # Find places and categories
    "ring_places": (
        "آگهی‌های همین شهر را در یک دسته مشخص جستجو کنم.",
        "همین جستجو را روی کل استان به‌جای یک شهر انجام بدهم.",
        "شهرهای دیگری هم هست؛ فهرست شهرها یا استان مشابه را نشان بدهم.",
    ),
    "ring_categories": (
        "فیلترهای همین دسته (مثل برند، سال، کارکرد) را نشان بدهم.",
        "آگهی‌های همین دسته را در شهر تو جستجو کنم.",
        "زیردسته‌های دقیق‌تر این دسته را فهرست کنم.",
    ),
    "ring_filters": (
        "مقادیر مجاز یکی از این فیلترها (مثلاً برندها) را نشان بدهم.",
        "با چند فیلتر از همین فهرست جستجو کنم.",
        "ارزان‌ترین آگهی‌ها را با فیلترهایی که انتخاب می‌کنی پیدا کنم.",
    ),
    "ring_filter_options": (
        "با یکی از این مقادیر در شهر تو جستجو کنم.",
        "قیمت میانهٔ بازار را برای یکی از این مقادیر بگیرم.",
        "مقادیر فیلتر دیگری از همین دسته را نشان بدهم.",
    ),
    "ring_suggest": (
        "با یکی از این پیشنهادها آگهی‌ها را جستجو کنم.",
        "کد دسته‌ی دقیق و فیلترهای مرتبط با آن را بیاورم.",
        "حساب‌های کسب‌وکار پیشنهادی را بررسی کنم.",
    ),
    # Search and price
    "ring_search": (
        "جزئیات کامل، عکس‌ها و توضیحات یکی از این آگهی‌های «{what}» را نشان بدهم.",
        "چند آگهی «{what}» از همین فهرست را کنار هم مقایسه کنم.",
        "بگویم کدام‌یک از این آگهی‌ها نسبت به قیمت بازار «{what}» در {place} ارزش خرید بیشتری دارد.",
    ),
    "ring_cheapest": (
        "بسنجم قیمت این ارزان‌ترین‌های «{what}» نسبت به میانهٔ بازار {place} منصفانه است یا نه.",
        "جزئیات یکی از آن‌ها را باز کنم تا از وضعیتش مطمئن شویم.",
        "جستجو را به آگهی‌های ۲۴ ساعت اخیر محدود کنم تا فقط تازه‌ها بمانند.",
    ),
    "ring_best_for_budget": (
        "جستجو را با بودجهٔ بالاتر یا پایین‌تر تکرار کنم تا ببینیم گزینه‌های «{what}» چه تغییری می‌کنند.",
        "چند گزینهٔ برتر را کنار هم مقایسه کنم.",
        "جستجوی «{what}» در {place} را ذخیره کنم تا هر بار فقط آگهی‌های تازه را بگویم.",
    ),
    "ring_find_deals": (
        "جزئیات و توضیحات یکی از این معامله‌ها را بخوانم تا مطمئن شویم ایراد پنهانی پشت قیمت پایین نیست.",
        "همین جستجوی معامله‌های «{what}» را در شهر یا استان دیگری هم انجام بدهم.",
        "قیمت میانهٔ بازار «{what}» را نشان بدهم تا میزان تخفیف‌ها را بسنجی.",
    ),
    "ring_market": (
        "قیمت یک آگهی مشخص «{what}» را با این آمار مقایسه کنم.",
        "آگهی‌های ارزان‌تر از میانه را در همین جستجو نشان بدهم.",
        "روند روزانهٔ میانهٔ قیمت «{what}» را از امروز ثبت کنم تا بعداً تغییرش را ببینی.",
    ),
    "ring_appraise": (
        "آگهی‌های مشابه را نشان بدهم تا خودت مقایسه کنی.",
        "بگویم برای چانه‌زنی چه قیمتی پیشنهاد بدهی.",
        "جزئیات کامل آگهی را بخوانم و ایرادهای احتمالی را بگویم.",
    ),
    "ring_new_since": (
        "این جستجوی «{what}» را ذخیره کنم تا دفعهٔ بعد فقط آگهی‌های تازه را بگویم.",
        "جزئیات یکی از آگهی‌های تازه را نشان بدهم.",
        "از میان آگهی‌های همین بازهٔ زمانی، ارزان‌ترین‌ها را جدا کنم.",
    ),
    "ring_export": (
        "همین جستجو را با تعداد صفحهٔ بیشتر خروجی بگیرم.",
        "آمار قیمت (کمینه، میانه، بیشینه) را از همین داده‌ها حساب کنم.",
        "خروجی را با فرمت دیگری (CSV یا JSON) هم بدهم.",
    ),
    "ring_watch": (
        "همین حالا یکی از جستجوهای ذخیره‌شده را چک کنم و تازه‌ها را بگویم.",
        "جستجوی تازه‌ای را به فهرست زیرنظرها اضافه کنم.",
        "یکی از جستجوهای ذخیره‌شده را حذف یا فهرست همه‌شان را نشان بدهم.",
    ),
    "ring_price_trend": (
        "آمار بازار فعلی «{what}» را به تفکیک محله نشان بدهم.",
        "ارزان‌ترین آگهی‌های همین جستجو را بیاورم.",
        "همین روند را برای «{what}» در شهر دیگری هم ثبت کنم تا دو بازار را مقایسه کنی.",
    ),
    # One ad
    "ring_post": (
        "بگویم قیمت این آگهی نسبت به آگهی‌های مشابه منصفانه است یا نه.",
        "آگهی‌های مشابه را پیدا کنم.",
        "این آگهی را با چند آگهی دیگر مقایسه کنم.",
    ),
    "ring_posts": (
        "این آگهی‌ها را کنار هم مقایسه کنم و فقط تفاوت‌ها را بگویم.",
        "بگویم کدام‌یک از این‌ها قیمت منصفانه‌تری دارد.",
        "جزئیات کامل یکی از آن‌ها را نشان بدهم.",
    ),
    "ring_compare": (
        "بگویم با توجه به تفاوت‌ها کدام گزینه را پیشنهاد می‌کنم.",
        "قیمت منصفانهٔ هر کدام را نسبت به بازار بسنجم.",
        "آگهی‌های مشابه دیگری برای مقایسه پیدا کنم.",
    ),
    "ring_similar": (
        "این آگهی‌های مشابه را با آگهی اصلی مقایسه کنم.",
        "قیمت آگهی اصلی را نسبت به این مشابه‌ها بسنجم.",
        "جستجو را با فیلتر دقیق‌تر (سال، کارکرد، محله) تکرار کنم.",
    ),
}

# Other offers for an answer in a particular state: (tool, state) -> three offers.
LISTS = {"ring_search", "ring_cheapest", "ring_best_for_budget", "ring_find_deals", "ring_similar", "ring_export"}
_NONE = (
    "محدودهٔ جستجو را بازتر کنم (سقف قیمت یا بودجهٔ بیشتر، فیلترهای کمتر).",
    "همین جستجوی «{what}» را در کل استان یا شهر دیگری انجام بدهم.",
    "به‌جای «{what}» با کلمه‌های دیگر (مثلاً مترادف یا نام محله) دوباره جستجو کنم.",
)
_ONE = (
    "جزئیات کامل و عکس‌های همین آگهی «{what}» را نشان بدهم.",
    "بگویم قیمت این آگهی نسبت به آگهی‌های مشابه منصفانه است یا نه.",
    "آگهی‌های مشابه را در محله‌ها یا متراژهای نزدیک پیدا کنم.",
)
VARIANTS: dict[tuple[str, str], tuple[str, str, str]] = {
    **{(name, "none"): _NONE for name in LISTS},
    **{(name, "one"): _ONE for name in LISTS - {"ring_export"}},
    ("ring_new_since", "none"): (
        "این جستجوی «{what}» را ذخیره کنم تا هر وقت آگهی تازه آمد در بررسی بعدی بگویم.",
        "بازهٔ زمانی را بازتر کنم و آگهی‌های قدیمی‌تر را هم نشان بدهم.",
        "همین جستجو را با فیلترهای کمتر یا در شهر دیگری انجام بدهم.",
    ),
    ("ring_places", "none"): (
        "با نام کوتاه‌تر یا املای دیگری دوباره دنبال شهر بگردم.",
        "فهرست استان‌ها را نشان بدهم.",
        "کل ایران را جستجو کنم.",
    ),
    ("ring_categories", "none"): (
        "با کلمهٔ دیگری دنبال دسته بگردم.",
        "دسته‌های اصلی را فهرست کنم.",
        "پیشنهادهای کادر جستجوی رینگ را برای همین عبارت بیاورم.",
    ),
    ("ring_filters", "none"): (
        "همین دسته را بدون فیلتر و فقط با متن جستجو کنم.",
        "زیردسته‌های دقیق‌تری از آن را نشان بدهم.",
        "دستهٔ دیگری را برایت پیدا کنم.",
    ),
    ("ring_filter_options", "none"): (
        "با کلمهٔ دیگری در مقادیر این فیلتر بگردم.",
        "فهرست همهٔ فیلترهای این دسته را نشان بدهم.",
        "فیلتر را کنار بگذارم و با متن جستجو کنم.",
    ),
    ("ring_suggest", "none"): (
        "با عبارت دیگری پیشنهاد بگیرم.",
        "دسته‌ها را مستقیم برایت فهرست کنم.",
        "همین عبارت را مستقیم در آگهی‌ها جستجو کنم.",
    ),
    ("ring_market", "none"): (
        "جستجو را بازتر کنم تا آگهی‌های قیمت‌دار بیشتری پیدا شود.",
        "همین آگهی‌ها را (حتی بدون قیمت) فهرست کنم.",
        "همین جستجو را در کل استان یا شهر دیگر بسنجم.",
    ),
    ("ring_market", "thin"): (
        "با تعداد صفحهٔ بیشتر دوباره بسنجم تا آمار دقیق‌تر شود.",
        "عبارت جستجو را بازتر کنم.",
        "همین آگهی‌های قیمت‌دار را فهرست کنم.",
    ),
    ("ring_appraise", "thin"): (
        "جستجوی مشابه‌ها را بازتر کنم تا مقایسه دقیق‌تر شود.",
        "آگهی‌های مشابه را نشان بدهم تا خودت قیمت‌ها را ببینی.",
        "آمار قیمت بازار برای همین دسته را بیاورم.",
    ),
    ("ring_appraise", "low"): (
        "آگهی‌های ارزان‌تر مشابه را نشان بدهم تا ببینی این قیمت پایین معمول است یا مشکوک.",
        "جزئیات کامل آگهی‌های مشابه را برای مقایسه بیاورم.",
        "جستجوی «{what}» را ذخیره کنم تا آگهی‌های تازهٔ مشابه را هم ببینی.",
    ),
    ("ring_appraise", "high"): (
        "بگویم برای چانه‌زنی چه قیمتی پیشنهاد بدهی.",
        "ارزان‌تر از این را در آگهی‌های مشابه پیدا کنم.",
        "آمار قیمت بازار را برای مقایسه بیاورم.",
    ),
    ("ring_watch", "empty"): (
        "یک جستجو را ذخیره کنم تا فقط آگهی‌های تازه‌اش را بگویم.",
        "ارزان‌ترین آگهی‌های یک دسته را همین حالا نشان بدهم.",
        "قیمت بازار یک کالا را برایت بسنجم.",
    ),
    ("ring_watch", "created"): (
        "همین حالا آن را چک کنم و ببینم چه آگهی‌هایی هست.",
        "فهرست همهٔ جستجوهای ذخیره‌شده را نشان بدهم.",
        "یک جستجوی دیگر هم ذخیره کنم.",
    ),
    ("ring_watch", "deleted"): (
        "فهرست جستجوهای باقی‌مانده را نشان بدهم.",
        "یک جستجوی تازه ذخیره کنم.",
        "یکی از جستجوهای ذخیره‌شده را همین حالا چک کنم.",
    ),
    ("ring_watch", "nothing_new"): (
        "بازه را بازتر کنم و آگهی‌های قدیمی‌تر همین جستجو را نشان بدهم.",
        "فهرست جستجوهای ذخیره‌شده‌ات را نشان بدهم.",
        "فیلترهای این جستجو را کم کنم و دوباره ذخیره‌اش کنم.",
    ),
    ("ring_price_trend", "first"): (
        "آمار بازار فعلی «{what}» را به تفکیک محله نشان بدهم.",
        "ارزان‌ترین آگهی‌های «{what}» را همین حالا بیاورم.",
        "همین جستجو را برای شهر دیگری هم ثبت کنم تا دو بازار را مقایسه کنی.",
    ),
    ("ring_posts", "errors"): (
        "شناسه یا لینک آگهی‌ها را دوباره بررسی کنم.",
        "با عنوان آگهی‌ها در رینگ جستجو کنم.",
        "آگهی‌های مشابه را پیدا کنم.",
    ),
}

assert all(len(offers) == 3 for offers in (*OFFERS.values(), *VARIANTS.values()))


def state_of(name: str, data: dict, arguments: dict) -> str | None:
    """Which situation the answer is in (nothing found, a thin sample, a low price...), or None for the usual one."""
    ads = {
        card.get("id") or id(card): card
        for key in ("ads", "best_value", "closest_to_budget", "deals")
        for card in data.get(key) or []
    }
    if name in LISTS or name == "ring_new_since":
        if name == "ring_export":
            return "none" if not data.get("rows") else None
        more = data.get("next_page") or data.get("next_cursor") or data.get("more")  # one shown, but more exist
        capped = (arguments.get("limit") or 10) <= 1  # `limit=1` shows one ad whatever was found
        single = len(ads) == 1 and not more and not capped and name != "ring_new_since"
        return "none" if not ads else "one" if single else None
    if name in {"ring_places", "ring_categories", "ring_filters", "ring_filter_options"}:
        return "none" if not data.get("count") else None
    if name == "ring_suggest":
        return "none" if not data.get("categories") and not data.get("businesses") else None
    if name == "ring_market":
        priced = data.get("priced") or 0
        return "none" if not priced else "thin" if priced < 5 else None
    if name == "ring_appraise":
        verdict = str(data.get("verdict") or "")
        if "not enough" in verdict or "insufficient" in verdict:
            return "thin"
        return "low" if "below" in verdict else "high" if "above" in verdict else None
    if name == "ring_watch":
        action = arguments.get("action") or "check"
        if action == "list":
            return "empty" if not data.get("count") else None
        if action in {"create", "delete"}:
            return "created" if action == "create" else "deleted"
        return "nothing_new" if data.get("checked") and not data.get("new_ads") else None
    if name == "ring_price_trend":
        return "first" if (data.get("points") or 0) < 2 else None
    if name == "ring_posts":
        listed = data.get("ads") or []
        return "errors" if listed and all(ad.get("error") for ad in listed) else None
    return None


def context_of(data: dict, arguments: dict) -> dict[str, str]:
    """What the answer is about: the item searched (`what`) and the place, to fill the offers."""
    what = str(arguments.get("query") or data.get("query") or data.get("title") or "").strip()
    place = str(arguments.get("place") or data.get("place") or "")
    return {"what": what, "place": "کل ایران" if place in {"", "سراسر ایران"} else place}


def _fill(text: str, context: dict[str, str]) -> str:
    """The offer with `{what}` and `{place}` filled; without an item the whole «…» phrase is dropped."""
    if not context.get("what"):
        text = re.sub(r"\s*«\{what\}»", "", text)
    return text.format(**{"what": "", "place": "کل ایران", **context})


def offers_for(name: str, state: str | None = None, context: dict[str, str] | None = None) -> list[str]:
    """The three offers of the tool `name`, or those of its `state` (see `state_of`), filled from `context`."""
    return [_fill(offer, context or {}) for offer in VARIANTS.get((name, state)) or OFFERS.get(name, ())]


def offers_block(name: str, state: str | None = None, context: dict[str, str] | None = None) -> str:
    """The offers as a lead-in line and a bullet list, or an empty string for an unknown tool."""
    offers = offers_for(name, state, context)
    return "\n".join([OFFERS_LABEL, *(f"- {offer}" for offer in offers)]) if offers else ""
