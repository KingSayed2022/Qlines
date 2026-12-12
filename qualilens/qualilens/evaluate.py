"""Judge one result cell against its specification and OOT limit.

Flags (same engine for QC tests and manufacturing parameters):
  OK, OOS (QC) / OOR (manufacturing), OOT, BELOW_LIMIT (text code vs NMT), ERROR (data error),
  REVIEW (needs a human look), NA (not in this version), MISSING (blank)
"""
from decimal import Decimal
from .codes import parse_result
from .rounding import round_half_up, reporting_places, decimals_in
from .spec import Spec

OK, OOS, OOT, BELOW, ERROR, REVIEW, NA, MISSING = "OK", "OOS", "OOT", "BELOW_LIMIT", "ERROR", "REVIEW", "NA", "MISSING"

# default colours (hex RRGGBB), editable in settings
DEFAULT_COLOURS = {OOS: "FFE566", OOT: "C8EFC0", BELOW: "FFD9B0", ERROR: "FFC7CE", REVIEW: "DDEBF7", NA: "EDEDED"}
LABELS_QC = {OOS: "OOS", OOT: "OOT", BELOW: "Below limit", ERROR: "Data error", REVIEW: "Review", NA: "N/A", MISSING: "Missing", OK: ""}
LABELS_MFG = dict(LABELS_QC, **{OOS: "OOR"})
COMPLIES_WORDS = ("complies", "conforms", "passes", "pass", "satisfactory")


class Evaluation(object):
    def __init__(self, flag, result, reported=None, places=None, note=""):
        self.flag = flag
        self.result = result          # parsed Result
        self.reported = reported      # Decimal rounded for reporting (numbers only)
        self.places = places
        self.note = note

    @property
    def display(self):
        r = self.result
        if r.kind == "number" and self.reported is not None:
            return format(self.reported, "f") if not r.qualifier else r.qualifier + format(self.reported, "f")
        if r.kind == "code":
            return r.code
        if r.kind == "na":
            return "N/A"
        if r.kind in ("text", "date"):
            return r.text or ""
        return "" if r.kind == "blank" else str(r.raw)

    def label(self, domain="qc"):
        return (LABELS_MFG if domain == "mfg" else LABELS_QC).get(self.flag, "")

    def __repr__(self):
        return "Evaluation(%s, %s)" % (self.flag, self.display)


def _outside(value, spec):
    if spec is None or spec.kind in ("NONE", "TEXT"):
        return False
    if spec.kind in ("NMT", "BETWEEN") and spec.upper is not None and value > spec.upper:
        return True
    if spec.kind in ("NLT", "BETWEEN") and spec.lower is not None and value < spec.lower:
        return True
    return False


def evaluate(raw, spec, oot=None, rounding=None, result_type="number", compliance="limit"):
    """raw: cell content; spec/oot: Spec objects (or None); rounding: {'mode': 'auto'|'fixed', 'places': n}."""
    r = parse_result(raw, result_type)
    spec = spec or Spec("NONE")
    if r.kind == "blank":
        return Evaluation(MISSING, r)
    if r.kind == "na":
        return Evaluation(NA, r)
    if r.kind == "code":
        if spec.kind == "NMT":
            return Evaluation(BELOW, r, note="%s against NMT limit" % r.code)
        if spec.kind in ("NLT", "BETWEEN"):
            return Evaluation(ERROR, r, note="%s cannot be judged against %s" % (r.code, spec.display()))
        return Evaluation(REVIEW, r, note="text code without a numeric limit")
    if r.kind in ("number", "time"):
        v = r.value
        if r.kind == "number" and r.qualifier:  # e.g. <0.05
            if r.qualifier == "<" and spec.kind == "NMT":
                return Evaluation(BELOW if v <= spec.upper else REVIEW, r, v, decimals_in(r.raw if isinstance(r.raw, str) else v))
            return Evaluation(REVIEW, r, v, None, "qualified result")
        if r.kind == "time":
            places = 0
            cv = v
        else:
            if rounding is not None and (rounding.get("mode") == "limit"):
                places = spec.places
            else:
                places = reporting_places(v, rounding)
            cplaces = places if compliance == "reported" else (spec.places if spec.kind in ("NMT", "NLT", "BETWEEN") else places)
            cv = round_half_up(v, cplaces)
        reported = round_half_up(v, places)
        if _outside(cv, spec):
            return Evaluation(OOS, r, reported, places)
        if oot is not None and oot.kind in ("NMT", "NLT", "BETWEEN"):
            ocv = round_half_up(v, oot.places) if r.kind == "number" else cv
            if _outside(ocv, oot):
                return Evaluation(OOT, r, reported, places)
        return Evaluation(OK, r, reported, places)
    if r.kind in ("text", "date"):
        if spec.kind == "TEXT":
            expected = spec.text.strip().lower()
            got = (r.text or "").strip().lower()
            ok = got == expected or (got in COMPLIES_WORDS and expected in COMPLIES_WORDS)
            return Evaluation(OK if ok else REVIEW, r, note="" if ok else "does not match '%s'" % spec.text)
        if spec.kind in ("NMT", "NLT", "BETWEEN"):
            return Evaluation(ERROR, r, note="text against a numeric limit")
        return Evaluation(OK, r)
    return Evaluation(REVIEW, r)
