#!/usr/bin/env python3
"""Cut and freeze fresh qualification position sets for Empyrean I candidate qualification (#562).

Produces:
  - qual-mates.jsonl   (1,000 attacker mates: 250 each exact M2, M3, M4, M5 from Lichess puzzle game buckets 6..9)
  - qual-endgame.jsonl (9,100 positions: 14 classes x 650, generator seed 2026122103, Syzygy 3-5 man WDL)
  - sets-manifest.json (counts, skip counts, seed, buckets, exclusion key counts)
  - sets.SHA256SUMS    (SHA-256 of the two JSONL files)

Enforces zero canonical overlap with the study's exclusion lists and with the reserved V3 sets.
Game bucket formula matches r3_tools/src/bin/prep_r3.rs: vexnet::mix(FNV-1a(base_game_id)) % 20.
The study used buckets 0..5; this script selects buckets 6..9 directly from the pinned parquet files.

Run with: uv run --offline --with chess --with numpy --with pyarrow python cut_qual_sets.py
"""
import hashlib
import json
import pathlib
import random
from collections import Counter

import chess
import chess.syzygy
import numpy as np
import pyarrow.parquet as pq

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[3]
WORK_S = REPO_ROOT.parent / "vex-nnue-work" / "successor"
WORK_R3 = REPO_ROOT.parent / "vex-nnue-work" / "direction-study"
SYZ_DIR = WORK_S / "data" / "syzygy-345"
PUZ_DIR = WORK_S / "data" / "puzzles"
EXCL_DIR = WORK_R3 / "exclusions"
V3_DIR = REPO_ROOT / "docs" / "engineering" / "investigations" / "2026-12-20-empyrean-direction-study-data" / "v3-reserved-sets"
OUT_DIR = HERE / "sets"

SEED = 2026122103
BUCKETS = {6, 7, 8, 9}
MASK64 = (1 << 64) - 1
FNV_OFFSET = 0xcbf29ce484222325
FNV_PRIME = 0x0100000001b3


def mix64(z: int) -> int:
    z = (z + 0x9e3779b97f4a7c15) & MASK64
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & MASK64
    return (z ^ (z >> 31)) & MASK64


def fnv_bucket(base_gid: str) -> int:
    h = FNV_OFFSET
    for byte in base_gid.encode("utf-8"):
        h = ((h ^ byte) * FNV_PRIME) & MASK64
    return mix64(h) % 20


PT_MAP = {chess.PAWN: 0, chess.KNIGHT: 1, chess.BISHOP: 2, chess.ROOK: 3, chess.QUEEN: 4, chess.KING: 5}


def canon_key(board: chess.Board) -> int:
    stm_w = board.turn == chess.WHITE
    a = 0
    m = 0
    for sq, piece in board.piece_map().items():
        theirs = 0 if ((piece.color == chess.WHITE) == stm_w) else 1
        rel_sq = sq if stm_w else (sq ^ 56)
        pc = (theirs << 3) | PT_MAP[piece.piece_type]
        a ^= mix64(pc * 64 + rel_sq)
        m ^= mix64(pc * 64 + (rel_sq ^ 7))
    return mix64(min(a, m))


class SortedU64Set:
    def __init__(self, paths):
        self.arrs = [np.memmap(p, dtype="<u8", mode="r") for p in paths]

    def __contains__(self, x: int) -> bool:
        val = np.uint64(x)
        for arr in self.arrs:
            i = int(np.searchsorted(arr, val))
            if i < len(arr) and arr[i] == val:
                return True
        return False

    def __len__(self) -> int:
        return sum(len(a) for a in self.arrs)


ENDGAME_CLASSES = [
    ("KPK",   "P",  ""),
    ("KPPK",  "PP", ""),
    ("KPvKP", "P",  "p"),
    ("KRK",   "R",  ""),
    ("KRPKR", "RP", "r"),
    ("KRKP",  "R",  "p"),
    ("KQK",   "Q",  ""),
    ("KQKR",  "Q",  "r"),
    ("KBNK",  "BN", ""),
    ("KBBK",  "BB", ""),
    ("KRKB",  "R",  "b"),
    ("KRKN",  "R",  "n"),
    ("KPPKP", "PP", "p"),
    ("KBPKB", "BP", "b"),
]
CHAR_TO_PT = {"P": chess.PAWN, "N": chess.KNIGHT, "B": chess.BISHOP, "R": chess.ROOK, "Q": chess.QUEEN}


def random_legal_board(rng: random.Random, w_pieces: str, b_pieces: str, stm_white: bool):
    for _ in range(500):
        sqs = rng.sample(range(64), 2 + len(w_pieces) + len(b_pieces))
        b = chess.Board.empty()
        b.turn = chess.WHITE if stm_white else chess.BLACK
        b.set_piece_at(sqs[0], chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(sqs[1], chess.Piece(chess.KING, chess.BLACK))
        idx = 2
        ok = True
        for ch in w_pieces:
            pt = CHAR_TO_PT[ch]
            sq = sqs[idx]
            idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False
                break
            b.set_piece_at(sq, chess.Piece(pt, chess.WHITE))
        if not ok:
            continue
        for ch in b_pieces:
            pt = CHAR_TO_PT[ch.upper()]
            sq = sqs[idx]
            idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False
                break
            b.set_piece_at(sq, chess.Piece(pt, chess.BLACK))
        if not ok or not b.is_valid() or b.is_checkmate() or b.is_stalemate():
            continue
        return b
    return None


def probe_wdl_safe(tb, b: chess.Board) -> int:
    if b.is_insufficient_material():
        return 0
    return int(tb.probe_wdl(b))


def move_class(board: chess.Board, mv: chess.Move) -> str:
    if board.is_check():
        return "in_check"
    if mv.promotion is not None:
        return "promotion"
    if board.is_capture(mv):
        return "capture"
    return "quiet"


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return h.hexdigest()


def load_v3_canon_keys(v3_dir: pathlib.Path) -> set[int]:
    keys: set[int] = set()
    for name in ("v3-endgame.jsonl", "v3-mates.jsonl", "v3-defence.jsonl", "v3-general.jsonl"):
        p = v3_dir / name
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                row = json.loads(line)
                keys.add(canon_key(chess.Board(row["fen"])))
    return keys


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)

    excl_paths = [
        WORK_S / "slice2" / "exclusions" / "slice2-exclusion-canon.u64",
        EXCL_DIR / "r2_train_canon.u64",
        EXCL_DIR / "r2_tm_canon.u64",
        EXCL_DIR / "r2_tu_canon.u64",
        EXCL_DIR / "r3-exclusion-canon.u64",
        EXCL_DIR / "r3_extra_excl_canon.u64",
    ]
    print("Loading exclusion sets...", flush=True)
    excl = SortedU64Set(excl_paths)
    v3_keys = load_v3_canon_keys(V3_DIR)
    print(f"Loaded {len(excl):,} u64 exclusion keys + {len(v3_keys):,} direct V3 canonical keys.", flush=True)

    def is_excluded(k: int) -> bool:
        return k in v3_keys or k in excl

    manifest = {
        "seed": SEED,
        "mate_buckets": sorted(BUCKETS),
        "excl_files": [p.name for p in excl_paths],
        "excl_u64_keys": len(excl),
        "v3_direct_canon_keys": len(v3_keys),
    }

    # 1. qual-endgame.jsonl (9,100: 14 classes x 650, balanced STM, Syzygy 3-5 man)
    eg_rows = []
    eg_skipped_excl = 0
    used_canon: set[int] = set()
    with chess.syzygy.open_tablebase(str(SYZ_DIR)) as tb:
        for cls, wp, bp in ENDGAME_CLASSES:
            for stm_w in (True, False):
                got = 0
                while got < 325:
                    b = random_legal_board(rng, wp, bp, stm_w)
                    if b is None:
                        continue
                    ck = canon_key(b)
                    if ck in used_canon or is_excluded(ck):
                        eg_skipped_excl += 1
                        continue
                    wdl = probe_wdl_safe(tb, b)
                    used_canon.add(ck)
                    eg_rows.append({
                        "id": f"qeg-{cls}-{'s' if stm_w else 'w'}-{got:03d}",
                        "class": cls,
                        "fen": b.fen(),
                        "stronger_to_move": stm_w,
                        "wdl": wdl,
                    })
                    got += 1
            print(f"  qual-endgame {cls}: 650 ok", flush=True)
    manifest["qual_endgame"] = {
        "n": len(eg_rows),
        "skipped_excl": eg_skipped_excl,
        "wdl_counts": dict(sorted(Counter(r["wdl"] for r in eg_rows).items())),
    }

    # 2. qual-mates.jsonl (1,000 attacker mates: 250 each exact M2..M5, game buckets 6..9)
    parquets = sorted(PUZ_DIR.glob("train-*.parquet"))
    assert parquets, f"no parquet files found in {PUZ_DIR}"
    cands_by_m: dict[int, list] = {2: [], 3: [], 4: [], 5: []}
    seen_games: set[str] = set()
    total_rows = 0
    for pq_path in parquets:
        pf = pq.ParquetFile(pq_path)
        for batch in pf.iter_batches(batch_size=65536, columns=["PuzzleId", "GameId", "FEN", "Moves", "Rating", "Themes"]):
            d = batch.to_pydict()
            n = len(d["PuzzleId"])
            total_rows += n
            for i in range(n):
                g_raw = d["GameId"][i] or ""
                g = g_raw.split("#", 1)[0].split("/", 1)[0]
                bk = fnv_bucket(g)
                if bk not in BUCKETS:
                    continue
                ths = d["Themes"][i] or []
                mate_d = 0
                for t in ths:
                    if t == "mateIn2":
                        mate_d = 2
                        break
                    elif t == "mateIn3":
                        mate_d = 3
                        break
                    elif t == "mateIn4":
                        mate_d = 4
                        break
                    elif t == "mateIn5":
                        mate_d = 5
                        break
                if mate_d == 0 or len(cands_by_m[mate_d]) >= 6000:
                    continue
                moves_str = d["Moves"][i] or ""
                if (len(moves_str.split()) - 1 + 1) // 2 != mate_d:
                    continue
                if g in seen_games:
                    continue
                seen_games.add(g)
                cands_by_m[mate_d].append((
                    bk, d["PuzzleId"][i], g, d["FEN"][i], moves_str, int(d["Rating"][i] or 0), ",".join(ths)
                ))
        print(f"  scanned {pq_path.name}: rows={total_rows:,} cands={ {m: len(v) for m, v in cands_by_m.items()} }", flush=True)
        if all(len(v) >= 6000 for v in cands_by_m.values()):
            break

    mate_rows = []
    mate_skip_excl = 0
    mate_skip_ply = 0
    mate_att_classes: Counter = Counter()
    mate_buckets_used: Counter = Counter()
    for m in (2, 3, 4, 5):
        rng.shuffle(cands_by_m[m])
        got = 0
        for bk, pid, gid, fen, moves_str, rating, themes in cands_by_m[m]:
            if got >= 250:
                break
            moves = moves_str.split()
            if len(moves) < 2:
                continue
            exact_m = (len(moves[1:]) + 1) // 2
            if exact_m != m:
                mate_skip_ply += 1
                continue
            try:
                b0 = chess.Board(fen)
                mv0 = chess.Move.from_uci(moves[0])
                if mv0 not in b0.legal_moves:
                    continue
                b1 = b0.copy()
                b1.push(mv0)
                mv1 = chess.Move.from_uci(moves[1])
                if mv1 not in b1.legal_moves:
                    continue
                b2 = b1.copy()
                b2.push(mv1)
                line_boards = [b0, b1, b2]
                if len(moves) >= 3:
                    mv2 = chess.Move.from_uci(moves[2])
                    if mv2 in b2.legal_moves:
                        b3 = b2.copy()
                        b3.push(mv2)
                        line_boards.append(b3)
            except Exception:
                continue
            lks = [canon_key(bx) for bx in line_boards]
            if any(k in used_canon or is_excluded(k) for k in lks):
                mate_skip_excl += 1
                continue
            used_canon.add(lks[1])
            att_mc = move_class(b1, mv1)
            mate_att_classes[att_mc] += 1
            mate_buckets_used[bk] += 1
            mate_rows.append({
                "id": f"qm-M{m}-{got:03d}-A",
                "puzzle_id": pid,
                "bucket": bk,
                "role": "attacker",
                "exact_mate_in": m,
                "fen": b1.fen(),
                "att_move_class": att_mc,
                "solution_uci": moves[1:],
                "themes": themes,
            })
            got += 1
        assert got == 250, f"only got {got} exact M{m} puzzles"
        print(f"  qual-mates exact M{m}: 250 ok", flush=True)

    manifest["qual_mates"] = {
        "n": len(mate_rows),
        "parquet_rows_scanned": total_rows,
        "skipped_excl_or_1ply": mate_skip_excl,
        "skipped_wrong_exact_ply": mate_skip_ply,
        "attacker_move_classes": dict(sorted(mate_att_classes.items())),
        "bucket_counts": dict(sorted(mate_buckets_used.items())),
        "parquet_files": [p.name for p in parquets],
    }

    for fname, rows in (("qual-mates.jsonl", mate_rows), ("qual-endgame.jsonl", eg_rows)):
        p = OUT_DIR / fname
        with open(p, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")

    sums = [f"{sha256_file(OUT_DIR / fname)}  {fname}" for fname in ("qual-mates.jsonl", "qual-endgame.jsonl")]
    (OUT_DIR / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("DONE! Wrote qual-mates.jsonl, qual-endgame.jsonl, SHA256SUMS, manifest.json", flush=True)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
