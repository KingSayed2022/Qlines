"""End-to-end demo with dummy data: template -> filled workbook -> inspect -> processed Excel + Word report.
Usage:  python run_demo.py [output_folder]"""
import os
import sys
from qualilens import sample, template, process, report, export_xlsx, export_docx
from qualilens.store import Store


def main(out):
    os.makedirs(out, exist_ok=True)
    store = Store(os.path.join(out, "qualilens_demo.db"))
    for t in sample.LIBRARY:
        store.save_test(t)
    product = sample.product()
    store.save_product(product)
    lib = dict((t["name"], t) for t in store.list_tests())
    blank = os.path.join(out, "1_blank_template.xlsx")
    template.build_template(product, lib, blank)
    filled = os.path.join(out, "2_filled_sample.xlsx")
    template.build_template(product, lib, filled)
    sample.fill_template(filled, product, sample.dataset())
    data = template.read_filled(filled, product)
    P = process.inspect(product, lib, data, treatment="exclude")
    charts = report.make_charts(P, product, lib, {"rule_set": "nelson"})
    xl = export_xlsx.write_processed(P, product, lib, os.path.join(out, "3_processed_output.xlsx"),
                                     charts=[(c["title"], c["png"]) for c in charts], user=store.user)
    wd = export_docx.write_docx(P, product, lib, os.path.join(out, "4_APQR_report.docx"), charts=charts, user=store.user)
    print("Flags:", P.counts)
    print("Graphs made:", len(charts))
    for p in (blank, filled, xl, wd):
        print(" ", p)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "demo_output")
