"""Specification / limit parsing: NMT, NLT, BETWEEN (range), or qualitative text."""
import re
from decimal import Decimal
from .rounding import decimals_in, to_decimal

_NUM = r"([+\-\u2212]?\d+(?:\.\d+)?)"


class Spec(object):
    """kind: NMT | NLT | BETWEEN | TEXT | NONE. lower/upper are Decimals (or None)."""

    def __init__(self, kind="NONE", lower=None, upper=None, text="", lower_places=0, upper_places=0, signed=False):
        self.signed = signed
        self.kind = kind
        self.lower = lower
        self.upper = upper
        self.text = text
        self.lower_places = lower_places
        self.upper_places = upper_places

    @property
    def lsl(self):
        return self.lower if self.kind in ("NLT", "BETWEEN") else None

    @property
    def usl(self):
        return self.upper if self.kind in ("NMT", "BETWEEN") else None

    @property
    def places(self):
        """Decimals of the limit(s) as typed - used for compliance rounding."""
        if self.kind == "NMT":
            return self.upper_places
        if self.kind == "NLT":
            return self.lower_places
        if self.kind == "BETWEEN":
            return max(self.lower_places, self.upper_places)
        return 0

    def display(self):
        if self.kind == "NMT":
            return "NMT %s" % _s(self.upper, self.upper_places)
        if self.kind == "NLT":
            return "NLT %s" % _s(self.lower, self.lower_places)
        if self.kind == "BETWEEN":
            return "%s to %s" % (_s(self.lower, self.lower_places, self.signed), _s(self.upper, self.upper_places, self.signed))
        return self.text or ""

    def to_dict(self):
        return {"kind": self.kind, "text": self.display()}

    def __repr__(self):
        return "Spec(%s)" % self.display()


def _s(v, places, sign=False):
    t = format(v, "f") if places is None else format(v.quantize(Decimal(1).scaleb(-places)), "f")
    if sign and v > 0:
        t = "+" + t
    return t


def _d(txt):
    return to_decimal(txt.replace("\u2212", "-").replace("+", ""))


def parse_spec(text):
    """'NMT 0.50' / 'NLT 98.0' / '98.0 - 102.0' / '+12.0 to +14.0' / 'Complies' / '' -> Spec"""
    if text is None or str(text).strip() in ("", "-", "\u2014"):
        return Spec("NONE")
    s = str(text).strip().replace("%", "").replace("\u2264", "NMT ").replace("\u2265", "NLT ")
    s = re.sub(r"\s+", " ", s)
    m = re.match(r"^(?:NMT|not more than|max(?:imum)?|<=?)\s*" + _NUM + r".*$", s, re.I)
    if m:
        return Spec("NMT", upper=_d(m.group(1)), upper_places=decimals_in(m.group(1)))
    m = re.match(r"^(?:NLT|not less than|min(?:imum)?|>=?)\s*" + _NUM + r".*$", s, re.I)
    if m:
        return Spec("NLT", lower=_d(m.group(1)), lower_places=decimals_in(m.group(1)))
    m = re.match(r"^(?:between\s+)?" + _NUM + r"\s*(?:to|and|-|\u2013|\u2014|~)\s*" + _NUM + r"$", s, re.I)
    if m:
        lo, hi = _d(m.group(1)), _d(m.group(2))
        if lo > hi:
            lo, hi = hi, lo
        return Spec("BETWEEN", lower=lo, upper=hi, lower_places=decimals_in(m.group(1)), upper_places=decimals_in(m.group(2)), signed="+" in s)
    return Spec("TEXT", text=str(text).strip())


def make_spec(kind, lower=None, upper=None):
    """Build from structured fields (what the Product Master screen stores)."""
    kind = kind.upper()
    lo = to_decimal(lower) if lower not in (None, "") else None
    hi = to_decimal(upper) if upper not in (None, "") else None
    return Spec(kind, lo, hi, lower_places=decimals_in(lower) if lo is not None else 0,
                upper_places=decimals_in(upper) if hi is not None else 0)
