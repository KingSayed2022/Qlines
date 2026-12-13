"""Word report from a Processed result: product details, flagged data tables, summary (Min, Max, Cpl, Cpu, Cpk),
graphs with comments, conclusions and a review/approval block."""
import io
import datetime as _dt
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from . import CREDIT, TOOL_NAME, TAGLINE, __version__
from .evaluate import DEFAULT_COLOURS, OK, NA, MISSING
from .codes import minutes_to_hhmm
from .rounding import round_half_up
from .export_xlsx import BAND_FILLS


def _shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_)
    tcPr.append(shd)


def _set(cell, text, size=7, bold=False, fill=None):
    cell.text = ""
    p = cell.paragraphs[0]
    run = p.add_run(str(text))
    run.font.size = Pt(size); run.bold = bold
    p.paragraph_format.space_after = Pt(0)
    if fill:
        _shade(cell, fill)


def _table(doc, head, size=7):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    for j, h in enumerate(head):
        _set(t.rows[0].cells[j], h, size, True, "D9E2EC")
    return t


def _row(t, vals, fills=None, size=7):
    cells = t.add_row().cells
    for j, v in enumerate(vals):
        _set(cells[j], v, size, False, (fills or {}).get(j))


def _footer(doc):
    for s in doc.sections:
        p = s.footer.paragraphs[0]
        p.text = "%s  \u00b7  %s" % (CREDIT, "%s %s" % (TOOL_NAME, __version__))
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for r in p.runs:
            r.font.size = Pt(7); r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)


def _fmt_summary(s, key):
    is_t = s.get("ptype") == "time"
    pl = s.get("places", 2)
    v = s.get(key)
    if v is None:
        return "\u2014"
    if key in ("cpl", "cpu", "cpk"):
        return "%.2f" % v
    if is_t:
        return minutes_to_hhmm(round(v)) if key != "sd" else "%.1f min" % v
    return format(round_half_up(v, pl + (1 if key in ("mean", "sd") else 0)), "f")


def _ensure_docx_parts_dir():
    """python-docx builds footer/header paths as <pkg>/parts/../templates/...; inside a PyInstaller bundle the 'parts'
    folder does not exist on disk, so the path cannot be resolved. Create it when missing."""
    import os
    import docx
    d = os.path.join(os.path.dirname(docx.__file__), "parts")
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass


def write_docx(P, product, library, path, charts=None, colours=None, user=""):
    _ensure_docx_parts_dir()
    colours = colours or DEFAULT_COLOURS
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, m, Cm(1.6))
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10)
    h = doc.add_heading("Annual Product Quality Review \u2013 %s" % product["name"], 0)
    doc.add_paragraph("%s \u00b7 %s" % (TOOL_NAME, TAGLINE))
    t = _table(doc, ["Item", "Detail"], 9)
    for a, b in [("Product", "%s (%s)" % (product["name"], product["code"])), ("IUPAC name", product.get("iupac", "")),
                 ("Master type", product.get("master_type", "")), ("Template version", product.get("version", "")),
                 ("Generated", _dt.datetime.now().strftime("%d/%m/%Y %H:%M")), ("Prepared by", user),
                 ("BQL / ND / BDRL in statistics", P.settings.get("censor_treatment", "exclude")),
                 ("Flag totals", ", ".join("%s: %d" % (k, v) for k, v in P.counts.items()))]:
        _row(t, [a, b], size=9)
    doc.add_heading("1. QC data by stage", 1)
    for sname, sd in P.stages.items():
        doc.add_heading("%s (spec ref. %s; versions in data: %s)" % (sname, sd.get("spec_ref", ""), ", ".join(sd["versions_in_data"])), 2)
        vendor_cols = sd["kind"] in ("KSM", "KI")
        head = ["Batch", "Ver."] + (["Vendor"] if vendor_cols else []) + [t_ for t_ in sd["tests"]]
        tb = _table(doc, head, 6.5)
        for row in sd["rows"]:
            vals = [row["batch"], row["version"]] + ([row.get("vendor", "")] if vendor_cols else [])
            fills = {}
            off = len(vals)
            for k, t_ in enumerate(sd["tests"]):
                c = row["cells"][t_]
                txt = c.ev.display
                lab = c.ev.label("qc")
                if c.flag in ("OOS", "OOT") and lab:
                    txt = "%s (%s)" % (txt, lab)
                vals.append(txt)
                if c.flag in colours:
                    fills[off + k] = colours[c.flag]
            _row(tb, vals, fills, 6.5)
        doc.add_paragraph()
        doc.add_heading("Statistical summary \u2013 %s" % sname, 3)
        tb = _table(doc, ["Attribute", "Ver.", "Spec", "N used", "Min (batch)", "Max (batch)", "Mean", "SD", "Cpl", "Cpu", "Cpk", "Comment"], 7)
        for s in sd["summaries"]:
            fills = {10: BAND_FILLS[s["band"]]} if s.get("band") is not None else {}
            _row(tb, [s["name"], s["version"], s["spec_text"], s["n"], "%s (%s)" % (_fmt_summary(s, "min"), s["min_batch"]),
                      "%s (%s)" % (_fmt_summary(s, "max"), s["max_batch"]), _fmt_summary(s, "mean"), _fmt_summary(s, "sd"),
                      _fmt_summary(s, "cpl"), _fmt_summary(s, "cpu"), _fmt_summary(s, "cpk"), s.get("comment", "")], fills, 7)
    if P.mfg:
        doc.add_heading("2. Manufacturing data", 1)
        params = P.mfg["params"]
        tb = _table(doc, ["Batch", "BPCR"] + ["%s S%s %s (%s)" % (k.split("|")[0], p["step"], p["name"], p.get("unit", "")) for k, p in params], 6.5)
        for row in P.mfg["rows"]:
            vals, fills = [row["batch"], row["version"]], {}
            for k, (key, p) in enumerate(params):
                c = row["cells"][key]
                txt = minutes_to_hhmm(c.ev.result.value) if c.ev.result.kind == "time" else c.ev.display
                if c.flag == "OOS":
                    txt += " (OOR)"
                vals.append(txt)
                if c.flag in colours:
                    fills[2 + k] = colours[c.flag]
            _row(tb, vals, fills, 6.5)
        doc.add_paragraph()
        tb = _table(doc, ["Parameter", "BPCR ver.", "Range", "N used", "Min (batch)", "Max (batch)", "Mean", "SD", "Cpl", "Cpu", "Cpk", "Comment"], 7)
        for s in P.mfg["summaries"]:
            fills = {10: BAND_FILLS[s["band"]]} if s.get("band") is not None else {}
            _row(tb, [s["name"], s["version"], s["spec_text"], s["n"], "%s (%s)" % (_fmt_summary(s, "min"), s["min_batch"]),
                      "%s (%s)" % (_fmt_summary(s, "max"), s["max_batch"]), _fmt_summary(s, "mean"), _fmt_summary(s, "sd"),
                      _fmt_summary(s, "cpl"), _fmt_summary(s, "cpu"), _fmt_summary(s, "cpk"), s.get("comment", "")], fills, 7)
    if charts:
        doc.add_heading("3. Graphs and comments", 1)
        for c in charts:
            doc.add_heading(c["title"], 3)
            doc.add_picture(io.BytesIO(c["png"]), width=Inches(6.4))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            for line in c.get("comment") or []:
                doc.add_paragraph(line, style="List Bullet")
    if P.warnings:
        doc.add_heading("Warnings raised during inspection", 2)
        for w in P.warnings:
            doc.add_paragraph(w, style="List Bullet")
    doc.add_heading("4. Conclusions", 1)
    doc.add_paragraph("[Analyst conclusions \u2013 edit here]")
    doc.add_heading("5. Review and approval", 1)
    tb = _table(doc, ["Role", "Name", "Signature", "Date"], 9)
    for role in ("Prepared by", "Reviewed by (QA)", "Approved by"):
        _row(tb, [role, "", "", ""], size=9)
    _footer(doc)
    doc.save(path)
    return path
