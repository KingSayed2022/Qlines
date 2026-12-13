"""Sample test library, product master and batch data used by tests and the demo (all dummy values)."""
import random

LIBRARY = [
    {"name": "Assay (HPLC)", "unit": "%", "result_type": "number", "rounding": {"mode": "fixed", "places": 1}, "ql": "", "disregard": "", "dl": "",
     "graphs": ["Line chart", "Histogram", "I-MR chart"], "stats": "Cpk", "group": ""},
    {"name": "Imp-A", "unit": "%", "result_type": "number", "rounding": {"mode": "auto"}, "ql": "0.03", "disregard": "0.05", "dl": "0.01",
     "graphs": ["Time series (multiple)", "Histogram", "I-MR chart"], "stats": "Cpu", "group": "HPLC related substances"},
    {"name": "Imp-B", "unit": "%", "result_type": "number", "rounding": {"mode": "auto"}, "ql": "0.03", "disregard": "0.05", "dl": "0.01",
     "graphs": ["Time series (multiple)", "Histogram"], "stats": "Cpu", "group": "HPLC related substances"},
    {"name": "Imp-F", "unit": "%", "result_type": "number", "rounding": {"mode": "auto"}, "ql": "0.03", "disregard": "0.05", "dl": "0.01",
     "graphs": ["Time series (multiple)"], "stats": "Cpu", "group": "HPLC related substances"},
    {"name": "Water content (KF)", "unit": "%", "result_type": "number", "rounding": {"mode": "fixed", "places": 1}, "ql": "", "disregard": "", "dl": "",
     "graphs": ["Line chart"], "stats": "Cpk", "group": ""},
    {"name": "Specific optical rotation", "unit": "\u00b0", "result_type": "number", "rounding": {"mode": "fixed", "places": 1}, "ql": "", "disregard": "", "dl": "",
     "graphs": ["Line chart"], "stats": "Cpk", "group": ""},
    {"name": "Appearance", "unit": "", "result_type": "text", "rounding": {"mode": "auto"}, "ql": "", "disregard": "", "dl": "",
     "graphs": [], "stats": "", "group": ""},
]


def product():
    return {
        "code": "PRD-001", "name": "Sample Product", "iupac": "[IUPAC name]", "version": "1.0", "master_type": "production",
        "stages": [
            {"name": "KSM-1", "kind": "KSM", "spec_ref": "KSM1-SPC-007",
             "vendors": ["[Vendor A]", "[Vendor B]"],
             "versions": [
                 {"version": "V2", "effective": "2026-07-01", "items": [
                     {"test": "Assay (HPLC)", "spec": "NLT 98.0", "oot": "NLT 98.6"},
                     {"test": "Imp-A", "spec": "NMT 0.50", "oot": "NMT 0.35"},
                     {"test": "Imp-F", "spec": "NMT 0.15", "oot": "NMT 0.10"},
                     {"test": "Water content (KF)", "spec": "NMT 1.0", "oot": "NMT 0.8"},
                     {"test": "Appearance", "spec": "Complies", "oot": ""}]},
                 {"version": "V1", "effective": "2026-01-01", "items": [
                     {"test": "Assay (HPLC)", "spec": "NLT 97.5", "oot": "NLT 98.2"},
                     {"test": "Imp-A", "spec": "NMT 0.60", "oot": "NMT 0.40"},
                     {"test": "Water content (KF)", "spec": "NMT 1.0", "oot": "NMT 0.8"},
                     {"test": "Appearance", "spec": "Complies", "oot": ""}]}]},
            {"name": "API", "kind": "API", "spec_ref": "API-SPC-001", "vendors": [],
             "versions": [{"version": "V1", "effective": "2026-01-01", "items": [
                 {"test": "Assay (HPLC)", "spec": "NLT 98.0", "oot": "NLT 98.8"},
                 {"test": "Imp-A", "spec": "NMT 0.50", "oot": "NMT 0.35"},
                 {"test": "Imp-B", "spec": "NMT 0.30", "oot": "NMT 0.20"},
                 {"test": "Specific optical rotation", "spec": "+12.0 to +14.0", "oot": "+12.4 to +13.6"}]}]},
        ],
        "mfg": {"bpcr_ref": "BPCR-INT1-021", "stages": [
            {"name": "Stage 2", "versions": [
                {"version": "V2", "effective": "2026-07-01", "params": [
                    {"step": 1, "operation": "Charge solvent and raw material", "name": "Quantity", "unit": "Kg", "type": "number", "range": "100 - 110", "cpp": True},
                    {"step": 2, "operation": "Heat reaction mass", "name": "Temperature", "unit": "\u00b0C", "type": "number", "range": "60 - 65", "cpp": True},
                    {"step": 3, "operation": "Stir", "name": "Time", "unit": "HH:MM", "type": "time", "range": "02:00 - 03:00", "cpp": True},
                    {"step": 5, "operation": "Filtration start", "name": "Date", "unit": "DD/MM/YYYY", "type": "date", "range": "", "cpp": False}]},
                {"version": "V1", "effective": "2026-01-01", "params": [
                    {"step": 1, "operation": "Charge solvent and raw material", "name": "Quantity", "unit": "Kg", "type": "number", "range": "100 - 115", "cpp": True},
                    {"step": 2, "operation": "Heat reaction mass", "name": "Temperature", "unit": "\u00b0C", "type": "number", "range": "60 - 70", "cpp": True},
                    {"step": 5, "operation": "Filtration start", "name": "Date", "unit": "DD/MM/YYYY", "type": "date", "range": "", "cpp": False}]}]}]},
    }


def dataset(n=24, seed=7):
    """Return a Dataset-like dict as the Excel reader would: batches with stage results and mfg values (raw strings)."""
    rnd = random.Random(seed)
    batches = []
    for i in range(n):
        b = "B%03d" % (i + 1)
        v = "V1" if i < 8 else "V2"
        ksm = {"spec_version": v, "vendor": "[Vendor A]" if i % 3 else "[Vendor B]", "vendor_lot": "L%04d" % (100 + i), "results": {
            "Assay (HPLC)": "%.1f" % rnd.gauss(99.2, 0.3),
            "Imp-A": "%.3f" % abs(rnd.gauss(0.22, 0.05)),
            "Water content (KF)": "%.2f" % abs(rnd.gauss(0.5, 0.1)),
            "Appearance": "Complies"}}
        if v == "V2":
            ksm["results"]["Imp-F"] = "ND" if i % 5 == 0 else "%.3f" % abs(rnd.gauss(0.05, 0.02))
        if i == 12:
            ksm["results"]["Imp-A"] = "BQL"
        if i == 15:
            ksm["results"]["Imp-A"] = "0.62"          # OOS on V2
        if i == 17:
            ksm["results"]["Imp-A"] = "0.41"          # OOT on V2
        api = {"spec_version": "V1", "vendor": "", "vendor_lot": "", "results": {
            "Assay (HPLC)": "%.1f" % rnd.gauss(99.3, 0.25),
            "Imp-A": "%.2f" % abs(rnd.gauss(0.2, 0.05)),
            "Imp-B": "ND" if i % 4 == 0 else "%.2f" % abs(rnd.gauss(0.1, 0.03)),
            "Specific optical rotation": "+%.1f" % rnd.gauss(13.0, 0.25)}}
        mv = "V1" if i < 8 else "V2"
        temp = rnd.gauss(62.5, 0.9) if mv == "V2" else rnd.gauss(63, 1.5)
        mfg = {"bpcr_version": mv, "values": {
            "Stage 2|1|Quantity": "%.1f" % rnd.gauss(105, 1.5),
            "Stage 2|2|Temperature": "%.1f" % temp,
            "Stage 2|5|Date": "%02d/%02d/2026" % (1 + i % 28, 1 + i // 28 + 2)}}
        if mv == "V2":
            mfg["values"]["Stage 2|3|Time"] = "02:%02d" % rnd.randint(5, 55)
        if i == 20:
            mfg["values"]["Stage 2|2|Temperature"] = "67.5"   # OOR on V2
        batches.append({"batch": b, "stages": {"KSM-1": ksm, "API": api}, "mfg": mfg})
    return {"product": "PRD-001", "batches": batches}


def fill_template(path, product, data):
    """Simulate a user filling a downloaded template (used by tests and the demo)."""
    import json
    from openpyxl import load_workbook
    wb = load_workbook(path)
    meta = json.loads(wb["_qualilens"]["A1"].value)
    for sm in meta["stages"]:
        ws = wb[sm["sheet"]]
        cm = sm["cols"]
        r = sm["data_start"]
        for b in data["batches"]:
            sd = b["stages"].get(sm["stage"])
            if not sd:
                continue
            ws.cell(row=r, column=cm["batch"], value=b["batch"])
            ws.cell(row=r, column=cm["spec_version"], value=sd["spec_version"])
            if "vendor" in cm:
                ws.cell(row=r, column=cm["vendor"], value=sd["vendor"]); ws.cell(row=r, column=cm["vendor_lot"], value=sd["vendor_lot"])
            for t, v in sd["results"].items():
                if t in cm["tests"]:
                    ws.cell(row=r, column=cm["tests"][t], value=v)
            r += 1
    mm = meta.get("mfg")
    if mm:
        ws = wb[mm["sheet"]]
        r = mm["data_start"]
        for b in data["batches"]:
            md = b.get("mfg")
            if not md:
                continue
            ws.cell(row=r, column=1, value=b["batch"]); ws.cell(row=r, column=2, value=md["bpcr_version"])
            for k, v in md["values"].items():
                if k in mm["cols"]:
                    ws.cell(row=r, column=mm["cols"][k], value=v)
            r += 1
    wb.save(path)
