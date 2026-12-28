"""How much of "this late quiet move raises alpha" lies outside what the reduction reads today.
   python3 d2_fit.py RECORDS.csv... (and RECORDS.csv.nodes beside each)
   Grouped five-fold by root position, every number out of fold, intervals by bootstrap over positions."""
import sys, zlib
import numpy as np
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression


def roc_auc_score(labels, p):
    """Rank form of the area under the curve. The library's own call raised an IndexError on this runner."""
    n1 = int(labels.astype(np.int64).sum())
    return (rankdata(p)[labels == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(labels) - n1))


COLS = ("root depth mi qs improving hist c1 c2 ea ntype ttm ttcap corr piece topawn frompawn "
        "hangs child rfh raised cut").split()

rows = np.concatenate([np.loadtxt(f, delimiter=",", dtype=np.int64, ndmin=2) for f in sys.argv[1:]])
d = {n: rows[:, i] for i, n in enumerate(COLS)}
y = d["raised"].astype(np.int8)
roots, group = np.unique(d["root"], return_inverse=True)
fold = np.array([zlib.crc32(str(r).encode()) % 5 for r in roots])[group]
print("records", len(y), "positions", len(roots), "raised %.3f%%" % (100 * y.mean()),
      "reduced fail highs %.3f%%" % (100 * d["rfh"].mean()),
      "of them confirmed %.1f%%" % (100 * y[d["rfh"] == 1].mean()))

ld, lm = np.log(d["depth"]), np.log(d["mi"] + 1)
H = d["hist"] / 16384.0
C1, C2 = d["c1"] / 16384.0, d["c2"] / 16384.0
clip = lambda v: np.clip(v, -800, 800) / 200.0
base = [ld, lm, ld * lm, d["improving"]]
hist = [H, C1, C2]
node = [d["ntype"] == 1, d["ntype"] == 2]
ea = [clip(d["ea"]), np.maximum(clip(d["ea"]), 0), clip(d["corr"]), np.abs(d["corr"]) / 32.0]
tt = [d["ttm"], d["ttcap"]]
board = [d["piece"] == k for k in range(1, 7)] + [d["topawn"], d["frompawn"], d["hangs"], np.log(d["qs"] + 1)]
child = [clip(d["child"]), np.maximum(clip(d["child"]), 0), clip(d["child"] - d["ea"])]
SETS = {
    "M0 depth,index,improving": base,
    "M0+history": base + hist,
    "M0+butterfly only": base + [H],
    "M0+node type": base + node,
    "M0+static-alpha": base + ea,
    "M0+table move": base + tt,
    "M0+board": base + board,
    "M0+child value": base + child,
    "M1 all before the move": base + hist + node + ea + tt + board,
    "M2 M1+child value": base + hist + node + ea + tt + board + child,
}
GBDT = ("M0 depth,index,improving", "M1 all before the move", "M2 M1+child value")


def oof(X, make):
    p = np.zeros(len(y))
    for k in range(5):
        tr, te = fold != k, fold == k
        m = make()
        m.fit(X[tr], y[tr])
        p[te] = m.predict_proba(X[te])[:, 1]
    return np.clip(p, 1e-7, 1 - 1e-7)


def per_position_loss(p):
    return np.bincount(group, weights=-(y * np.log(p) + (1 - y) * np.log(1 - p)), minlength=len(roots))


def skippable(p, miss):
    """Share of moves that can be skipped, lowest estimate first, while losing at most `miss` of the raises."""
    order = np.argsort(p, kind="stable")
    lost = np.cumsum(y[order]) / max(1, y.sum())
    return np.searchsorted(lost, miss, side="right") / len(y)


rng = np.random.default_rng(1)
draws = rng.integers(0, len(roots), size=(2000, len(roots)))
ref = None
models = [(n, "logistic") for n in SETS] + [(n, "trees") for n in GBDT]
print("%-32s %-8s %9s %24s %6s %8s %8s" % ("model", "form", "logloss", "ratio to M0 [95%]", "AUC", "skip@1%", "skip@5%"))
for name, form in models:
    X = np.column_stack([np.asarray(c, dtype=np.float64) for c in SETS[name]])
    if form == "logistic":
        mu, sd = X.mean(0), X.std(0) + 1e-9
        p = oof((X - mu) / sd, lambda: LogisticRegression(C=1.0, max_iter=2000))
    else:
        p = oof(X, lambda: HistGradientBoostingClassifier(max_iter=300, max_leaf_nodes=31, learning_rate=0.05,
                                                          min_samples_leaf=200, early_stopping=False))
    loss = per_position_loss(p)
    if ref is None:
        ref = loss
    boot = loss[draws].sum(1) / ref[draws].sum(1)
    print("%-32s %-8s %9.5f %8.3f [%.3f, %.3f] %6.3f %7.1f%% %7.1f%%" % (
        name, form, loss.sum() / len(y), loss.sum() / ref.sum(), *np.percentile(boot, [2.5, 97.5]),
        roc_auc_score(y, p), 100 * skippable(p, 0.01), 100 * skippable(p, 0.05)), flush=True)

# Added after the first fitted tables: the per-position form of each ratio and the raw rates a simple rule reads.
def geometric(p):
    r = np.log(per_position_loss(p) / ref)
    return (np.exp(r.mean()), *np.exp(np.percentile(r[draws].mean(1), [2.5, 97.5])))


print("\ngeometric mean over positions of the log loss ratio to M0 [95%]")
for name in ("M0+history", "M0+static-alpha", "M1 all before the move", "M2 M1+child value", "M0+child only"):
    SETS.setdefault("M0+child only", base + child[:2])
    X = np.column_stack([np.asarray(c, dtype=np.float64) for c in SETS[name]])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    p = oof((X - mu) / sd, lambda: LogisticRegression(C=1.0, max_iter=2000))
    print("%-32s %.3f [%.3f, %.3f]  total ratio %.3f skip@1%% %.1f%%" % (
        name, *geometric(p), per_position_loss(p).sum() / ref.sum(), 100 * skippable(p, 0.01)), flush=True)

# Confound check: at small depth the reduced search all but returns the static value after the move, so the label and
# the feature are one computation. The same out of fold predictions, read within depth bands.
def predict(name):
    X = np.column_stack([np.asarray(c, dtype=np.float64) for c in SETS[name]])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    return oof((X - mu) / sd, lambda: LogisticRegression(C=1.0, max_iter=2000))


P = {n: predict(n) for n in ("M0 depth,index,improving", "M0+history", "M0+static-alpha", "M1 all before the move",
                             "M2 M1+child value")}
print("\nby depth band: records, raised, log loss ratio")
for lo, hi in ((3, 4), (5, 7), (8, 200)):
    m = (d["depth"] >= lo) & (d["depth"] <= hi)
    L = {n: float(-(y[m] * np.log(p[m]) + (1 - y[m]) * np.log(1 - p[m])).sum()) for n, p in P.items()}
    b = L["M0 depth,index,improving"]
    print("  depth %d-%d records %d raised %d  history/M0 %.3f  static/M0 %.3f  M1/M0 %.3f  M2/M1 %.3f" % (
        lo, min(hi, int(d["depth"].max())), m.sum(), int(y[m].sum()), L["M0+history"] / b, L["M0+static-alpha"] / b,
        L["M1 all before the move"] / b, L["M2 M1+child value"] / L["M1 all before the move"]))

edges = [-10**9, -200, -100, -40, 0, 40, 10**9]
for label, v in (("static value of the node minus alpha", d["ea"]), ("static value after the move minus alpha", d["child"])):
    print("\n" + label + ": share of moves, share of them that raised")
    for lo, hi in zip(edges, edges[1:]):
        m = (v >= lo) & (v < hi)
        print("  [%6s, %6s) %6.1f%% %7.3f%%" % ("" if lo < -10**8 else lo, "" if hi > 10**8 else hi,
                                               100 * m.mean(), 100 * y[m].mean() if m.any() else 0))

tot = np.zeros(16, dtype=np.int64)
for f in sys.argv[1:]:
    tot += np.array([int(v) for v in open(f + ".nodes").read().strip().split(",")], dtype=np.int64)
names = "no_cut table_move good_capture killer quiet losing_capture other".split()
oc = tot[:14].reshape(2, 7)
n = oc.sum()
print("nodes that generated moves", n, "with a legal table move %.1f%%" % (100 * oc[1].sum() / n))
for t, label in enumerate(("without table move", "with table move")):
    print(label, " ".join("%s %.1f%%" % (nm, 100 * v / n) for nm, v in zip(names, oc[t])))
print("cut before any quiet is needed (table move or good capture): %.1f%%" % (100 * oc[:, 1:3].sum() / n))
print("moves generated per such node %.1f, loop positions passed %.1f" % (tot[14] / n, tot[15] / n))
