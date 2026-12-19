"""The reverse futility exits of the target set S, one line each, from revision 3's classification rows.

Usage: python s_cuts.py POSID CLS_TSV S_PATHS_TSV
Prints: position, path, iteration, pass, depth, alpha, beta, network static evaluation, margin, clearance
(se - margin - beta), Classical's static evaluation, Classical's clearance.
"""
import csv
import sys

posid, cls, spaths = sys.argv[1:4]
paths = {l.split("\t")[0] for l in open(spaths) if l.strip()}
print("position\tpath\titeration\tpass\tdepth\talpha\tbeta\tnetwork_se\tmargin\tclearance\tclassical_se\tclassical_clearance")
for r in csv.DictReader(open(cls), delimiter="\t"):
    if r["path"] in paths and r["sf_mate"] == "1":
        print("\t".join([posid, r["path"], r["it"], r["pass"], r["depth"], r["alpha"], r["beta"], r["se"], r["margin"],
                         r["clear"], r["classical"], r["classical_clear"]]))
