#!/usr/bin/env python3
"""Offline replay of the correction history logs written by CorrProbe. Stdlib only. plan.md holds the measures
and the decision rule.

    replay.py --selftest
    replay.py positions OUT.tsv          (run from the repository root)
    replay.py analyse RAWDIR POSITIONS.tsv OUT.json
"""
import io
import json
import math
import random
import struct
import sys
from multiprocessing import Pool
from pathlib import Path

GRAIN = 256
NOT_EVAL = 99_000  # a score at or beyond this is a mate or tablebase score
EVALUATORS = ("classical", "empyrean")
TREES = ("P", "N")  # tree searched with the present rule / with correction history off
EXACT, LOWER, UPPER = 0, 1, 2
HEAD_R = struct.Struct(">BBBHHHhh")
HEAD_W = struct.Struct(">BBBi")
HEAD_P = struct.Struct(">H")
GATE_NAMES = ("rfp", "razor", "futility", "nmp")

VARIANTS = {
    "present": {},
    "colour": {"colour": True},
    "bounds": {"bounds": True},
    "quiet": {"quiet": True},
    "nomate": {"nomate": True},
    "decay256": {"decay": 256},
    "decay1024": {"decay": 1024},
    "decay4096": {"decay": 4096},
    "legit": {"bounds": True, "quiet": True, "nomate": True},
    "repair256": {"bounds": True, "quiet": True, "nomate": True, "decay": 256},
    "repair1024": {"bounds": True, "quiet": True, "nomate": True, "decay": 1024},
    "repair4096": {"bounds": True, "quiet": True, "nomate": True, "decay": 4096},
    "clamp16": {"clamp": 16},
    "clamp64": {"clamp": 64},
    "weight4": {"wdiv": 4},
}
NAMES = list(VARIANTS)
ALL = NAMES + ["none", "const"]


def tdiv(a, b):
    """Java integer division, which truncates toward zero. b is positive."""
    return a // b if a >= 0 else -(-a // b)


def make_variants():
    out = []
    for name in NAMES:
        v = VARIANTS[name]
        out.append((v.get("colour", False), v.get("bounds", False), v.get("quiet", False), v.get("nomate", False),
                    v.get("decay", 0), v.get("clamp", 32) * GRAIN, v.get("wdiv", 1), [0] * 8192))
    return out


def depth_bucket(d):
    return "1" if d <= 1 else "2" if d == 2 else "3-4" if d <= 4 else "5-7" if d <= 7 else "8+"


def bump(d, key, n=1):
    d[key] = d.get(key, 0) + n


class Entry:
    """Bookkeeping for one slot of the present table."""
    __slots__ = ("plus", "minus", "writes", "depth", "bound", "utag", "ckey", "saturated_once")

    def __init__(self):
        self.plus = self.minus = self.saturated_once = False
        self.writes = 0
        self.depth = self.bound = self.utag = self.ckey = None


def replay(data, samples, const_c, check):
    """data: log bytes. samples: {pos: {read index: judged score}}. const_c: the constant control in cp.
    check: 'P' requires present replay == logged correction, 'N' requires no logged correction.
    Returns {pos: metrics} and the present table statistics {pos: counters}."""
    result, stats = {}, {}
    i, end = 0, len(data)
    pos = -1
    n_all = len(ALL)
    i_none, i_const = ALL.index("none"), ALL.index("const")
    while i < end:
        tag = data[i]
        i += 1
        if tag == 80:  # P
            pos, = HEAD_P.unpack_from(data, i)
            i += HEAD_P.size
            variants = make_variants()
            present = variants[0][7]
            book = {}
            stack = {}
            index = 0
            wanted = samples.get(pos, {})
            m = result[pos] = {"m1": [[0.0, 0.0] for _ in ALL], "m1n": 0, "m1t": [0.0] * n_all, "m1tn": 0,
                               "abs_c": [0.0] * n_all, "m2": [0.0] * n_all, "m2n": 0,
                               "m2x": [[0.0, 0.0] for _ in ALL], "m2xn": 0}
            s = stats[pos] = {}
        elif tag == 82:  # R
            ply, flags, depth, ukey, ckey, utag, raw, corr = HEAD_R.unpack_from(data, i)
            i += HEAD_R.size
            side = (flags & 1) << 12
            u = side | ukey
            c_key = side | ckey
            cs = [tdiv(t[c_key if colour else u], GRAIN) for colour, _, _, _, _, _, _, t in variants]
            cs.append(0)
            cs.append(const_c)
            if check == "P":
                if cs[0] != corr - raw and -31_000 < raw < 31_000:
                    raise AssertionError(f"replay differs from the engine at position {pos} read {index}: "
                                         f"{cs[0]} != {corr - raw}")
            elif corr != raw:
                raise AssertionError(f"tree N carries a correction at position {pos} read {index}")
            stack[ply] = (raw, cs, u, ckey, utag)
            v = present[u]
            e = book.get(u)
            bump(s, "reads")
            if v == 0:
                bump(s, "read_zero")
                if e is None:
                    bump(s, "read_never_written")
            elif abs(v) >= 32 * GRAIN:
                bump(s, "read_saturated")
                if (v > 0 and e.minus) or (v < 0 and e.plus):
                    bump(s, "read_saturated_after_opposite_limit")
                bump(s, f"read_sat_by_writer d={depth_bucket(e.depth)} b={e.bound}")
            else:
                bump(s, "read_partial")
            if e is not None:
                if e.plus and e.minus:
                    bump(s, "read_from_entry_that_hit_both_limits")
                if e.utag != utag:
                    bump(s, "read_other_pawn_union")
                elif e.ckey != ckey:
                    bump(s, "read_same_union_other_colours")
            judged = wanted.get(index)
            if judged is not None:
                diff = judged - raw
                near = -200 <= diff <= 200
                m["m1n"] += 1
                m["m1tn"] += near
                for k in range(n_all):
                    err = diff - cs[k]
                    cell = m["m1"][k]
                    cell[0] += abs(err)
                    cell[1] += err
                    m["abs_c"][k] += abs(cs[k])
                    if near:
                        m["m1t"][k] += abs(err)
            index += 1
        elif tag == 87:  # W
            ply, flags, depth, score = HEAD_W.unpack_from(data, i)
            i += HEAD_W.size
            if not flags & 8:
                continue
            raw, cs, u, ckey, utag = stack[ply]
            bound = flags & 3
            noisy = flags & 4
            mate = score >= NOT_EVAL or score <= -NOT_EVAL
            if not mate:
                m["m2n"] += 1
                if bound == EXACT:
                    m["m2xn"] += 1
                for k in range(n_all):
                    err = score - raw - cs[k]
                    if bound == EXACT:
                        loss = abs(err)
                        cell = m["m2x"][k]
                        cell[0] += loss
                        cell[1] += err
                    elif bound == LOWER:
                        loss = err if err > 0 else 0
                    else:
                        loss = -err if err < 0 else 0
                    m["m2"][k] += loss
            error = score - raw
            weight = depth * 16
            if weight > GRAIN:
                weight = GRAIN
            legit = bound == EXACT or (bound == LOWER and error > 0) or (bound == UPPER and error < 0)
            quiet_ok = bound == UPPER or not noisy
            side = u & 4096
            before = present[u]
            for colour, need_bounds, need_quiet, need_nomate, decay, limit, wdiv, table in variants:
                if (need_bounds and not legit) or (need_quiet and not quiet_ok) or (need_nomate and mate):
                    continue
                key = side | ckey if colour else u
                w = weight // wdiv
                value = table[key]
                if decay:
                    value -= tdiv(value * w, decay)
                value += error * w
                table[key] = limit if value > limit else -limit if value < -limit else value
            after = present[u]
            e = book.get(u)
            if e is None:
                e = book[u] = Entry()
            e.writes += 1
            e.depth, e.bound, e.utag, e.ckey = depth, bound, utag, ckey
            bump(s, "writes")
            bump(s, f"writes_bound_{bound}")
            if mate:
                bump(s, "writes_mate")
            if bound == LOWER and error <= 0 or bound == UPPER and error >= 0:
                bump(s, "writes_without_direction")
            if noisy and bound != UPPER:
                bump(s, "writes_noisy_best")
            limit = 32 * GRAIN
            if abs(after) == limit and after != before:
                bump(s, f"to_limit d={depth_bucket(depth)} b={bound}{' mate' if mate else ''}")
                if (after > 0 and e.minus) or (after < 0 and e.plus):
                    bump(s, "limit_to_opposite_limit")
                if before == -after:
                    bump(s, "full_flip_in_one_write")
                if not e.saturated_once:
                    e.saturated_once = True
                    n = e.writes
                    bump(s, "first_limit_after " + ("1" if n == 1 else "2-3" if n <= 3 else "4-7" if n <= 7 else "8+"))
                if after > 0:
                    e.plus = True
                else:
                    e.minus = True
        else:
            raise ValueError(f"bad tag {tag} at byte {i - 1}")
    return result, stats


def read_tsv(path):
    return [line.split("\t") for line in Path(path).read_text().splitlines() if line]


def load_samples(path):
    """id, read index, depth, raw, fen, judged score, judge depth"""
    out = {}
    for f in read_tsv(path):
        score = int(f[5])
        if -NOT_EVAL < score < NOT_EVAL:
            out.setdefault(int(f[0]), {})[int(f[1])] = (score, int(f[3]))
    return out


def constant_control(samples, fit_ids):
    """The constant in cp that minimises the judged absolute error on the fit positions: their median residual."""
    residual = sorted(j - raw for pos in fit_ids for j, raw in samples.get(pos, {}).values())
    return max(-32, min(32, residual[len(residual) // 2]))


def analyse_one(job):
    raw_dir, evaluator, tree, const_c = job
    stem = Path(raw_dir) / f"{evaluator}-{tree}"
    samples = load_samples(f"{stem}.samples.judged.tsv")
    judged = {p: {i: j for i, (j, _) in d.items()} for p, d in samples.items()}
    metrics, stats = replay(Path(f"{stem}.bin").read_bytes(), judged, const_c, tree)
    return evaluator, tree, metrics, stats


def mean(xs):
    return sum(xs) / len(xs)


def paired(d, resamples):
    """Mean of per-position differences, 95% bootstrap interval over positions, and a two-sided sign test."""
    n = len(d)
    boot = sorted(sum([d[i] for i in idx]) / n for idx in resamples[n])
    down, up = sum(x < 0 for x in d), sum(x > 0 for x in d)
    return {"delta": mean(d), "lo": boot[int(0.025 * len(boot))], "hi": boot[int(0.975 * len(boot))],
            "better": down, "worse": up, "p": sign_p(down, up)}


def sign_p(a, b):
    n = a + b
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(a, b) + 1)) / 2 ** n)


def per_position(metrics, ids, measure):
    """{variant: {position: value}} for one measure."""
    out = {name: {} for name in ALL}
    for pos in ids:
        m = metrics.get(pos)
        if m is None:
            continue
        for k, name in enumerate(ALL):
            if measure == "m1" and m["m1n"]:
                out[name][pos] = m["m1"][k][0] / m["m1n"]
            elif measure == "m1_signed" and m["m1n"]:
                out[name][pos] = m["m1"][k][1] / m["m1n"]
            elif measure == "m1_near" and m["m1tn"]:
                out[name][pos] = m["m1t"][k] / m["m1tn"]
            elif measure == "abs_c" and m["m1n"]:
                out[name][pos] = m["abs_c"][k] / m["m1n"]
            elif measure == "m2" and m["m2n"]:
                out[name][pos] = m["m2"][k] / m["m2n"]
            elif measure == "m2_exact" and m["m2xn"]:
                out[name][pos] = m["m2x"][k][0] / m["m2xn"]
            elif measure == "m2_exact_signed" and m["m2xn"]:
                out[name][pos] = m["m2x"][k][1] / m["m2xn"]
    return out


def compare(values, v, w, resamples):
    keys = sorted(values[v])
    return paired([values[v][p] - values[w][p] for p in keys], resamples)


def flip_summary(raw_dir, evaluator):
    """Changed static decisions on tree P, judged by an independent search."""
    stem = Path(raw_dir) / f"{evaluator}-P"
    cells, net = {}, {}
    for f in read_tsv(f"{stem}.flips.judged.tsv"):
        pos, gate, direction, depth = int(f[0]), int(f[2]), int(f[3]), int(f[4])
        alpha, beta, judged = int(f[5]), int(f[6]), int(f[10])
        truth = judged >= beta if gate in (0, 3) else judged <= alpha
        better = truth == (direction == 0)
        cell = cells.setdefault((gate, direction), {})
        hit = cell.setdefault(pos, [0, 0])
        hit[0] += better
        hit[1] += 1
        if gate != 3:  # the null move gate only decides whether a verification search is tried
            net[pos] = net.get(pos, 0) + (1 if better else -1)
    seen, reads, eligible, improving = {}, 0, 0, 0
    for f in read_tsv(f"{stem}.runs.tsv"):
        pos = int(f[0])
        reads += int(f[1])
        eligible += int(f[2])
        improving += int(f[3])
        for s in range(8):
            seen[(pos, s // 2, s % 2)] = int(f[4 + s])
    table = {}
    for (gate, direction), cell in sorted(cells.items()):
        total = sum(seen[(pos, gate, direction)] for pos in cell)
        weighted = sum(seen[(pos, gate, direction)] * h / n for pos, (h, n) in cell.items()) / total
        table[f"{GATE_NAMES[gate]} {'added' if direction == 0 else 'removed'}"] = {
            "changed_per_1000_eligible_reads": 1000 * total / eligible,
            "judged": sum(n for _, n in cell.values()),
            "correction_right_share_weighted": weighted}
    up, down = sum(x > 0 for x in net.values()), sum(x < 0 for x in net.values())
    return {"eligible_reads": eligible, "reads": reads,
            "improving_changed_per_1000_eligible_reads": 1000 * improving / eligible,
            "gates": table, "positions_correction_better": up, "positions_correction_worse": down,
            "p": sign_p(up, down)}


def decide(res):
    """The rule of plan.md, applied to the held-out results."""
    def beats(v, w, ev):
        p = res[ev]["P"]["m1_delta"][v][w]
        n = res[ev]["N"]["m1_delta"][v][w]
        return p["delta"] <= -1.0 and p["hi"] < 0 and n["delta"] < 0

    chosen_decay, chosen_repair = res["chosen"]["decay"], res["chosen"]["repair"]
    order = ["nomate", "quiet", "bounds", chosen_decay, "colour", "legit", chosen_repair]  # simplest first
    qualify = [v for v in order if all(
        beats(v, "present", ev) and beats(v, "none", ev) and res[ev]["P"]["m2_delta_present"][v]["delta"] <= 1.0
        for ev in EVALUATORS)]
    present_beats_none = [beats("present", "none", ev) for ev in EVALUATORS]
    any_beats_none = any(beats(v, "none", ev) for v in ["present"] + order for ev in EVALUATORS)
    flips_favour = [f["positions_correction_better"] > f["positions_correction_worse"] and f["p"] < 0.01
                    for f in (res[ev]["flips"] for ev in EVALUATORS)]
    out = {"qualifying": qualify, "present_beats_none": present_beats_none,
           "flips_favour_correction": flips_favour}
    if qualify:
        score = {v: mean([res[ev]["P"]["m1_delta"][v]["present"]["delta"] for ev in EVALUATORS]) for v in qualify}
        pick = next(v for v in qualify if score[v] <= min(score.values()) + 0.5)
        if all(beats(pick, "const", ev) for ev in EVALUATORS):
            out["verdict"] = f"repair: {pick}"
        else:
            out["verdict"] = f"no repair: {pick} qualifies but does not beat a constant on both evaluators"
    elif not any_beats_none:
        out["verdict"] = ("no verdict: nothing beats no correction, but changed decisions favour the correction"
                          if any(flips_favour) else "removal candidate")
    elif all(present_beats_none):
        out["verdict"] = "benign: the present table beats no correction and no variant qualifies against it"
    else:
        out["verdict"] = "mixed: no candidate"
    return out


def analyse(raw_dir, positions_path, out_path):
    positions = read_tsv(positions_path)
    ids = {split: [int(f[0]) for f in positions if f[2] == split] for split in ("fit", "held")}
    kinds = {int(f[0]): f[1] for f in positions}
    consts = {ev: constant_control(load_samples(Path(raw_dir) / f"{ev}-P.samples.judged.tsv"), ids["fit"])
              for ev in EVALUATORS}
    jobs = [(raw_dir, ev, tree, consts[ev]) for ev in EVALUATORS for tree in TREES]
    with Pool(4) as pool:
        done = pool.map(analyse_one, jobs)
    data = {(ev, tree): (metrics, stats) for ev, tree, metrics, stats in done}

    rng = random.Random(1)
    resamples = {}
    res = {"const_cp": consts}
    fit_scores = {name: [] for name in ALL}
    for ev in EVALUATORS:
        fit = per_position(data[(ev, "P")][0], ids["fit"], "m1")
        for name in ALL:
            fit_scores[name].append(mean(list(fit[name].values())))
    res["fit_m1"] = {name: mean(v) for name, v in fit_scores.items()}
    res["chosen"] = {family: min((n for n in NAMES if n.startswith(family)), key=res["fit_m1"].get)
                     for family in ("decay", "repair")}

    for ev in EVALUATORS:
        res[ev] = {}
        for tree in TREES:
            metrics, stats = data[(ev, tree)]
            held = [p for p in ids["held"] if p in metrics]
            block = res[ev][tree] = {}
            for measure in ("m1", "m1_signed", "m1_near", "abs_c", "m2", "m2_exact", "m2_exact_signed"):
                values = per_position(metrics, held, measure)
                block[measure] = {name: mean(list(v.values())) for name, v in values.items()}
                block[measure + "_positions"] = len(values["none"])
                if measure in ("m1", "m1_near", "m2"):
                    n = len(values["none"])
                    if n not in resamples:
                        resamples[n] = [[rng.randrange(n) for _ in range(n)] for _ in range(4000)]
                if measure == "m1":
                    block["m1_delta"] = {v: {w: compare(values, v, w, resamples) for w in ("none", "present", "const")}
                                         for v in ALL}
                if measure == "m2":
                    block["m2_delta_present"] = {v: compare(values, v, "present", resamples) for v in ALL}
                    block["m2_delta_none"] = {v: compare(values, v, "none", resamples) for v in ALL}
            by_kind = {}
            for kind in sorted(set(kinds.values())):
                chosen = [p for p in held if kinds[p] == kind]
                values = per_position(metrics, chosen, "m1")
                by_kind[kind] = {name: mean(list(v.values())) for name, v in values.items() if v}
            block["m1_by_kind"] = by_kind
        # table state: present rule on its own tree, every position
        total, per_kind = {}, {}
        for pos, s in data[(ev, "P")][1].items():
            for key, n in s.items():
                bump(total, key, n)
                bump(per_kind.setdefault(kinds[pos], {}), key, n)
        res[ev]["table"] = total
        res[ev]["table_by_kind"] = per_kind
        res[ev]["flips"] = flip_summary(raw_dir, ev)
    res["decision"] = decide(res)
    Path(out_path).write_text(json.dumps(res, indent=1, sort_keys=True))
    report(res)


def report(res):
    print("decision:", json.dumps(res["decision"]))
    print("constant control (cp):", res["const_cp"], "chosen on fit:", res["chosen"])
    for ev in EVALUATORS:
        for tree in TREES:
            b = res[ev][tree]
            print(f"\n== {ev} tree {tree}: held-out positions {b['m1_positions']}")
            print("variant      M1     vs none [95% CI]        vs present [95% CI]     signed  near200 |c|    M2     M2exact")
            for v in ALL:
                d = b["m1_delta"][v]
                print(f"{v:11} {b['m1'][v]:6.1f} "
                      + " ".join(f"{d[w]['delta']:+6.2f} [{d[w]['lo']:+6.2f},{d[w]['hi']:+6.2f}]"
                                 for w in ("none", "present"))
                      + f" {b['m1_signed'][v]:+6.1f} {b['m1_near'][v]:6.1f} {b['abs_c'][v]:5.1f}"
                      + f" {b['m2'][v]:6.2f} {b['m2_exact'][v]:6.1f}")
        t = res[ev]["table"]
        print(f"\n{ev} table (tree P):", json.dumps(t, sort_keys=True))
        print(f"{ev} flips:", json.dumps(res[ev]["flips"]))


def positions(out_path):
    """128 positions from files in the repository, 32 per kind, 12 to fit and 20 held out per kind."""
    rng = random.Random(20261225)

    def pieces(fen):
        return sum(c.isalpha() for c in fen.split()[0])

    def fens(path):
        for line in Path(path).read_text().splitlines():
            if line and not line.startswith("#"):
                yield line

    openings = list(fens("docs/architecture/research/release-strength-sprt-v0.5.7-v0.6.0/openings-v1.epd"))
    def repaired(line):
        # Most rows lost the trailing empty count of rank 1 (investigation of 2026-12-03); the repair is to append it.
        f = line.split()[:6]
        squares = sum(int(c) if c.isdigit() else 1 for c in f[0].rsplit("/", 1)[1])
        if squares < 8:
            f[0] += str(8 - squares)
        return " ".join(f)

    played = [repaired(line) for line in fens("data/wdl-selfplay.epd")]
    middle = [f for f in played if 20 <= pieces(f) <= 28 and int(f.split()[5]) >= 12]
    end = [f for f in played if 6 <= pieces(f) <= 12]
    def four_fields(path):
        return [" ".join(line.split()[:4]) + " 0 1" for line in fens(path)]

    # The WAC file holds 20 positions; 12 short mates fill the tactical kind.
    tactical = four_fields("engine-core/src/test/resources/regression/wac.epd")
    tactical += rng.sample(four_fields("engine-core/src/test/resources/tactical/mate_2_3_50.epd"), 32 - len(tactical))
    rows = []
    for kind, pool in (("opening", openings), ("middlegame", middle), ("endgame", end), ("tactical", tactical)):
        for n, fen in enumerate(rng.sample(pool, 32)):
            rows.append(f"{len(rows)}\t{kind}\t{'fit' if n < 12 else 'held'}\t{fen}")
    Path(out_path).write_text("\n".join(rows) + "\n")
    print(len(rows), "positions")


def selftest():
    def record(tag, fmt, *values):
        return tag + fmt.pack(*values)

    def read(ply, raw, corr, key=5):
        return record(b"R", HEAD_R, ply, 0, 4, key, key, key, raw, corr)

    def write(ply, depth, score, bound=EXACT):
        return record(b"W", HEAD_W, ply, bound | 8, depth, score)

    assert tdiv(-257, 256) == -1 and tdiv(257, 256) == 1
    log = io.BytesIO()
    log.write(record(b"P", HEAD_P, 0))
    log.write(read(1, 0, 0) + write(1, 4, 130))              # one depth 4 write of 130 cp fills the entry
    log.write(read(1, 0, 32) + write(1, 1, 50, UPPER))       # fail low above the static value: no direction
    log.write(read(1, 0, 32) + write(1, 16, -600))           # crosses from one limit to the other
    log.write(read(1, 10, -22))
    metrics, stats = replay(log.getvalue(), {0: {1: 40, 3: -30}}, 7, "P")
    m, s = metrics[0], stats[0]
    k = ALL.index
    # sample at read 1: present c=32, none 0, const 7, judged 40, raw 0; read 3: present -32, raw 10, judged -30
    assert m["m1n"] == 2
    assert m["m1"][k("present")][0] == 8 + 8 and m["m1"][k("none")][0] == 40 + 40
    assert m["m1"][k("const")][0] == 33 + 47
    # decay 256 at weight 64: 130*64 = 8320, clamped to 8192 = 32 cp, the same as present after one write
    assert m["abs_c"][k("decay256")] / 2 > 0 and m["abs_c"][k("clamp16")] / 2 == 16
    assert s["full_flip_in_one_write"] == 1 and s["read_saturated"] == 3 and s["read_never_written"] == 1
    assert s["writes_without_direction"] == 1 and s["read_saturated_after_opposite_limit"] == 1
    assert m["m2n"] == 3 and m["m2"][k("none")] == 130 + 0 + 600  # the upper bound 50 allows a prediction of 0
    # the legitimate-bounds table skipped the fail low, so it holds the same value as present here
    one = io.BytesIO()
    one.write(record(b"P", HEAD_P, 0) + read(1, 0, 0) + write(1, 1, 50, UPPER) + read(1, 0, 3))
    metrics, _ = replay(one.getvalue(), {0: {1: 0}}, 0, "P")
    assert metrics[0]["abs_c"][k("bounds")] == 0 and metrics[0]["abs_c"][k("present")] == 3
    assert metrics[0]["abs_c"][k("legit")] == 0 and metrics[0]["abs_c"][k("decay1024")] == 3
    try:
        replay(record(b"P", HEAD_P, 0) + read(1, 0, 5), {}, 0, "P")
    except AssertionError:
        pass
    else:
        raise AssertionError("a logged correction that the replay cannot reproduce must fail")
    assert sign_p(0, 0) == 1.0 and sign_p(10, 0) < 0.01
    assert constant_control({1: {0: (50, 0), 1: (20, 10), 2: (-5, 0)}}, [1]) == 10
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif sys.argv[1] == "positions":
        positions(sys.argv[2])
    else:
        analyse(*sys.argv[2:5])
