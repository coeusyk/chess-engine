#!/usr/bin/env python3
"""Follow-up of the correction history study: index controls. plan2.md holds the measure and the rule.
Needs replay.py of the first study beside it or one folder up. Stdlib only.

    controls.py --selftest
    controls.py positions FIRST_POSITIONS.tsv OUT.tsv          (run from the repository root)
    controls.py analyse RAWDIR POSITIONS.tsv OUTDIR
    controls.py export1 RAWDIR POSITIONS.tsv RESULTS.json OUTDIR   (compact tables of the first study)
    controls.py flips RAWDIR OUTDIR                                (its changed decisions only, part of export1)
"""
import io
import json
import mmap
import random
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path += [str(HERE), str(HERE.parent)]
import replay as r  # noqa: E402

VARIANTS = ("none", "present", "global", "shuffled", "shuffled-written", "const")
CONST_CP = 32  # frozen from the first study
LIMIT = 32 * r.GRAIN
NEAR = 200


def positions(first_path, out_path):
    rng = random.Random(20261226)
    used = {f[3] for f in r.read_tsv(first_path)}

    def pieces(fen):
        return sum(c.isalpha() for c in fen.split()[0])

    def fens(path):
        return [line for line in Path(path).read_text().splitlines() if line and not line.startswith("#")]

    def six(line):
        f = line.split()[:6]
        squares = sum(int(c) if c.isdigit() else 1 for c in f[0].rsplit("/", 1)[1])
        if squares < 8:  # rank 1 lost its trailing empty count, see plan.md amendment 1
            f[0] += str(8 - squares)
        return " ".join(f)

    def four(path):
        return [" ".join(line.split()[:4]) + " 0 1" for line in fens(path)]

    def fresh(pool):
        return [f for f in dict.fromkeys(pool) if f not in used]

    openings = fens("docs/architecture/research/release-strength-sprt-v0.5.7-v0.6.0/openings-v1.epd")
    played = [six(line) for line in fens("data/wdl-selfplay.epd")]
    short = fresh(four("engine-core/src/test/resources/tactical/mate_2_3_50.epd"))
    used.update(short)
    longer = fresh(six(line) if len(line.split()) >= 6 else " ".join(line.split()[:4]) + " 0 1" for line in fens(
        "docs/engineering/investigations/2026-12-19-empyrean-1-rfp-interventions-data/b2/mates-1001-1500.fens"))
    kinds = (("opening", rng.sample(fresh(openings), 160)),
             ("middlegame", rng.sample(fresh(f for f in played if 20 <= pieces(f) <= 28 and int(f.split()[5]) >= 12), 160)),
             ("endgame", rng.sample(fresh(f for f in played if 6 <= pieces(f) <= 12), 160)),
             ("tactical", short + rng.sample(longer, 160 - len(short))))
    rows = []
    for kind, chosen in kinds:
        for fen in chosen:
            rows.append(f"{len(rows)}\t{kind}\ttest\t{fen}")
    Path(out_path).write_text("\n".join(rows) + "\n")
    first = {f[3] for f in r.read_tsv(first_path)}
    assert not first & {row.split("\t")[3] for row in rows}
    print(len(rows), "positions, short mates", len(short))


def replay(data, samples, check):
    """samples: {pos: {read index: judged score}}. Returns {pos: metrics} and {pos: capped-read counts}."""
    result, stats = {}, {}
    i, end, pos = 0, len(data), -1
    while i < end:
        tag = data[i]
        i += 1
        if tag == 80:  # P
            pos, = r.HEAD_P.unpack_from(data, i)
            i += r.HEAD_P.size
            table, glob = [0] * 8192, [0, 0]
            written, keys = set(), ([], [])
            stack, index = {}, 0
            rng = random.Random(20261226 + pos)
            wanted = samples.get(pos, {})
            # per subset (near, all): count, then per variant [abs error, signed error, abs correction]
            m = result[pos] = {s: [0, [[0, 0, 0] for _ in VARIANTS]] for s in ("near", "all")}
            s = stats[pos] = [[0, 0, 0], [0, 0, 0]]  # per side: reads, at +limit, at -limit
        elif tag == 82:  # R
            ply, flags, depth, ukey, ckey, utag, raw, corr = r.HEAD_R.unpack_from(data, i)
            i += r.HEAD_R.size
            side = flags & 1
            u = side << 12 | ukey
            value = table[u]
            present = r.tdiv(value, r.GRAIN)
            if check == "P":
                if present != corr - raw and -31_000 < raw < 31_000:
                    raise AssertionError(f"replay differs from the engine at position {pos} read {index}")
            elif corr != raw:
                raise AssertionError(f"tree N carries a correction at position {pos} read {index}")
            stack[ply] = (raw, u, side)
            s[side][0] += 1
            if value == LIMIT:
                s[side][1] += 1
            elif value == -LIMIT:
                s[side][2] += 1
            judged = wanted.get(index)
            if judged is not None:
                others = keys[side]
                n = len(others) - (u in written)
                shuffled = 0
                if n > 0:
                    pick = others[rng.randrange(n)]
                    if pick == u:
                        pick = others[-1]
                    shuffled = r.tdiv(table[pick], r.GRAIN)
                cs = (0, present, r.tdiv(glob[side], r.GRAIN), shuffled, shuffled if u in written else 0, CONST_CP)
                diff = judged - raw
                for name in ("near", "all"):
                    if name == "near" and not -NEAR <= diff <= NEAR:
                        continue
                    cell = m[name]
                    cell[0] += 1
                    for c, sums in zip(cs, cell[1]):
                        sums[0] += abs(diff - c)
                        sums[1] += diff - c
                        sums[2] += abs(c)
            index += 1
        elif tag == 87:  # W
            ply, flags, depth, score = r.HEAD_W.unpack_from(data, i)
            i += r.HEAD_W.size
            if not flags & 8:
                continue
            raw, u, side = stack[ply]
            step = (score - raw) * min(r.GRAIN, depth * 16)
            table[u] = max(-LIMIT, min(LIMIT, table[u] + step))
            glob[side] = max(-LIMIT, min(LIMIT, glob[side] + step))
            if u not in written:
                written.add(u)
                keys[side].append(u)
        else:
            raise ValueError(f"bad tag {tag} at byte {i - 1}")
    return result, stats


def analyse_one(job):
    raw_dir, evaluator, tree = job
    stem = Path(raw_dir) / f"{evaluator}-{tree}"
    samples = r.load_samples(f"{stem}.samples.judged.tsv")
    judged = {p: {i: j for i, (j, _) in d.items()} for p, d in samples.items()}
    with open(f"{stem}.bin", "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        metrics, stats = replay(data, judged, tree)  # mapped, because four logs of 800 MB do not fit in memory
    return evaluator, tree, metrics, stats


def analyse(raw_dir, positions_path, out_dir):
    kinds = {int(f[0]): f[1] for f in r.read_tsv(positions_path)}
    jobs = [(raw_dir, ev, tree) for ev in r.EVALUATORS for tree in r.TREES]
    with Pool(4) as pool:
        done = pool.map(analyse_one, jobs)
    header = ["evaluator", "tree", "position", "kind", "subset", "reads"]
    header += [f"{v}:{what}" for v in VARIANTS for what in ("abs", "signed", "corr")]
    rows, table = ["\t".join(header)], ["evaluator\tkind\tside\treads\tat_plus_32\tat_minus_32"]
    for ev, tree, metrics, stats in done:
        for pos in sorted(metrics):
            for subset in ("near", "all"):
                count, sums = metrics[pos][subset]
                if count:
                    rows.append("\t".join(map(str, [ev, tree, pos, kinds[pos], subset, count]
                                              + [x for cell in sums for x in cell])))
        if tree == "P":
            total = {}
            for pos, sides in stats.items():
                for side, counts in enumerate(sides):
                    cell = total.setdefault((kinds[pos], side), [0, 0, 0])
                    for k in range(3):
                        cell[k] += counts[k]
            for (kind, side), cell in sorted(total.items()):
                table.append("\t".join(map(str, [ev, kind, "white" if side == 0 else "black"] + cell)))
    out = Path(out_dir)
    (out / "study2-positions.tsv").write_text("\n".join(rows) + "\n")
    (out / "study2-table.tsv").write_text("\n".join(table) + "\n")


def export1(raw_dir, positions_path, results_path, out_dir):
    """Per position M1 sums of the first study, its table counts and its judged changed decisions."""
    kinds = {int(f[0]): (f[1], f[2]) for f in r.read_tsv(positions_path)}
    res = json.loads(Path(results_path).read_text())
    jobs = [(raw_dir, ev, tree, res["const_cp"][ev]) for ev in r.EVALUATORS for tree in r.TREES]
    with Pool(4) as pool:
        done = pool.map(r.analyse_one, jobs)
    rows = ["\t".join(["evaluator", "tree", "position", "kind", "split", "reads"] + r.ALL + ["outcomes"]
                      + [f"m2:{v}" for v in r.ALL])]
    for ev, tree, metrics, _ in done:
        for pos in sorted(metrics):
            m = metrics[pos]
            if m["m1n"]:
                rows.append("\t".join(map(str, [ev, tree, pos, *kinds[pos], m["m1n"]]
                                          + [int(cell[0]) for cell in m["m1"]]
                                          + [m["m2n"]] + [int(x) for x in m["m2"]])))
    table = ["evaluator\tcounter\tcount"]
    flips = ["evaluator\tdecision\tchanged_per_1000_eligible_reads\tjudged\tcorrection_right_share"]
    for ev in r.EVALUATORS:
        table += [f"{ev}\t{k}\t{v}" for k, v in sorted(res[ev]["table"].items())]
        for name, g in res[ev]["flips"]["gates"].items():
            flips.append(f"{ev}\t{name}\t{g['changed_per_1000_eligible_reads']:.3f}\t{g['judged']}\t"
                         f"{g['correction_right_share_weighted']:.4f}")
    out = Path(out_dir)
    (out / "study1-positions.tsv").write_text("\n".join(rows) + "\n")
    (out / "study1-table.tsv").write_text("\n".join(table) + "\n")
    (out / "study1-decisions.tsv").write_text("\n".join(flips) + "\n")
    export_flips(raw_dir, out_dir)


def export_flips(raw_dir, out_dir):
    """The judged changed decisions of the first study without their FENs, and the counts that weight them."""
    flips = ["evaluator\tposition\tgate\tdirection\tdepth\talpha\tbeta\traw\tcorrected\tjudged"]
    runs = ["\t".join(["evaluator", "position", "reads", "eligible_reads", "improving_changed"]
                      + [f"{g}:{d}" for g in r.GATE_NAMES for d in ("added", "removed")])]
    for ev in r.EVALUATORS:
        for f in r.read_tsv(Path(raw_dir) / f"{ev}-P.flips.judged.tsv"):
            flips.append("\t".join([ev, f[0], r.GATE_NAMES[int(f[2])], "added" if f[3] == "0" else "removed",
                                    *f[4:9], f[10]]))
        for f in r.read_tsv(Path(raw_dir) / f"{ev}-P.runs.tsv"):
            runs.append("\t".join([ev, *f[:12]]))
    out = Path(out_dir)
    (out / "study1-flips.tsv").write_text("\n".join(flips) + "\n")
    (out / "study1-runs.tsv").write_text("\n".join(runs) + "\n")


def selftest():
    def read(raw, corr, key, side=0):
        return b"R" + r.HEAD_R.pack(1, side, 4, key, key, key, raw, corr)

    def write(score, depth=4):
        return b"W" + r.HEAD_W.pack(1, 8, depth, score)

    log = io.BytesIO()
    log.write(b"P" + r.HEAD_P.pack(0))
    log.write(read(0, 0, 5) + write(130))     # key 5 at +32
    log.write(read(0, 0, 9) + write(-130))    # key 9 at -32; global went to its limit and back by 8320, so -128 units
    log.write(read(10, 42, 5))                # read 2: present +32, other key -32
    log.write(read(10, 10, 7))                # read 3: never written: present 0, shuffled another key's entry
    log.write(read(0, 0, 5, side=1))          # read 4: the other side has no written key
    metrics, stats = replay(log.getvalue(), {0: {2: 20, 3: 500, 4: 0}}, "P")
    count, sums = metrics[0]["near"]
    k = VARIANTS.index
    assert count == 2 and metrics[0]["all"][0] == 3
    # read 2: diff 10, corrections none 0, present 32, global 0 (-128 units), shuffled -32 (key 9), const 32
    # read 4: diff 0 on the unwritten other side, only the constant is non-zero; read 3 (diff 490) is outside near
    assert sums[k("present")] == [22 + 0, -22 + 0, 32 + 0]
    assert sums[k("shuffled")] == [42 + 0, 42 + 0, 32 + 0]
    assert sums[k("global")] == [10, 10, 0] and sums[k("const")][0] == 22 + 32
    total = metrics[0]["all"][1]
    assert total[k("shuffled")][2] == 32 + 32 and total[k("shuffled-written")][2] == 32
    assert stats[0] == [[4, 1, 0], [1, 0, 0]]
    print("selftest ok")


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "--selftest":
        selftest()
    elif command == "positions":
        positions(*sys.argv[2:4])
    elif command == "analyse":
        analyse(*sys.argv[2:5])
    elif command == "flips":
        export_flips(*sys.argv[2:4])
    else:
        export1(*sys.argv[2:6])
