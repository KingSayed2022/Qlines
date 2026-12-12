"""Parsing of result cells: numbers, pharma text codes (BDRL, BQL, BDL, ND), N/A, text, time, date."""
import re
import datetime as _dt
from decimal import Decimal, InvalidOperation

# canonical code -> accepted spellings (lower case, punctuation-insensitive)
CODE_ALIASES = {
    "BDRL": ["bdrl", "below disregard level", "below disregard limit", "below disregard", "bdr"],
    "BQL": ["bql", "blq", "below quantification limit", "below quantitation limit", "below ql", "below loq"],
    "BDL": ["bdl", "bld", "below detection limit", "below detection level", "below dl", "below lod"],
    "ND": ["nd", "not detected", "not detect", "none detected"],
}
NA_ALIASES = ["n/a", "na", "not applicable", "-", "--", "\u2014", "\u2013", "nil"]
_LOOKUP = {}
for _canon, _names in CODE_ALIASES.items():
    for _n in _names:
        _LOOKUP[_n] = _canon


def _norm(s):
    return re.sub(r"\s+", " ", str(s).strip().lower().replace(".", "")).strip()


def _norm_na(s):
    return str(s).strip().lower()


class Result(object):
    """kind: number | code | na | text | blank | time | date"""

    def __init__(self, raw, kind, value=None, code=None, qualifier=None, text=None):
        self.raw = raw
        self.kind = kind
        self.value = value          # Decimal for number/time(minutes)
        self.code = code            # canonical code for kind == 'code'
        self.qualifier = qualifier  # '<' or '>' for numbers like <0.05
        self.text = text

    def __repr__(self):
        return "Result(%s, %r)" % (self.kind, self.value if self.kind == "number" else self.code or self.text)


_NUM = re.compile(r"^([<>]=?)?\s*([+\-\u2212]?\d+(?:\.\d+)?|[+\-\u2212]?\.\d+)\s*%?$")


def parse_result(raw, result_type="number"):
    """Parse a raw cell value (str, int, float, datetime, None) into a Result."""
    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        return Result(raw, "blank")
    if isinstance(raw, (_dt.datetime, _dt.date)):
        return Result(raw, "date", text=raw.isoformat())
    if isinstance(raw, _dt.time):
        return Result(raw, "time", value=Decimal(raw.hour * 60 + raw.minute))
    if isinstance(raw, bool):
        return Result(raw, "text", text=str(raw))
    if isinstance(raw, (int, float)):
        if result_type == "time":
            return Result(raw, "time", value=Decimal(str(round(float(raw) * 24 * 60))))
        return Result(raw, "number", value=Decimal(repr(raw) if isinstance(raw, float) else str(raw)))
    s = str(raw).strip()
    if _norm_na(s) in NA_ALIASES:
        return Result(raw, "na")
    key = _norm(s)
    if key in _LOOKUP:
        return Result(raw, "code", code=_LOOKUP[key])
    if result_type == "time":
        m = re.match(r"^(\d{1,3}):([0-5]\d)$", s)
        if m:
            return Result(raw, "time", value=Decimal(int(m.group(1)) * 60 + int(m.group(2))))
        return Result(raw, "text", text=s)
    if result_type == "date":
        d = parse_date(s)
        return Result(raw, "date", text=d.isoformat()) if d else Result(raw, "text", text=s)
    m = _NUM.match(s.replace("\u2212", "-"))
    if m:
        try:
            return Result(raw, "number", value=Decimal(m.group(2).replace("\u2212", "-")), qualifier=(m.group(1) or "")[:1] or None)
        except InvalidOperation:
            pass
    return Result(raw, "text", text=s)


_DATE_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%b-%Y", "%d %b %Y", "%d/%m/%y", "%d-%b-%y", "%m/%d/%Y"]


def parse_date(s, formats=None):
    for f in (formats or _DATE_FORMATS):
        try:
            return _dt.datetime.strptime(s.strip(), f).date()
        except ValueError:
            continue
    return None


def minutes_to_hhmm(m):
    m = int(m)
    return "%02d:%02d" % (m // 60, m % 60)
