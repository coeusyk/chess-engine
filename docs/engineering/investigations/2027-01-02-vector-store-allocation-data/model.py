"""The sum of class checks in applyFusedMoveDelta from the failures of its two inlined paths: 14 loads and 10 additions or subtractions (6 and 4 where only the quiet move is inlined).
python3 -I model.py EXPERIMENT..."""
import re, sys
LOAD, ARITHMETIC = {"dummyVector", "fromArray0Template", "fromArray"}, {"opKind", "lanewise", "lanewiseTemplate"}
ok = n = 0
for e in sys.argv[1:]:
    log = {l.split()[0]: [(int(a), int(s)) for a, s in re.findall(r"total (\d+), virtual calls \d+, stores (\d+)", l)] for l in open(f"{e}/total.txt")}
    for l in open(f"{e}/traps.txt"):
        run = l.split()[0]; hits = [(m.split(".")[-1], int(c)) for m, c in re.findall(r"class_check ([^@ ]+)@\d+ x(\d+)", l) if "Short256" not in m and "Int" not in m]
        load, add = (sum(c for m, c in hits if m in names) for names in (LOAD, ARITHMETIC))
        good = any(t in (14 * load + 10 * add, 6 * load + 4 * add) for t, _ in log[run]); ok += good; n += 1
        print(f"{run:28} loads {load:3}, additions {add:3}: 14 x {load} + 10 x {add} = {14 * load + 10 * add:4} | in the log {[t for t, _ in log[run]]}{'' if good else '  NOT EXPLAINED'}")
print("runs explained:", ok, "of", n)
