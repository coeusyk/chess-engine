"""Correction made after the held out half was seen: the fit grid with the clamp of TimeManager.setStabilityScale.

Usage: PYTHONDONTWRITEBYTECODE=1 python3 correction.py <raw data dir>   run from this folder
Writes fit-grid-clamped.tsv. Only when another cell is chosen than the registered one, it also evaluates the held out
half with that cell and writes heldout-clamped.tsv in the format of heldout.tsv.
"""
import sys

import analysis
from analysis import EVALS, GRID, Half, calibrate, load, mean, sim

REGISTERED = (0.7, 0.6, 6)


def main(raw):
    analysis.SCALE_CLAMP = (0.4, 2.0)
    held_sets, results = {}, {rule: {} for rule in GRID}
    with open("fit-grid-clamped.tsv", "w") as grid:
        grid.write("evaluator\tk\tthreshold\tfactor\tmin_depth\tsaving\tchanged_E\tchanged_U\tchanged_S\n")
        for ev in EVALS:
            ps = load(raw, ev)
            fit = [p for p in ps if int(p.id.split("-")[1]) % 2 == 0]
            k = calibrate(fit)
            held_sets[ev] = ([p for p in ps if int(p.id.split("-")[1]) % 2 == 1], k)
            half = Half(fit, k, ("U", "S"))
            for rule in GRID:
                e = results[rule][ev] = half.evaluate(rule)
                grid.write(f"{ev}\t{k!r}\t{rule[0]}\t{rule[1]}\t{rule[2]}\t{e['saving']!r}\t{mean(e['E'])!r}\t"
                           f"{mean(e['U'])!r}\t{mean(e['S'])!r}\n")
    scored = [(min(100 * (min(mean(e["U"]), mean(e["S"])) - mean(e["E"])) for e in es.values()), rule)
              for rule, es in results.items() if min(e["saving"] for e in es.values()) >= 0.05]
    margin, cell = max(scored, key=lambda x: x[0])
    print(f"clamped grid: chosen cell T={cell[0]} F={cell[1]} D={cell[2]} (fit margin {margin:+.2f})")
    if cell[:2] == REGISTERED[:2]:
        print("same threshold and factor as registered: the held out half is not evaluated again")
        return
    with open("heldout-clamped.tsv", "w") as out:
        out.write("evaluator\tid\tused_current\tused_E\tref\tmove_E\tmove_U\tmove_S\tmove_1m\t"
                  "changed_current\tchanged_E\tchanged_U\tchanged_S\tchanged_Ssoft\n")
        for ev in EVALS:
            held, k = held_sets[ev]
            half = Half(held, k)
            e = half.evaluate(cell)
            for i, p in enumerate(held):
                row = [ev, p.id, sim(p, k)[1], sim(p, k, rule=cell)[1], half.ref[i], e["moves"][i], e["movesU"][i],
                       e["movesS"][i], p.final, int(half.cur_changed[i]), int(e["E"][i]), repr(e["U"][i]),
                       repr(e["S"][i]), repr(e["Ssoft"][i])]
                out.write("\t".join(map(str, row)) + "\n")
    print("another cell: run check.py for the held out decision with it")


if __name__ == "__main__":
    main(sys.argv[1])
