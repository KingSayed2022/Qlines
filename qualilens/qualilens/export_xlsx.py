"""Processed output workbook: coloured results, summary rows (Min, Max, Mean, SD) under each test column,
Cpl / Cpu / Cpk where the test has a limit, flag worklist, summary and a Method & settings sheet."""
import io
import datetime as _dt
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage
from . import CREDIT, TOOL_NAME, TAGLINE, __version__
from .evaluate import DEFAULT_COLOURS, OK, NA, MISSING, OOS, OOT, BELOW, ERROR, REVIEW
from .codes import minutes_to_hhmm
from .rounding import round_half_up

THIN = Side(style="thin", color="9AA7B4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD = PatternFill("solid", fgColor="D9E2EC")
GREYF = PatternFill("solid", fgColor="F3F6F9")
BAND_FILLS = ["FFC7CE", "FFE566", "FFD9B0", "C8EFC0"]


def _fill(hex_):
    return PatternFill("solid", fgColor=hex_)


def _numfmt(places):
    return "0" if not places else "0." + "0" * places


def _safe_name(wb, name):
    s = name[:31]
    k = 2
    while s in wb.sheetnames:
        s = name[:28] + "-%d" % k
        k += 1
    return s


def _fmtn(v, places):
    return "\u2014" if v is None else format(round_half_up(v, places), "f")


def _write_cell(c, cell, colours, is_time=False, places=2):
    ev = cell.ev
    r = ev.result
    if r.kind == "number" and not r.qualifier and ev.reported is not None:
        c.value = float(r.value)           # raw value kept; display rounded by number format
        c.number_format = _numfmt(ev.places if ev.places is not None else places)
    elif r.kind == "time":
        c.value = minutes_to_hhmm(r.value)
    else:
        c.value = ev.display
    if ev.flag in colours:
        c.fill = _fill(colours[ev.flag])
    c.border = BORDER


def _summary_block(ws, row, first_col, tests_cols, summaries_by_key, label_suffix, n_rows_range, use_formulas, colours, band_fills):
    """tests_cols: {key: col}. summaries_by_key: {key: summary dict or None}. Returns next row."""
    labs = ["N used", "Min", "Max", "Mean", "SD", "Cpl", "Cpu", "Cpk", "Cpk comment"]
    for k, lab in enumerate(labs):
        r = row + k
        a = ws.cell(row=r, column=1, value=lab + label_suffix)
        a.font = Font(bold=True)
        for j in range(1, first_col):
            ws.cell(row=r, column=j).fill = HEAD
            ws.cell(row=r, column=j).border = BORDER
        for key, col in tests_cols.items():
            s = summaries_by_key.get(key)
            c = ws.cell(row=r, column=col)
            c.border = BORDER
            c.fill = GREYF
            if s is None:
                c.value = "\u2014"
                continue
            places = s.get("places", 2)
            L = get_column_letter(col)
            rng = "%s%d:%s%d" % (L, n_rows_range[0], L, n_rows_range[1])
            is_time = s.get("ptype") == "time"
            if lab == "N used":
                c.value = ("=COUNT(%s)" % rng) if use_formulas and not is_time else s["n"]
            elif lab in ("Min", "Max", "Mean", "SD"):
                if use_formulas and not is_time:
                    c.value = {"Min": "=MIN(%s)", "Max": "=MAX(%s)", "Mean": "=AVERAGE(%s)", "SD": "=STDEV(%s)"}[lab] % rng
                    c.number_format = _numfmt(places + (1 if lab in ("Mean", "SD") else 0))
                else:
                    v = {"Min": s["min"], "Max": s["max"], "Mean": s["mean"], "SD": s["sd"]}[lab]
                    if v is None:
                        c.value = "\u2014"
                    elif is_time:
                        c.value = minutes_to_hhmm(round(v)) if lab != "SD" else "%.1f min" % v
                    else:
                        c.value = float(v); c.number_format = _numfmt(places + (1 if lab in ("Mean", "SD") else 0))
            elif lab in ("Cpl", "Cpu", "Cpk"):
                v = s.get(lab.lower())
                c.value = "\u2014" if v is None else round(v, 2)
                if v is not None:
                    c.number_format = "0.00"
                if lab == "Cpk" and v is not None and s.get("band") is not None:
                    c.fill = _fill(band_fills[s["band"]])
            else:
                c.value = s.get("comment") or "\u2014"
                c.alignment = Alignment(wrap_text=True, vertical="top")
                c.font = Font(size=8)
    return row + len(labs) + 1


def write_processed(P, product, library, path, charts=None, colours=None, band_fills=None, extra_notes=(), user=""):
    """charts: optional list of (title, png_bytes) for a Graphs sheet."""
    colours = colours or DEFAULT_COLOURS
    band_fills = band_fills or BAND_FILLS
    wb = Workbook()
    wb.remove(wb.active)
    # ---- stage sheets
    for sname, sd in P.stages.items():
        ws = wb.create_sheet(_safe_name(wb, sname))
        tests = sd["tests"]
        vendor_cols = sd["kind"] in ("KSM", "KI")
        fixed = ["Batch No.", "Spec ver."] + (["Vendor", "Vendor lot"] if vendor_cols else [])
        first = len(fixed) + 1
        ws["A1"] = "%s \u2013 %s \u2013 spec ref. %s" % (product["name"], sname, sd.get("spec_ref", ""))
        ws["A1"].font = Font(bold=True, size=12)
        heads = fixed + [("%s (%s)" % (t, library.get(t, {}).get("unit", "")) if library.get(t, {}).get("unit") else t) for t in tests]
        for j, h in enumerate(heads, 1):
            c = ws.cell(row=3, column=j, value=h); c.font = Font(bold=True); c.fill = HEAD; c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center")
        tcols = dict((t, first + i) for i, t in enumerate(tests))
        r0 = 4
        for i, row in enumerate(sd["rows"]):
            r = r0 + i
            ws.cell(row=r, column=1, value=row["batch"]).border = BORDER
            ws.cell(row=r, column=2, value=row["version"]).border = BORDER
            if vendor_cols:
                ws.cell(row=r, column=3, value=row.get("vendor", "")).border = BORDER
                ws.cell(row=r, column=4, value=row.get("vendor_lot", "")).border = BORDER
            for t in tests:
                cell = row["cells"][t]
                tl = library.get(t, {})
                _write_cell(ws.cell(row=r, column=tcols[t]), cell, colours)
        r1 = r0 + len(sd["rows"]) - 1
        row = r1 + 2
        versions = sd["versions_in_data"]
        by_ver = {}
        for s in sd["summaries"]:
            by_ver.setdefault(s["version"], {})[s["name"]] = s
        treat = P.settings.get("censor_treatment", "exclude")
        if len(versions) <= 1:
            sm = by_ver.get(versions[0], {}) if versions else {}
            row = _summary_block(ws, row, first, tcols, sm, "", (r0, r1), treat == "exclude", colours, band_fills)
        else:
            # observed over ALL batches: formulas on the whole column; per-version blocks carry the values
            allsm = {}
            for t in tests:
                vs = [by_ver[v][t] for v in versions if t in by_ver.get(v, {})]
                if vs:
                    a = dict(vs[0]); a["cpl"] = a["cpu"] = a["cpk"] = None; a["comment"] = ""; a["band"] = None
                    allsm[t] = a
            row = _summary_block(ws, row, first, tcols, allsm, " (all batches)", (r0, r1), treat == "exclude", colours, band_fills)
            for v in versions:
                row = _summary_block(ws, row, first, tcols, by_ver.get(v, {}), " (%s)" % v, (r0, r1), False, colours, band_fills)
        ws.cell(row=row, column=1, value="Limits for Cpl/Cpu/Cpk come from each batch's specification version; N used excludes missing and (per your choice) censored results.").font = Font(italic=True, size=8)
        for j in range(1, len(heads) + 1):
            ws.column_dimensions[get_column_letter(j)].width = 15 if j > 2 else 12
        ws.freeze_panes = ws.cell(row=4, column=3)
    # ---- manufacturing
    if P.mfg:
        ws = wb.create_sheet(_safe_name(wb, "Manufacturing"))
        params = P.mfg["params"]
        ws["A1"] = "%s \u2013 Manufacturing data" % product["name"]; ws["A1"].font = Font(bold=True, size=12)
        heads = ["Batch No.", "BPCR ver."] + ["%s \u00b7 S%s %s (%s)" % (k.split("|")[0], p["step"], p["name"], p.get("unit", "")) for k, p in params]
        for j, h in enumerate(heads, 1):
            c = ws.cell(row=3, column=j, value=h); c.font = Font(bold=True); c.fill = HEAD; c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center")
        pcols = dict((k, 3 + i) for i, (k, p) in enumerate(params))
        r0 = 4
        for i, row in enumerate(P.mfg["rows"]):
            r = r0 + i
            ws.cell(row=r, column=1, value=row["batch"]).border = BORDER
            ws.cell(row=r, column=2, value=row["version"]).border = BORDER
            for k, p in params:
                _write_cell(ws.cell(row=r, column=pcols[k]), row["cells"][k], colours, places=1)
        r1 = r0 + len(P.mfg["rows"]) - 1
        by_ver = {}
        for s in P.mfg["summaries"]:
            by_ver.setdefault(s["version"], {})[s["key"]] = s
        row = r1 + 2
        for v in by_ver:
            row = _summary_block(ws, row, 3, pcols, by_ver[v], " (%s)" % v, (r0, r1), False, colours, band_fills)
        for j in range(1, len(heads) + 1):
            ws.column_dimensions[get_column_letter(j)].width = 16 if j > 2 else 12
        ws.freeze_panes = ws.cell(row=4, column=3)
    # ---- summary
    ws = wb.create_sheet(_safe_name(wb, "Summary"), 0)
    ws["A1"] = "Data summary \u2013 %s" % product["name"]; ws["A1"].font = Font(bold=True, size=12)
    hd = ["Section", "Attribute", "Version", "Spec / range", "Batches", "N used", "Min (batch)", "Max (batch)", "Mean", "SD", "Cpl", "Cpu", "Cpk", "Comment", "Notes"]
    for j, h in enumerate(hd, 1):
        c = ws.cell(row=3, column=j, value=h); c.font = Font(bold=True); c.fill = HEAD; c.border = BORDER
    r = 4

    def put(section, s):
        nonlocal r
        pl = s.get("places", 2)
        is_t = s.get("ptype") == "time"
        f = (lambda v: "\u2014" if v is None else (minutes_to_hhmm(round(v)) if is_t else format(round_half_up(v, pl), "f")))
        vals = [section, s["name"], s["version"], s["spec_text"], s["n_batches"], s["n"],
                "%s (%s)" % (f(s["min"]), s["min_batch"]) if s["n"] else "\u2014", "%s (%s)" % (f(s["max"]), s["max_batch"]) if s["n"] else "\u2014",
                f(s["mean"]) if s["n"] else "\u2014", ("%.3f" % s["sd"]) if s["sd"] is not None and not is_t else ("\u2014" if s["sd"] is None else "%.1f min" % s["sd"]),
                "\u2014" if s["cpl"] is None else round(s["cpl"], 2), "\u2014" if s["cpu"] is None else round(s["cpu"], 2),
                "\u2014" if s["cpk"] is None else round(s["cpk"], 2), s.get("comment", ""), "; ".join(s.get("notes", []))]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=r, column=j, value=v); c.border = BORDER
            if j == 13 and s.get("band") is not None:
                c.fill = _fill(band_fills[s["band"]])
        r += 1
    for sname, sd in P.stages.items():
        for s in sd["summaries"]:
            put(sname, s)
    if P.mfg:
        for s in P.mfg["summaries"]:
            put("Manufacturing", s)
    for j, w in enumerate([16, 30, 9, 18, 9, 8, 16, 16, 10, 10, 7, 7, 7, 46, 40], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = "C4"
    # ---- flags worklist
    ws = wb.create_sheet(_safe_name(wb, "Flags"), 1)
    ws["A1"] = "Flag worklist (every cell that is not plainly OK)"; ws["A1"].font = Font(bold=True, size=12)
    for j, h in enumerate(["Section", "Batch", "Version", "Attribute", "Result", "Specification / range", "Flag", "Note"], 1):
        c = ws.cell(row=3, column=j, value=h); c.font = Font(bold=True); c.fill = HEAD; c.border = BORDER
    r = 4
    def flags(section, rows, names, domain):
        nonlocal r
        for row in rows:
            for key, cell in row["cells"].items():
                if cell.flag in (OK, NA, MISSING):
                    continue
                vals = [section, row["batch"], row["version"], names.get(key, key), cell.ev.display,
                        cell.spec.display() if cell.spec else "", cell.ev.label(domain) or cell.flag, cell.ev.note]
                for j, v in enumerate(vals, 1):
                    ws.cell(row=r, column=j, value=v).border = BORDER
                ws.cell(row=r, column=7).fill = _fill(colours.get(cell.flag, "FFFFFF"))
                r += 1
    for sname, sd in P.stages.items():
        flags(sname, sd["rows"], dict((t, t) for t in sd["tests"]), "qc")
    if P.mfg:
        flags("Manufacturing", P.mfg["rows"], dict((k, "%s S%s %s" % (k.split("|")[0], p["step"], p["name"])) for k, p in P.mfg["params"]), "mfg")
    for j, w in enumerate([16, 10, 9, 34, 12, 20, 12, 50], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    # ---- method
    ws = wb.create_sheet(_safe_name(wb, "Method & settings"))
    lines = [("%s %s" % (TOOL_NAME, __version__), TAGLINE), ("Generated", _dt.datetime.now().strftime("%d/%m/%Y %H:%M")), ("User", user),
             ("Product", "%s (%s), template version %s" % (product["name"], product["code"], product.get("version", ""))),
             ("Censored results (BQL/ND/BDRL)", P.settings.get("censor_treatment", "exclude")),
             ("Indicative-below N", str(P.settings.get("min_points", 20))), ("", ""),
             ("N used / Min / Max / Mean / SD", "Excel formulas (COUNT, MIN, MAX, AVERAGE, STDEV) when censored results are excluded; written values otherwise."),
             ("Sigma (within)", "Average moving range of span 2 divided by 1.128 (same convention as Minitab I-MR)."),
             ("Cpu / Cpl", "(USL - mean) / (3 x sigma within)  /  (mean - LSL) / (3 x sigma within); shown only where the limit exists."),
             ("Cpk", "Lower of Cpu and Cpl. Judged after rounding to 2 decimals against the editable Cpk bands."),
             ("Compliance rounding", "Results are judged after rounding to the decimals of the limit as written in the specification."),
             ("Spec versions", "Each batch is judged against the specification / BPCR version it was tested or made on."), ("", "")]
    for sname, sd in P.stages.items():
        lines.append(("Stage %s" % sname, "spec ref. %s; versions in data: %s" % (sd.get("spec_ref", ""), ", ".join(sd["versions_in_data"]))))
    lines.append(("", ""))
    lines.append(("Colours", "  ".join("%s=%s" % (k, v) for k, v in colours.items())))
    for w in P.warnings:
        lines.append(("Warning", w))
    for n in extra_notes:
        lines.append(("Note", n))
    lines.append(("", "")); lines.append(("", CREDIT))
    for a, b in lines:
        ws.append([a, b])
    ws.column_dimensions["A"].width = 34; ws.column_dimensions["B"].width = 120
    for row in ws.iter_rows():
        row[0].font = Font(bold=True)
    # ---- graphs
    if charts:
        ws = wb.create_sheet(_safe_name(wb, "Graphs"))
        r = 1
        for title, png in charts:
            ws.cell(row=r, column=1, value=title).font = Font(bold=True)
            img = XLImage(io.BytesIO(png)); img.width, img.height = 640, int(640 * img.height / img.width)
            ws.add_image(img, "A%d" % (r + 1))
            r += int(img.height / 20) + 4
    wb.save(path)
    return path
