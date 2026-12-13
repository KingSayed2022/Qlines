"""Tab 1 - Test Library and Vendor Master."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QDialog, QCheckBox, QDialogButtonBox, QGroupBox)
from .common import make_table, item, combo, btn, info, warn, ask_yes, GRAPH_CHOICES, IMPLEMENTED_GRAPHS

HEAD = ["Test", "Group", "Unit", "Result type", "Rounding", "QL", "Disregard", "DL", "Graphs", "Statistics"]
RESULT_TYPES = ["number", "text", "time", "date"]
ROUNDING = ["auto (<1: 2, else 1)", "decimals of limit", "fixed 0", "fixed 1", "fixed 2", "fixed 3", "fixed 4"]
STATS = ["", "Cpk", "Cpu", "Cpl"]


def rounding_to_text(r):
    r = r or {"mode": "auto"}
    if r.get("mode") == "fixed":
        return "fixed %d" % int(r.get("places", 2))
    return "decimals of limit" if r.get("mode") == "limit" else ROUNDING[0]


def text_to_rounding(t):
    if t.startswith("fixed"):
        return {"mode": "fixed", "places": int(t.split()[1])}
    return {"mode": "limit"} if t.startswith("decimals") else {"mode": "auto"}


class GraphDialog(QDialog):
    def __init__(self, parent, chosen):
        super(GraphDialog, self).__init__(parent)
        self.setWindowTitle("Graphs for this test")
        lay = QVBoxLayout(self)
        self.boxes = []
        for g in GRAPH_CHOICES:
            cb = QCheckBox(g + ("" if g in IMPLEMENTED_GRAPHS else "  (coming soon)"))
            cb.setChecked(g in chosen)
            cb.setEnabled(g in IMPLEMENTED_GRAPHS)
            self.boxes.append((g, cb)); lay.addWidget(cb)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def chosen(self):
        return [g for g, cb in self.boxes if cb.isChecked()]


class LibraryTab(QWidget):
    def __init__(self, state):
        super(LibraryTab, self).__init__()
        self.state = state
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Test Library</b> \u2013 define each test once; every product reuses it."))
        top.addStretch(1)
        top.addWidget(btn("+ New test", self.add_row))
        top.addWidget(btn("Retire selected", self.retire))
        top.addWidget(btn("Save library", self.save, True))
        lay.addLayout(top)
        self.table = make_table(HEAD)
        lay.addWidget(self.table, 3)
        lay.addWidget(QLabel("Text codes understood: BDRL, BQL, BDL, ND (spellings are mapped to one code). "
                             "Group = components of one chromatography test (e.g. HPLC related substances)."))
        box = QGroupBox("Vendor Master (names typed once, picked for KSM / KI stages)")
        vl = QVBoxLayout(box)
        vt = QHBoxLayout(); vt.addStretch(1)
        vt.addWidget(btn("+ Vendor", self.add_vendor)); vt.addWidget(btn("Save vendors", self.save_vendors, True))
        vl.addLayout(vt)
        self.vtable = make_table(["Vendor name", "Site"])
        self.vtable.setMaximumHeight(150)
        vl.addWidget(self.vtable)
        lay.addWidget(box, 1)
        self.load()

    # ---- load / build rows
    def load(self):
        self.table.setRowCount(0)
        for t in self.state.store.list_tests():
            self.add_row(t)
        self.vtable.setRowCount(0)
        for v in self.state.store.list_vendors():
            self.add_vendor(v)

    def add_row(self, t=None):
        t = t if isinstance(t, dict) else {"name": "", "unit": "", "result_type": "number", "rounding": {"mode": "auto"},
                                           "ql": "", "disregard": "", "dl": "", "graphs": [], "stats": "", "group": ""}
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, item(t["name"])); self.table.setItem(r, 1, item(t.get("group", "")))
        self.table.setItem(r, 2, item(t.get("unit", "")))
        self.table.setCellWidget(r, 3, combo(RESULT_TYPES, t.get("result_type", "number")))
        self.table.setCellWidget(r, 4, combo(ROUNDING, rounding_to_text(t.get("rounding"))))
        for j, k in ((5, "ql"), (6, "disregard"), (7, "dl")):
            self.table.setItem(r, j, item(t.get(k, "")))
        b = btn(", ".join(t.get("graphs", [])) or "choose\u2026")
        b.graphs = list(t.get("graphs", []))
        b.clicked.connect(lambda _=False, bb=b: self.pick_graphs(bb))
        self.table.setCellWidget(r, 8, b)
        self.table.setCellWidget(r, 9, combo(STATS, t.get("stats", "")))
        self.table.setColumnWidth(0, 170); self.table.setColumnWidth(1, 160); self.table.setColumnWidth(2, 50)
        self.table.setColumnWidth(3, 85); self.table.setColumnWidth(4, 150); self.table.setColumnWidth(8, 280)
        for j in (5, 6, 7):
            self.table.setColumnWidth(j, 65)

    def pick_graphs(self, b):
        d = GraphDialog(self, b.graphs)
        if d.exec_():
            b.graphs = d.chosen()
            b.setText(", ".join(b.graphs) or "choose\u2026")

    def collect(self):
        out = []
        for r in range(self.table.rowCount()):
            name = self.table.item(r, 0).text().strip()
            if not name:
                continue
            g = lambda c: self.table.item(r, c).text().strip()
            out.append({"name": name, "group": g(1), "unit": g(2), "result_type": self.table.cellWidget(r, 3).currentText(),
                        "rounding": text_to_rounding(self.table.cellWidget(r, 4).currentText()),
                        "ql": g(5), "disregard": g(6), "dl": g(7), "graphs": list(self.table.cellWidget(r, 8).graphs),
                        "stats": self.table.cellWidget(r, 9).currentText()})
        return out

    def save(self):
        tests = self.collect()
        names = [t["name"] for t in tests]
        if len(set(names)) != len(names):
            warn(self, "Test Library", "Two tests have the same name."); return
        problems = []
        from decimal import Decimal, InvalidOperation
        for t in tests:
            vals = []
            for k in ("dl", "ql", "disregard"):
                if t[k]:
                    try:
                        vals.append((k, Decimal(t[k])))
                    except InvalidOperation:
                        problems.append("%s: %s is not a number" % (t["name"], k))
            d = dict(vals)
            if "ql" in d and "disregard" in d and d["disregard"] < d["ql"]:
                problems.append("%s: disregard limit (%s) is below the QL (%s) - please check" % (t["name"], d["disregard"], d["ql"]))
            if "dl" in d and "ql" in d and d["dl"] > d["ql"]:
                problems.append("%s: DL (%s) is above the QL (%s) - please check" % (t["name"], d["dl"], d["ql"]))
        bad = [p for p in problems if "not a number" in p]
        if bad:
            warn(self, "Test Library", "\n".join(bad)); return
        existing = set(t["name"] for t in self.state.store.list_tests())
        for t in tests:
            self.state.store.save_test(t)
        for n in existing - set(names):
            self.state.store.retire_test(n, "removed in Test Library")
        self.state.notify("library")
        msg = "Saved %d tests." % len(tests)
        if problems:
            msg += "\n\nWarnings (saved anyway):\n" + "\n".join(problems)
        info(self, "Test Library", msg)

    def retire(self):
        rows = sorted(set(i.row() for i in self.table.selectedIndexes()), reverse=True)
        if rows and ask_yes(self, "Retire", "Retire %d selected test(s)? They stay in the audit trail." % len(rows)):
            for r in rows:
                self.table.removeRow(r)

    def add_vendor(self, v=None):
        v = v if isinstance(v, dict) else {"name": "", "site": ""}
        r = self.vtable.rowCount(); self.vtable.insertRow(r)
        self.vtable.setItem(r, 0, item(v["name"])); self.vtable.setItem(r, 1, item(v.get("site", "")))
        self.vtable.setColumnWidth(0, 260)

    def save_vendors(self):
        for r in range(self.vtable.rowCount()):
            n = self.vtable.item(r, 0).text().strip()
            if n:
                self.state.store.save_vendor({"name": n, "site": self.vtable.item(r, 1).text().strip()})
        self.state.notify("vendors")
        info(self, "Vendors", "Vendor Master saved.")
