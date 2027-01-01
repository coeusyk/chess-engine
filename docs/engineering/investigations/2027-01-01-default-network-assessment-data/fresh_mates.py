"""Draws the fresh mate suite of the default-network assessment and shows that no earlier evaluation used its positions.

    python fresh_mates.py used OUT.txt REPO [FOLDER_OR_FILE ...]      every position in the records, as canonical keys
    python fresh_mates.py draw SOURCE.csv USED.txt JAR OUT_DIR MATES_FILE [MATES_FILE ...]
    python fresh_mates.py trained OUT_DIR TRAIN.bf [TRAIN.bf ...]     positions of the suite inside the network training files
    python fresh_mates.py check                                       known answers, needs no engine

No evaluator of Vex takes part in the choice. The only engine code used is the move generator of JAR, through tools/mate_moves.py, which proves the
mate distance of a position. The source is the one of the earlier suites, so this is a new sample of the same population and not another population.

"used" reads every version of every file that a branch, a remote branch or a tag of REPO reaches, the insides of archives included, and the folders and files named after it.
A position counts as used when it, its colour flip or its left-right mirror image stands anywhere in that text as a FEN.

"draw" keeps a row when all of this holds:
  the label is a mate in 2 to 6 for the side to move; the position is legal by python-chess, and its material can arise by promotions (the rule of
  reachability.py of 2026-12-23); the row is not one of 100,000 to 149,999, the holdout of older networks; the position is not used;
  it is no near duplicate of a row of the MATES_FILEs, which are the mate suites drawn from this source before, nor of a row taken before it.
Near duplicates have the same pawn structure and either at least 6 pawns (a structure that particular comes from one game) or at most 6 squares that differ. A first
draw on 2027-01-01 left out every pawn structure of an earlier suite. That took the sparse endings out, where networks had failed before. It was thrown away before any
search, after the independent review.
The rows are taken in the order of a salted SHA-256. The prover then gives the shortest
mate. Rows whose proved distance is not the label are dropped and counted. The first SHORT rows with a proved mate in 2 or 3 and the first LONG rows with one in
4 to 6 are the suite. MATES.tsv has the columns id, fen, proved distance, source row, and the order of the hash.
"""
import bz2
import csv
import gzip
import hashlib
import io
import json
import lzma
import os
import re
import subprocess
import sys
import tarfile
import zipfile
import zlib
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[3] / "tools"
SALT = "default-network-assessment-20270101 "
SHORT, LONG = 1_000, 500
HOLDOUT = range(100_000, 150_000)
BOARD = re.compile(rb"(?<![A-Za-z0-9/])((?:[pnbrqkPNBRQK1-8]{1,8}/){7}[pnbrqkPNBRQK1-8]{1,8})[ _]([wb])(?![A-Za-z0-9])")
TOOLCHAINS = ("libcublas", "cuda_", "jdk.")  # downloaded archives of compilers and libraries
LARGEST = 400 * 1024 * 1024
SKIP = {".bf", ".jar", ".class", ".exe", ".dll", ".parquet", ".bin", ".nnue", ".u64", ".rtbw", ".rtbz", ".png", ".so", ".pdf", ".npy", ".pt"}


def canonical(board, turn):
    """The position seen by the side to move, and the smaller one of it and its left-right mirror image. Castling and en passant are left out."""
    if turn == "b":
        board = "/".join(reversed(board.split("/"))).swapcase()
    return min(board, "/".join(rank[::-1] for rank in board.split("/")))


def keys_in(data):
    return {canonical(m[1].decode(), m[2].decode()) for m in BOARD.finditer(data)}


def read_all(name, data, keys, count):
    """Adds the positions of one file. Archives (zip, tar) are read member by member and gz, xz and bz2 are unpacked, also inside each other."""
    for magic, unpack in ((b"\x1f\x8b", gzip.decompress), (b"\xfd7zXZ", lzma.decompress), (b"BZh", bz2.decompress)):
        if data.startswith(magic):
            try:
                read_all(name, unpack(data), keys, count)
            except (OSError, EOFError, lzma.LZMAError, zlib.error):
                count["unreadable archive"] += 1
            return
    if data[257:262] == b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for member in t:
                if member.isfile() and Path(member.name).suffix.lower() not in SKIP:
                    read_all(member.name, t.extractfile(member).read(), keys, count)
        return
    if data[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for member in z.namelist():
                    read_all(member, z.read(member), keys, count)
            return
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
            count["unreadable archive"] += 1
            return
    count["texts"] += 1
    keys |= keys_in(data)


def git_blobs(repo):
    """(path, content) of every blob that any ref reaches, once."""
    listing = subprocess.run(["git", "-C", repo, "rev-list", "--objects", "--branches", "--remotes", "--tags"], capture_output=True, check=True).stdout
    names = dict((line.split(b" ", 1) + [b""])[:2] for line in listing.splitlines())
    feed = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    out, _ = feed.communicate(b"\n".join(names) + b"\n")
    blobs = [sha for sha, kind, size in (line.split() for line in out.splitlines()) if kind == b"blob" and int(size) <= LARGEST
             and Path(names[sha].decode(errors="replace")).suffix.lower() not in SKIP]
    p = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in blobs:
        p.stdin.write(sha + b"\n")
        p.stdin.flush()
        size = int(p.stdout.readline().split()[2])
        data = p.stdout.read(size)
        p.stdout.read(1)
        yield names[sha].decode(errors="replace"), data
    p.stdin.close()
    p.wait()


def files_of(place):
    """Every file of a place that can hold text. Clones of the repository are left out: what they track is in the versions read from git."""
    if place.is_file():
        yield place
        return
    for folder, inner, names in os.walk(place):
        inner[:] = sorted(d for d in inner if d != ".git" and not (Path(folder) / d / ".git").exists())
        yield from (Path(folder) / n for n in sorted(names) if Path(n).suffix.lower() not in SKIP and not n.startswith(TOOLCHAINS))


def used(out, repo, *places):
    keys, count, report = set(), Counter(), []

    def note(label, before, texts):
        """After every place, so that an interrupted run leaves what it has."""
        report.append({"place": label, "texts": count["texts"] - texts, "new_positions": len(keys) - before})
        text = "".join(k + "\n" for k in sorted(keys))
        Path(out).write_text(text)
        digest = hashlib.sha256(text.encode()).hexdigest()
        Path(out).with_suffix(".json").write_text(json.dumps({"positions": len(keys), "sha256": digest, "counts": dict(count), "places": report}, indent=1) + "\n")
        print(report[-1], flush=True)
    before, texts = 0, 0
    for name, data in git_blobs(repo):
        read_all(name, data, keys, count)
    note("every version on branches, remote branches and tags", before, texts)
    for place in map(Path, places):
        before, texts = len(keys), count["texts"]
        for f in files_of(place):
            try:
                if f.stat().st_size > LARGEST:
                    count["larger than the limit"] += 1
                    print("not read, too large:", f.name, flush=True)
                    continue
                read_all(f.name, f.read_bytes(), keys, count)
            except OSError:
                count["unreadable"] += 1
        note(place.name, before, texts)
    print("complete:", len(keys), "positions", flush=True)


def pawns(board):
    return "".join(c if c in "pP/" else "." * (int(c) if c.isdigit() else 1) for c in board)


def pawn_key(board, turn):
    """The pawn structure as canonical() sees it, so a flipped or mirrored structure is the same one."""
    if turn == "b":
        board = "/".join(reversed(board.split("/"))).swapcase()
    one = pawns(board)
    return min(one, "/".join(rank[::-1] for rank in one.split("/")))


def squares(board, turn):
    """The 64 squares as the side to move sees them."""
    if turn == "b":
        board = "/".join(reversed(board.split("/"))).swapcase()
    return "".join(c if not c.isdigit() else "." * int(c) for c in board.replace("/", ""))


def near(one, two):
    """For two positions of the same pawn_key()."""
    other = "".join(two[i:i + 8][::-1] for i in range(0, 64, 8))
    return sum(c in "pP" for c in one) >= 6 or min(sum(a != b for a, b in zip(one, x)) for x in (two, other)) <= 6


def composition(rows):
    """Share in percent of some kinds of position among the short and the long mates of (FEN, distance)."""
    out = {}
    for name, part in (("short", [f for f, m in rows if m <= 3]), ("long", [f for f, m in rows if m > 3])):
        boards = [f.split()[0] for f in part]
        men, pawn = [sum(c.isalpha() for c in b) for b in boards], [sum(c in "pP" for c in b) for b in boards]
        out[name] = {"positions": len(part), "2 to 7 men": round(100 * sum(m <= 7 for m in men) / len(part), 1), "8 to 16 men": round(100 * sum(8 <= m <= 16 for m in men) / len(part), 1),
                     "17 to 32 men": round(100 * sum(m >= 17 for m in men) / len(part), 1), "no pawns": round(100 * sum(p == 0 for p in pawn) / len(part), 1), "mean pawns": round(sum(pawn) / len(part), 2)}
    return out


def order(fen):
    return hashlib.sha256((SALT + fen).encode()).hexdigest()


def reachable(fen):
    sys.path.insert(0, str(HERE.parent / "2026-12-20-empyrean-1-adoption-policies-data"))
    from policy_effect import unreachable
    return not unreachable(fen)


def draw(source, used_file, jar, out, *earlier):
    import chess
    sys.path.insert(0, str(TOOLS))
    from mate_moves import Prover, Query
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    taken, count = set(Path(used_file).read_text().split()), Counter()
    before, groups = [], defaultdict(list)
    for f in earlier:
        for line in Path(f).read_text().splitlines():
            board, turn = line.split("\t")[0].split()[:2]
            groups[pawn_key(board, turn)].append(squares(board, turn))
            assert canonical(board, turn) in taken, "an earlier mate suite is not among the used positions"
    old = [line.split("\t") for line in Path(earlier[0]).read_text().splitlines()[:1000]]
    before = [(fen, abs(int(mate))) for fen, mate, _ in old]
    count["positions of earlier suites"] = sum(map(len, groups.values()))
    found = []
    for row, (fen, _, mate) in enumerate(csv.reader(open(source, newline=""))):
        if not mate or not 2 <= int(mate) <= 6:
            continue
        count["mates in 2 to 6 in the source"] += 1
        board, turn = fen.split()[:2]
        if row in HOLDOUT:
            count["dropped: holdout rows"] += 1
        elif canonical(board, turn) in taken:
            count["dropped: used position"] += 1
        else:
            found.append((order(fen), fen + " 0 1", int(mate), row))
    ranked, earlier_suites = [], {k: len(v) for k, v in groups.items()}
    for item in sorted(found):
        here = item[1].split()[:2]
        group, mine = groups[pawn_key(*here)], squares(*here)
        like = next((k for k, x in enumerate(group) if near(mine, x)), None)
        if like is not None:
            count["dropped: near duplicate of an earlier suite" if like < earlier_suites.get(pawn_key(*here), 0) else "dropped: near duplicate of a row before it"] += 1
            continue
        if not chess.Board(item[1]).is_valid():
            count["dropped: not legal"] += 1
        elif not reachable(item[1]):
            count["dropped: material cannot arise"] += 1
        else:
            ranked.append(item)
            group.append(mine)
    count["candidates"] = len(ranked)
    # The prover is asked in the order of the hash until both parts are full.
    prover, parts, limits, at = Prover(Path(jar), cache=out / "distances.jsonl"), {"short": [], "long": []}, {"short": SHORT, "long": LONG}, 0
    while any(len(parts[k]) < limits[k] for k in parts) and at < len(ranked):
        batch = [i for i in ranked[at:at + 400] if len(parts["short" if i[2] <= 3 else "long"]) < limits["short" if i[2] <= 3 else "long"]]
        at += 400
        answers = prover.ask(Query("any", fen, (), "-", mate) for _, fen, mate, _ in batch)
        for digest, fen, mate, row in batch:
            verdict, part = answers[Query("any", fen, (), "-", mate)], "short" if mate <= 3 else "long"
            if verdict.proved != mate:
                count["dropped: label is not the proved distance" if verdict.proved else "dropped: no proof within the budget or no such mate"] += 1
            elif len(parts[part]) < limits[part]:
                parts[part].append((digest, fen, mate, row))
    for k, wanted in limits.items():
        assert len(parts[k]) == wanted, (k, len(parts[k]), "the source has too few positions")
    suite = sorted(parts["short"] + parts["long"])
    lines = [f"fresh-{n:04d}\t{fen}\t{mate}\t{row}\n" for n, (_, fen, mate, row) in enumerate(suite, 1)]
    keys = [canonical(*line.split("\t")[1].split()[:2]) for line in lines]
    assert len(set(keys)) == len(keys) and not set(keys) & taken
    (out / "fresh-mates.tsv").write_text("".join(lines))
    manifest = {"positions": len(lines), "sha256": hashlib.sha256("".join(lines).encode()).hexdigest(), "salt": SALT,
                "source_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest(), "used_positions": len(taken),
                "used_sha256": hashlib.sha256(Path(used_file).read_bytes()).hexdigest(), "prover": prover.version,
                "by_distance": dict(sorted(Counter(i[2] for i in suite).items())), "white_to_move": sum(" w " in i[1] for i in suite),
                "composition_percent": composition([(i[1], i[2]) for i in suite]), "composition_percent_of_the_registered_suite": composition(before),
                "counts": dict(count)}
    (out / "fresh-mates.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps(manifest, indent=1))


def trained(out, *files):
    """Which positions of the suite a training file holds. A record starts with the occupancy and sixteen bytes of pieces, seen by the side to move. The occupancy
    alone is compared first, in both mirror images, and only its matches are looked at piece by piece."""
    import chess
    import numpy as np
    rows = [line.split("\t") for line in (Path(out) / "fresh-mates.tsv").read_text().splitlines()]
    kind = np.dtype([("occ", "<u8"), ("pcs", "u1", 16), ("rest", "u1", 8)])
    wanted = {}
    for ident, fen, *_ in rows:
        board = chess.Board(fen)
        for mirrored in (False, True):
            placed = {}
            for sq, piece in board.piece_map().items():
                sq = sq if board.turn else sq ^ 56
                placed[sq ^ 7 if mirrored else sq] = ((piece.color != board.turn) << 3) | (piece.piece_type - 1)
            occ = sum(1 << sq for sq in placed)
            wanted.setdefault(occ, []).append((ident, [placed[sq] for sq in sorted(placed)]))
    occupancies, report = np.array(sorted(wanted), dtype=np.uint64), {}
    for name in files:
        data, hits, same = np.memmap(name, dtype=kind, mode="r"), set(), 0
        for start in range(0, len(data), 5_000_000):
            part = np.asarray(data[start:start + 5_000_000])
            for record in part[np.isin(part["occ"], occupancies)]:
                same += 1
                nibbles = [n for b in record["pcs"] for n in (int(b) & 15, int(b) >> 4)]
                hits |= {ident for ident, pieces in wanted[int(record["occ"])] if nibbles[:len(pieces)] == pieces}
        report[Path(name).name] = {"records": len(data), "same_occupancy": same, "positions_in_file": sorted(hits)}
        print(Path(name).name, report[Path(name).name], flush=True)
    (Path(out) / "training-overlap.json").write_text(json.dumps(report, indent=1) + "\n")


def check():
    a = "r1b5/8/8/8/8/8/8/4K2k w"
    flip = "/".join(reversed(a.split()[0].split("/"))).swapcase()
    mirror = "/".join(r[::-1] for r in a.split()[0].split("/"))
    assert canonical(a.split()[0], "w") == canonical(flip, "b") == canonical(mirror, "w") != canonical(a.split()[0], "b")
    text = b'"fen": "r1b5/8/8/8/8/8/8/4K2k w - - 0 1", 1/2-1/2 and a path x/y/z/1/2/3/4/5 b'
    assert keys_in(text) == {canonical(*a.split())}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("a.txt", text)
    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as z:
        z.writestr("inner.zip", buffer.getvalue())
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        member = tarfile.TarInfo("b.txt")
        member.size = len(text)
        t.addfile(member, io.BytesIO(text))
    for packed in (outer.getvalue(), gzip.compress(text), gzip.compress(tar.getvalue()), lzma.compress(tar.getvalue()), bz2.compress(text)):
        keys = set()
        read_all("x", packed, keys, Counter())
        assert keys == {canonical(*a.split())}  # also inside a zip in a zip
    assert pawn_key("8/p7/8/8/8/8/7P/8", "w") == pawn_key("8/7p/8/8/8/8/P7/8", "w") == pawn_key("8/p7/8/8/8/8/7P/8", "b")
    assert pawn_key("8/p7/8/8/8/8/P7/8", "w") != pawn_key("8/p7/8/8/8/8/7P/8", "w")
    thin, moved = squares("8/p7/8/8/3k4/8/7P/4K2Q", "w"), squares("8/7p/8/8/4k3/8/P7/Q2K4", "w")  # the second is the mirror image of the first
    assert near(thin, moved) and not near(thin, squares("k7/p7/8/5n2/8/2R5/5K1P/1R5B", "w"))
    full = squares("4k3/ppp5/8/8/8/8/PPP5/4K2Q", "w")
    assert near(full, squares("k7/ppp4r/8/5n2/8/2R5/PPP2K2/1R5B", "w"))  # 6 pawns: the structure alone is enough
    assert composition([("8/8/8/8/8/8/8/K1k5 w", 2), ("8/p7/8/8/8/8/8/K1k5 w", 5)])["short"]["no pawns"] == 100
    assert reachable("4k3/8/8/8/8/8/8/4K2R w - - 0 1") and not reachable("k3B3/2p1B1PK/ppp1B3/4B3/4p3/4B3/PP2B3/1b2B2B w - - 0 1")  # mates-438
    print("known answers ok")


if __name__ == "__main__":
    what, *args = sys.argv[1:] or [""]
    parts = {"used": used, "draw": draw, "trained": trained, "check": check}
    if what not in parts:
        raise SystemExit(__doc__)
    parts[what](*args)
