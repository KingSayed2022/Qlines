"""Shared GUI helpers: resource paths, state object, small widgets."""
import os
import sys
import copy
from PyQt5.QtCore import Qt, QSize, QRectF
from PyQt5.QtGui import QPixmap, QPainter, QPainterPath, QColor, QFont, QBrush
from PyQt5.QtWidgets import (QTableWidget, QTableWidgetItem, QComboBox, QPushButton, QHeaderView, QAbstractItemView,
                             QLabel, QMessageBox, QHBoxLayout, QWidget)
from .. import stats as st
from ..evaluate import DEFAULT_COLOURS
from ..spec import parse_spec
from ..rounding import decimals_in

NAVY = "#1b3a57"
BLUE = "#1f5f99"
GRAPH_CHOICES = ["Line chart", "Time series (simple)", "Time series (multiple)", "Histogram", "I-MR chart", "Box plot",
                 "Run chart", "Probability plot", "Capability histogram"]
IMPLEMENTED_GRAPHS = ["Line chart", "Time series (simple)", "Time series (multiple)", "Histogram", "I-MR chart", "Probability plot"]


def resource_path(rel):
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


def data_dir():
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(root, "QualiLens")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


DEFAULT_SETTINGS = {"rule_set": "nelson", "transform": "none", "alpha": 0.05, "min_points": 20, "show_minmax": True,
                    "show_spec": True, "bands": st.DEFAULT_CPK_BANDS, "colours": DEFAULT_COLOURS}


class AppState(object):
    """Holds the store and the current working data; tabs register a listener to refresh."""

    def __init__(self, store):
        self.store = store
        self.dataset = None
        self.P = None
        self.charts = []
        self.treatment = "exclude"
        self.listeners = []
        self.last_product_code = None
        self.P_product_code = None
        self.extra_charts = []

    def library(self):
        return dict((t["name"], t) for t in self.store.list_tests())

    def settings(self):
        s = copy.deepcopy(DEFAULT_SETTINGS)
        s.update(self.store.get_setting("app", {}) or {})
        return s

    def products(self):
        return self.store.list_products()

    def product(self, code=None):
        return self.store.get_product(code or self.last_product_code) if (code or self.last_product_code) else None

    def notify(self, what):
        for fn in list(self.listeners):
            fn(what)


def circle_pixmap(path, size):
    src = QPixmap(path)
    out = QPixmap(size, size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addEllipse(0, 0, size, size)
    p.setClipPath(clip)
    scaled = src.scaledToWidth(size, Qt.SmoothTransformation)
    p.drawPixmap(0, -int(size * 0.05), scaled)      # keep the face, trim the shoulders
    p.end()
    return out


def rounded_pixmap(path, w, h, r=8):
    src = QPixmap(path).scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    out = QPixmap(w, h)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), r, r)
    p.setClipPath(clip)
    p.drawPixmap(0, 0, src)
    p.end()
    return out


def make_table(headers, stretch_last=True):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.horizontalHeader().setStretchLastSection(stretch_last)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    return t


def item(text="", editable=True, bg=None, bold=False, align=None):
    it = QTableWidgetItem(str(text))
    if not editable:
        it.setFlags(it.flags() & ~Qt.ItemIsEditable)
        it.setForeground(QBrush(QColor("#444444")))
    if bg:
        it.setBackground(QBrush(QColor("#" + bg.lstrip("#"))))
    if bold:
        f = QFont(); f.setBold(True); it.setFont(f)
    if align:
        it.setTextAlignment(align)
    return it


def combo(items, current=None):
    c = QComboBox()
    c.addItems(items)
    if current is not None and current in items:
        c.setCurrentIndex(items.index(current))
    return c


def info(parent, title, text):
    QMessageBox.information(parent, title, text)


def warn(parent, title, text):
    QMessageBox.warning(parent, title, text)


def ask_yes(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes


def btn(text, slot=None, primary=False):
    b = QPushButton(text)
    b.setMinimumHeight(28)
    if primary:
        b.setProperty("primary", True)
    if slot:
        b.clicked.connect(lambda _=False: slot())
    return b


# ---- spec text <-> structured fields ---------------------------------------------------------
SPEC_TYPES = ["NMT", "NLT", "Between", "Text", "None"]


def spec_to_fields(text):
    s = parse_spec(text)
    if s.kind == "NMT":
        return "NMT", "", format(s.upper.quantize(__import__("decimal").Decimal(1).scaleb(-s.upper_places)), "f")
    if s.kind == "NLT":
        return "NLT", format(s.lower.quantize(__import__("decimal").Decimal(1).scaleb(-s.lower_places)), "f"), ""
    if s.kind == "BETWEEN":
        q = __import__("decimal").Decimal
        lo = format(s.lower.quantize(q(1).scaleb(-s.lower_places)), "f")
        hi = format(s.upper.quantize(q(1).scaleb(-s.upper_places)), "f")
        if s.signed and not lo.startswith("-"):
            lo = "+" + lo
        if s.signed and not hi.startswith("-"):
            hi = "+" + hi
        return "Between", lo, hi
    if s.kind == "TEXT":
        return "Text", "", s.text
    return "None", "", ""


def fields_to_spec(kind, lo, hi):
    lo, hi = (lo or "").strip(), (hi or "").strip()
    if kind == "NMT" and hi:
        return "NMT " + hi
    if kind == "NLT" and lo:
        return "NLT " + lo
    if kind == "Between" and lo and hi:
        return "%s to %s" % (lo, hi)
    if kind == "Text":
        return hi
    return ""


def oot_to_fields(text):
    kind, lo, hi = spec_to_fields(text)
    return lo, hi


def fields_to_oot(lo, hi):
    lo, hi = (lo or "").strip(), (hi or "").strip()
    if lo and hi:
        return "%s to %s" % (lo, hi)
    if hi:
        return "NMT " + hi
    if lo:
        return "NLT " + lo
    return ""
