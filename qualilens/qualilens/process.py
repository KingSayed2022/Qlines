"""Inspect a dataset against a product master: per-cell flags, per-test statistics (per spec version)."""
import re
from decimal import Decimal
from collections import OrderedDict
from .spec import parse_spec, Spec
from .rounding import to_decimal
from .evaluate import evaluate, OK, OOS, OOT, BELOW, ERROR, REVIEW, NA, MISSING
from .template import stage_tests, mfg_params
from . import stats as st

CENSOR_CHOICES = ("exclude", "zero", "half", "limit")


class Cell(object):
    def __init__(self, ev, spec, oot, note=""):
        self.ev, self.spec, self.oot, self.note = ev, spec, oot, note

    @property
    def flag(self):
        return self.ev.flag


def latest_version(versions):
    return sorted(versions, key=lambda v: v.get("effective", ""), reverse=True)[0]


def find_version(versions, name):
    for v in versions:
        if v["version"] == name:
            return v, ""
    lv = latest_version(versions)
    return lv, ("no version given" if not name else "unknown version '%s'" % name) + "; judged against %s" % lv["version"]


def parse_range(text, ptype="number"):
    t = (text or "").strip()
    if not t or t in ("-", "\u2014"):
        return Spec("NONE")
    if ptype == "time":
        m = re.match(r"^(\d{1,3}):(\d\d)\s*(?:-|\u2013|to)\s*(\d{1,3}):(\d\d)$", t)
        if m:
            lo = int(m.group(1)) * 60 + int(m.group(2)); hi = int(m.group(3)) * 60 + int(m.group(4))
            return Spec("BETWEEN", Decimal(lo), Decimal(hi))
        m = re.match(r"^(?:NMT|<=?|\u2264)\s*(\d{1,3}):(\d\d)$", t)
        if m:
            return Spec("NMT", upper=Decimal(int(m.group(1)) * 60 + int(m.group(2))))
        m = re.match(r"^(?:NLT|>=?|\u2265)\s*(\d{1,3}):(\d\d)$", t)
        if m:
            return Spec("NLT", lower=Decimal(int(m.group(1)) * 60 + int(m.group(2))))
        return Spec("NONE")
    return parse_spec(t)


def censored_value(result, test, treatment):
    """Number to use in statistics for a BQL/ND/BDRL/<x cell, or None to exclude."""
    if treatment == "exclude":
        return None
    code = result.code
    lim = None
    if result.kind == "number" and result.qualifier == "<":
        lim = result.value
    else:
        key = {"BQL": "ql", "BDRL": "disregard", "BDL": "dl", "ND": "dl"}.get(code)
        raw = (test or {}).get(key) or (test or {}).get("ql") if key else None
        lim = to_decimal(raw) if raw else None
    if treatment == "zero":
        return 0.0
    if lim is None:
        return None
    return float(lim) / 2.0 if treatment == "half" else float(lim)


def _stat_values(cells_by_batch, test, treatment):
    pairs, cens = [], 0
    for b, cell in cells_by_batch:
        r = cell.ev.result
        if cell.ev.flag in (NA, MISSING, ERROR):
            continue
        if r.kind in ("number", "time") and not r.qualifier:
            pairs.append((b, float(r.value))); continue
        if r.kind in ("code",) or (r.kind == "number" and r.qualifier):
            cens += 1
            v = censored_value(r, test, treatment)
            if v is not None:
                pairs.append((b, v))
    return pairs, cens


def summarise(key, name, unit, version, spec, pairs, censored, n_batches, bands=None, rule_sets=None, min_points=20):
    d = st.describe(pairs)
    out = {"key": key, "name": name, "unit": unit, "version": version, "spec_text": spec.display() if spec else "",
           "n_batches": n_batches, "censored": censored}
    out.update(d)
    x = [p[1] for p in pairs]
    out.update({"cpl": None, "cpu": None, "cpk": None, "ppk": None, "band": None, "comment": "", "notes": []})
    if len(x) >= 2:
        lsl = float(spec.lsl) if spec and spec.lsl is not None else None
        usl = float(spec.usl) if spec and spec.usl is not None else None
        cap = st.capability(x, lsl, usl)
        for k in ("cpl", "cpu", "cpk", "ppk"):
            out[k] = cap[k]
        out["sigma_within"] = cap["sigma_within"]
        if cap["cpk"] is not None:
            out["band"], out["comment"] = st.cpk_band(cap["cpk"], bands)
    if 0 < len(x) < min_points:
        out["notes"].append("N=%d: indicative only (<%d)" % (len(x), min_points))
    if censored:
        out["notes"].append("%d censored result(s) (BQL/ND/BDRL) handled as per upload choice" % censored)
    return out


class Processed(object):
    def __init__(self):
        self.stages = OrderedDict()   # stage name -> {"kind","tests","rows":[...],"summaries":[...]}
        self.mfg = None
        self.warnings = []
        self.counts = dict((k, 0) for k in (OOS, OOT, BELOW, ERROR, REVIEW))
        self.settings = {}


def inspect(product, library, dataset, treatment="exclude", bands=None, min_points=20):
    """library: {name: test dict}. dataset: {'batches': [...]}. Returns Processed."""
    P = Processed()
    P.settings = {"censor_treatment": treatment, "min_points": min_points}
    batches = dataset["batches"]
    for stage in product["stages"]:
        tests = stage_tests(stage)
        rows = []
        for b in batches:
            sd = b["stages"].get(stage["name"])
            if not sd:
                continue
            ver, warn = find_version(stage["versions"], sd.get("spec_version"))
            if warn:
                P.warnings.append("%s / %s: %s" % (b["batch"], stage["name"], warn))
            items = dict((i["test"], i) for i in ver["items"])
            cells = OrderedDict()
            for t in tests:
                raw = sd["results"].get(t)
                tl = library.get(t, {})
                it = items.get(t)
                if it is None:
                    ev = evaluate(None, None)
                    if raw not in (None, ""):
                        ev = evaluate("N/A", None); ev.flag = REVIEW; ev.note = "result entered but test not in %s" % ver["version"]
                        P.counts[REVIEW] += 1
                    else:
                        ev.flag = NA
                    cells[t] = Cell(ev, None, None); continue
                spec, oot = parse_spec(it.get("spec")), parse_spec(it.get("oot"))
                ev = evaluate(raw, spec, oot, tl.get("rounding"), tl.get("result_type", "number"))
                cells[t] = Cell(ev, spec, oot)
                if ev.flag in P.counts:
                    P.counts[ev.flag] += 1
            rows.append({"batch": b["batch"], "version": ver["version"], "vendor": sd.get("vendor", ""),
                         "vendor_lot": sd.get("vendor_lot", ""), "date": sd.get("date"), "cells": cells})
        summaries = []
        versions_in_data = list(OrderedDict.fromkeys(r["version"] for r in rows))
        for t in tests:
            tl = library.get(t, {})
            if tl.get("result_type", "number") not in ("number",):
                continue
            # observed min / max over ALL batches regardless of version
            allpairs, allc = _stat_values([(r["batch"], r["cells"][t]) for r in rows if r["cells"][t].spec], tl, treatment)
            if not allpairs:
                continue
            alld = st.describe(allpairs)
            for vname in versions_in_data:
                vrows = [r for r in rows if r["version"] == vname and r["cells"][t].spec is not None]
                if not vrows:
                    continue
                pairs, cens = _stat_values([(r["batch"], r["cells"][t]) for r in vrows], tl, treatment)
                spec = vrows[0]["cells"][t].spec
                s = summarise("%s|%s" % (stage["name"], t), t, tl.get("unit", ""), vname, spec, pairs, cens, len(vrows), bands, None, min_points)
                s["all_min"], s["all_max"] = alld["min"], alld["max"]
                s["places"] = _places(tl, spec)
                summaries.append(s)
        P.stages[stage["name"]] = {"kind": stage.get("kind", ""), "tests": tests, "rows": rows, "summaries": summaries,
                                   "spec_ref": stage.get("spec_ref", ""), "versions_in_data": versions_in_data}
    mf = product.get("mfg")
    if mf and mf.get("stages"):
        params = []
        for ms in mf["stages"]:
            params.extend(mfg_params(ms))
        rows = []
        for b in batches:
            md = b.get("mfg")
            if not md:
                continue
            allv = []
            for ms in mf["stages"]:
                allv.extend(ms["versions"])
            names = list(OrderedDict.fromkeys(v["version"] for v in allv))
            vname = md.get("bpcr_version") or ""
            if vname not in names:
                vname_used = sorted(names)[-1] if names else ""
                latest = latest_version(allv)["version"]
                P.warnings.append("%s / manufacturing: %s; judged against %s" % (b["batch"], "no BPCR version" if not vname else "unknown BPCR version '%s'" % vname, latest))
                vname = latest
            cells = OrderedDict()
            for key, p in params:
                ms_name = key.split("|")[0]
                pv = None
                for ms in mf["stages"]:
                    if ms["name"] == ms_name:
                        for v in ms["versions"]:
                            if v["version"] == vname:
                                for q in v["params"]:
                                    if q["step"] == p["step"] and q["name"] == p["name"]:
                                        pv = q
                raw = md["values"].get(key)
                if pv is None:
                    ev = evaluate(None, None); ev.flag = NA
                    if raw not in (None, ""):
                        ev.flag = REVIEW; ev.note = "value entered but parameter not in %s" % vname; P.counts[REVIEW] += 1
                    cells[key] = Cell(ev, None, None); continue
                rng = parse_range(pv.get("range"), pv.get("type", "number"))
                ev = evaluate(raw, rng, None, {"mode": "fixed", "places": 1 if pv.get("type") != "time" else 0}, pv.get("type", "number"))
                cells[key] = Cell(ev, rng, None)
                if ev.flag in P.counts:
                    P.counts[ev.flag] += 1
            rows.append({"batch": b["batch"], "version": vname, "cells": cells})
        summaries = []
        for key, p in params:
            if p.get("type") not in ("number", "time"):
                continue
            pl = {"name": p["name"], "unit": p.get("unit", "")}
            vnames = list(OrderedDict.fromkeys(r["version"] for r in rows if r["cells"][key].spec is not None))
            for vname in vnames:
                vrows = [r for r in rows if r["version"] == vname and r["cells"][key].spec is not None]
                pairs, cens = _stat_values([(r["batch"], r["cells"][key]) for r in vrows], pl, treatment)
                if not pairs:
                    continue
                spec = vrows[0]["cells"][key].spec
                s = summarise(key, "%s S%s %s" % (key.split("|")[0], p["step"], p["name"]), p.get("unit", ""), vname, spec, pairs, cens, len(vrows), bands, None, min_points)
                s["ptype"] = p.get("type")
                s["places"] = 0 if p.get("type") == "time" else 1
                summaries.append(s)
        P.mfg = {"params": params, "rows": rows, "summaries": summaries}
    return P


def _places(tl, spec):
    rule = tl.get("rounding") or {}
    if rule.get("mode") == "fixed":
        return int(rule.get("places", 2))
    if rule.get("mode") == "limit":
        return spec.places
    return 2
