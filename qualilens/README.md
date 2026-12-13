# QualiLens APQR (prototype)

Every batch, in perspective.
Developed by MAHABOOB SUBHANI SAYED, Senior Pharmaceutical Professional.

## What exists in this build (v0.2: engine + Windows screens)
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
## Screens (PyQt5)
`main.py` starts the program: splash with photo -> four tabs (Test Library, Product Master, Upload & Check, Stats & Graphs),
bottom banner on every screen. `File > Load sample data` adds a dummy library and product to try things out.

## Build the Windows 7 program
* On GitHub: Actions > "Build QualiLens for Windows 7" > Run workflow; download the artifact `QualiLens-Windows7`.
* On a PC: install Python 3.8.10 (64-bit), run `build.bat` in this folder; result in `dist\QualiLens\`.
Windows 7 needs Service Pack 1 and update KB2999226 (Universal C Runtime).
