"""Tab 4 - Stats & Graphs: Generate All from inspected data, or paste values for a standalone analysis."""
from collections import OrderedDict
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QScrollArea, QPlainTextEdit, QGroupBox,
                             QFormLayout, QDoubleSpinBox, QCheckBox, QDialog, QLineEdit, QDialogButtonBox, QFileDialog, QSplitter)
from .common import btn, combo, info, warn
from .actions import ensure_charts, export_excel, export_word
from .. import charts as ch
from .. import stats as st


class PasteDialog(QDialog):
    def __init__(self, parent):
        super(PasteDialog, self).__init__(parent)
        self.setWindowTitle("Standalone analysis \u2013 paste results")
        self.resize(520, 480)
        lay = QVBoxLayout(self)
        f = QFormLayout()
        self.name = QLineEdit("Result"); self.unit = QLineEdit("%"); self.lsl = QLineEdit(); self.usl = QLineEdit()
        f.addRow("Attribute name", self.name); f.addRow("Unit", self.unit); f.addRow("LSL (optional)", self.lsl); f.addRow("USL (optional)", self.usl)
        lay.addLayout(f)
        lay.addWidget(QLabel("Paste values, one per line, or 'batch<TAB>value' (copy two columns from Excel):"))
        self.text = QPlainTextEdit(); lay.addWidget(self.text, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def parse(self):
        pairs = []
        for ln in self.text.toPlainText().splitlines():
            parts = [p for p in ln.replace(";", "\t").replace(",", "\t").split("\t") if p.strip()] if ("\t" in ln or ";" in ln or "," in ln) else ln.split()
            if not parts:
                continue
            try:
                v = float(parts[-1].strip().replace("%", ""))
            except ValueError:
                continue
            pairs.append((parts[0].strip() if len(parts) > 1 else "%d" % (len(pairs) + 1), v))
        def num(e):
            try:
                return float(e.text())
            except ValueError:
                return None
        return pairs, num(self.lsl), num(self.usl)


class StatsTab(QWidget):
    def __init__(self, state):
        super(StatsTab, self).__init__()
        self.state = state
        self.items = []     # chart dicts shown in the list
        state.listeners.append(self.on_event)
        lay = QHBoxLayout(self)
        left = QVBoxLayout(); lw = QWidget(); lw.setLayout(left); lw.setMaximumWidth(330)
        box = QGroupBox("Options"); f = QFormLayout(box)
        s = state.settings()
        self.rule = combo(["nelson", "we"], s["rule_set"]); f.addRow("Rules", self.rule)
        self.trans = combo(["none", "boxcox", "log", "sqrt"], s["transform"]); f.addRow("Transform", self.trans)
        self.alpha = QDoubleSpinBox(); self.alpha.setDecimals(3); self.alpha.setRange(0.001, 0.2); self.alpha.setValue(s["alpha"]); f.addRow("Normality \u03b1", self.alpha)
        self.mm = QCheckBox("Mark min / max"); self.mm.setChecked(s["show_minmax"]); f.addRow(self.mm)
        self.sp = QCheckBox("Show spec / OOT limits"); self.sp.setChecked(s["show_spec"]); f.addRow(self.sp)
        left.addWidget(box)
        left.addWidget(btn("Generate All (inspected data)", self.generate, True))
        left.addWidget(btn("Standalone: paste data\u2026", self.paste))
        self.list = QListWidget(); self.list.currentRowChanged.connect(self.show_item)
        left.addWidget(self.list, 1)
        left.addWidget(btn("Save selected graph\u2026", self.save_png))
        left.addWidget(btn("Export Excel\u2026", lambda: export_excel(self, self.state)))
        left.addWidget(btn("Export Word\u2026", lambda: export_word(self, self.state)))
        lay.addWidget(lw)
        right = QVBoxLayout()
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.img = QLabel("Press 'Generate All' after uploading a filled template, or paste data for a standalone analysis.")
        self.img.setAlignment(Qt.AlignCenter); self.img.setWordWrap(True)
        self.scroll.setWidget(self.img); right.addWidget(self.scroll, 4)
        right.addWidget(QLabel("<b>Comment</b> (editable draft \u2013 the auto-comment and your Cpk band comment)"))
        self.comment = QPlainTextEdit(); self.comment.setMaximumHeight(110); right.addWidget(self.comment, 1)
        self.comment.textChanged.connect(self.comment_edited)
        self.loading = False
        lay.addLayout(right, 1)

    def on_event(self, what):
        if what == "processed":
            self.items = []; self.state.extra_charts = []; self.refresh_list()
            self.img.setText("New data loaded. Press 'Generate All'.")

    def cfg(self):
        s = self.state.settings()
        s.update({"rule_set": self.rule.currentText(), "transform": self.trans.currentText(), "alpha": self.alpha.value(),
                  "show_minmax": self.mm.isChecked(), "show_spec": self.sp.isChecked()})
        return s

    def refresh_list(self):
        self.list.clear()
        for c in self.items:
            self.list.addItem(c["title"])
        if self.items:
            self.list.setCurrentRow(0)

    def generate(self):
        if self.state.P is None:
            warn(self, "Stats & Graphs", "Upload a filled template on the Upload & Check tab first (or use 'paste data')."); return
        s = self.cfg()
        self.state.charts = []
        for k in ("rule_set", "transform", "alpha", "show_minmax", "show_spec"):
            pass
        from .. import report
        product = self.state.store.get_product(self.state.P_product_code)
        try:
            self.state.charts = report.make_charts(self.state.P, product, self.state.library(),
                                                   {"rule_set": s["rule_set"], "transform": s["transform"], "alpha": s["alpha"], "bands": s["bands"],
                                                    "show_minmax": s["show_minmax"], "show_spec": s["show_spec"]})
        except ValueError as e:
            warn(self, "Transformation", "%s\n\nChoose another transformation or 'none'." % e); return
        self.items = list(self.state.charts) + list(self.state.extra_charts)
        self.refresh_list()
        if not self.items:
            info(self, "Stats & Graphs", "No graphs were requested in the Test Library for the tests in this data, or there were too few numeric results.")

    def paste(self):
        d = PasteDialog(self)
        if not d.exec_():
            return
        pairs, lsl, usl = d.parse()
        if len(pairs) < 3:
            warn(self, "Standalone", "Need at least 3 numeric values."); return
        s = self.cfg()
        name, unit = d.name.text().strip() or "Result", d.unit.text().strip()
        y = [p[1] for p in pairs]
        try:
            yt, lims, info_t = st.transform(s["transform"], y, (lsl, usl))
        except ValueError as e:
            warn(self, "Transformation", str(e)); return
        pt = [(p[0], float(v)) for p, v in zip(pairs, yt)]
        cap = st.capability(list(yt), lims[0], lims[1])
        ic = st.i_chart(list(yt))
        rules = st.nelson_rules(list(yt), ic["mean"], ic["sigma"]) if s["rule_set"] == "nelson" else st.western_electric(list(yt), ic["mean"], ic["sigma"])
        comment = st.auto_comment(len(yt), rules, s["min_points"])
        cpk = []
        if cap["cpk"] is not None:
            cpk = ["Cpk %.2f: %s" % (cap["cpk"], st.cpk_band(cap["cpk"], s["bands"])[1])]
        norm = st.normality(list(yt), s["alpha"])
        tnote = [] if info_t["method"] == "none" else ["Transformation: %s" % info_t["method"]]
        new = [
            {"title": "Standalone I-MR: %s" % name, "png": ch.i_mr_chart(pt, name, unit, lims[0], lims[1], None, None, rules, s["rule_set"], tnote + comment + cpk, cap, s["show_spec"], s["show_minmax"]), "comment": comment + cpk},
            {"title": "Standalone histogram: %s" % name, "png": ch.histogram(pt, name, unit, lims[0], lims[1], cap, norm, comment_lines=tnote + cpk), "comment": cpk},
            {"title": "Standalone time series: %s" % name, "png": ch.time_series(OrderedDict([(name, pt)]), name, unit, lims[0], lims[1], show_minmax=s["show_minmax"]), "comment": comment[-1:]},
            {"title": "Standalone probability plot: %s" % name, "png": ch.probability_plot(pt, name, s["alpha"], norm), "comment": []}]
        self.state.extra_charts.extend(new)
        self.items = list(self.state.charts) + list(self.state.extra_charts)
        self.refresh_list()
        self.list.setCurrentRow(len(self.items) - len(new))

    def show_item(self, row):
        if row < 0 or row >= len(self.items):
            return
        c = self.items[row]
        pm = QPixmap(); pm.loadFromData(c["png"])
        w = max(400, self.scroll.viewport().width() - 20)
        self.img.setPixmap(pm.scaledToWidth(w, Qt.SmoothTransformation))
        self.loading = True
        self.comment.setPlainText("\n".join(c.get("comment") or []))
        self.loading = False

    def comment_edited(self):
        r = self.list.currentRow()
        if not self.loading and 0 <= r < len(self.items):
            self.items[r]["comment"] = [ln for ln in self.comment.toPlainText().splitlines() if ln.strip()]

    def resizeEvent(self, e):
        super(StatsTab, self).resizeEvent(e)
        if self.list.currentRow() >= 0:
            self.show_item(self.list.currentRow())

    def save_png(self):
        r = self.list.currentRow()
        if r < 0:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save graph", "graph.png", "PNG (*.png)")
        if path:
            with open(path, "wb") as fh:
                fh.write(self.items[r]["png"])
