"""Counts, from the saved records, the 2b results that counted as found with a mate longer than the label.

    python -I strict_recount.py RECORDS_DIR CLASSES_TSV

RECORDS_DIR holds the files of records.zip. CLASSES_TSV is the registered suite's classes.tsv from
2026-12-19-empyrean-1-tactical-policy-data. Category 2 and the short mates are taken exactly as policy_effect.py
takes them. Added after the independent review of 2026-12-20; it changes no record.
"""
import importlib.util
import sys
from pathlib import Path

import chess


def load_policy_effect():
    spec = importlib.util.spec_from_file_location("policy_effect", Path(__file__).with_name("policy_effect.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def count(pe, records_dir, name, classical, network, classes):
    cl, c = pe.records(str(records_dir / classical)), pe.records(str(records_dir / network))
    kinds = {}
    if classes:
        for line in list(open(classes, encoding="utf-8"))[1:]:
            fields = line.rstrip("\n").split("\t")
            kinds[fields[0]] = fields[2]
    category2 = []
    for i in sorted(set(cl) & set(c)):
        fen = cl[i]["fen"]
        bad = (kinds.get(i) == "unreachable") if kinds else pe.unreachable(fen)
        if not (bad or not chess.Board(fen).is_valid()):
            category2.append(i)
    short = [i for i in category2 if cl[i].get("mate") and cl[i]["mate"] <= 3]
    for side, rows in (("classical", cl), ("network", c)):
        longer = [i for i in short if pe.found(rows[i]) and rows[i]["value"] > cl[i]["mate"]]
        over3 = [i for i in longer if rows[i]["value"] > 3]
        print(f"{name} {side}: {len(short)} short mates; found with a longer mate than the label {len(longer)}, "
              f"of which longer than 3 moves {len(over3)}")
        for i in longer:
            print(f"    {i}: label {cl[i]['mate']}, reported {rows[i]['value']}")


def main():
    records_dir, classes = Path(sys.argv[1]), sys.argv[2]
    pe = load_policy_effect()
    count(pe, records_dir, "registered", "registered-classical.jsonl", "reg-C.jsonl", classes)
    count(pe, records_dir, "further", "new-Classical.jsonl", "new-C.jsonl", None)


if __name__ == "__main__":
    main()
