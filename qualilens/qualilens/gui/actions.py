"""Shared actions used by several tabs: results grids, chart generation, Excel / Word export."""
import os
import datetime as _dt
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QFileDialog
from .common import make_table, item, info, warn
from .. import report, export_xlsx, export_docx
from ..export_xlsx import BAND_FILLS
from ..export_docx import _fmt_summary
from ..codes import minutes_to_hhmm

SUMMARY_BG = "EEF2F6"


def cell_text(cell, domain="qc"):
    t = cell.ev.display
    if cell.ev.result.kind == "time":
        t = minutes_to_hhmm(cell.ev.result.value)
    lab = cell.ev.label(domain)
    if cell.flag in ("OOS", "OOT") and lab:
        t = "%s \u00b7 %s" % (t, lab)
    return t


def _summary_rows(table, first_col, colkeys, summaries, versions, colours):
    """colkeys: {key: column index}; summaries: list of dicts (key, version, ...)."""
    metrics = [("N used", None), ("Min", "min"), ("Max", "max"), ("Mean", "mean"), ("SD", "sd"), ("Cpl", "cpl"), ("Cpu", "cpu"), ("Cpk", "cpk")]
    for v in versions:
        by = dict((s["key"] if s["key"] in colkeys else s["name"], s) for s in summaries if s["version"] == v)
        for label, k in metrics:
            r = table.rowCount(); table.insertRow(r)
            lab = label + ((" (%s)" % v) if len(versions) > 1 else "")
            table.setItem(r, 0, item(lab, False, SUMMARY_BG, True))
            for j in range(1, first_col):
                table.setItem(r, j, item("", False, SUMMARY_BG))
            for key, col in colkeys.items():
                s = by.get(key)
                if s is None:
                    table.setItem(r, col, item("\u2014", False, SUMMARY_BG)); continue
                if k is None:
                    txt = str(s["n"])
                elif k in ("min", "max"):
                    txt = "\u2014" if s[k] is None else "%s" % _fmt_summary(s, k)
                else:
                    txt = _fmt_summary(s, k)
                bg = SUMMARY_BG
                if k == "cpk" and s.get("band") is not None:
                    bg = BAND_FILLS[s["band"]]
                it = item(txt, False, bg, k == "cpk")
                if k == "cpk" and s.get("comment"):
                    it.setToolTip(s["comment"])
                table.setItem(r, col, it)


def fill_stage_table(table, sd, library, colours):
    vendor = sd["kind"] in ("KSM", "KI")
    fixed = ["Batch", "Ver."] + (["Vendor", "Vendor lot"] if vendor else [])
    tests = sd["tests"]
    heads = fixed + ["%s (%s)" % (t, library.get(t, {}).get("unit", "")) if library.get(t, {}).get("unit") else t for t in tests]
    table.clear(); table.setRowCount(0); table.setColumnCount(len(heads)); table.setHorizontalHeaderLabels(heads)
    for row in sd["rows"]:
        r = table.rowCount(); table.insertRow(r)
        vals = [row["batch"], row["version"]] + ([row.get("vendor", ""), row.get("vendor_lot", "")] if vendor else [])
        for j, v in enumerate(vals):
            table.setItem(r, j, item(v, False))
        for k, t in enumerate(tests):
            c = row["cells"][t]
            it = item(cell_text(c), False, colours.get(c.flag))
            tip = []
            if c.spec is not None:
                tip.append("Spec: " + c.spec.display())
            if c.ev.note:
                tip.append(c.ev.note)
            it.setToolTip("\n".join(tip))
            table.setItem(r, len(fixed) + k, it)
    col_of = dict((t, len(fixed) + k) for k, t in enumerate(tests))
    _summary_rows(table, len(fixed), col_of, [s for s in sd["summaries"]], sd["versions_in_data"], colours)
    table.resizeColumnsToContents()


def fill_mfg_table(table, mf, colours):
    params = mf["params"]
    heads = ["Batch", "BPCR ver."] + ["%s S%s %s (%s)" % (k.split("|")[0], p["step"], p["name"], p.get("unit", "")) for k, p in params]
    table.clear(); table.setRowCount(0); table.setColumnCount(len(heads)); table.setHorizontalHeaderLabels(heads)
    for row in mf["rows"]:
        r = table.rowCount(); table.insertRow(r)
        table.setItem(r, 0, item(row["batch"], False)); table.setItem(r, 1, item(row["version"], False))
        for k, (key, p) in enumerate(params):
            c = row["cells"][key]
            it = item(cell_text(c, "mfg"), False, colours.get(c.flag))
            if c.spec is not None:
                it.setToolTip("Range: " + (c.spec.display() if p.get("type") != "time" else str(p.get("range", ""))))
            table.setItem(r, 2 + k, it)
    versions = list(dict.fromkeys(s["version"] for s in mf["summaries"]))
    _summary_rows(table, 2, dict((key, 2 + k) for k, (key, p) in enumerate(params)), mf["summaries"], versions, colours)
    table.resizeColumnsToContents()


def ensure_charts(state):
    if state.P is None:
        return []
    if not state.charts:
        product = state.store.get_product(state.P_product_code)
        s = state.settings()
        state.charts = report.make_charts(state.P, product, state.library(), {
            "rule_set": s["rule_set"], "transform": s["transform"], "alpha": s["alpha"], "bands": s["bands"],
            "show_minmax": s["show_minmax"], "show_spec": s["show_spec"]})
    return state.charts


def export_excel(parent, state):
    if state.P is None:
        warn(parent, "Export", "Upload and inspect a filled template first."); return None
    product = state.store.get_product(state.P_product_code)
    default = "%s_processed_%s.xlsx" % (product["code"], _dt.date.today().strftime("%Y%m%d"))
    path, _ = QFileDialog.getSaveFileName(parent, "Save processed Excel", default, "Excel (*.xlsx)")
    if not path:
        return None
    charts = list(ensure_charts(state)) + list(getattr(state, "extra_charts", []))
    export_xlsx.write_processed(state.P, product, state.library(), path, charts=[(c["title"], c["png"]) for c in charts],
                                colours=state.settings()["colours"], user=state.store.user)
    info(parent, "Export", "Saved:\n%s" % path)
    return path


def export_word(parent, state):
    if state.P is None:
        warn(parent, "Export", "Upload and inspect a filled template first."); return None
    product = state.store.get_product(state.P_product_code)
    default = "%s_APQR_report_%s.docx" % (product["code"], _dt.date.today().strftime("%Y%m%d"))
    path, _ = QFileDialog.getSaveFileName(parent, "Save Word report", default, "Word (*.docx)")
    if not path:
        return None
    charts = list(ensure_charts(state)) + list(getattr(state, "extra_charts", []))
    export_docx.write_docx(state.P, product, state.library(), path, charts=charts, colours=state.settings()["colours"], user=state.store.user)
    info(parent, "Export", "Saved:\n%s" % path)
    return path
