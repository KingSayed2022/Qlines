"""Blank Excel template (one sheet per stage + Manufacturing) and the reader for the filled workbook.
A hidden sheet '_qualilens' stores product code, template version and the sheet/column map, so a file can be
refused when loaded against the wrong product, and columns are matched by key, not by position."""
import json
import re
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Protection, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

META = "_qualilens"
HEAD_FILL = PatternFill("solid", fgColor="D9E2EC")
SPEC_FILL = PatternFill("solid", fgColor="EEF2F6")
THIN = Side(style="thin", color="9AA7B4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
DATA_ROWS = 300


def safe_sheet(name, used):
    s = re.sub(r"[\\/*?:\[\]]", "-", name)[:31] or "Sheet"
    base, k = s, 2
    while s.lower() in used:
        s = (base[:28] + "-%d" % k)
        k += 1
    used.add(s.lower())
    return s


def stage_tests(stage):
    """Ordered union of tests across versions: first appearance order, newest version first."""
    seen, out = set(), []
    for ver in stage["versions"]:
        for it in ver["items"]:
            if it["test"] not in seen:
                seen.add(it["test"]); out.append(it["test"])
    return out


def mfg_params(mstage):
    seen, out = {}, []
    for ver in mstage["versions"]:
        for p in ver["params"]:
            key = "%s|%s|%s" % (mstage["name"], p["step"], p["name"])
            if key not in seen:
                seen[key] = p; out.append((key, p))
    return out


def _title(ws, text, ncols):
    ws["A1"] = text
    ws["A1"].font = Font(bold=True, size=12)
    ws.row_dimensions[1].height = 20


def build_template(product, library, path):
    """library: {test name: test dict}. Returns the meta map that was embedded."""
    wb = Workbook()
    wb.remove(wb.active)
    used = set([META.lower()])
    meta = {"product": product["code"], "template_version": product.get("version", "1.0"), "stages": [], "mfg": None}
    for stage in product["stages"]:
        ws = wb.create_sheet(safe_sheet(stage["name"], used))
        tests = stage_tests(stage)
        vendor_cols = stage.get("kind") in ("KSM", "KI")
        cols = ["Batch No.", "Spec ver."] + (["Vendor", "Vendor lot"] if vendor_cols else []) + ["Date tested"]
        first_test_col = len(cols) + 1
        headers = cols + ["%s (%s)" % (t, library.get(t, {}).get("unit", "")) if library.get(t, {}).get("unit") else t for t in tests]
        _title(ws, "%s \u2013 %s \u2013 spec ref. %s" % (product["name"], stage["name"], stage.get("spec_ref", "")), len(headers))
        hdr_row = 3
        for j, h in enumerate(headers, 1):
            c = ws.cell(row=hdr_row, column=j, value=h)
            c.font = Font(bold=True); c.fill = HEAD_FILL; c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center")
        r = hdr_row + 1
        for ver in stage["versions"]:
            by_test = dict((i["test"], i) for i in ver["items"])
            for label, field in (("Specification", "spec"), ("OOT limit", "oot")):
                ws.cell(row=r, column=1, value=label)
                ws.cell(row=r, column=2, value=ver["version"])
                for k, t in enumerate(tests):
                    it = by_test.get(t)
                    ws.cell(row=r, column=first_test_col + k, value=(it.get(field) or "\u2014") if it else "N/A")
                for j in range(1, len(headers) + 1):
                    ws.cell(row=r, column=j).fill = SPEC_FILL
                    ws.cell(row=r, column=j).border = BORDER
                    ws.cell(row=r, column=j).font = Font(italic=True)
                r += 1
        data_start = r
        for rr in range(data_start, data_start + DATA_ROWS):
            for j in range(1, len(headers) + 1):
                c = ws.cell(row=rr, column=j)
                c.protection = Protection(locked=False)
                c.border = BORDER
                if j >= first_test_col or headers[j - 1] in ("Vendor lot",):
                    c.number_format = "@"          # keeps 0.50 as typed
        versions = [v["version"] for v in stage["versions"]]
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(versions), allow_blank=True)
        ws.add_data_validation(dv)
        dv.add("B%d:B%d" % (data_start, data_start + DATA_ROWS - 1))
        if vendor_cols and stage.get("vendors"):
            dv2 = DataValidation(type="list", formula1='"%s"' % ",".join(stage["vendors"]), allow_blank=True)
            ws.add_data_validation(dv2)
            dv2.add("C%d:C%d" % (data_start, data_start + DATA_ROWS - 1))
        for j in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(j)].width = 16 if j > 2 else 14
        ws.freeze_panes = ws.cell(row=data_start, column=3)
        ws.protection.sheet = True
        ws.protection.formatColumns = False
        ws.protection.formatRows = False
        meta["stages"].append({"stage": stage["name"], "sheet": ws.title, "header_row": hdr_row, "data_start": data_start,
                               "cols": _colmap(cols, tests, first_test_col)})
    # ---- manufacturing
    mf = product.get("mfg")
    if mf and mf.get("stages"):
        ws = wb.create_sheet(safe_sheet("Manufacturing", used))
        params = []
        for ms in mf["stages"]:
            params.extend(mfg_params(ms))
        headers = ["Batch No.", "BPCR ver."] + ["%s \u00b7 S%s %s (%s)" % (k.split("|")[0], p["step"], p["name"], p.get("unit", "")) for k, p in params]
        _title(ws, "%s \u2013 Manufacturing data \u2013 BPCR %s" % (product["name"], mf.get("bpcr_ref", "")), len(headers))
        for j, h in enumerate(headers, 1):
            c = ws.cell(row=3, column=j, value=h)
            c.font = Font(bold=True); c.fill = HEAD_FILL; c.border = BORDER
            c.alignment = Alignment(wrap_text=True, vertical="center")
        r = 4
        versions = []
        for ms in mf["stages"]:
            for v in ms["versions"]:
                if v["version"] not in versions:
                    versions.append(v["version"])
        for ver in versions:
            ws.cell(row=r, column=1, value="Range"); ws.cell(row=r, column=2, value=ver)
            for k, (key, p) in enumerate(params):
                rng = ""
                found = False
                for ms in mf["stages"]:
                    for v in ms["versions"]:
                        if v["version"] == ver:
                            for q in v["params"]:
                                if "%s|%s|%s" % (ms["name"], q["step"], q["name"]) == key:
                                    rng, found = q.get("range") or "\u2014", True
                ws.cell(row=r, column=3 + k, value=rng if found else "N/A")
            for j in range(1, len(headers) + 1):
                ws.cell(row=r, column=j).fill = SPEC_FILL; ws.cell(row=r, column=j).border = BORDER
                ws.cell(row=r, column=j).font = Font(italic=True)
            r += 1
        data_start = r
        for rr in range(data_start, data_start + DATA_ROWS):
            for j in range(1, len(headers) + 1):
                c = ws.cell(row=rr, column=j); c.protection = Protection(locked=False); c.border = BORDER
                if j > 2:
                    c.number_format = "@"
        dv = DataValidation(type="list", formula1='"%s"' % ",".join(versions), allow_blank=True)
        ws.add_data_validation(dv); dv.add("B%d:B%d" % (data_start, data_start + DATA_ROWS - 1))
        for j in range(1, len(headers) + 1):
            ws.column_dimensions[get_column_letter(j)].width = 18
        ws.freeze_panes = ws.cell(row=data_start, column=3)
        ws.protection.sheet = True; ws.protection.formatColumns = False; ws.protection.formatRows = False
        meta["mfg"] = {"sheet": ws.title, "header_row": 3, "data_start": data_start,
                       "cols": dict((key, 3 + k) for k, (key, p) in enumerate(params))}
    m = wb.create_sheet(META)
    m["A1"] = json.dumps(meta)
    m.sheet_state = "hidden"
    wb.save(path)
    return meta


def _colmap(cols, tests, first_test_col):
    cm = {"batch": 1, "spec_version": 2, "tests": {}}
    j = 3
    if "Vendor" in cols:
        cm["vendor"], cm["vendor_lot"] = 3, 4
        j = 5
    cm["date"] = j
    for k, t in enumerate(tests):
        cm["tests"][t] = first_test_col + k
    return cm


class TemplateMismatch(Exception):
    pass


def read_filled(path, product):
    """Read a filled workbook into the dataset structure (raw cell values; blanks skipped)."""
    wb = load_workbook(path, data_only=True)
    if META not in wb.sheetnames:
        raise TemplateMismatch("This file was not created by QualiLens (hidden template sheet missing).")
    meta = json.loads(wb[META]["A1"].value)
    if meta["product"] != product["code"]:
        raise TemplateMismatch("File belongs to product %s, but %s is selected." % (meta["product"], product["code"]))
    if meta.get("template_version") != product.get("version", "1.0"):
        raise TemplateMismatch("Template version %s in file differs from current master version %s. Download a fresh template."
                               % (meta.get("template_version"), product.get("version", "1.0")))
    batches = {}
    order = []

    def get(b):
        if b not in batches:
            batches[b] = {"batch": b, "stages": {}, "mfg": None}
            order.append(b)
        return batches[b]

    def val(ws, r, c):
        v = ws.cell(row=r, column=c).value
        return v.strip() if isinstance(v, str) else v

    for sm in meta["stages"]:
        ws = wb[sm["sheet"]]
        cm = sm["cols"]
        r = sm["data_start"]
        while r < sm["data_start"] + DATA_ROWS:
            b = val(ws, r, cm["batch"])
            if b not in (None, ""):
                row = {"spec_version": val(ws, r, cm["spec_version"]) or "", "vendor": val(ws, r, cm["vendor"]) if "vendor" in cm else "",
                       "vendor_lot": val(ws, r, cm["vendor_lot"]) if "vendor_lot" in cm else "", "date": val(ws, r, cm["date"]), "results": {}}
                for t, c in cm["tests"].items():
                    v = val(ws, r, c)
                    if v not in (None, ""):
                        row["results"][t] = v
                get(str(b))["stages"][sm["stage"]] = row
            r += 1
    mm = meta.get("mfg")
    if mm:
        ws = wb[mm["sheet"]]
        r = mm["data_start"]
        while r < mm["data_start"] + DATA_ROWS:
            b = val(ws, r, 1)
            if b not in (None, ""):
                row = {"bpcr_version": val(ws, r, 2) or "", "values": {}}
                for key, c in mm["cols"].items():
                    v = val(ws, r, c)
                    if v not in (None, ""):
                        row["values"][key] = v
                get(str(b))["mfg"] = row
            r += 1
    return {"product": meta["product"], "batches": [batches[b] for b in order]}
