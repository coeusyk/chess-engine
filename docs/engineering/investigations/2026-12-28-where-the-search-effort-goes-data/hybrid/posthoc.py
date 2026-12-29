"""Post hoc rivals for reading C. Imports the loaders of saved_records.py, which prints its own tables first.

Usage: python3 -I posthoc.py <investigations folder>
"""
import contextlib
import io
import os
import runpy
import sys

with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "saved_records.py"))
rows, ids, N, ci, diff = g["rows"], g["ids"], g["N"], g["ci"], g["diff"]
base, mpv, g11, deeper, graded = g["base"], g["mpv"], g["g11"], g["deeper"], g["graded"]
net = [r["B256_move"] != r["N400_move"] for r in rows]
net100 = [r["B256_move"] != r["N100_move"] for r in rows]

selfd = [mpv[i]["move"] != base[i]["move"] for i in ids]
ks = sum(selfd)
print(f"self trigger selects {ks}, shares {sum(a and b for a, b in zip(selfd, net))} with net")
for name, v in deeper.items():
    print(f"  {name}: self {ci([x if m else 0.0 for x, m in zip(v, selfd)])}; "
          f"self minus random {ci([x * (m - ks / N) for x, m in zip(v, selfd)])}; "
          f"net minus self {ci([x * (a - b) for x, a, b in zip(v, net, selfd)])}")

print("\nreading B with an interval: (N400 over N100) minus room(N400,B1M), per position")
for gr in ("sf19", "sf12"):
    print(f"  {gr}: {ci([diff(r, 'N400', 'N100', gr) - x for r, x in zip(rows, g['rooms']['N400', 'B1M', gr])])}")

print("\nequal-budget reading: the network with four times the evaluations against the hybrid")
for a, b in (("N400", "D100"), ("D100", "N100")):
    print(f"  {a} over {b}: " + " | ".join(f"{gr} {ci([diff(r, a, b, gr) for r in rows])}" for gr in ("sf19", "sf12")))

k = sum(net)
print("\nat equal counts (net thinned at random to the self count) net minus self, per position")
for name, v in deeper.items():
    print(f"  {name}: {ci([x * (a * ks / k - b) for x, a, b in zip(v, net, selfd)])}")

# value of net-selected positions under B1M, split by what the deeper search did
print("\nnet-selected positions, B1M against B256, per position of 962")
kinds = {"to the network's move": lambda r: r["B1M_move"] == r["N400_move"],
         "to a third move": lambda r: r["B1M_move"] not in (r["N400_move"], r["B256_move"]),
         "base move kept": lambda r: r["B1M_move"] == r["B256_move"]}
for label, f in kinds.items():
    mask = [m and f(r) for m, r in zip(net, rows)]
    print(f"  {label:22} n {sum(mask):3d} " + " | ".join(
        f"{gr} {sum(diff(r, 'B1M', 'B256', gr) for r, m in zip(rows, mask) if m) / N:+.4f}" for gr in ("sf19", "sf12")))

print("\nD100 (root price) against net100-triggered B1M, same network output, per position")
for gr in ("sf19", "sf12"):
    v = [diff(r, "D100", "B256", gr) - (diff(r, "B1M", "B256", gr) if m else 0.0) for r, m in zip(rows, net100)]
    print(f"  {gr}: {ci(v)}")
print("D400 against net-triggered B1M")
for gr in ("sf19", "sf12"):
    v = [diff(r, "D400", "B256", gr) - (diff(r, "B1M", "B256", gr) if m else 0.0) for r, m in zip(rows, net)]
    print(f"  {gr}: {ci(v)}")
print("net-triggered B1M against N400, the network alone")
for gr in ("sf19", "sf12"):
    v = [diff(r, "B1M", "N400", gr) if m else diff(r, "B256", "N400", gr) for r, m in zip(rows, net)]
    print(f"  {gr}: {ci(v)}")

# Stockfish 11 on B1M pairs, where it graded both moves
v, have, missing = [], 0, 0
for i, r in zip(ids, rows):
    a, b = r["B1M_move"], r["B256_move"]
    if a == b:
        v.append(0.0)
    elif (i, a) in g11 and (i, b) in g11:
        v.append(graded(g11, i, a) - graded(g11, i, b))
        have += 1
    else:
        v.append(None)
        missing += 1
keep = [n for n in range(N) if v[n] is not None]
print(f"\nsf11 on B1M against B256: {have} changed pairs graded, {missing} not graded and left out")
print(f"  all    {ci([v[n] for n in keep])}")
print(f"  net    {ci([v[n] if net[n] else 0.0 for n in keep])}")
print(f"  agreed {ci([0.0 if net[n] else v[n] for n in keep])}")
