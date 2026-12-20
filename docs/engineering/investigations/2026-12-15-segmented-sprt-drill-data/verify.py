#!/usr/bin/env python3
"""Checks the finished drill without importing the supervisor or any other tool of the repository: the counts come from the PGN
and log text, the schedule from the book, and the LLR from a second implementation of the trinomial BayesElo model.

    verify.py RUN_FOLDER BOOK

A file may be stored as FILE.gz. A file that is not there (the committed evidence leaves out those with local paths) is counted as
absent, and its hash stays in the ledger."""
import collections, gzip, hashlib, json, math, pathlib, re, sys

run, book = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
checks = []


def check(name, ok, detail=""):
    checks.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail != "" else ""))


def data(path):
    packed = path.with_name(path.name + ".gz")
    return path.read_bytes() if path.is_file() else gzip.decompress(packed.read_bytes()) if packed.is_file() else None


def text_of(path):
    return (data(path) or b"").decode("utf-8", errors="replace").replace("\r\n", "\n")


def llr(w, l, d, elo0, elo1):
    """Log likelihood ratio of two BayesElo hypotheses with the draw Elo estimated from the counts, half a game added to each."""
    w, l, d = w + .5, l + .5, d + .5
    n = w + l + d
    logit = lambda p: math.log(p / (1 - p))
    k = math.log(10) / 400
    drawelo = -(logit(w / n) + logit(l / n)) / (2 * k)
    to_bayes = math.cosh(k * drawelo / 2) ** 2  # 1 / scale, with scale = 4x / (1 + x)^2
    win = lambda e: 1 / (1 + math.exp(k * (drawelo - e)))
    total = 0.0
    for sign, elo in ((1, elo1), (-1, elo0)):
        b = elo * to_bayes
        total += sign * (w * math.log(win(b)) + l * math.log(win(-b)) + d * math.log(1 - win(b) - win(-b)))
    return total


def games(folder):
    """White, FEN key and result of every finished game in the PGN."""
    text = text_of(folder / "match.pgn")
    out = []
    for block in re.split(r"(?=^\[Event )", text, flags=re.M)[1:]:
        tag = dict(re.findall(r'^\[(\w+) "(.*)"\]', block, re.M))
        out.append((tag["White"], " ".join(tag["FEN"].split()[:4]), tag["Result"], tag.get("Termination", "normal")))
    return out


def wld(rows):
    c = collections.Counter("d" if r == "1/2-1/2" else "open" if r == "*" else "w" if (r == "1-0") == (white == "NEW") else "l" for white, _, r, _ in rows)
    return c["w"], c["l"], c["d"], c["open"]


manifest = json.loads((run / "manifest.json").read_text())
records = [json.loads(line) for line in (run / "ledger.jsonl").read_text().splitlines()]
schedule = (run / "schedule.epd").read_text().splitlines()
ends = [r for r in records if r["event"] == "segment_end"]
key = lambda line: " ".join(line.split()[:4])

check("settings", [manifest[k] for k in ("seed", "cap_games", "segment_pairs", "tc", "concurrency", "hash", "threads", "max_time_losses", "elo0", "elo1")]
      == [20261701, 384, 32, "5+0.05", 6, 16, 1, 0, 0.0, 5.0])
check("both sides are the published v0.8.1 jar", {manifest["files"][s]["sha256"] for s in ("new jar", "old jar")}
      == {"360c6b38178b38878960a28550e3e1341d5eca85698c3c11cbcfcb08c9663843"})
salt = b"vex-segmented-sprt-v1\n20261701\n"
lines = [l.rstrip() for l in book.read_bytes().split(b"\n") if l.strip()]
check("schedule rebuilt from the book and the seed", [l.decode() for l in sorted(lines, key=lambda l: hashlib.sha256(salt + l).digest())[:192]] == schedule)
check("ledger sequence", [r["seq"] for r in records] == list(range(1, len(records) + 1)))
check("segments 1 to 6 counted once each, in order", [r["k"] for r in ends] == [1, 2, 3, 4, 5, 6])

total, worst, steps = [0, 0, 0], 0.0, []
counted, absent = [], 0
for r in ends:
    folder = run / "segments" / f"{r['k']:04d}-attempt-{r['attempt']}"
    rows = games(folder)
    w, l, d, unfinished = wld(rows)
    stored = {n: data(run / n) for n in r["files"]}
    absent += sum(b is None for b in stored.values())
    files_ok = all(b is None or hashlib.sha256(b).hexdigest() == r["files"][n] for n, b in stored.items())
    normal = not unfinished and all(t in ("normal", "adjudication") for *_, t in rows)
    wanted = sorted((key(line), side) for line in schedule[(r["k"] - 1) * 32:r["k"] * 32] for side in ("NEW", "OLD"))
    ok = (w, l, d) == (r["wins"], r["losses"], r["draws"]) and len(rows) == 64 and files_ok and normal and sorted((f, s) for s, f, *_ in rows) == wanted
    total = [a + b for a, b in zip(total, (w, l, d))]
    mine = llr(*total, 0, 5)
    worst = max(worst, abs(mine - r["llr"]))
    steps.append(mine)
    counted += rows
    check(f"segment {r['k']} attempt {r['attempt']}", ok, f"PGN +{w} -{l} ={d}, cumulative {total}, LLR own {mine:.9f} ledger {r['llr']:.9f}")
check("LLR equals the ledger at every boundary", worst < 1e-9, f"largest difference {worst:.1e}")
bound = math.log(.95 / .05)
check("no boundary before the end reaches a bound", all(abs(s) < bound for s in steps[:-1]))
end = records[-1]
check("run_end", end["event"] == "run_end" and [end["wins"], end["losses"], end["draws"]] == total and abs(end["llr"] - steps[-1]) < 1e-9, end.get("state"))
pairs = collections.Counter(f for _, f, *_ in counted)
check("every scheduled opening counted twice, once per colour", set(pairs) == {key(l) for l in schedule} and set(pairs.values()) == {2} and len(counted) == 384,
      f"{len(pairs)} openings, {len(counted)} games")
joined = [" ".join(m.split()[:4]) for m in re.findall(r'^\[FEN "(.*)"\]', text_of(run / "match.pgn"), re.M)]
check("the joined PGN holds the counted games only", sorted(joined) == sorted(f for _, f, *_ in counted), len(joined))
print(f"evidence files of counted segments: {sum(len(r['files']) for r in ends) - absent} verified by hash, {absent} absent")

print("\nattempt | status | started | finished | counted")
status = {(r["k"], r["attempt"]): r["event"] for r in records if r["event"] in ("segment_end", "segment_discarded", "segment_quarantined")}
sums, abnormal = [0, 0, 0], 0
for folder in sorted((run / "segments").iterdir()):
    k, attempt = int(folder.name[:4]), int(folder.name.split("-")[-1])
    log = text_of(folder / "match.log")
    started, done = len(re.findall(r"^Started game ", log, re.M)), re.findall(r"^Finished game \d+ \(.*\): (\S+) \{(.*)\}", log, re.M)
    finished = sum(r != "*" for r, _ in done)
    abnormal += sum(any(t in text for t in ("illegal move", "disconnects", "connection stalls", "loses on time")) for _, text in done)
    n = 64 if status[(k, attempt)] == "segment_end" else 0
    sums = [a + b for a, b in zip(sums, (started, finished, n))]
    print(f"{folder.name} | {status[(k, attempt)]} | {started} | {finished} | {n}")
print(f"total | | {sums[0]} | {sums[1]} | {sums[2]}")
check("no illegal move, disconnect or time loss in any attempt", abnormal == 0, abnormal)

discarded = [r for r in records if r["event"] == "segment_discarded"]
for r in discarded:
    rows = games(run / "segments" / f"{r['k']:04d}-attempt-{r['attempt']}")
    w, l, d, _ = wld(rows)
    before = [r2 for r2 in ends if r2["seq"] < r["seq"]]
    c = [sum(x[n] for x in before) for n in ("wins", "losses", "draws")]
    with_it = llr(c[0] + w, c[1] + l, c[2] + d, 0, 5)
    check(f"discarded segment {r['k']} attempt {r['attempt']} is outside the statistic", not {"wins", "losses", "draws", "llr"} & set(r),
          f"it holds +{w} -{l} ={d}. LLR without it {llr(*c, 0, 5):.6f}, with it {with_it:.6f}. The ledger stays at {before[-1]['llr']:.6f}")
print("\nALL PASS" if all(checks) else "\nFAILED")
sys.exit(not all(checks))
