"""python3 analyse.py match.pgn RESULTS_DIR OUT_DIR
Value of thinking time by stage from the probe rows, then the clock model: present rule, simple rules, best policy. See prereg.md."""
import glob
import json
import sys

import numpy as np

import games as G

N_T = 11  # budgets 2000 x 2^i reported nodes
BUDGET = [2000 * 2**i for i in range(N_T)]
EVS = ("classical", "nnue")
TCS = {"5+0.05": (5000, 50), "10+0.1": (10000, 100), "60+0.6": (60000, 600), "10+0": (10000, 0), "60+0": (60000, 0)}
SELECT = ("5+0.05", "10+0.1", "60+0.6")
K = 300
EDGES = np.geomspace(1, 300_000, 481)
CENTRES = np.concatenate([[1.0], np.sqrt(EDGES[1:] * EDGES[:-1]), [300_000.0]])
NB = len(CENTRES)
STRATUM = np.array([G.stratum(k) for k in range(K)])
ALPHAS = np.arange(0.05, 2.0001, 0.01)
RNG = np.random.default_rng(20261227)


def say(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- measurement


def expect(score, a):
    if a is None:
        w, d, _ = score["wdl"]
        return (w + d / 2) / 1000
    if "mate" in score:
        return 1.0 if score["mate"] > 0 else 0.0
    return 1 / (1 + np.exp(-a * score["cp"]))


def fit_logistic(rows):
    cp = np.array([r["best"]["cp"] for r in rows if "cp" in r["best"]], float)
    y = np.array([r["result"] for r in rows if "cp" in r["best"]], float)
    best = None
    for a in np.geomspace(3e-4, 0.05, 600):
        p = np.clip(1 / (1 + np.exp(-a * cp)), 1e-9, 1 - 1e-9)
        loss = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        if best is None or loss < best[0]:
            best = (loss, a)
    return best[1], best[0], len(cp)


def moves_at(entry):
    it = entry["it"]
    if not it:
        return [entry["bm"]] * N_T
    out = []
    for t in BUDGET:
        move = it[0][2]
        for _, n, m in it:
            if n > t:
                break
            move = m
        out.append(move)
    return out


def deltas(rows, ev, a):
    """rows x 10: expected points gained by the move at 2t over the move at t, NaN where the budget was not searched."""
    D = np.full((len(rows), N_T - 1), np.nan)
    changed = np.zeros((len(rows), N_T - 1))
    for n, r in enumerate(rows):
        m = moves_at(r["ev"][ev])
        e = [expect(r["moves"][x], a) for x in m]
        # A doubling counts only where the search covered it: a 1,000,000 call search completes its last iteration near
        # 200,000 reported nodes (covered to 128k = BUDGET[6]), a 4,000,000 call search near 700,000 (to 512k = BUDGET[8]).
        for i in range(8 if r["deep"] else 6):
            D[n, i] = e[i + 1] - e[i]
            changed[n, i] = m[i + 1] != m[i]
    return D, changed


def cells(D, strata, w):
    """Weighted sum and count of D per stratum and doubling."""
    onehot = np.eye(6)[strata] * w[:, None]
    mask = ~np.isnan(D)
    N = onehot.T @ mask
    S = onehot.T @ np.where(mask, D, 0.0)
    return S / np.maximum(N, 1e-12), N


def separable(V, N, alpha=None):
    """v(s, i) = g[s] * 2^(-alpha i), least squares weighted by the counts."""
    alphas = ALPHAS if alpha is None else np.array([alpha])
    q = 2.0 ** (-alphas[:, None] * np.arange(N_T - 1))  # alphas x doublings
    g = (q @ (N * V).T) / (q**2 @ N.T)  # alphas x strata
    sse = np.array([np.sum(N * (V - g[j][:, None] * q[j]) ** 2) for j in range(len(alphas))])
    j = int(np.argmin(sse))
    return float(alphas[j]), np.maximum(g[j], 0.0)


def loss_sep(alpha, g, nps):
    """strata x time bins: expected points lost for a move that used that time."""
    x = np.maximum(np.log2(CENTRES[None, :] * nps[:, None] / BUDGET[0]), -2.0)
    return g[:, None] * 2.0 ** (-alpha * x) / (1 - 2.0**-alpha)


def loss_iso(V, N, alpha, g, nps):
    tail = g[:, None] * 2.0 ** (-alpha * np.arange(N_T - 1))
    v = np.maximum(np.where(N > 0, V, tail), 0.0)
    total = np.concatenate([np.zeros((6, 1)), np.cumsum(v, axis=1)], axis=1)  # gain from the first budget to budget i
    x = np.maximum(np.log2(CENTRES[None, :] * nps[:, None] / BUDGET[0]), -2.0)
    out = np.empty((6, NB))
    for s in range(6):
        y = np.interp(x[s], np.arange(N_T), total[s])
        y = np.where(x[s] < 0, x[s] * v[s, 0], y)
        beyond = x[s] > N_T - 1
        t = g[s] * 2.0 ** (-alpha * (N_T - 1)) / (1 - 2.0**-alpha)
        y = np.where(beyond, total[s, -1] + t * (1 - 2.0 ** (-alpha * (x[s] - (N_T - 1)))), y)
        out[s] = -y
    return out


def node_speed(rows):
    """Reported nodes a millisecond of the match host, cold table: nodes to the recorded depth / recorded time."""
    out = np.zeros(6)
    count = []
    for s in range(6):
        v, censored = [], 0
        for r in rows:
            it = r["ev"]["nnue"]["it"]
            if r["s"] != s or r["t"] < 20 or not it:
                continue
            hit = [n for d, n, _ in it if d == r["depth"]]
            if hit:
                v.append(hit[0] / r["t"])
            elif r["depth"] > it[-1][0]:  # the recorded depth needs more cold nodes than the probe searched
                v.append(np.inf)
                censored += 1
        out[s] = np.median(v)
        count.append((len(v), censored, float(out[s])))
    return out, count


# ---------------------------------------------------------------- clock model


def clock_stats(games):
    """Per stratum factor quantiles and survival, plus lag."""
    f = [[] for _ in range(6)]
    over, at_hard = [], []
    alive = np.zeros(K)
    end = []
    for g in games:
        side_moves = [0, 0]
        black = g["fen"].split()[1] == "b"
        first = int(g["fen"].split()[5])
        for ply, m in enumerate(g["moves"]):
            half = ply + black
            j = side_moves[half % 2]
            side_moves[half % 2] += 1
            if j < K:
                alive[j] += 1
            if not m["timed"]:
                continue
            f[G.stratum(m["k"])].append(m["t"] / m["soft"])
            over.append(m["t"] - m["hard"])
            if m["t"] >= m["hard"]:
                at_hard.append(m["t"] - m["hard"])
        last = [None, None]
        for ply, m in enumerate(g["moves"]):
            last[(ply + black) % 2] = m["r"] - m["t"] + G.INC
        end += [x for x in last if x is not None]
    n = 2 * len(games)
    q = (np.arange(20) + 0.5) / 20
    allf = np.concatenate([np.array(x) for x in f])
    return dict(
        fq=np.array([np.quantile(x, q) for x in f]),
        S=alive / n,
        lag=float(np.median(at_hard)) if at_hard else 5.0,
        lagmax=max(10.0, float(np.max(over))),
        f999=float(np.quantile(allf, 0.999)),
        over_q=[float(x) for x in np.quantile(over, [0.99, 0.999, 1.0])],
        at_hard=len(at_hard) / len(over),
        f_mean=[float(np.mean(x)) for x in f],
        f_q=[[round(float(v), 2) for v in np.quantile(x, [0.1, 0.5, 0.9])] for x in f],
        end_left=float(np.median(end)),
    )


def lengths(S):
    stretched = np.array([S[k // 2] for k in range(K)])
    return {"match": S, "double": stretched, "150": (np.arange(K) < 150).astype(float), "250": (np.arange(K) < 250).astype(float)}


def vlimits(r, soft):
    soft = np.trunc(soft)
    hard = np.minimum(np.floor(r / 3), soft * 2) - G.OVER
    soft_l = np.maximum(soft, 50)
    hard_l = np.maximum(hard, soft_l + 50)
    cap = np.maximum(1, np.floor((r - G.OVER) / 2))
    return np.minimum(soft_l, cap), np.minimum(hard_l, cap)


def present(r, inc, k):
    return np.floor(r / max(15, min(40, 50 - k))) + inc * 3 // 4 - G.OVER


def rule_r1(D, f):
    return lambda r, inc, k: np.floor(r / D) + int(f * inc) - G.OVER


def rule_r2(c):
    def soft(r, inc, k):
        left = np.maximum(1.0, r + 49 * inc - 52 * G.OVER)
        opt = np.minimum(0.0029869 + 0.00033554 * np.log10(np.maximum(r, 1) / 1000), 0.004905)
        share = np.clip(np.minimum(0.0121431 + (2 * k + 2.94693) ** 0.461073 * opt, 0.213035 * r / left), 0, None)
        return c * share * left

    return soft


def rule_r3(M, lo):
    return lambda r, inc, k: np.floor(r / max(lo, min(40, M - k))) + inc * 3 // 4 - G.OVER


FAMILIES = {
    "R1 full increment": (1, {f"D={D}": rule_r1(D, 1.0) for D in range(10, 61, 2)}),
    "R1 three quarters": (1, {f"D={D}": rule_r1(D, 0.75) for D in range(10, 61, 2)}),
    "R2 stockfish form": (1, {f"c={c / 10:.1f}": rule_r2(c / 10) for c in range(6, 31)}),
    "R3 present form": (2, {f"M={M},lo={lo}": rule_r3(M, lo) for M in range(30, 81, 5) for lo in (*range(6, 31, 2), 15)}),
}


def grid_for(base, inc):
    return np.unique(np.concatenate([np.linspace(0, 40 * max(inc, 50), 500), np.linspace(0, 1.2 * base + 30 * inc, 1500)]))


def deposit(p, grid, r2, mass):
    lo = np.clip(np.searchsorted(grid, r2, side="right") - 1, 0, len(grid) - 2)
    w = np.clip((r2 - grid[lo]) / (grid[lo + 1] - grid[lo]), 0, 1)
    p += np.bincount(lo.ravel(), (mass * (1 - w)).ravel(), len(grid))
    p += np.bincount(lo.ravel() + 1, (mass * w).ravel(), len(grid))


def forward(soft_fn, tc, st, table=None):
    """Occupancy of (move, time used) of a rule, conditional on the game reaching the move."""
    base, inc = TCS[tc]
    grid = grid_for(base, inc)
    p = np.zeros(len(grid))
    deposit(p, grid, np.array([float(base)]), np.array([1.0]))
    M = np.zeros((K, NB))
    clock, flag, low = np.zeros(K + 1), np.zeros(K), np.zeros(K)
    fq = st["fq"]
    for k in range(K):
        nz = np.nonzero(p > 1e-10)[0]
        r, mass = grid[nz], p[nz]
        clock[k] = float(mass @ r / mass.sum())
        low[k] = mass[r < 100].sum()
        wanted = soft_fn(r, inc, k) if table is None else np.interp(r, table[0], table[1][k])
        soft, hard = vlimits(r, wanted)
        used = np.minimum(fq[STRATUM[k]][None, :] * soft[:, None], hard[:, None] + st["lag"])
        m = np.repeat(mass[:, None] / 20, 20, axis=1)
        flag[k] = m[used > r[:, None]].sum()
        M[k] = np.bincount(np.searchsorted(EDGES, used).ravel(), m.ravel(), NB)
        p = np.zeros(len(grid))
        deposit(p, grid, np.maximum(r[:, None] - used, 0) + inc, m)
    clock[K] = clock[K - 1]
    return M, clock, flag, low


def occupancy(M, S):
    """strata x time bins, weighted by survival."""
    A = np.zeros((6, NB))
    np.add.at(A, STRATUM, M * S[:, None])
    return A


def reserve(soft_fn, tc, st):
    """Worst case, every move at the hard limit plus the 99th percentile excess: first move that loses on time, or None."""
    base, inc = TCS[tc]
    r = float(base)
    for k in range(500):
        _, hard = vlimits(np.array([r]), soft_fn(np.array([r]), inc, k))
        used = hard[0] + st["over_q"][0]
        if r - used < 0:
            return k
        r = r - used + inc
    return None


def reserve_ok(first, p0_first, inc):
    if first is None:
        return True
    return inc == 0 and p0_first is not None and first >= p0_first


def best_policy(tc, st, S, L):
    """Backward induction over (move, clock): soft limit per state."""
    base, inc = TCS[tc]
    grid = grid_for(base, inc)[::2]
    actions = np.geomspace(15, 0.4 * (base + 20 * inc), 56)
    V = np.zeros(len(grid))
    policy = np.zeros((K, len(grid)))
    r = grid[:, None]
    for k in range(K - 1, -1, -1):
        go = S[k + 1] / S[k] if k + 1 < K and S[k] > 0 else 0.0
        s = STRATUM[k]
        soft, hard = vlimits(r, actions[None, :])
        used = np.minimum(st["fq"][s][None, None, :] * soft[:, :, None], hard[:, :, None] + st["lag"])
        after = np.maximum(r[:, :, None] - used, 0) + inc
        value = -L[s][np.searchsorted(EDGES, used)] + go * np.interp(after, grid, V) - 0.5 * (used > r[:, :, None])
        value = value.mean(axis=2)
        j = np.argmax(value, axis=1)
        V = value[np.arange(len(grid)), j]
        policy[k] = actions[j]
    return grid, policy


# ---------------------------------------------------------------- run


def main(pgn, results, out):
    games = G.load(pgn)
    rows = [json.loads(line) for f in sorted(glob.glob(results + "/**/*.jsonl", recursive=True)) for line in open(f)]
    rows.sort(key=lambda r: r["i"])
    say("positions", len(rows), "games in the PGN", len(games), "deep", sum(r["deep"] for r in rows))
    a, ll, n = fit_logistic(rows)
    say("logistic a = %.5f (cp for 0.75 expected: %.0f), log loss %.4f on %d positions" % (a, np.log(3) / a, ll, n))
    nps, npsn = node_speed(rows)
    say("node speed per stratum, reported nodes per ms:", [int(x) for x in nps], npsn)
    last = {ev: [r["ev"][ev]["it"][-1][1] for r in rows if r["ev"][ev]["it"] and not r["deep"]] for ev in EVS}
    say("last completed iteration, nodes, quantiles 10/50/90:", {ev: [int(x) for x in np.quantile(v, [0.1, 0.5, 0.9])] for ev, v in last.items()})
    say("share of non-deep searches ending below 512k:", {ev: round(float(np.mean(np.array(v) < 512_000)), 3) for ev, v in last.items()})

    strata = np.array([r["s"] for r in rows])
    half = np.array([r["half"] for r in rows])
    game = np.array([r["game"] for r in rows])
    result = dict(logistic_a=float(a), nps=nps.tolist(), positions=len(rows), curves={}, families={}, chosen=None)
    data = {}
    for ev in EVS:
        for conv, aa in (("cp", a), ("wdl", None)):
            data[ev, conv] = deltas(rows, ev, aa)
        D, changed = data[ev, "cp"]
        V, N = cells(D, strata, np.ones(len(rows)))
        alpha, g = separable(V, N)
        boots = []
        ugame, inv = np.unique(game, return_inverse=True)
        for _ in range(1000):
            w = np.bincount(RNG.integers(0, len(ugame), len(ugame)), minlength=len(ugame))[inv].astype(float)
            Vb, Nb = cells(D, strata, w)
            al, gb = separable(Vb, Nb)
            boots.append((al, gb, (w @ np.nan_to_num(D)) / np.maximum(w @ (~np.isnan(D)), 1)))
        al_q = np.quantile([b[0] for b in boots], [0.025, 0.975])
        g_q = np.quantile([b[1] for b in boots], [0.025, 0.975], axis=0)
        pooled_q = np.quantile([b[2] for b in boots], [0.025, 0.975], axis=0)
        pooled = np.nanmean(D, axis=0)
        chg = [float(np.mean(changed[:, i][~np.isnan(D[:, i])])) for i in range(N_T - 1)]
        result["curves"][ev] = dict(
            alpha=alpha, alpha_ci=al_q.tolist(), g=g.tolist(), g_ci=g_q.tolist(), pooled=pooled.tolist(), pooled_ci=pooled_q.tolist(),
            cells=V.tolist(), counts=N.tolist(), changed=chg)
        say(f"\n== {ev}: value of a doubling, expected points x 1000")
        say("from nodes " + "".join(f"{BUDGET[i] // 1000:>8}k" for i in range(N_T - 1)))
        for s in range(6):
            say("stratum %d  " % s + "".join(f"{1000 * V[s, i]:9.2f}" for i in range(N_T - 1)))
        say("pooled     " + "".join(f"{1000 * x:9.2f}" for x in pooled))
        say("pooled lo  " + "".join(f"{1000 * x:9.2f}" for x in pooled_q[0]))
        say("pooled hi  " + "".join(f"{1000 * x:9.2f}" for x in pooled_q[1]))
        say("moves changed " + " ".join(f"{x:.2f}" for x in chg))
        say("alpha %.2f [%.2f, %.2f]" % (alpha, *al_q))
        say("scale by stratum x1000 (first doubling 2k to 4k):", [round(1000 * float(x), 2) for x in g])
        say("  low ", [round(1000 * float(x), 2) for x in g_q[0]])
        say("  high", [round(1000 * float(x), 2) for x in g_q[1]])
        say("value of a doubling at 32k nodes by stratum x1000:", [round(1000 * float(x) * 2 ** (-alpha * 4), 2) for x in g])

    st = {h: clock_stats([x for x in games if x["pair"] % 2 == h]) for h in (0, 1)}
    S = {h: lengths(st[h]["S"]) for h in (0, 1)}
    for h in (0, 1):
        s = st[h]
        say("\nclock stats half", "AB"[h], "lag typical %.0f max %.0f, excess over hard 99/99.9/100 %s, share at hard %.3f, f999 %.2f" % (
            s["lag"], s["lagmax"], s["over_q"], s["at_hard"], s["f999"]))
        say("f = used/soft, 10/50/90 by stratum:", s["f_q"], "mean", [round(x, 2) for x in s["f_mean"]], "clock left at end, median ms %.0f" % s["end_left"])
        say("S(k) at 0,20,40,60,80,100,150:", [round(float(s["S"][k]), 3) for k in (0, 20, 40, 60, 80, 100, 150)])
    result["clock_stats"] = {("A", "B")[h]: {k: v for k, v in st[h].items() if k not in ("fq", "S")} for h in (0, 1)}

    def variants(ev, h):
        """name -> loss table, from the weight positions of half h."""
        idx = half == h
        D, _ = data[ev, "cp"]
        V, N = cells(D[idx], strata[idx], np.ones(idx.sum()))
        alpha, g = separable(V, N)
        lo_al, hi_al = result["curves"][ev]["alpha_ci"]
        # corner profiles: each half's scales moved by the relative bounds of the whole sample
        c = result["curves"][ev]
        rel_lo = np.array(c["g_ci"][0]) / np.maximum(c["g"], 1e-12)
        rel_hi = np.array(c["g_ci"][1]) / np.maximum(c["g"], 1e-12)
        early = np.arange(6) < 3
        out = {"main": loss_sep(alpha, g, nps), "iso": loss_iso(V, N, alpha, g, nps),
               "pooled": loss_sep(alpha, np.full(6, float(g @ N.sum(axis=1) / N.sum())), nps)}
        for name, al in (("alpha low", lo_al), ("alpha high", hi_al)):
            al2, g2 = separable(V, N, al)
            out[name] = loss_sep(al2, g2, nps)
        out["early low late high"] = loss_sep(alpha, g * np.where(early, rel_lo, rel_hi), nps)
        out["early high late low"] = loss_sep(alpha, g * np.where(early, rel_hi, rel_lo), nps)
        out["node speed halved"] = loss_sep(alpha, g, nps / 2)
        out["node speed doubled"] = loss_sep(alpha, g, nps * 2)
        Dw, _ = data[ev, "wdl"]
        Vw, Nw = cells(Dw[idx], strata[idx], np.ones(idx.sum()))
        alw, gw = separable(Vw, Nw)
        out["reference wdl"] = loss_sep(alw, gw, nps)
        return out

    L = {(ev, h): variants(ev, h) for ev in EVS for h in (0, 1)}
    cache = {}

    def occ(key, fn, tc, h, table=None):
        if (key, tc, h) not in cache:
            M, clock, flag, low = forward(fn, tc, st[h], table)
            cache[key, tc, h] = ({n: occupancy(M, s) for n, s in S[h].items()}, clock, flag, M, low)
        return cache[key, tc, h]

    def value(A, table):
        return -float(np.sum(A * table))

    p0_occ = {(tc, h): occ("P0", present, tc, h) for tc in TCS for h in (0, 1)}

    def doubling_elo(table, h, length="match"):
        return 695 * (value(p0_occ["10+0.1", h][0][length], table) - value(p0_occ["5+0.05", h][0][length], table))

    def gain(key, tc, h, ev, variant="main", length="match"):
        """(raw Elo, doubling equivalent Elo) of a simulated rule over the present one."""
        table = L[ev, h][variant]
        raw = 695 * (value(cache[key, tc, h][0][length], table) - value(p0_occ[tc, h][0][length], table))
        return raw, raw / doubling_elo(table, h, length) * 123

    say("\n== model: Elo of doubling base and increment under the present rule (measured elsewhere: 123)")
    for ev in EVS:
        for h in (0, 1):
            say(ev, "half", "AB"[h], {v: round(doubling_elo(L[ev, h][v], h)) for v in L[ev, h]})
    result["model_doubling_elo"] = {f"{ev} {'AB'[h]}": {v: doubling_elo(L[ev, h][v], h) for v in L[ev, h]} for ev in EVS for h in (0, 1)}
    say("P0 model clock at end by half:", [round(float(np.sum(-np.diff(np.append(st[h]["S"], 0)) * p0_occ["5+0.05", h][1][1:]) / st[h]["S"][0])) for h in (0, 1)],
        "match median:", [round(st[h]["end_left"]) for h in (0, 1)])

    # ---- choose on half A
    p0_first = {(tc, h): reserve(present, tc, st[h]) for tc in TCS for h in (0, 1)}
    say("present rule, first move breaking the reserve (worst case):", {tc: p0_first[tc, 0] for tc in TCS})
    chosen = {}
    for family, (nconst, members) in FAMILIES.items():
        best = None
        for name, fn in members.items():
            if not all(reserve_ok(reserve(fn, tc, st[0]), p0_first[tc, 0], TCS[tc][1]) for tc in TCS):
                continue
            key = f"{family}|{name}"
            for tc in SELECT:
                occ(key, fn, tc, 0)
            score = float(np.mean([min(gain(key, tc, 0, ev)) for tc in SELECT for ev in EVS]))
            if best is None or score > best[0]:
                best = (score, name, fn)
            for tc in SELECT:
                del cache[key, tc, 0]
        if best:
            chosen[family] = (nconst, best[1], best[2], best[0])
            say(f"half A best of {family}: {best[1]}  score {best[0]:.1f}")
        else:
            say(f"half A: no member of {family} keeps the reserve")

    # ---- best policy, designed on A and on B
    for h_design in (0, 1):
        for ev in EVS:
            for tc in SELECT:
                table = best_policy(tc, st[h_design], st[h_design]["S"], L[ev, h_design]["main"])
                for h_eval in ((1,) if h_design == 0 else (1,)):
                    key = f"BEST{'AB'[h_design]} {ev}"
                    cache.pop((key, tc, h_eval), None)
                    occ(key, None, tc, h_eval, table)
    say("\n== best policy over the present rule, Elo (raw / doubling equivalent), evaluated on half B")
    result["best"] = {}
    for h_design in (0, 1):
        for ev in EVS:
            for tc in SELECT:
                key = f"BEST{'AB'[h_design]} {ev}"
                raw, eq = gain(key, tc, 1, ev)
                result["best"][f"designed on {'AB'[h_design]} {ev} {tc}"] = [raw, eq]
                say(f"designed on {'AB'[h_design]}  {ev:9s} {tc:7s} raw {raw:6.1f}  equivalent {eq:6.1f}")

    # ---- report on half B
    for family, (nconst, name, fn, score) in chosen.items():
        key = f"{family}|{name}"
        for tc in TCS:
            occ(key, fn, tc, 1)
        entry = dict(constants=nconst, chosen=name, half_a_score=score, gains={}, reserve={tc: [reserve(fn, tc, st[1]), p0_first[tc, 1]] for tc in TCS})
        for ev in EVS:
            for tc in TCS:
                entry["gains"][f"{ev} {tc} main match"] = gain(key, tc, 1, ev)
                for length in ("double", "150", "250"):
                    entry["gains"][f"{ev} {tc} main {length}"] = gain(key, tc, 1, ev, "main", length)
                for variant in L[ev, 1]:
                    entry["gains"][f"{ev} {tc} {variant} match"] = gain(key, tc, 1, ev, variant)
        entry["flag_probability"] = {tc: [float(np.sum(cache[k_, tc, 1][2] * S[1]["match"])) for k_ in (key, "P0")] for tc in TCS}
        entry["flag_probability_250_moves"] = {tc: [float(np.sum(cache[k_, tc, 1][2][:250])) for k_ in (key, "P0")] for tc in TCS}
        entry["moves_under_100ms"] = {tc: [float(np.sum(cache[k_, tc, 1][4] * S[1]["match"])) for k_ in (key, "P0")] for tc in TCS}
        result["families"][family] = entry

    best_score = max(v[3] for v in chosen.values())
    near = [(v[0], -v[3], f) for f, v in chosen.items() if v[3] >= best_score - 1]
    pick = min(near)[2]
    nconst, name, fn, score = chosen[pick]
    key = f"{pick}|{name}"
    result["chosen"] = [pick, name]

    # ---- bootstrap over games, half B, 5+0.05
    say(f"\n== candidate by the preregistered choice: {pick} {name} (half A score {score:.1f})")
    idx = half == 1
    ugame, inv = np.unique(game[idx], return_inverse=True)
    A_c, A_p = cache[key, "5+0.05", 1][0]["match"], p0_occ["5+0.05", 1][0]["match"]
    A_d = p0_occ["10+0.1", 1][0]["match"]
    result["bootstrap"] = {}
    for family, v in result["families"].items():
        fkey = f"{family}|{v['chosen']}"
        A_f = cache[fkey, "5+0.05", 1][0]["match"]
        for ev in EVS:
            D = data[ev, "cp"][0][idx]
            raws, eqs, mins = [], [], []
            rng = np.random.default_rng(1)
            for _ in range(1000):
                w = np.bincount(rng.integers(0, len(ugame), len(ugame)), minlength=len(ugame))[inv].astype(float)
                al, g = separable(*cells(D, strata[idx], w))
                table = loss_sep(al, g, nps)
                raw = 695 * (value(A_f, table) - value(A_p, table))
                eq = raw / (695 * (value(A_d, table) - value(A_p, table))) * 123
                raws.append(raw), eqs.append(eq), mins.append(min(raw, eq))
            result["bootstrap"][f"{family} {ev}"] = dict(raw=np.quantile(raws, [0.025, 0.5, 0.975]).tolist(), equivalent=np.quantile(eqs, [0.025, 0.5, 0.975]).tolist(),
                                                        gate=np.quantile(mins, [0.025, 0.5, 0.975]).tolist())
            say(f"bootstrap {family:18s} {ev:9s} gate quantity 2.5/50/97.5: " + " ".join(f"{x:6.1f}" for x in result["bootstrap"][f"{family} {ev}"]["gate"]))

    for family, v in result["families"].items():
        say(f"\n== {family} {v['chosen']} on half B (raw/equivalent Elo)")
        for ev in EVS:
            for tc in TCS:
                say(f"{ev:9s} {tc:7s} " + "  ".join(f"{lab} {v['gains'][f'{ev} {tc} main {lab}'][0]:.1f}/{v['gains'][f'{ev} {tc} main {lab}'][1]:.1f}" for lab in ("match", "double", "150", "250")))
        for ev in EVS:
            say(f"{ev:9s} 5+0.05 profiles: " + ", ".join(f"{vn} {v['gains'][f'{ev} 5+0.05 {vn} match'][0]:.1f}/{v['gains'][f'{ev} 5+0.05 {vn} match'][1]:.1f}" for vn in L[ev, 1]))
        worst = min(min(x) for x in v["gains"].values())
        worst_at = min(v["gains"], key=lambda g_: min(v["gains"][g_]))
        say("worst of all cases: %.1f at %s" % (worst, worst_at))
        say("reserve (first losing move of the rule, of the present rule):", v["reserve"])
        say("loss probability in the model [rule, present]:", v["flag_probability"], "within 250 moves", v["flag_probability_250_moves"])
        say("moves a game with under 100 ms [rule, present]:", {t: [round(x, 3) for x in y] for t, y in v["moves_under_100ms"].items()})

    # ---- where the time goes
    say("\n== expected time of a move (ms) and mean clock (ms) by move, half B")
    moves = (0, 5, 10, 20, 30, 40, 50, 60, 80, 100, 150)
    result["paths"] = {}
    for tc in TCS:
        say(tc, "move " + "".join(f"{k:8d}" for k in moves))
        keys = ["P0"] + [f"{f}|{v['chosen']}" for f, v in result["families"].items()] + ([f"BESTA nnue"] if tc in SELECT else [])
        for k_ in keys:
            _, clock, _, M, _ = cache[k_, tc, 1]
            t = [float(M[k] @ CENTRES / M[k].sum()) for k in moves]
            result["paths"][f"{tc} {k_}"] = dict(time=t, clock=[float(clock[k]) for k in moves])
            say(f"{k_[:28]:28s} t " + "".join(f"{x:8.0f}" for x in t))
            say(f"{'':28s} r " + "".join(f"{clock[k]:8.0f}" for k in moves))
    with open(out + "/analysis.json", "w") as f:
        json.dump(result, f, indent=1, default=float)


if __name__ == "__main__":
    sys.path.insert(0, sys.path[0])
    main(*sys.argv[1:4])
