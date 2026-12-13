"""Tab 3 - Upload & Check: load the filled Excel, ask ONCE how to treat BQL/ND/BDRL, show flagged grids."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTabWidget, QFileDialog, QDialog, QRadioButton,
                             QDialogButtonBox, QPlainTextEdit)
from .common import btn, info, warn, make_table
from .actions import fill_stage_table, fill_mfg_table, export_excel, export_word
from .. import template as tpl
from .. import process
from ..evaluate import OOS, OOT, BELOW, ERROR, REVIEW

CHOICES = [("exclude", "Exclude them from statistics (recommended)"), ("zero", "Use zero"),
           ("half", "Use half of the limit (QL / disregard / DL)"), ("limit", "Use the limit value itself")]


class CensorDialog(QDialog):
    def __init__(self, parent, n, default="exclude"):
        super(CensorDialog, self).__init__(parent)
        self.setWindowTitle("BQL / ND / BDRL results")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("This file has %d result(s) reported as BQL, BDL, ND or BDRL (or '<x').\n"
                             "How should they be used in statistics and graphs?\n(You are asked once for the whole file.)" % n))
        self.radios = []
        for key, text in CHOICES:
            rb = QRadioButton(text); rb.setChecked(key == default); self.radios.append((key, rb)); lay.addWidget(rb)
        lay.addWidget(QLabel("The choice is printed on the graphs and in the exported report."))
        bb = QDialogButtonBox(QDialogButtonBox.Ok); bb.accepted.connect(self.accept); lay.addWidget(bb)

    def choice(self):
        return [k for k, rb in self.radios if rb.isChecked()][0]


class UploadTab(QWidget):
    def __init__(self, state, goto_stats):
        super(UploadTab, self).__init__()
        self.state = state
        self.goto_stats = goto_stats
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.title = QLabel("<b>Upload & Check</b>")
        top.addWidget(self.title); top.addStretch(1)
        top.addWidget(btn("Upload filled Excel\u2026", self.upload, True))
        top.addWidget(btn("Export Excel\u2026", lambda: export_excel(self, self.state)))
        top.addWidget(btn("Export Word\u2026", lambda: export_word(self, self.state)))
        top.addWidget(btn("Open Stats && Graphs \u2192", self.goto_stats))
        lay.addLayout(top)
        self.counts = QLabel("No file loaded yet.")
        lay.addWidget(self.counts)
        self.tabs = QTabWidget(); lay.addWidget(self.tabs, 1)
        self.legend = QLabel()
        lay.addWidget(self.legend)
        self.notes = QPlainTextEdit(); self.notes.setReadOnly(True); self.notes.setMaximumHeight(70); self.notes.hide()
        lay.addWidget(self.notes)
        state.listeners.append(self.on_event)
        self.refresh_legend()

    def on_event(self, what):
        if what in ("product-loaded", "products"):
            p = self.state.product()
            self.title.setText("<b>Upload & Check</b> \u2013 %s" % (("%s (%s)" % (p["name"], p["code"])) if p else "no product selected"))

    def refresh_legend(self):
        c = self.state.settings()["colours"]
        sw = lambda col, txt: "<span style='background:#%s;padding:2px 8px'>%s</span>&nbsp; " % (col, txt)
        self.legend.setText(sw(c[OOS], "OOS / OOR") + sw(c[OOT], "OOT") + sw(c[BELOW], "BQL / BDL / ND / BDRL vs NMT") + sw(c[ERROR], "data error") + sw(c[REVIEW], "review"))

    def upload(self):
        product = self.state.product()
        if not product:
            warn(self, "Upload", "Select or create a product on the Product Master tab first."); return
        path, _ = QFileDialog.getOpenFileName(self, "Open the filled Excel template", "", "Excel (*.xlsx *.xlsm)")
        if not path:
            return
        try:
            data = tpl.read_filled(path, product)
        except tpl.TemplateMismatch as e:
            warn(self, "Upload", str(e)); return
        except Exception as e:
            warn(self, "Upload", "Could not read the file:\n%s" % e); return
        if not data["batches"]:
            warn(self, "Upload", "No batch rows found in the file."); return
        self.run(product, data)

    def run(self, product, data, treatment=None):
        s = self.state.settings(); lib = self.state.library()
        P = process.inspect(product, lib, data, "exclude", s["bands"], s["min_points"])
        if treatment is None:
            if P.counts[BELOW] > 0:
                d = CensorDialog(self, P.counts[BELOW]); d.exec_(); treatment = d.choice()
            else:
                treatment = "exclude"
        if treatment != "exclude":
            P = process.inspect(product, lib, data, treatment, s["bands"], s["min_points"])
        self.state.dataset, self.state.P, self.state.P_product_code = data, P, product["code"]
        self.state.treatment = treatment
        self.state.charts = []
        self.show_results(P, product, lib)
        self.state.notify("processed")

    def show_results(self, P, product, lib):
        colours = self.state.settings()["colours"]
        self.tabs.clear()
        for name, sd in P.stages.items():
            if not sd["rows"]:
                continue
            t = make_table([]); fill_stage_table(t, sd, lib, colours); self.tabs.addTab(t, name)
        if P.mfg and P.mfg["rows"]:
            t = make_table([]); fill_mfg_table(t, P.mfg, colours); self.tabs.addTab(t, "Manufacturing")
        n = len(self.state.dataset["batches"])
        self.counts.setText("<b>%d batches</b> \u00b7 OOS/OOR: <b>%d</b> \u00b7 OOT: <b>%d</b> \u00b7 below limit: <b>%d</b> \u00b7 data errors: <b>%d</b> \u00b7 review: <b>%d</b> \u00b7 BQL/ND handling: <b>%s</b>"
                            % (n, P.counts[OOS], P.counts[OOT], P.counts[BELOW], P.counts[ERROR], P.counts[REVIEW], self.state.treatment))
        if P.warnings:
            self.notes.setPlainText("\n".join(P.warnings)); self.notes.show()
        else:
            self.notes.hide()
        self.refresh_legend()
