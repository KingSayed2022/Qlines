"""Rounding helpers. Decimal is used throughout so 0.125 -> 0.13 (half-up), never float surprises."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


def to_decimal(x):
    if isinstance(x, Decimal):
        return x
    return Decimal(str(x).strip())


def round_half_up(value, places):
    """Round a Decimal half-up to `places` decimals (places >= 0)."""
    q = Decimal(1).scaleb(-places)
    return to_decimal(value).quantize(q, rounding=ROUND_HALF_UP)


def decimals_in(text):
    """Number of decimals typed in a numeric string: '0.50' -> 2, '98' -> 0."""
    s = str(text).strip().lstrip("+-")
    if "." in s:
        return len(s.split(".", 1)[1])
    return 0


def reporting_places(value, rule):
    """Decimals used to REPORT a result.

    rule = {"mode": "auto"}              ICH Q3A style: <1.0 -> 2 decimals, >=1.0 -> 1 decimal
           {"mode": "fixed", "places": n}
           {"mode": "limit"}             handled by caller (decimals of the limit)
    """
    mode = (rule or {}).get("mode", "auto")
    if mode == "fixed":
        return int(rule.get("places", 2))
    # auto
    return 2 if abs(to_decimal(value)) < 1 else 1


def fmt(value, places):
    if value is None:
        return ""
    return format(round_half_up(value, places), "f")
