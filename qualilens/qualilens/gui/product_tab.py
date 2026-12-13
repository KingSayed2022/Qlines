"""Tab 2 - Product Master: stages (KSM / KI / Intermediate / API), spec versions, vendors, add/remove columns,
BPCR + CPP versions, save and download the blank Excel template."""
import copy
import datetime as _dt
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QListWidget, QListWidgetItem,
                             QTabWidget, QInputDialog, QDialog, QCheckBox, QDialogButtonBox, QFileDialog, QSplitter, QGroupBox,
                             QFormLayout)
from .common import (make_table, item, combo, btn, info, warn, ask_yes, SPEC_TYPES, spec_to_fields, fields_to_spec,
                     oot_to_fields, fields_to_oot)
from .. import template as tpl
from ..spec import parse_spec

KINDS = ["KSM", "KI", "INTERMEDIATE", "API"]
BASE_COLS = ["Test (from library)", "Spec type", "LSL", "USL / text", "OOT LSL", "OOT USL", "Unit"]
OPTIONAL_COLS = ["STP No.", "Pharmacopoeia ref.", "Sampling point", "Note", "Min \u2013 Max (data)"]
MINMAX = "Min \u2013 Max (data)"
PTYPES = ["number", "time", "date", "text"]


class ColumnsDialog(QDialog):
    def __init__(self, parent, chosen):
        super(ColumnsDialog, self).__init__(parent)
        self.setWindowTitle("Columns shown in this table")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Test and specification columns are always shown (locked)."))
        self.boxes = []
        names = OPTIONAL_COLS + [c for c in chosen if c not in OPTIONAL_COLS]
        for n in names:
            cb = QCheckBox(n + ("  (read-only, from uploaded data)" if n == MINMAX else ""))
            cb.setChecked(n in chosen); self.boxes.append((n, cb)); lay.addWidget(cb)
        row = QHBoxLayout()
        self.custom = QLineEdit(); self.custom.setPlaceholderText("new custom column name, e.g. Method ID")
        row.addWidget(self.custom); lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); lay.addWidget(bb)

    def result_cols(self):
        cols = [n for n, cb in self.boxes if cb.isChecked()]
        c = self.custom.text().strip()
        if c and c not in cols and c not in BASE_COLS:
            cols.append(c)
        return cols


class ProductTab(QWidget):
    def __init__(self, state):
        super(ProductTab, self).__init__()
        self.state = state
        self.model = None
        self.loading = False
        self.qs = -1          # current QC stage index
        self.qv = None        # current QC version name
        self.ms = -1
        self.mv = None
        state.listeners.append(self.on_event)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("<b>Product:</b>"))
        self.pick = QComboBox(); self.pick.setMinimumWidth(260)
        self.pick.activated.connect(lambda _=0: self.choose())
        top.addWidget(self.pick)
        for t, f, p in (("New", self.new_product, False), ("Clone", self.clone_product, False), ("Retire", self.retire_product, False)):
            top.addWidget(btn(t, f))
        top.addStretch(1)
        top.addWidget(btn("Save", self.save, True))
        top.addWidget(btn("Download Excel template\u2026", self.download_template))
        lay.addLayout(top)
        hdr = QHBoxLayout()
        self.code, self.name, self.iupac, self.version = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.mtype = combo(["production", "final"], "production")
        for lab, w, st in (("Code", self.code, 1), ("Generic name", self.name, 2), ("IUPAC name", self.iupac, 3), ("Template version", self.version, 1)):
            hdr.addWidget(QLabel(lab)); hdr.addWidget(w, st)
        hdr.addWidget(QLabel("Master type")); hdr.addWidget(self.mtype)
        self.version.setMaximumWidth(70)
        lay.addLayout(hdr)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_qc(), "QC Data")
        self.tabs.addTab(self._build_mfg(), "Manufacturing Data")
        lay.addWidget(self.tabs, 1)
        self.refresh_products()

    # ------------------------------------------------------------------ QC panel
    def _build_qc(self):
        w = QWidget(); lay = QHBoxLayout(w)
        left = QVBoxLayout()
        left.addWidget(QLabel("<b>Stages</b> (any number)"))
        self.qstages = QListWidget(); self.qstages.setMaximumWidth(220)
        self.qstages.currentRowChanged.connect(self.qc_stage_changed)
        left.addWidget(self.qstages, 1)
        left.addWidget(btn("+ Add stage", self.qc_add_stage)); left.addWidget(btn("Remove stage", self.qc_remove_stage))
        lay.addLayout(left)
        right = QVBoxLayout()
        form = QHBoxLayout()
        self.q_ref = QLineEdit(); self.q_kind = combo(KINDS); self.q_eff = QLineEdit(); self.q_eff.setMaximumWidth(100)
        self.q_ver = QComboBox(); self.q_ver.setMinimumWidth(90)
        self.q_ver.activated.connect(lambda _=0: self.qc_version_changed())
        for lab, wdg in (("Spec ref. no.", self.q_ref), ("Kind", self.q_kind), ("Version", self.q_ver)):
            form.addWidget(QLabel(lab)); form.addWidget(wdg)
        form.addWidget(btn("+ New version", self.qc_new_version))
        form.addWidget(QLabel("Effective (YYYY-MM-DD)")); form.addWidget(self.q_eff)
        right.addLayout(form)
        self.vbox = QGroupBox("Approved vendors for this material (KSM / KI)")
        vl = QVBoxLayout(self.vbox); self.q_vendors = QListWidget(); self.q_vendors.setMaximumHeight(70); vl.addWidget(self.q_vendors)
        right.addWidget(self.vbox)
        right.addWidget(QLabel("Tests and specification \u2013 USL / LSL are read from these fields; UCL / LCL are calculated from data."))
        self.qtable = make_table(BASE_COLS)
        right.addWidget(self.qtable, 1)
        row = QHBoxLayout()
        row.addWidget(btn("+ Add test", lambda: self.qc_add_row(None))); row.addWidget(btn("Remove test", self.qc_remove_row))
        row.addWidget(btn("Columns\u2026", self.qc_columns)); row.addStretch(1)
        right.addLayout(row)
        lay.addLayout(right, 1)
        return w

    def qc_cols(self, st):
        return BASE_COLS + list(st.get("columns", []))

    def cur_qstage(self):
        return self.model["stages"][self.qs] if self.model and 0 <= self.qs < len(self.model["stages"]) else None

    def cur_qver(self, st=None):
        st = st or self.cur_qstage()
        if not st:
            return None
        for v in st["versions"]:
            if v["version"] == self.qv:
                return v
        return None

    def qc_flush(self):
        st = self.cur_qstage()
        if not st or self.loading:
            return
        st["spec_ref"] = self.q_ref.text().strip(); st["kind"] = self.q_kind.currentText()
        st["vendors"] = [self.q_vendors.item(i).text() for i in range(self.q_vendors.count()) if self.q_vendors.item(i).checkState() == Qt.Checked]
        v = self.cur_qver(st)
        if v is None:
            return
        v["effective"] = self.q_eff.text().strip()
        cols = self.qc_cols(st)
        items = []
        for r in range(self.qtable.rowCount()):
            test = self.qtable.cellWidget(r, 0).currentText().strip()
            if not test:
                continue
            kind = self.qtable.cellWidget(r, 1).currentText()
            g = lambda c: self.qtable.item(r, c).text().strip() if self.qtable.item(r, c) else ""
            it = {"test": test, "spec": fields_to_spec(kind, g(2), g(3)), "oot": fields_to_oot(g(4), g(5))}
            extra = {}
            for j, cn in enumerate(cols[7:], 7):
                if cn != MINMAX:
                    extra[cn] = g(j)
            if extra:
                it["extra"] = extra
            items.append(it)
        v["items"] = items

    def qc_load_stage(self):
        self.loading = True
        st = self.cur_qstage()
        self.q_ver.clear()
        self.q_vendors.clear()
        self.qtable.setRowCount(0)
        if not st:
            self.loading = False; return
        self.q_ref.setText(st.get("spec_ref", "")); self.q_kind.setCurrentText(st.get("kind", "KSM"))
        for v in self.state.store.list_vendors():
            li = QListWidgetItem(v["name"]); li.setFlags(li.flags() | Qt.ItemIsUserCheckable)
            li.setCheckState(Qt.Checked if v["name"] in st.get("vendors", []) else Qt.Unchecked); self.q_vendors.addItem(li)
        for n in st.get("vendors", []):
            if not self.q_vendors.findItems(n, Qt.MatchExactly):
                li = QListWidgetItem(n); li.setFlags(li.flags() | Qt.ItemIsUserCheckable); li.setCheckState(Qt.Checked); self.q_vendors.addItem(li)
        names = [v["version"] for v in st["versions"]]
        self.q_ver.addItems(names)
        if self.qv not in names:
            self.qv = names[0] if names else None
        if self.qv:
            self.q_ver.setCurrentIndex(names.index(self.qv))
        self.loading = False
        self.qc_load_version()

    def qc_load_version(self):
        self.loading = True
        st, v = self.cur_qstage(), None
        v = self.cur_qver()
        cols = self.qc_cols(st) if st else BASE_COLS
        self.qtable.clear(); self.qtable.setColumnCount(len(cols)); self.qtable.setHorizontalHeaderLabels(cols); self.qtable.setRowCount(0)
        if v:
            self.q_eff.setText(v.get("effective", ""))
            for it in v["items"]:
                self.qc_add_row(it)
        self.loading = False

    def qc_add_row(self, it):
        st = self.cur_qstage()
        if not st:
            warn(self, "Product Master", "Add a stage first."); return
        it = it or {"test": "", "spec": "", "oot": ""}
        cols = self.qc_cols(st)
        names = sorted(self.state.library())
        r = self.qtable.rowCount(); self.qtable.insertRow(r)
        tc = combo([""] + names + ([it["test"]] if it["test"] and it["test"] not in names else []), it["test"])
        tc.currentTextChanged.connect(lambda _t, rr=tc: self.qc_unit_update(rr))
        self.qtable.setCellWidget(r, 0, tc)
        kind, lo, hi = spec_to_fields(it.get("spec", ""))
        self.qtable.setCellWidget(r, 1, combo(SPEC_TYPES, kind))
        olo, ohi = oot_to_fields(it.get("oot", ""))
        for j, v in ((2, lo), (3, hi), (4, olo), (5, ohi)):
            self.qtable.setItem(r, j, item(v))
        self.qtable.setItem(r, 6, item(self.state.library().get(it["test"], {}).get("unit", ""), False))
        for j, cn in enumerate(cols[7:], 7):
            if cn == MINMAX:
                self.qtable.setItem(r, j, item(self.minmax_text(st["name"], it["test"]), False))
            else:
                self.qtable.setItem(r, j, item((it.get("extra") or {}).get(cn, "")))
        for j, w in enumerate((200, 80, 70, 110, 70, 70, 50)):
            self.qtable.setColumnWidth(j, w)

    def qc_unit_update(self, cb):
        for r in range(self.qtable.rowCount()):
            if self.qtable.cellWidget(r, 0) is cb:
                self.qtable.item(r, 6).setText(self.state.library().get(cb.currentText(), {}).get("unit", ""))

    def minmax_text(self, stage, test):
        P = self.state.P
        if not P or stage not in P.stages:
            return ""
        for s in P.stages[stage]["summaries"]:
            if s["name"] == test and s.get("all_min") is not None:
                pl = s.get("places", 2)
                return "%s \u2013 %s" % (format(round(s["all_min"], pl), "f"), format(round(s["all_max"], pl), "f"))
        return ""

    def qc_remove_row(self):
        for r in sorted(set(i.row() for i in self.qtable.selectedIndexes()), reverse=True):
            self.qtable.removeRow(r)

    def qc_columns(self):
        st = self.cur_qstage()
        if not st:
            return
        self.qc_flush()
        d = ColumnsDialog(self, st.get("columns", []))
        if d.exec_():
            st["columns"] = d.result_cols()
            self.qc_load_version()

    def qc_add_stage(self):
        if not self.model:
            warn(self, "Product Master", "Create or select a product first."); return
        name, ok = QInputDialog.getText(self, "Add stage", "Stage name (e.g. KSM-1, KI-1, Intermediate-1, API):")
        if not ok or not name.strip():
            return
        name = name.strip()
        if name in [s["name"] for s in self.model["stages"]]:
            warn(self, "Product Master", "A stage with this name already exists."); return
        guess = "KSM" if name.upper().startswith("KSM") else "KI" if name.upper().startswith("KI") else "API" if name.upper().startswith("API") else "INTERMEDIATE"
        kind, ok = QInputDialog.getItem(self, "Add stage", "Kind:", KINDS, KINDS.index(guess), False)
        if not ok:
            return
        self.qc_flush()
        self.model["stages"].append({"name": name, "kind": kind, "spec_ref": "", "vendors": [],
                                     "versions": [{"version": "V1", "effective": _dt.date.today().isoformat(), "items": []}]})
        self.fill_qstages(len(self.model["stages"]) - 1)

    def qc_remove_stage(self):
        if self.cur_qstage() and ask_yes(self, "Remove stage", "Remove stage '%s' from this template?" % self.cur_qstage()["name"]):
            del self.model["stages"][self.qs]; self.qs = -1
            self.fill_qstages(0)

    def fill_qstages(self, sel=0):
        self.loading = True
        self.qstages.clear()
        for s in (self.model or {}).get("stages", []):
            self.qstages.addItem("%s  [%s]" % (s["name"], s["kind"]))
        self.loading = False
        self.qs = -1
        if self.qstages.count():
            self.qstages.setCurrentRow(min(sel, self.qstages.count() - 1))
        else:
            self.qc_load_stage()

    def qc_stage_changed(self, row):
        if self.loading:
            return
        self.qc_flush()
        self.qs = row
        self.qv = None
        self.qc_load_stage()

    def qc_version_changed(self):
        if self.loading:
            return
        self.qc_flush()
        self.qv = self.q_ver.currentText()
        self.qc_load_version()

    def qc_new_version(self):
        st = self.cur_qstage()
        if not st:
            return
        self.qc_flush()
        names = [v["version"] for v in st["versions"]]
        default = "V%d" % (len(names) + 1)
        name, ok = QInputDialog.getText(self, "New version", "Name of the new version (copies the current tests):", text=default)
        if not ok or not name.strip() or name.strip() in names:
            return
        cur = self.cur_qver(st)
        st["versions"].insert(0, {"version": name.strip(), "effective": _dt.date.today().isoformat(),
                                  "items": copy.deepcopy(cur["items"]) if cur else []})
        self.qv = name.strip()
        self.qc_load_stage()

    # ------------------------------------------------------------------ manufacturing panel
    def _build_mfg(self):
        w = QWidget(); lay = QHBoxLayout(w)
        left = QVBoxLayout(); left.addWidget(QLabel("<b>Manufacturing stages</b>"))
        self.mstages = QListWidget(); self.mstages.setMaximumWidth(220); self.mstages.currentRowChanged.connect(self.m_stage_changed)
        left.addWidget(self.mstages, 1); left.addWidget(btn("+ Add stage", self.m_add_stage)); left.addWidget(btn("Remove stage", self.m_remove_stage))
        lay.addLayout(left)
        right = QVBoxLayout(); top = QHBoxLayout()
        self.bpcr = QLineEdit(); self.m_ver = QComboBox(); self.m_ver.setMinimumWidth(90); self.m_eff = QLineEdit(); self.m_eff.setMaximumWidth(100)
        self.m_ver.activated.connect(lambda _=0: self.m_version_changed())
        top.addWidget(QLabel("Master BPCR ref. no.")); top.addWidget(self.bpcr)
        top.addWidget(QLabel("BPCR version")); top.addWidget(self.m_ver); top.addWidget(btn("+ New version", self.m_new_version))
        top.addWidget(QLabel("Effective")); top.addWidget(self.m_eff)
        right.addLayout(top)
        right.addWidget(QLabel("Critical process parameters per BPCR version. Ranges can be tightened, relaxed, added or removed between versions."))
        self.mtable = make_table(["Step", "Operation description", "Parameter", "Unit", "Type", "Range", "CPP"])
        right.addWidget(self.mtable, 1)
        row = QHBoxLayout(); row.addWidget(btn("+ Add parameter", lambda: self.m_add_row(None))); row.addWidget(btn("Remove parameter", self.m_remove_row)); row.addStretch(1)
        right.addLayout(row); lay.addLayout(right, 1)
        return w

    def mfg(self):
        if self.model is not None and not self.model.get("mfg"):
            self.model["mfg"] = {"bpcr_ref": "", "stages": []}
        return self.model.get("mfg") if self.model else None

    def cur_mstage(self):
        m = self.mfg()
        return m["stages"][self.ms] if m and 0 <= self.ms < len(m["stages"]) else None

    def cur_mver(self):
        st = self.cur_mstage()
        if st:
            for v in st["versions"]:
                if v["version"] == self.mv:
                    return v
        return None

    def m_flush(self):
        m = self.mfg()
        if not m or self.loading:
            return
        m["bpcr_ref"] = self.bpcr.text().strip()
        v = self.cur_mver()
        if v is None:
            return
        v["effective"] = self.m_eff.text().strip()
        params = []
        for r in range(self.mtable.rowCount()):
            g = lambda c: self.mtable.item(r, c).text().strip() if self.mtable.item(r, c) else ""
            name = g(2)
            if not name:
                continue
            try:
                step = int(g(0))
            except ValueError:
                step = r + 1
            params.append({"step": step, "operation": g(1), "name": name, "unit": g(3), "type": self.mtable.cellWidget(r, 4).currentText(),
                           "range": g(5), "cpp": self.mtable.cellWidget(r, 6).currentText() == "Yes"})
        v["params"] = params

    def m_add_row(self, p):
        if not self.cur_mstage():
            warn(self, "Product Master", "Add a manufacturing stage first."); return
        p = p or {"step": self.mtable.rowCount() + 1, "operation": "", "name": "", "unit": "", "type": "number", "range": "", "cpp": True}
        r = self.mtable.rowCount(); self.mtable.insertRow(r)
        for j, k in ((0, "step"), (1, "operation"), (2, "name"), (3, "unit"), (5, "range")):
            self.mtable.setItem(r, j, item(p.get(k, "")))
        self.mtable.setCellWidget(r, 4, combo(PTYPES, p.get("type", "number")))
        self.mtable.setCellWidget(r, 6, combo(["Yes", "No"], "Yes" if p.get("cpp") else "No"))
        for j, w in enumerate((50, 260, 130, 80, 80, 120)):
            self.mtable.setColumnWidth(j, w)

    def m_remove_row(self):
        for r in sorted(set(i.row() for i in self.mtable.selectedIndexes()), reverse=True):
            self.mtable.removeRow(r)

    def m_load_stage(self):
        self.loading = True
        self.m_ver.clear(); self.mtable.setRowCount(0)
        m = self.mfg(); st = self.cur_mstage()
        self.bpcr.setText(m["bpcr_ref"] if m else "")
        if st:
            names = [v["version"] for v in st["versions"]]
            self.m_ver.addItems(names)
            if self.mv not in names:
                self.mv = names[0] if names else None
            if self.mv:
                self.m_ver.setCurrentIndex(names.index(self.mv))
        self.loading = False
        self.m_load_version()

    def m_load_version(self):
        self.loading = True
        self.mtable.setRowCount(0)
        v = self.cur_mver()
        if v:
            self.m_eff.setText(v.get("effective", ""))
            for p in v["params"]:
                self.m_add_row(p)
        self.loading = False

    def fill_mstages(self, sel=0):
        self.loading = True
        self.mstages.clear()
        m = self.mfg()
        for s in (m or {}).get("stages", []):
            self.mstages.addItem(s["name"])
        self.loading = False
        self.ms = -1
        if self.mstages.count():
            self.mstages.setCurrentRow(min(sel, self.mstages.count() - 1))
        else:
            self.m_load_stage()

    def m_stage_changed(self, row):
        if self.loading:
            return
        self.m_flush(); self.ms = row; self.mv = None; self.m_load_stage()

    def m_version_changed(self):
        if self.loading:
            return
        self.m_flush(); self.mv = self.m_ver.currentText(); self.m_load_version()

    def m_add_stage(self):
        m = self.mfg()
        if m is None:
            warn(self, "Product Master", "Create or select a product first."); return
        name, ok = QInputDialog.getText(self, "Add manufacturing stage", "Stage name (e.g. Stage 1):", text="Stage %d" % (len(m["stages"]) + 1))
        if ok and name.strip() and name.strip() not in [s["name"] for s in m["stages"]]:
            self.m_flush()
            m["stages"].append({"name": name.strip(), "versions": [{"version": "V1", "effective": _dt.date.today().isoformat(), "params": []}]})
            self.fill_mstages(len(m["stages"]) - 1)

    def m_remove_stage(self):
        st = self.cur_mstage()
        if st and ask_yes(self, "Remove stage", "Remove manufacturing stage '%s'?" % st["name"]):
            del self.mfg()["stages"][self.ms]; self.ms = -1; self.fill_mstages(0)

    def m_new_version(self):
        st = self.cur_mstage()
        if not st:
            return
        self.m_flush()
        names = [v["version"] for v in st["versions"]]
        name, ok = QInputDialog.getText(self, "New BPCR version", "Name of the new version (copies current parameters):", text="V%d" % (len(names) + 1))
        if ok and name.strip() and name.strip() not in names:
            cur = self.cur_mver()
            st["versions"].insert(0, {"version": name.strip(), "effective": _dt.date.today().isoformat(),
                                      "params": copy.deepcopy(cur["params"]) if cur else []})
            self.mv = name.strip(); self.m_load_stage()

    # ------------------------------------------------------------------ product level
    def on_event(self, what):
        if what in ("library", "products"):
            if what == "products":
                self.refresh_products()
            elif self.model:
                self.qc_flush(); self.qc_load_version()

    def refresh_products(self, select=None):
        self.loading = True
        self.pick.clear()
        prods = self.state.products()
        for p in prods:
            self.pick.addItem("%s \u2013 %s" % (p["code"], p["name"]), p["code"])
        self.loading = False
        want = select or self.state.last_product_code
        idx = [p["code"] for p in prods].index(want) if want in [p["code"] for p in prods] else 0
        if prods:
            self.pick.setCurrentIndex(idx)
            self.load(prods[idx]["code"])
        else:
            self.model = None; self.fill_qstages(); self.fill_mstages()

    def choose(self):
        self.flush_all()
        self.load(self.pick.currentData())

    def load(self, code):
        p = self.state.store.get_product(code)
        if not p:
            return
        self.model = copy.deepcopy(p)
        self.state.last_product_code = code
        self.loading = True
        self.code.setText(p["code"]); self.name.setText(p["name"]); self.iupac.setText(p.get("iupac", "")); self.version.setText(p.get("version", "1.0"))
        self.mtype.setCurrentText(p.get("master_type", "production"))
        self.code.setReadOnly(True)
        self.loading = False
        self.qs, self.qv, self.ms, self.mv = -1, None, -1, None
        self.fill_qstages(0)
        self.fill_mstages(0)
        self.state.notify("product-loaded")

    def flush_all(self):
        if not self.model:
            return
        self.qc_flush(); self.m_flush()
        self.model["name"] = self.name.text().strip(); self.model["iupac"] = self.iupac.text().strip()
        self.model["version"] = self.version.text().strip() or "1.0"; self.model["master_type"] = self.mtype.currentText()

    def validate(self):
        lib = self.state.library()
        problems = []
        if not self.model["name"]:
            problems.append("Generic name is empty.")
        for st in self.model["stages"]:
            seen = set()
            for v in st["versions"]:
                for it in v["items"]:
                    if it["test"] not in lib:
                        problems.append("%s %s: test '%s' is not in the Test Library." % (st["name"], v["version"], it["test"]))
                    kind = parse_spec(it["spec"]).kind
                    if kind == "NONE" and it["test"] in lib and lib[it["test"]].get("result_type") == "number":
                        problems.append("%s %s: '%s' has no specification." % (st["name"], v["version"], it["test"]))
        return problems

    def save(self, quiet=False):
        if not self.model:
            return False
        self.flush_all()
        probs = self.validate()
        if probs:
            warn(self, "Product Master \u2013 please check", "\n".join(probs[:12]))
            if any("not in the Test Library" in p or "Generic name" in p for p in probs):
                return False
        self.state.store.save_product(self.model)
        self.state.notify("products")
        if not quiet:
            info(self, "Product Master", "Saved '%s'." % self.model["name"])
        return True

    def new_product(self):
        code, ok = QInputDialog.getText(self, "New product", "Product code (cannot be changed later):")
        if not ok or not code.strip():
            return
        code = code.strip()
        if self.state.store.get_product(code):
            warn(self, "New product", "That code already exists."); return
        name, ok = QInputDialog.getText(self, "New product", "Generic name:")
        if not ok:
            return
        self.state.store.save_product({"code": code, "name": name.strip(), "iupac": "", "version": "1.0", "master_type": "production",
                                       "stages": [], "mfg": {"bpcr_ref": "", "stages": []}})
        self.refresh_products(code)

    def clone_product(self):
        if not self.model:
            return
        self.flush_all()
        code, ok = QInputDialog.getText(self, "Clone product", "Code for the copy:")
        if not ok or not code.strip() or self.state.store.get_product(code.strip()):
            return
        c = copy.deepcopy(self.model); c["code"] = code.strip(); c["name"] = self.model["name"] + " (copy)"
        self.state.store.save_product(c)
        self.refresh_products(c["code"])

    def retire_product(self):
        if self.model and ask_yes(self, "Retire product", "Retire '%s'? It stays in the audit trail." % self.model["name"]):
            self.state.store.retire_product(self.model["code"], "retired in Product Master")
            self.state.last_product_code = None
            self.refresh_products()

    def download_template(self):
        if not self.model:
            return
        if not self.save(quiet=True):
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save blank Excel template", "%s_template.xlsx" % self.model["code"], "Excel (*.xlsx)")
        if path:
            tpl.build_template(self.model, self.state.library(), path)
            info(self, "Template", "Blank template saved:\n%s\n\nFill it with batch data, then upload it on the Upload & Check tab." % path)
