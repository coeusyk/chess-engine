"""Check of the simulator's hard limit and partial root rule against the real search (Classical).

Usage: python3 check_sim.py <data dir> write    writes <data dir>/hard.in (id, fen, budget) for 200 positions
       python3 check_sim.py <data dir> compare  compares <data dir>/hard.out (harness/Hard.java) with the simulator
"""
import sys

from analysis import load, sim

K = 2000.0  # any clock constant will do, the budget only has to fall inside the logged searches


def main(data, mode):
    ps = load(data, "classical")[:200]
    budgets = {p.id: max(1000, int(p.hard_ms * K * (0.3 + (i % 8) * 0.2))) for i, p in enumerate(ps)}
    budgets = {k: min(v, 900_000) for k, v in budgets.items()}
    if mode == "write":
        with open(f"{data}/hard.in", "w") as out:
            for p in ps:
                out.write(f"{p.id}\t{p.fen}\t{budgets[p.id]}\n")
        return
    real = dict(line.split() for line in open(f"{data}/hard.out") if line.startswith("classical-"))
    wrong, partial = [], 0
    for p in ps:
        # No soft limit and no stability: only the hard limit ends the simulated search, at exactly the budget.
        move, _, depth, censored = sim(p, budgets[p.id] / p.hard_ms, c=1e9, c_hard=1.0, stab=False)
        done = max((d for d, cum, *_ in p.depths if cum <= budgets[p.id]), default=0)
        partial += depth > done
        if move != real[p.id]:
            wrong.append((p.id, budgets[p.id], move, real[p.id], censored))
    print(f"{len(ps)} positions, {partial} decided by a partial root result, {len(wrong)} moves differ")
    for row in wrong[:10]:
        print("  ", row)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
