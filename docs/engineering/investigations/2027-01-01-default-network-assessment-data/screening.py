"""The fresh mate suite under Classical, Empyrean I and h512_s8_a, and the tactical rules for a default network.

    python -I screening.py search JAR H512.nnue SUITE.tsv OUT_DIR         1,000,000 moves for each position, then 10,000,000 where no mate was proved
    python -I screening.py judge JAR STOCKFISH OUT_DIR                    the rules, in OUT_DIR/verdict.json, and every position in OUT_DIR/records.jsonl
    python -I screening.py reports JAR OUT.json ROWS.jsonl...             the correctness rule for the network rows ("nnue") of the registered harness
    python -I screening.py rates                                          how often the rules pass a network of a given quality (simulation)
    python -I screening.py check                                          known answers, needs no engine

"search" needs the owner's word. This file is not that word. It can be started again after an interruption and goes on where it stopped: searches are limited by nodes,
with one thread and an empty table, so they repeat exactly. Every evaluator gets the same jar, options and positions. Only the evaluator differs.

A position is solved when the selected move mates within the shortest distance plus four moves. What the engine reports does not matter for that. Every record says how its
move was settled:
  proved       tools/mate_moves.py proved the mate, with at most 20,000,000 moves of its own. This is an exact proof
  refuted      it proved that the move does not force mate within that distance. Also exact
  adjudicated  its budget ended without an answer, and Stockfish 19 (10,000,000 nodes, one thread) reports a mate within the distance. This is the finding of a finite
               search by a strong engine and no proof
  unresolved   neither of them settled it
  no move      the engine gave no answer or an illegal one
Solved are "proved" and "adjudicated", for every evaluator alike. "Classical only" is a position that Classical solves and the network does not, "network only" the reverse.
The verdict also holds the rules with the proved moves alone, and says which of them would change. The reading with both decides.

Rules for each network against Classical, all of them needed. They were fixed before the first search of this suite:
  correctness  fault       an illegal move, a false mate report, a wrong mate line, a desync, or a static score in the mate range, in any search
               unresolved  a search without an answer, or a mate report that the prover can neither prove nor refute, asked once more with 200,000,000 moves
               pass        neither of them. Only this passes, for the network question and for the default. Stockfish settles no report
  aggregate    all 1,500 positions at 1,000,000 moves: the one-sided 95 percent upper limit of (Classical only - network only) / 1,500 is below 1.5 percent
  short        the 1,000 mates in 2 and 3, solved at 1,000,000 or, when not, at 10,000,000 moves, on both sides: the same limit is below 1.0 percent
  severe       at most 3 of these 1,000 where the network misses severely and Classical does not. A miss is severe when the position is not solved after 10,000,000 moves and
               Stockfish 19 (as above, its own evaluation from the side that moved) gives less than +200 centipawns and no mate
For the question which network is shipped, the severe rule is applied once more to h512_s8_a with Empyrean I in the place of Classical.
The limit is the score interval of Tango (1998) for paired proportions.
"""
import json
import math
import random
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NETWORKS = ("empyrean-1", "h512_s8_a")
EVALUATORS = ("classical", *NETWORKS)
FIRST, AGAIN, SHORT, PROOF_BUDGET, REPORT_BUDGET = 1_000_000, 10_000_000, 3, 20_000_000, 200_000_000
AGGREGATE_MARGIN, SHORT_MARGIN, SEVERE_MAX = 0.015, 0.010, 3
KINDS, SOLVED = ("proved", "adjudicated", "refuted", "unresolved", "no move"), ("proved", "adjudicated")
Z95 = 1.6448536269514722
MATE_RANGE = 100_000 - 128  # MATE_SCORE - MAX_PLY of the engine


@lru_cache(maxsize=None)
def upper_limit(lost, gained, n, z=Z95):
    """One-sided upper limit of the difference lost/n - gained/n of paired proportions (Tango 1998, closed form of the restricted estimate)."""
    def statistic(d):
        b = -lost - gained + (2 * n - lost + gained) * d
        q = (math.sqrt(max(b * b + 8 * n * gained * d * (1 - d), 0)) - b) / (4 * n)
        variance = n * (2 * q + d * (1 - d))
        return (lost - gained - n * d) / math.sqrt(variance) if variance > 0 else 0.0
    low, high = (lost - gained) / n, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (low, middle) if statistic(middle) < -z else (middle, high)
    return high


def rule(lost, gained, n, margin):
    limit = upper_limit(lost, gained, n)
    return {"classical_only": lost, "network_only": gained, "positions": n, "difference_percent": round(100 * (lost - gained) / n, 3),
            "upper_limit_percent": round(100 * limit, 3), "margin_percent": 100 * margin, "pass": limit < margin}


def correctness(records):
    """The correctness rule over the records of one evaluator. What is unresolved is no demonstrated fault, and it is no pass."""
    found = {k: [text for r in records for text in r[k]] for k in ("faults", "unresolved_reports", "unanswered")}
    return {"status": "fault" if found["faults"] else "unresolved" if found["unresolved_reports"] or found["unanswered"] else "pass", **found}


def verdict(first, again, short, sparse=frozenset()):
    """first and again: {evaluator: {id: record}}, a record being {"how": one of KINDS, "severe": bool, "faults": [text], "unresolved_reports": [text], "unanswered": [text]}.
    again has every position whose move was not proved in the first search. short: the ids of the mates in 2 and 3. sparse: the ids with at most 7 men, where networks failed
    before. They are reported and decide nothing."""
    ids, out = list(first["classical"]), {}
    for e in EVALUATORS:
        assert set(again[e]) == {i for i, r in first[e].items() if r["how"] != "proved"}, f"{e}: the second search does not fit the first"

    def solved(e, i, twice, kinds):
        return first[e][i]["how"] in kinds or twice and i in again[e] and again[e][i]["how"] in kinds

    def severe(e, kinds):
        return sorted(i for i in again[e] if again[e][i]["severe"] and not solved(e, i, True, kinds))

    def severe_only(e, reference, kinds):
        found = sorted(set(severe(e, kinds)) & short - set(severe(reference, kinds)))
        return {"count": len(found), "positions": found, "limit": SEVERE_MAX, "pass": len(found) <= SEVERE_MAX}

    def compare(e, group, twice, kinds):
        sides = [(solved("classical", i, twice, kinds), solved(e, i, twice, kinds)) for i in group]
        return sum(a and not b for a, b in sides), sum(b and not a for a, b in sides), len(sides)

    def tactics(e, kinds):
        rules = {"aggregate": rule(*compare(e, ids, False, kinds), AGGREGATE_MARGIN), "short": rule(*compare(e, sorted(short), True, kinds), SHORT_MARGIN),
                 "severe": severe_only(e, "classical", kinds)}
        return rules | ({"severe_for_the_network_question": severe_only(e, "empyrean-1", kinds)} if e == "h512_s8_a" else {})
    for e in EVALUATORS:
        last = {i: again[e][i] if i in again[e] and first[e][i]["how"] not in SOLVED else first[e][i] for i in ids}
        count = lambda records: {k: sum(r["how"] == k for r in records) for k in KINDS}  # noqa: E731
        out[e] = {"solved": sum(solved(e, i, False, SOLVED) for i in ids), "solved_short": sum(solved(e, i, False, SOLVED) for i in short),
                  "solved_short_after_10M": sum(solved(e, i, True, SOLVED) for i in short),
                  "moves_by_settlement": {"first_search": count(first[e].values()), "short_after_10M": count([last[i] for i in short])},  # a list, because count() goes through it once for every kind
                  "severe": [i for i in severe(e, SOLVED) if i in short], "severe_longer_mates_reported_only": [i for i in severe(e, SOLVED) if i not in short],
                  "correctness": correctness([*first[e].values(), *again[e].values()])}
    few = {"all": sorted(sparse), "short": sorted(short & sparse)}
    for e in NETWORKS:
        rules, proved = tactics(e, SOLVED), tactics(e, ("proved",))
        network = {"severe_for_the_network_question": rules.pop("severe_for_the_network_question")} if "severe_for_the_network_question" in rules else {}
        out[e] |= {"rules": rules, **network, "pass_apart_from_correctness": all(r["pass"] for r in rules.values()),
                   "pass": out[e]["correctness"]["status"] == "pass" and all(r["pass"] for r in rules.values()),
                   "proved_moves_alone_reported_only": {"rules": proved, "verdicts_that_change": [k for k, r in (rules | network).items() if r["pass"] != proved[k]["pass"]]},
                   "at_most_7_men_reported_only": {k: dict(zip(("classical_only", "network_only", "positions"), compare(e, group, k == "short", SOLVED))) for k, group in few.items()}}
    one, two = ({i for i in ids if solved(e, i, False, SOLVED)} for e in NETWORKS)
    out["networks_compared_reported_only"] = {"empyrean_1_only": len(one - two), "h512_s8_a_only": len(two - one)}
    return out


def harness():
    sys.path[:0] = [str(HERE.parent / "2026-12-18-empyrean-1-qualification-data"), str(ROOT / "tools")]
    import mate_moves
    import step1
    return step1, mate_moves


def suite(path):
    return [{"id": i, "fen": fen, "mate": int(mate)} for i, fen, mate, _ in (line.split("\t") for line in Path(path).read_text().splitlines())]


def rows_of(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def adjudicated(score, bound):
    """Does Stockfish report a mate within `bound` moves? score is the one after the move, so the move itself comes on top. None: Stockfish was not asked."""
    return score is not None and score.kind == "mate" and 0 <= score.value < bound


def settle(category, proof, score, bound):
    """One of KINDS, from a result of mate_moves.compare()."""
    if category == "illegal":
        return "no move"
    if proof.proved:
        return "proved"
    if proof.refuted >= bound:
        return "refuted"
    return "adjudicated" if adjudicated(score, bound) else "unresolved"


def prove(rows, mate_moves, prover, judge=None):
    """The record of every row, for the rows of one evaluator. compare() takes two sides and both are these rows, so its findings are about them alone."""
    answered = {(r["eval"], r["id"]): r for r in rows if "bestmove" in r}
    out = {r["id"]: {"how": "no move", "severe": False, "faults": [], "unresolved_reports": [],
                     "unanswered": [] if "bestmove" in r else [f"{r['id']}: {r.get('error')}"]} for r in rows}
    if not answered:
        return out
    result = mate_moves.compare({"reference": answered, "candidate": answered}, prover.ask, judge)
    for (_, i), r in answered.items():
        if r.get("mate"):  # the registered suite also has positions without a known mate. Only their reports are checked
            category, proof, score = result["evaluators"][r["eval"]]["results"]["candidate"][i]
            out[i]["how"] = settle(category, proof, score, (result["shortest"][i][1] or r["mate"]) + mate_moves.EXPLORATION)
            out[i]["severe"] = bool(score is not None and not score.winning()) or category == "illegal"
        if r.get("desync") or abs(r.get("static") or 0) >= MATE_RANGE:
            out[i]["faults"].append(f"{i}: desync or a static score in the mate range")
    for _, (_, i), text in result["findings"]["candidate"]:
        out[i]["faults"].append(text)
    for (_, i), text in result["unresolved"]["candidate"]:
        out[i]["unresolved_reports"].append(text)
    return out


def ask_again(rows, records, mate_moves, larger):
    """The mate reports that stayed open, with the larger budget. It changes what is said about a report and never how a move was settled."""
    for i, r in prove([r for r in rows if records[r["id"]]["unresolved_reports"]], mate_moves, larger).items():
        records[i].update(faults=r["faults"], unresolved_reports=r["unresolved_reports"])


def reports(jar, out, *files):
    _, mate_moves = harness()
    out, records = Path(out), []
    prover, larger = (mate_moves.Prover(Path(jar), n, out.with_suffix(f".{name}.jsonl")) for n, name in ((PROOF_BUDGET, "proofs"), (REPORT_BUDGET, "proofs-larger")))
    for file in files:
        rows = [r for r in rows_of(Path(file)) if r["eval"] == "nnue"]
        found = prove(rows, mate_moves, prover)
        ask_again(rows, found, mate_moves, larger)
        records += found.values()
    answer = {"searches": len(records), **correctness(records)}
    assert records, "no rows of the network"
    out.write_text(json.dumps(answer, indent=1) + "\n")
    print(json.dumps(answer, indent=1))


def search(jar, h512, suite_file, out):
    step1, mate_moves = harness()
    out, positions = Path(out), suite(suite_file)
    out.mkdir(parents=True, exist_ok=True)
    prover = mate_moves.Prover(Path(jar), PROOF_BUDGET, out / "proofs.jsonl")
    options = {"classical": None, "empyrean-1": "bundled", "h512_s8_a": h512}
    for e in EVALUATORS:
        for name, nodes in (("first", FIRST), ("again", AGAIN)):
            file = out / f"{e}-{name}.jsonl"
            wanted = positions
            if name == "again":
                records = prove(rows_of(out / f"{e}-first.jsonl"), mate_moves, prover)
                wanted = [p for p in positions if records[p["id"]]["how"] != "proved"]
            done = {r["id"] for r in rows_of(file)}
            engine = step1.Engine(jar, options[e])
            with file.open("a", encoding="utf-8") as f:
                for p in wanted:
                    if p["id"] in done:
                        continue
                    row = dict(p, eval=e, nodes_limit=nodes)
                    try:
                        engine.send("ucinewgame")
                        row["static"] = engine.static(p["fen"], e != "classical")
                        row.update(engine.search(p["fen"], None, f"go nodes {nodes}", 300))
                    except (RuntimeError, OSError) as error:  # OSError has the timeout and the pipe of an engine that is gone
                        row["error"] = f"{type(error).__name__}: {error}"
                    f.write(json.dumps(row) + "\n")
                    f.flush()
                    if "error" in row:  # written first, because a new engine can fail as well
                        engine.close()
                        engine = step1.Engine(jar, options[e])
            engine.close()
            print(e, name, len(wanted), flush=True)


def judge(jar, stockfish, out):
    _, mate_moves = harness()
    out = Path(out)
    mate_moves.JUDGE_NODES = 10_000_000
    prover, stockfish = mate_moves.Prover(Path(jar), PROOF_BUDGET, out / "proofs.jsonl"), mate_moves.Judge(Path(stockfish))
    referee = lru_cache(maxsize=None)(stockfish)  # the first and the second search often end with the same move
    first, again = ({e: prove(rows_of(out / f"{e}-{name}.jsonl"), mate_moves, prover, referee) for e in EVALUATORS} for name in ("first", "again"))
    stockfish.close()
    larger = mate_moves.Prover(Path(jar), REPORT_BUDGET, out / "proofs-larger.jsonl")  # its own cache, so that it never changes what counts as solved
    lines = []
    for name, records in (("first", first), ("again", again)):
        for e in EVALUATORS:
            searched = rows_of(out / f"{e}-{name}.jsonl")
            ask_again(searched, records[e], mate_moves, larger)
            lines += [{"evaluator": e, "search": name, **{k: r.get(k) for k in ("id", "fen", "mate", "bestmove")}, **records[e][r["id"]]} for r in searched]
    (out / "records.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    rows = rows_of(out / "classical-first.jsonl")
    assert len(rows) == 1_500 and all([r["id"] for r in rows_of(out / f"{e}-first.jsonl")] == [r["id"] for r in rows] for e in EVALUATORS), "the searches are not complete"
    sparse = {r["id"] for r in rows if sum(c.isalpha() for c in r["fen"].split()[0]) <= 7}
    result = {"judge": stockfish.identity, **verdict(first, again, {r["id"] for r in rows if r["mate"] <= SHORT}, sparse)}
    (out / "verdict.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


def rates(runs=20_000):
    random.seed(20270101)

    def binomial(n, p):
        u, k, q = random.random(), 0, (1 - p) ** n
        total = q
        while u > total and k < n:
            q *= (n - k) / (k + 1) * p / (1 - p)
            k, total = k + 1, total + q
        return k

    def passes(n, lost, gained, margin):
        return sum(upper_limit(binomial(n, lost), binomial(n, gained), n) < margin for _ in range(runs)) / runs
    for name, n, margin, cases in (("aggregate", 1500, AGGREGATE_MARGIN, ((.0076, .0171), (.0125, .0125), (.015, .010), (.0175, .0075), (.020, .005))),
                                   ("short", 1000, SHORT_MARGIN, ((.0025, .0025), (.005, .005), (.005, .0025), (.0075, .0025), (.010, .0025), (.0125, .0025)))):
        for lost, gained in cases:
            print(f"{name:9s} Classical only {100 * lost:.2f} %, network only {100 * gained:.2f} %: passes {passes(n, lost, gained, margin):.3f}")
    for p in (.0003, .0007, .001, .002, .003, .005, .0077, .01):
        print(f"severe    true rate {100 * p:.2f} %: passes {sum(math.comb(1000, i) * p ** i * (1 - p) ** (1000 - i) for i in range(SEVERE_MAX + 1)):.3f}")


def check():
    # The closed form against a direct maximum of the likelihood under the restriction, at the limit itself.
    for lost, gained, n in ((14, 25, 1050), (5, 3, 586), (3, 0, 1000), (0, 0, 1000), (30, 10, 1500)):
        d = upper_limit(lost, gained, n)

        def likelihood(q):
            return sum(k * math.log(max(x, 1e-300)) for k, x in ((lost, q + d), (gained, q), (n - lost - gained, 1 - 2 * q - d)) if k)
        low, high = 0.0, (1 - d) / 2
        for _ in range(200):
            a, b = low + (high - low) / 3, high - (high - low) / 3
            low, high = (a, high) if likelihood(a) < likelihood(b) else (low, b)
        assert abs((lost - gained - n * d) / math.sqrt(n * (2 * low + d * (1 - d))) + Z95) < 1e-3, (lost, gained, n, d)
    assert abs(upper_limit(0, 0, 1000) - Z95 ** 2 / (1000 + Z95 ** 2)) < 1e-9

    def record(how="proved", severe=False, faults=(), unresolved_reports=(), unanswered=()):
        return {"how": how, "severe": severe, "faults": list(faults), "unresolved_reports": list(unresolved_reports), "unanswered": list(unanswered)}

    def case(missed, **changes):
        """Every evaluator misses the numbered positions in `missed` at first. By default the second search solves them."""
        first = {e: {i: record("refuted" if i in missed.get(e, ()) else "proved") for i in range(1500)} for e in EVALUATORS}
        again = {e: {i: record() for i in missed.get(e, ())} for e in EVALUATORS}
        for (e, i), r in changes.get("again", {}).items():
            again[e][i] = r
        for (e, i), r in changes.get("first", {}).items():
            first[e][i] = r
        return verdict(first, again, set(range(1000)), {1, 2, 3, 1200})
    net = "h512_s8_a"
    level = case({})
    assert level[net]["pass"] and level["empyrean-1"]["pass"] and level["classical"]["solved"] == 1500
    worse, better = case({net: range(1000, 1030)}), case({"classical": range(1000, 1030)})
    assert not worse[net]["rules"]["aggregate"]["pass"] and worse[net]["rules"]["short"]["pass"] and worse["empyrean-1"]["pass"]
    assert better[net]["pass"] and better[net]["rules"]["aggregate"]["difference_percent"] == -2.0
    assert case({net: range(5)})[net]["rules"]["short"]["classical_only"] == 0                                      # solved in the second search
    lost = {(net, i): record("refuted") for i in range(12)}
    assert not case({net: range(12)}, again=lost)[net]["rules"]["short"]["pass"]
    both = {**lost, **{("classical", i): record("refuted") for i in range(20, 32)}}
    symmetric = case({net: range(12), "classical": range(20, 32)}, again=both)[net]["rules"]["short"]              # the same number on both sides
    assert (symmetric["classical_only"], symmetric["network_only"], symmetric["difference_percent"]) == (12, 12, 0)
    for k, ok in ((3, True), (4, False)):
        severe = {(net, i): record("refuted", severe=True) for i in range(k)}
        assert case({net: range(k)}, again=severe)[net]["rules"]["severe"]["pass"] is ok
        assert case({net: range(k)}, again=severe)[net]["severe_for_the_network_question"]["pass"] is ok
        for other, rules in (("classical", (True, ok)), ("empyrean-1", (ok, True))):                                # a severe miss that both share is no fault of the network
            shared = case({net: range(k), other: range(k)}, again=severe | {(other, i): record("refuted", severe=True) for i in range(k)})[net]
            assert (shared["rules"]["severe"]["pass"], shared["severe_for_the_network_question"]["pass"]) == rules
    at_first = case({}, first={(net, 5): record("adjudicated")}, again={(net, 5): record("refuted", severe=True)})[net]
    assert at_first["severe"] == [] and at_first["solved"] == 1500                                                   # solved at first, so the second search does not matter
    assert case({net: range(5)})["h512_s8_a"]["at_most_7_men_reported_only"] == {"all": {"classical_only": 3, "network_only": 0, "positions": 4}, "short": {"classical_only": 0, "network_only": 0, "positions": 3}}
    mate_moves = harness()[1]
    score, answer = mate_moves.Score, lambda proved, refuted: mate_moves.Verdict(proved, refuted)  # noqa: E731
    assert [adjudicated(s, 6) for s in (score("mate", 5), score("mate", 6), score("mate", -2), score("cp", 900), None)] == [True, False, False, False, False]
    # An exact answer goes before what Stockfish says, in both directions.
    assert [settle(c, v, s, 6) for c, v, s in (("shortest", answer(3, 2), score("cp", 0)), ("winning", answer(None, 6), score("mate", 2)), ("unresolved_longer", answer(None, 4), score("mate", 2)),
                                               ("unresolved_longer", answer(None, 4), score("cp", 900)), ("unresolved_longer", answer(None, 4), None), ("illegal", None, None))] == [
                                                   "proved", "refuted", "adjudicated", "unresolved", "unresolved", "no move"]
    assert case({net: [1200]}, again={(net, 1200): record("refuted", severe=True)})[net]["severe"] == []            # a longer mate is reported only
    for changed, status in (({"faults": ["a false mate"]}, "fault"), ({"unresolved_reports": ["open"]}, "unresolved"), ({"unanswered": ["timed out"]}, "unresolved"), ({}, "pass")):
        for e in NETWORKS:
            got = case({}, first={(e, 7): record(**changed)})[e]
            assert (got["correctness"]["status"], got["pass"], got["pass_apart_from_correctness"]) == (status, status == "pass", True)
        assert case({}, first={("classical", 7): record(**changed)})["classical"]["correctness"]["status"] == status
    for how, counts in (("unresolved", (1, 1)), ("adjudicated", (0, 0))):                                           # the same treatment of both sides
        both = case({net: [7, 9], "classical": [8, 9]}, first={(e, i): record(how) for e, i in ((net, 7), (net, 9), ("classical", 8), ("classical", 9))})[net]
        assert (both["rules"]["aggregate"]["classical_only"], both["rules"]["aggregate"]["network_only"]) == counts and both["moves_by_settlement"]["first_search"][how] == 2
        settled = both["moves_by_settlement"]                                                                       # every position is counted once, under its own kind
        assert sum(settled["first_search"].values()) == 1500 and sum(settled["short_after_10M"].values()) == 1000 and settled["short_after_10M"][how] == (2 if how == "adjudicated" else 0), settled
        alone = both["proved_moves_alone_reported_only"]
        assert alone["rules"]["aggregate"]["classical_only"] == 1 and alone["verdicts_that_change"] == []
    rest = {(net, i): record("adjudicated") for i in range(1000, 1030)}
    leaning = case({net: range(1000, 1030)}, first=rest, again=rest)[net]                                            # a verdict that rests on Stockfish says so
    assert leaning["pass"] and leaning["proved_moves_alone_reported_only"]["verdicts_that_change"] == ["aggregate"]
    print("known answers ok")


if __name__ == "__main__":
    what, *args = sys.argv[1:] or [""]
    parts = {"search": search, "judge": judge, "reports": reports, "rates": rates, "check": check}
    if what not in parts:
        raise SystemExit(__doc__)
    parts[what](*args)
