"""Statistics: summary, capability (Cpl/Cpu/Cpk), I-MR limits, Nelson / Western Electric rules,
normality, transformations, Cpk comments. Mirrors Minitab conventions (sigma within = MRbar / 1.128)."""
import math
from decimal import Decimal
import numpy as np
from scipy import stats as sps

D2 = 1.128  # d2 for moving range of span 2


def describe(pairs):
    """pairs: list of (batch, float). Returns dict with n, min/max (+batch), mean, sd."""
    if not pairs:
        return {"n": 0, "min": None, "max": None, "min_batch": None, "max_batch": None, "mean": None, "sd": None}
    vals = np.array([p[1] for p in pairs], float)
    imin, imax = int(vals.argmin()), int(vals.argmax())
    return {"n": len(vals), "min": float(vals[imin]), "max": float(vals[imax]), "min_batch": pairs[imin][0],
            "max_batch": pairs[imax][0], "mean": float(vals.mean()),
            "sd": float(vals.std(ddof=1)) if len(vals) > 1 else None}


def sigma_within(x):
    x = np.asarray(x, float)
    if len(x) < 2:
        return None
    s = float(np.abs(np.diff(x)).mean() / D2)
    return s if s > 0 else None


def capability(x, lsl=None, usl=None):
    """Return dict with cpl, cpu, cpk (within sigma) and ppl, ppu, ppk (overall sigma); None where not applicable."""
    x = np.asarray(x, float)
    out = {"cpl": None, "cpu": None, "cpk": None, "ppl": None, "ppu": None, "ppk": None, "sigma_within": None, "sigma_overall": None}
    if len(x) < 2 or (lsl is None and usl is None):
        return out
    mu = float(x.mean())
    sw = sigma_within(x)
    so = float(x.std(ddof=1))
    out["sigma_within"], out["sigma_overall"] = sw, so
    if sw:
        if usl is not None:
            out["cpu"] = (float(usl) - mu) / (3 * sw)
        if lsl is not None:
            out["cpl"] = (mu - float(lsl)) / (3 * sw)
        out["cpk"] = min(v for v in (out["cpu"], out["cpl"]) if v is not None)
    if so:
        if usl is not None:
            out["ppu"] = (float(usl) - mu) / (3 * so)
        if lsl is not None:
            out["ppl"] = (mu - float(lsl)) / (3 * so)
        out["ppk"] = min(v for v in (out["ppu"], out["ppl"]) if v is not None)
    return out


def i_chart(x):
    x = np.asarray(x, float)
    mu = float(x.mean())
    sw = sigma_within(x) or 0.0
    mrbar = float(np.abs(np.diff(x)).mean()) if len(x) > 1 else 0.0
    return {"mean": mu, "sigma": sw, "ucl": mu + 3 * sw, "lcl": mu - 3 * sw, "mrbar": mrbar,
            "mr_ucl": 3.267 * mrbar, "mr_lcl": 0.0}


# ---- control chart rules -------------------------------------------------------------------
def _side(z):
    return 1 if z > 0 else (-1 if z < 0 else 0)


def nelson_rules(x, mean, sigma, enabled=(1, 2, 3, 4, 5, 6, 7, 8), run9=9):
    """Return {rule_no: [indices flagged]} (0-based indices; the point completing the pattern is flagged)."""
    x = np.asarray(x, float)
    n = len(x)
    out = {k: [] for k in enabled}
    if sigma is None or sigma <= 0 or n == 0:
        return out
    z = (x - mean) / sigma
    s = np.array([_side(v) for v in z])
    for i in range(n):
        if 1 in out and abs(z[i]) > 3:
            out[1].append(i)
        if 2 in out and i >= run9 - 1:
            w = s[i - run9 + 1:i + 1]
            if (w > 0).all() or (w < 0).all():
                out[2].append(i)
        if 3 in out and i >= 5:
            d = np.diff(x[i - 5:i + 1])
            if (d > 0).all() or (d < 0).all():
                out[3].append(i)
        if 4 in out and i >= 13:
            d = np.diff(x[i - 13:i + 1])
            if (d[:-1] * d[1:] < 0).all():
                out[4].append(i)
        if 5 in out and i >= 2 and abs(z[i]) > 2:
            w = z[i - 2:i + 1]
            if ((w > 2).sum() >= 2 and z[i] > 2) or ((w < -2).sum() >= 2 and z[i] < -2):
                out[5].append(i)
        if 6 in out and i >= 4 and abs(z[i]) > 1:
            w = z[i - 4:i + 1]
            if ((w > 1).sum() >= 4 and z[i] > 1) or ((w < -1).sum() >= 4 and z[i] < -1):
                out[6].append(i)
        if 7 in out and i >= 14:
            if (np.abs(z[i - 14:i + 1]) < 1).all():
                out[7].append(i)
        if 8 in out and i >= 7:
            if (np.abs(z[i - 7:i + 1]) > 1).all():
                out[8].append(i)
    return out


def western_electric(x, mean, sigma):
    """WE rules: 1 beyond 3s; 2 two of three beyond 2s (same side); 3 four of five beyond 1s; 4 eight in a row one side."""
    r = nelson_rules(x, mean, sigma, enabled=(1, 5, 6, 2), run9=8)
    return {"WE1": r[1], "WE2": r[5], "WE3": r[6], "WE4": r[2]}


RULE_TEXT = {1: "one point beyond 3 sigma", 2: "9 points in a row on one side of the mean", 3: "6 points steadily rising or falling",
             4: "14 points alternating up and down", 5: "2 of 3 points beyond 2 sigma (same side)",
             6: "4 of 5 points beyond 1 sigma (same side)", 7: "15 points in a row within 1 sigma",
             8: "8 points in a row beyond 1 sigma (either side)"}


def auto_comment(n_points, rules, min_points=20):
    """Draft text for under a control chart (analyst edits before saving)."""
    hit = {k: v for k, v in rules.items() if v}
    lines = []
    if n_points < min_points:
        lines.append("Only %d batches: control limits and rule checks are indicative." % n_points)
    if not hit:
        lines.append("No control-chart rule violations detected; the process appears to be in statistical control.")
        return lines
    for k, v in sorted(hit.items()):
        label = RULE_TEXT.get(k, str(k)) if isinstance(k, int) else str(k)
        lines.append("Rule %s (%s) signalled at batch position(s) %s." % (k, label, ", ".join(str(i + 1) for i in v)))
    lines.append("The process shows signs of being OUT of statistical control; investigate before relying on capability.")
    return lines


# ---- normality & transformation ------------------------------------------------------------
def anderson_darling(x):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3 or np.ptp(x) == 0:
        return None
    y = np.sort(x)
    f = np.clip(sps.norm.cdf((y - y.mean()) / y.std(ddof=1)), 1e-12, 1 - 1e-12)
    i = np.arange(1, n + 1)
    a2 = float(-n - np.sum((2 * i - 1) * (np.log(f) + np.log(1 - f[::-1]))) / n)
    a = a2 * (1 + 0.75 / n + 2.25 / n ** 2)
    if a >= 0.6:
        p = math.exp(1.2937 - 5.709 * a + 0.0186 * a * a)
    elif a >= 0.34:
        p = math.exp(0.9177 - 4.279 * a - 1.38 * a * a)
    elif a > 0.2:
        p = 1 - math.exp(-8.318 + 42.796 * a - 59.938 * a * a)
    else:
        p = 1 - math.exp(-13.436 + 101.14 * a - 223.73 * a * a)
    return {"stat": a2, "p": min(max(p, 0.0), 1.0)}


def normality(x, alpha=0.05):
    x = np.asarray(x, float)
    res = {"n": len(x), "alpha": alpha, "shapiro_p": None, "ad_p": None, "ad_stat": None, "normal": None}
    if len(x) < 3 or np.ptp(x) == 0:
        return res
    res["shapiro_p"] = float(sps.shapiro(x).pvalue)
    ad = anderson_darling(x)
    if ad:
        res["ad_p"], res["ad_stat"] = ad["p"], ad["stat"]
    res["normal"] = bool(res["shapiro_p"] >= alpha and (res["ad_p"] is None or res["ad_p"] >= alpha))
    return res


def transform(name, x, limits=()):
    """Apply 'none' | 'log' | 'sqrt' | 'boxcox' to data and to limits. Returns (x_t, limits_t, info)."""
    x = np.asarray(x, float)
    lims = [None if v is None else float(v) for v in limits]
    if name in (None, "none"):
        return x, lims, {"method": "none"}
    if name == "log":
        if (x <= 0).any():
            raise ValueError("Log transformation needs all values > 0")
        return np.log(x), [None if v is None else math.log(v) for v in lims], {"method": "log"}
    if name == "sqrt":
        if (x < 0).any():
            raise ValueError("Square root transformation needs all values >= 0")
        return np.sqrt(x), [None if v is None else math.sqrt(v) for v in lims], {"method": "sqrt"}
    if name == "boxcox":
        if (x <= 0).any():
            raise ValueError("Box-Cox transformation needs all values > 0")
        xt, lam = sps.boxcox(x)
        f = (lambda v: math.log(v)) if abs(lam) < 1e-9 else (lambda v: (v ** lam - 1) / lam)
        return xt, [None if v is None else f(v) for v in lims], {"method": "boxcox", "lambda": float(lam)}
    raise ValueError("Unknown transformation: %s" % name)


# ---- Cpk comments --------------------------------------------------------------------------
DEFAULT_CPK_BANDS = {
    "t1": 1.00, "t2": 1.33,
    "comments": [
        "Not capable; defects are actively being produced.",
        "Barely meeting specs (\u00b13\u03c3); little to no margin if the mean shifts.",
        "Marginal; needs centering or variation reduction.",
        "Standard industry minimum for ongoing production.",
    ],
}


def cpk_band(cpk, bands=None):
    """Return (index 0..3, comment). Value is rounded half-up to 2 decimals first, so 0.996 counts as 1.00."""
    bands = bands or DEFAULT_CPK_BANDS
    v = float(Decimal(repr(float(cpk))).quantize(Decimal("0.01"), rounding="ROUND_HALF_UP"))
    if v < bands["t1"]:
        i = 0
    elif v == bands["t1"]:
        i = 1
    elif v < bands["t2"]:
        i = 2
    else:
        i = 3
    return i, bands["comments"][i]
