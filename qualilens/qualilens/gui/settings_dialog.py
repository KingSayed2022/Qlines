"""Settings: control-chart rules, transformation, normality alpha, Cpk bands and comments, highlight colours."""
import copy
from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QDoubleSpinBox, QSpinBox, QCheckBox, QLineEdit, QDialogButtonBox,
                             QLabel, QGroupBox)
from .common import combo, DEFAULT_SETTINGS
from ..evaluate import OOS, OOT, BELOW, ERROR, REVIEW


class SettingsDialog(QDialog):
    def __init__(self, parent, state):
        super(SettingsDialog, self).__init__(parent)
        self.state = state
        self.setWindowTitle("Settings")
        s = state.settings()
        lay = QVBoxLayout(self)
        g = QGroupBox("Statistics"); f = QFormLayout(g)
        self.rule = combo(["nelson", "we"], s["rule_set"]); f.addRow("Control-chart rules (nelson = tests 1\u20138, we = Western Electric)", self.rule)
        self.trans = combo(["none", "boxcox", "log", "sqrt"], s["transform"]); f.addRow("Data transformation", self.trans)
        self.alpha = QDoubleSpinBox(); self.alpha.setDecimals(3); self.alpha.setRange(0.001, 0.2); self.alpha.setSingleStep(0.01); self.alpha.setValue(s["alpha"])
        f.addRow("Normality significance level \u03b1", self.alpha)
        self.minp = QSpinBox(); self.minp.setRange(3, 100); self.minp.setValue(s["min_points"]); f.addRow("'Indicative only' below N batches", self.minp)
        self.mm = QCheckBox(); self.mm.setChecked(s["show_minmax"]); f.addRow("Mark min / max on graphs", self.mm)
        self.sp = QCheckBox(); self.sp.setChecked(s["show_spec"]); f.addRow("Show spec / OOT limits on graphs", self.sp)
        lay.addWidget(g)
        g2 = QGroupBox("Cpk bands (judged after rounding to 2 decimals) and your comments"); f2 = QFormLayout(g2)
        b = s["bands"]
        self.t1 = QDoubleSpinBox(); self.t1.setDecimals(2); self.t1.setValue(b["t1"]); self.t2 = QDoubleSpinBox(); self.t2.setDecimals(2); self.t2.setValue(b["t2"])
        f2.addRow("Lower threshold", self.t1); f2.addRow("Upper threshold", self.t2)
        self.cm = []
        for lab, txt in zip(("Cpk below lower", "Cpk equal to lower", "Between thresholds", "Cpk at or above upper"), b["comments"]):
            e = QLineEdit(txt); self.cm.append(e); f2.addRow(lab, e)
        lay.addWidget(g2)
        g3 = QGroupBox("Highlight colours (hex RRGGBB)"); f3 = QFormLayout(g3)
        self.col = {}
        for key, lab in ((OOS, "OOS / OOR"), (OOT, "OOT"), (BELOW, "BQL / ND / BDRL vs NMT"), (ERROR, "Data error"), (REVIEW, "Review")):
            e = QLineEdit(s["colours"].get(key, "FFFFFF")); e.setMaxLength(6); self.col[key] = e; f3.addRow(lab, e)
        lay.addWidget(g3)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.defaults)
        lay.addWidget(bb)

    def defaults(self):
        d = DEFAULT_SETTINGS
        self.rule.setCurrentText(d["rule_set"]); self.trans.setCurrentText(d["transform"]); self.alpha.setValue(d["alpha"])
        self.minp.setValue(d["min_points"]); self.t1.setValue(d["bands"]["t1"]); self.t2.setValue(d["bands"]["t2"])
        for e, t in zip(self.cm, d["bands"]["comments"]):
            e.setText(t)
        for k, e in self.col.items():
            e.setText(d["colours"].get(k, "FFFFFF"))

    def values(self):
        cols = copy.deepcopy(self.state.settings()["colours"])
        for k, e in self.col.items():
            t = e.text().strip().lstrip("#")
            if len(t) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in t):
                cols[k] = t.upper()
        return {"rule_set": self.rule.currentText(), "transform": self.trans.currentText(), "alpha": self.alpha.value(),
                "min_points": self.minp.value(), "show_minmax": self.mm.isChecked(), "show_spec": self.sp.isChecked(),
                "bands": {"t1": self.t1.value(), "t2": self.t2.value(), "comments": [e.text() for e in self.cm]}, "colours": cols}
