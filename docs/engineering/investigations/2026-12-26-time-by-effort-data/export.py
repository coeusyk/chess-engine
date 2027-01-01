"""Writes the committed tables from the raw logs (not committed).

Usage: PYTHONDONTWRITEBYTECODE=1 python3 export.py <raw data dir>   run from this folder
Writes positions.tsv, fit-grid.tsv, heldout.tsv and static-loss.tsv here.
"""
import sys

from analysis import EVALS, GRID, Half, calibrate, load, mean, sim

CELL = (0.7, 0.6, 6)  # chosen on the fit half; check.py chooses it again from fit-grid.tsv


def main(raw):
    with open("positions.tsv", "w") as positions, open("fit-grid.tsv", "w") as grid, open("heldout.tsv", "w") as held_out:
        positions.write("evaluator\tid\tgame\tply\tmove_number\tremaining_ms\tpgn_ms\tpgn_depth\tfen\n")
        grid.write("evaluator\tk\tthreshold\tfactor\tmin_depth\tsaving\tchanged_E\tchanged_U\tchanged_S\n")
        held_out.write("evaluator\tid\tused_current\tused_E\tref\tmove_E\tmove_U\tmove_S\tmove_1m\t"
                       "changed_current\tchanged_E\tchanged_U\tchanged_S\tchanged_Ssoft\n")
        for ev in EVALS:
            fens = dict(line.rstrip("\n").split("\t") for line in open(f"{raw}/{ev}.pos.tsv"))
            for line in open(f"{raw}/{ev}.meta.tsv"):
                f = line.rstrip("\n").split("\t")
                positions.write("\t".join([ev, *f, fens[f[0]]]) + "\n")
            ps = load(raw, ev)
            fit = [p for p in ps if int(p.id.split("-")[1]) % 2 == 0]
            held = [p for p in ps if int(p.id.split("-")[1]) % 2 == 1]
            k = calibrate(fit)
            half = Half(fit, k, ("U", "S"))
            for rule in GRID:
                e = half.evaluate(rule)
                grid.write(f"{ev}\t{k!r}\t{rule[0]}\t{rule[1]}\t{rule[2]}\t{e['saving']!r}\t{mean(e['E'])!r}\t"
                           f"{mean(e['U'])!r}\t{mean(e['S'])!r}\n")
            half = Half(held, k)
            e = half.evaluate(CELL)
            for i, p in enumerate(held):
                row = [ev, p.id, sim(p, k)[1], sim(p, k, rule=CELL)[1], half.ref[i], e["moves"][i], e["movesU"][i],
                       e["movesS"][i], p.final, int(half.cur_changed[i]), int(e["E"][i]), repr(e["U"][i]),
                       repr(e["S"][i]), repr(e["Ssoft"][i])]
                held_out.write("\t".join(map(str, row)) + "\n")

    value = {}
    for ev in EVALS:
        for line in open(f"{raw}/child.{ev}.out"):
            key, _, score = line.split("\t")[:3]
            pid, move = key.split(":")
            value[pid, move] = max(-1000, min(1000, -int(score)))
    with open("static-loss.tsv", "w") as out:
        out.write("evaluator\tid\tarm\tref\tmove\tvalue_ref_cp\tvalue_move_cp\n")
        for line in open(f"{raw}/child.map.tsv"):
            ev, pid, m, ref, e_move, u_move, s_move = line.rstrip("\n").split("\t")
            for arm, move in (("E", e_move), ("U", u_move), ("S", s_move)):
                if move == m and move != ref:
                    out.write(f"{ev}\t{pid}\t{arm}\t{ref}\t{move}\t{value[pid, ref]}\t{value[pid, move]}\n")


if __name__ == "__main__":
    main(sys.argv[1])
