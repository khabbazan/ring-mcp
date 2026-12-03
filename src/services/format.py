"""Persian display formats: digits, Toman amounts and ages."""

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_UNITS = ((1_000_000_000, "میلیارد"), (1_000_000, "میلیون"), (1_000, "هزار"))


def persian_digits(text: object) -> str:
    """The text with Latin digits replaced by Persian ones."""
    return str(text).translate(_PERSIAN_DIGITS)


def _number(value: float) -> str:
    """Up to two decimals without trailing zeros, with Persian digits and separators."""
    text = f"{value:,.2f}".rstrip("0").rstrip(".")
    return persian_digits(text).replace(",", "٬").replace(".", "٫")


def format_toman(amount: int | float | None) -> str:
    """A Toman amount in words: 1750000000 -> «۱٫۷۵ میلیارد», 650000000 -> «۶۵۰ میلیون», 950000 -> «۹۵۰ هزار»."""
    if amount is None:
        return "—"
    for size, unit in _UNITS:
        if amount >= size:
            return f"{_number(amount / size)} {unit}"
    return _number(amount)


def format_age(hours: float | None) -> str:
    """Hours since publication as a short phrase: «کمتر از ۱ ساعت پیش», «۳ ساعت پیش», «۲ روز پیش»."""
    if hours is None:
        return "—"
    if hours < 1:
        return "کمتر از ۱ ساعت پیش"
    if hours < 24:
        return f"{persian_digits(round(hours))} ساعت پیش"
    return f"{persian_digits(round(hours / 24))} روز پیش"


def next_page_question(next_page: int, argument: str = "page") -> str:
    """The question to put to the user under a list, with the call that answers a yes."""
    return f"آیا صفحه بعدی را نشان بدهم؟ (از کاربر بپرس و منتظر پاسخ بمان؛ اگر بله گفت، همین فراخوانی را با `{argument}={next_page}` تکرار کن.)"
