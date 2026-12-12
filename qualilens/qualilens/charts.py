"""Minitab-style charts: thin lines, white background, statistics written below the graph."""
import io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as sps
from . import stats as st

BLUE, RED, GREEN, ORANGE, GREY = "#1f4e9c", "#c62828", "#2e7d32", "#c26a00", "#555555"
plt.rcParams.update({"font.size": 8, "axes.linewidth": 0.6, "lines.linewidth": 0.8, "axes.edgecolor": GREY,
                     "xtick.color": GREY, "ytick.color": GREY, "axes.labelcolor": "#222222", "font.family": "DejaVu Sans"})


def _tidy(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(width=0.5, length=3)


def _hline(ax, y, color, label, ls="-", x_text=1.005):
    ax.axhline(y, color=color, lw=0.7, ls=ls)
    ax.annotate(label, xy=(x_text, y), xycoords=("axes fraction", "data"), fontsize=6.5, color=color, va="center")


def _footer(fig, lines):
    fig.text(0.07, 0.015, "\n".join(lines), fontsize=7, va="bottom", ha="left", family="DejaVu Sans Mono",
             bbox=dict(boxstyle="square,pad=0.5", fc="white", ec=GREY, lw=0.6))


def to_png(fig, dpi=130):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    plt.close(fig)
    return buf.getvalue()


def _mark_minmax(ax, xs, ys, labels):
    i0, i1 = int(np.argmin(ys)), int(np.argmax(ys))
    for i, tag in ((i0, "Min"), (i1, "Max")):
        ax.plot(xs[i], ys[i], marker="o", ms=7, mfc="none", mec="black", mew=0.6, ls="none")
        ax.annotate("%s %.4g (%s)" % (tag, ys[i], labels[i]), (xs[i], ys[i]), xytext=(0, 10 if tag == "Max" else -14),
                    textcoords="offset points", fontsize=6.5, ha="center")


def i_mr_chart(pairs, title, unit="", lsl=None, usl=None, oot_lo=None, oot_hi=None, rules=None, rule_set="nelson",
               comment_lines=(), cap=None, show_spec=True, show_minmax=True, ctrl_label="UCL/LCL"):
    """pairs: [(batch, value)]. Returns PNG bytes."""
    labels = [p[0] for p in pairs]
    y = np.array([p[1] for p in pairs], float)
    x = np.arange(1, len(y) + 1)
    ic = st.i_chart(y)
    if rules is None:
        rules = st.nelson_rules(y, ic["mean"], ic["sigma"]) if rule_set == "nelson" else st.western_electric(y, ic["mean"], ic["sigma"])
    fig = plt.figure(figsize=(8.2, 6.6))
    gs = fig.add_gridspec(2, 1, height_ratios=[3, 1.2], left=0.08, right=0.88, top=0.93, bottom=0.26, hspace=0.35)
    ax = fig.add_subplot(gs[0])
    ax.plot(x, y, color=BLUE, marker="s", ms=3.2, mfc=BLUE)
    flagged = {}
    for k, idxs in rules.items():
        for i in idxs:
            flagged.setdefault(i, []).append(str(k).replace("WE", "").replace("N", ""))
    for i, ks in flagged.items():
        ax.plot(x[i], y[i], marker="s", ms=5, color=RED, ls="none")
        ax.annotate(",".join(ks), (x[i], y[i]), xytext=(0, 6), textcoords="offset points", fontsize=6.5, color=RED, ha="center")
    _hline(ax, ic["mean"], GREEN, "X\u0304=%.4g" % ic["mean"])
    if ic["sigma"]:
        _hline(ax, ic["ucl"], RED, "UCL=%.4g" % ic["ucl"], ls="--")
        _hline(ax, ic["lcl"], RED, "LCL=%.4g" % ic["lcl"], ls="--")
    if show_spec:
        if usl is not None:
            _hline(ax, usl, "#000000", "USL=%.4g" % usl, ls=":")
        if lsl is not None:
            _hline(ax, lsl, "#000000", "LSL=%.4g" % lsl, ls=":")
        if oot_hi is not None:
            _hline(ax, oot_hi, ORANGE, "OOT=%.4g" % oot_hi, ls="-.")
        if oot_lo is not None:
            _hline(ax, oot_lo, ORANGE, "OOT=%.4g" % oot_lo, ls="-.")
    if show_minmax and len(y):
        _mark_minmax(ax, x, y, labels)
    ax.set_title("I-MR chart of %s%s" % (title, " (%s)" % unit if unit else ""), fontsize=9, loc="left")
    ax.set_ylabel("Individual value")
    _tidy(ax)
    ax.set_xticks(x if len(x) <= 25 else x[::max(1, len(x) // 20)])
    ax2 = fig.add_subplot(gs[1], sharex=ax)
    mr = np.abs(np.diff(y))
    ax2.plot(x[1:], mr, color=BLUE, marker="s", ms=3)
    _hline(ax2, ic["mrbar"], GREEN, "MR\u0304=%.4g" % ic["mrbar"])
    _hline(ax2, ic["mr_ucl"], RED, "UCL=%.4g" % ic["mr_ucl"], ls="--")
    ax2.set_ylabel("Moving range"); ax2.set_xlabel("Batch order")
    _tidy(ax2)
    lines = ["N=%d  Mean=%.4g  SD(within)=%.4g  SD(overall)=%s  Min=%.4g (%s)  Max=%.4g (%s)" % (
        len(y), ic["mean"], ic["sigma"], ("%.4g" % y.std(ddof=1)) if len(y) > 1 else "-", y.min(), labels[int(np.argmin(y))], y.max(), labels[int(np.argmax(y))])]
    if cap:
        lines.append("Cpl=%s  Cpu=%s  Cpk=%s  Ppk=%s" % tuple("-" if cap.get(k) is None else "%.2f" % cap[k] for k in ("cpl", "cpu", "cpk", "ppk")))
    lines.extend(list(comment_lines))
    _footer(fig, [l[:118] for l in lines])
    return to_png(fig)


def histogram(pairs, title, unit="", lsl=None, usl=None, cap=None, norm=None, bins=None, comment_lines=()):
    y = np.array([p[1] for p in pairs], float)
    fig = plt.figure(figsize=(8.2, 5.6))
    ax = fig.add_axes([0.08, 0.30, 0.82, 0.60])
    nb = bins or max(5, min(15, int(np.ceil(np.log2(len(y)) + 1))))
    ax.hist(y, bins=nb, color="#b5d0ea", edgecolor="#1b2733", lw=0.5)
    if len(y) > 2 and np.ptp(y) > 0:
        mu, sd = y.mean(), y.std(ddof=1)
        xs = np.linspace(min(y.min(), mu - 3 * sd), max(y.max(), mu + 3 * sd), 200)
        w = (np.ptp(y) / nb) if nb else 1
        ax.plot(xs, sps.norm.pdf(xs, mu, sd) * len(y) * w, color=RED, lw=0.8)
    if usl is not None:
        ax.axvline(usl, color="black", ls=":", lw=0.8); ax.annotate("USL", (usl, 1), xycoords=("data", "axes fraction"), fontsize=7, ha="center", va="bottom")
    if lsl is not None:
        ax.axvline(lsl, color="black", ls=":", lw=0.8); ax.annotate("LSL", (lsl, 1), xycoords=("data", "axes fraction"), fontsize=7, ha="center", va="bottom")
    ax.set_title("Histogram of %s%s" % (title, " (%s)" % unit if unit else ""), fontsize=9, loc="left")
    ax.set_xlabel("Result"); ax.set_ylabel("Frequency"); _tidy(ax)
    lines = ["N=%d  Mean=%.4g  SD=%s" % (len(y), y.mean(), ("%.4g" % y.std(ddof=1)) if len(y) > 1 else "-")]
    if norm and norm.get("shapiro_p") is not None:
        lines.append("Normality: Shapiro-Wilk p=%.3f%s  %s" % (norm["shapiro_p"], ("  Anderson-Darling p=%.3f" % norm["ad_p"]) if norm.get("ad_p") is not None else "",
                                                          "-> consistent with normal" if norm.get("normal") else "-> NOT normal"))
    if cap:
        lines.append("Cpl=%s  Cpu=%s  Cpk=%s" % tuple("-" if cap.get(k) is None else "%.2f" % cap[k] for k in ("cpl", "cpu", "cpk")))
    lines.extend(list(comment_lines))
    _footer(fig, [l[:118] for l in lines])
    return to_png(fig)


def time_series(series, title, unit="", lsl=None, usl=None, xlabels=None, show_minmax=True, comment_lines=()):
    """series: {name: [(batch, value)]}; one name = simple, several = multiple (same unit)."""
    fig = plt.figure(figsize=(8.2, 5.4))
    ax = fig.add_axes([0.08, 0.28, 0.80, 0.62])
    palette = [BLUE, "#d84315", "#2e7d32", "#6a1b9a", "#00838f", "#8d6e63", "#f9a825"]
    for k, (name, pairs) in enumerate(series.items()):
        xs = np.arange(1, len(pairs) + 1)
        ys = np.array([p[1] for p in pairs], float)
        ax.plot(xs, ys, color=palette[k % len(palette)], marker="o", ms=2.8, label=name)
        if show_minmax and len(series) == 1 and len(ys):
            _mark_minmax(ax, xs, ys, [p[0] for p in pairs])
    if usl is not None:
        _hline(ax, usl, "#000000", "USL=%.4g" % usl, ls=":")
    if lsl is not None:
        _hline(ax, lsl, "#000000", "LSL=%.4g" % lsl, ls=":")
    ax.set_title("Time series plot of %s%s" % (title, " (%s)" % unit if unit else ""), fontsize=9, loc="left")
    ax.set_xlabel("Batch order"); ax.set_ylabel("Result"); _tidy(ax)
    if len(series) > 1:
        ax.legend(frameon=False, fontsize=7, loc="upper left", ncol=min(len(series), 4))
    lines = []
    for name, pairs in series.items():
        d = st.describe(pairs)
        lines.append("%s: N=%d Min=%.4g (%s) Max=%.4g (%s) Mean=%.4g" % (name, d["n"], d["min"], d["min_batch"], d["max"], d["max_batch"], d["mean"]))
    lines.extend(list(comment_lines))
    _footer(fig, [l[:118] for l in lines[:6]])
    return to_png(fig)


def probability_plot(pairs, title, alpha=0.05, norm=None):
    y = np.sort(np.array([p[1] for p in pairs], float))
    fig = plt.figure(figsize=(6.2, 5.2))
    ax = fig.add_axes([0.12, 0.28, 0.80, 0.62])
    (osm, osr), (slope, intercept, r) = sps.probplot(y, dist="norm")
    ax.plot(osr, osm, ls="none", marker="o", ms=3, color=BLUE)
    ax.plot(osr, slope * osm + intercept, color=RED, lw=0.8)
    ax.set_title("Normal probability plot of %s" % title, fontsize=9, loc="left")
    ax.set_xlabel("Result"); ax.set_ylabel("Normal quantile (z)"); _tidy(ax)
    n = norm or st.normality(y, alpha)
    _footer(fig, ["N=%d  Shapiro-Wilk p=%s  Anderson-Darling p=%s" % (len(y), "-" if n.get("shapiro_p") is None else "%.3f" % n["shapiro_p"],
                                                                      "-" if n.get("ad_p") is None else "%.3f" % n["ad_p"])])
    return to_png(fig)
