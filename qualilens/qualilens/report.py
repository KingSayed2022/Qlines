"""Turns a Processed result into the set of graphs the Test Library asks for (one call = 'Generate All')."""
from collections import OrderedDict
from . import charts as ch
from . import stats as st

DEFAULTS = {"rule_set": "nelson", "transform": "none", "alpha": 0.05, "bands": None, "show_minmax": True, "show_spec": True}


def _latest(versions_in_data, versions_meta):
    best = sorted(versions_in_data, key=lambda v: versions_meta.get(v, ""), reverse=True)
    return best[0] if best else None


def _pairs(rows, key, version, treatment_cells=None):
    out = []
    for r in rows:
        if r["version"] != version:
            continue
        c = r["cells"][key]
        res = c.ev.result
        if c.flag in ("NA", "MISSING", "ERROR"):
            continue
        if res.kind in ("number", "time") and not res.qualifier:
            out.append((r["batch"], float(res.value)))
    return out


def make_charts(P, product, library, settings=None):
    cfg = dict(DEFAULTS); cfg.update(settings or {})
    out = []
    for stage in product["stages"]:
        sd = P.stages.get(stage["name"])
        if not sd or not sd["rows"]:
            continue
        eff = dict((v["version"], v.get("effective", "")) for v in stage["versions"])
        ver = _latest(sd["versions_in_data"], eff)
        done_groups = set()
        for t in sd["tests"]:
            tl = library.get(t, {})
            graphs = tl.get("graphs") or []
            if not graphs or tl.get("result_type", "number") != "number":
                continue
            pairs = _pairs(sd["rows"], t, ver)
            if len(pairs) < 2:
                continue
            first = next(r for r in sd["rows"] if r["version"] == ver and r["cells"][t].spec is not None)
            spec, oot = first["cells"][t].spec, first["cells"][t].oot
            lsl = float(spec.lsl) if spec.lsl is not None else None
            usl = float(spec.usl) if spec.usl is not None else None
            olo = float(oot.lsl) if oot is not None and oot.lsl is not None else None
            ohi = float(oot.usl) if oot is not None and oot.usl is not None else None
            unit = tl.get("unit", "")
            title = "%s \u2013 %s (%s)" % (stage["name"], t, ver)
            y = [p[1] for p in pairs]
            info = {"method": "none"}
            yt, lims, info = st.transform(cfg["transform"], y, (lsl, usl, olo, ohi))
            pairs_t = [(p[0], float(v)) for p, v in zip(pairs, yt)]
            tlsl, tusl, tolo, tohi = lims
            cap = st.capability(list(yt), tlsl, tusl)
            tnote = [] if info["method"] == "none" else ["Transformation: %s%s (limits transformed too)" % (info["method"], (", lambda=%.3f" % info["lambda"]) if "lambda" in info else "")]
            cpk_line = []
            if cap["cpk"] is not None:
                i, txt = st.cpk_band(cap["cpk"], cfg["bands"])
                cpk_line = ["Cpk %.2f: %s" % (cap["cpk"], txt)]
            norm = st.normality(list(yt), cfg["alpha"])
            ic = st.i_chart(list(yt))
            rules = st.nelson_rules(list(yt), ic["mean"], ic["sigma"]) if cfg["rule_set"] == "nelson" else st.western_electric(list(yt), ic["mean"], ic["sigma"])
            comment = st.auto_comment(len(yt), rules, 20)
            for g in graphs:
                if g in ("I-MR chart",):
                    png = ch.i_mr_chart(pairs_t, title, unit, tlsl, tusl, tolo, tohi, rules, cfg["rule_set"], tnote + comment + cpk_line, cap, cfg["show_spec"], cfg["show_minmax"])
                    out.append({"stage": stage["name"], "test": t, "kind": g, "title": "I-MR chart: " + title, "png": png, "comment": comment + cpk_line})
                elif g == "Histogram":
                    png = ch.histogram(pairs_t, title, unit, tlsl, tusl, cap, norm, comment_lines=tnote + cpk_line)
                    out.append({"stage": stage["name"], "test": t, "kind": g, "title": "Histogram: " + title, "png": png, "comment": cpk_line})
                elif g in ("Line chart", "Time series (simple)"):
                    png = ch.time_series(OrderedDict([(t, pairs_t)]), title, unit, tlsl, tusl, show_minmax=cfg["show_minmax"], comment_lines=tnote + comment[-1:] + cpk_line)
                    out.append({"stage": stage["name"], "test": t, "kind": g, "title": "%s: %s" % (g, title), "png": png, "comment": comment[-1:] + cpk_line})
                elif g == "Probability plot":
                    png = ch.probability_plot(pairs_t, title, cfg["alpha"], norm)
                    out.append({"stage": stage["name"], "test": t, "kind": g, "title": "Probability plot: " + title, "png": png, "comment": []})
                elif g == "Time series (multiple)":
                    grp = tl.get("group") or t
                    if (stage["name"], grp) in done_groups:
                        continue
                    done_groups.add((stage["name"], grp))
                    members = [m for m in sd["tests"] if (library.get(m, {}).get("group") or m) == grp and "Time series (multiple)" in (library.get(m, {}).get("graphs") or [])
                               and library.get(m, {}).get("unit", "") == unit]
                    series = OrderedDict()
                    for m in members:
                        pp = _pairs(sd["rows"], m, ver)
                        if len(pp) >= 2:
                            series[m] = pp
                    if len(series) >= 1:
                        png = ch.time_series(series, "%s \u2013 %s (%s)" % (stage["name"], grp, ver), unit, show_minmax=False)
                        out.append({"stage": stage["name"], "test": grp, "kind": g, "title": "Time series (multiple): %s \u2013 %s (%s)" % (stage["name"], grp, ver), "png": png, "comment": []})
    return out
