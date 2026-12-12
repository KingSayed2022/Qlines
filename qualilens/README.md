# QualiLens APQR (prototype)

Every batch, in perspective.
Developed by MAHABOOB SUBHANI SAYED, Senior Pharmaceutical Professional.

## What exists in this build (engine, no screens yet)
| Module | Purpose |
|---|---|
| `rounding.py` | half-up Decimal rounding, reporting decimals (<1.0 -> 2, >=1.0 -> 1, or fixed) |
| `spec.py` | NMT / NLT / range / text specs -> USL, LSL, decimals of the limit |
| `codes.py` | BDRL, BQL, BDL, ND, N/A, `<x`, HH:MM, dates (spelling variants mapped) |
| `evaluate.py` | OOS / OOT / below-limit / data-error / review, judged at the limit's decimals |
| `stats.py` | Min/Max/Mean/SD, Cpl/Cpu/Cpk (sigma within = MRbar/1.128), I-MR, Nelson + Western Electric, Shapiro-Wilk, Anderson-Darling, Box-Cox/log/sqrt, Cpk comments |
| `store.py` | SQLite: test library, vendors, products (versions inside), settings, audit trail, no hard deletes |
| `template.py` | blank Excel template per product (sheet per stage + Manufacturing) and reader for the filled file |
| `process.py` | inspection: per-cell flags, per-version statistics, censored-value choice |
| `charts.py`, `report.py` | Minitab-style thin-line charts with text under the graph; "Generate All" |
| `export_xlsx.py`, `export_docx.py` | processed Excel (summary rows + Cpl/Cpu/Cpk) and Word report |

## Run
```
pip install -r requirements.txt
python -m unittest discover -s tests
python run_demo.py demo_output
```
Next build step: the PyQt5 screens (splash, four tabs, bottom banner).
