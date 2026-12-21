#!/usr/bin/env python3
"""Cut and freeze brand-new, untouched R3 validation sets:
  - v3-endgame.jsonl  (9,100: 14 classes x 650, fresh seed 202612210, Syzygy 3-5 man WDL)
  - v3-mates.jsonl    (1,000 attacker + 1,000 defender, bucket 2, exact M2/M3/M4/M5 ply counts!)
  - v3-defence.jsonl  (720 Syzygy draws fresh seed + 600 tactical refutations bucket 3)
  - v3-general.jsonl  (3,000 non-mate pre-blunder FENs bucket 4, Stockfish 19 50k nodes, skip mates)

Enforces zero canonical overlap against:
  - slice2-exclusion-canon.u64 (holdout, yardstick, recovered_114, tools_endgame_20, R2 reserved, all spent sets)
  - R2 actual train.bf, slice2/tm/train.bf, slice2/tu/train.bf (fixing review B1!)
  - cross-set uniqueness across all V3-* sets
  - 1-ply line neighbors (b0..b3 for V3-mates, b0..b2 for V3-defence tac, b0 for V3-general)

Also writes r3-extra-excl-canon.u64 (all V3-* keys + 1-ply neighbors) for merging into r3-exclusion-canon.u64.
Run with: uv run --offline --with chess --with numpy python cut_v3_sets.py
"""
import bisect
import hashlib
import json
import pathlib
import random
import subprocess
import sys
from collections import Counter

import chess
import chess.syzygy
import numpy as np

WORK_S = pathlib.Path("../vex-nnue-work/successor")
WORK_R3 = pathlib.Path("../vex-nnue-work/direction-study")
SYZ_DIR = WORK_S / "data/syzygy-345"
PUZ_TSV = WORK_R3 / "v3-sets/puzzles-b234.tsv"
EXCL_BASE_DIR = WORK_R3 / "exclusions"
OUT_DIR = pathlib.Path("../chess-engine-wt-empyrean-direction/docs/engineering/investigations/2026-12-20-empyrean-direction-study-data/v3-reserved-sets")
SF_BIN = "stockfish"
SF_NAME = "Stockfish 18 (native Linux)"
SF_SHA256 = "65c1e4dade6102e4f8219be7d24181d25e7e1b6f039a20b3ae49488623ba61e5"
SEED = 202612210

MASK64 = (1 << 64) - 1
def mix64(z: int) -> int:
    z = (z + 0x9e3779b97f4a7c15) & MASK64
    z = ((z ^ (z >> 30)) * 0xbf58476d1ce4e5b9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94d049bb133111eb) & MASK64
    return (z ^ (z >> 31)) & MASK64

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
    """Zero-copy read-only memmap wrapper over multiple sorted .u64 files (fits safely in 11 GiB RAM)."""
    def __init__(self, paths):
        self.arrs = [np.memmap(p, dtype="<u8", mode="r") for p in paths]
    def __contains__(self, x: int) -> bool:
        val = np.uint64(x)
        for a in self.arrs:
            i = int(np.searchsorted(a, val))
            if i < len(a) and a[i] == val:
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
SYM_DRAW_CLASSES = [
    ("KRKB",           "R",  "b"),
    ("KRKN",           "R",  "n"),
    ("KNNK",           "NN", ""),
    ("KBBK_same_draw", "BB", ""),
    ("KBPK_wrong_draw","BP", ""),
    ("KQKP_draw",      "Q",  "p"),
]
CHAR_TO_PT = {"P": chess.PAWN, "N": chess.KNIGHT, "B": chess.BISHOP, "R": chess.ROOK, "Q": chess.QUEEN}

def random_legal_board(rng: random.Random, w_pieces: str, b_pieces: str, stm_white: bool, same_color_b: bool = False):
    for _ in range(500):
        sqs = rng.sample(range(64), 2 + len(w_pieces) + len(b_pieces))
        b = chess.Board.empty()
        b.turn = chess.WHITE if stm_white else chess.BLACK
        b.set_piece_at(sqs[0], chess.Piece(chess.KING, chess.WHITE))
        b.set_piece_at(sqs[1], chess.Piece(chess.KING, chess.BLACK))
        idx = 2
        ok = True
        b_colors = []
        for ch in w_pieces:
            pt = CHAR_TO_PT[ch]
            sq = sqs[idx]; idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False; break
            if same_color_b and pt == chess.BISHOP:
                b_colors.append((chess.square_file(sq) + chess.square_rank(sq)) % 2)
            b.set_piece_at(sq, chess.Piece(pt, chess.WHITE))
        if not ok:
            continue
        if same_color_b and (len(b_colors) != 2 or b_colors[0] != b_colors[1]):
            continue
        for ch in b_pieces:
            pt = CHAR_TO_PT[ch.upper()]
            sq = sqs[idx]; idx += 1
            if pt == chess.PAWN and chess.square_rank(sq) in (0, 7):
                ok = False; break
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

def run_sf_labeler(fens: list[str], nodes: int = 50_000) -> list[dict]:
    """Single persistent Stockfish 18 UCI process (native Linux, fixing review M4)."""
    p = subprocess.Popen(
        [SF_BIN], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, bufsize=1,
    )
    def send(s):
        p.stdin.write(s + "\n")
        p.stdin.flush()
    send("uci")
    while True:
        raw = p.stdout.readline()
        if not raw:
            raise RuntimeError("SF18 died during uci")
        if raw.strip() == "uciok":
            break
    send("setoption name Threads value 1")
    send("setoption name Hash value 64")
    send("isready")
    while True:
        raw = p.stdout.readline()
        if not raw:
            raise RuntimeError("SF18 died during isready")
        if raw.strip() == "readyok":
            break
    out = []
    for i, fen in enumerate(fens):
        send(f"position fen {fen}")
        send(f"go nodes {nodes}")
        last_cp = None
        last_mate = None
        last_depth = None
        best = None
        while True:
            raw = p.stdout.readline()
            if not raw:
                raise RuntimeError(f"SF18 died at {i}")
            line = raw.strip()
            if line.startswith("info ") and " score " in line:
                parts = line.split()
                if "depth" in parts:
                    last_depth = int(parts[parts.index("depth") + 1])
                si = parts.index("score")
                if parts[si + 1] == "cp":
                    last_cp = int(parts[si + 2])
                    last_mate = None
                elif parts[si + 1] == "mate":
                    last_mate = int(parts[si + 2])
                    last_cp = None
            elif line.startswith("bestmove "):
                best = line.split()[1]
                break
        out.append({"cp": last_cp, "mate": last_mate, "depth": last_depth, "bestmove": best})
        if (i + 1) % 500 == 0:
            print(f"  SF19 labeled {i + 1}/{len(fens)}", flush=True)
    send("quit")
    p.wait(timeout=10)
    return out

def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    print("Loading exclusion sets (including R2 train.bf, tm/train.bf, tu/train.bf)...", flush=True)
    excl = SortedU64Set([
        WORK_S / "slice2/exclusions/slice2-exclusion-canon.u64",
        EXCL_BASE_DIR / "r2_train_canon.u64",
        EXCL_BASE_DIR / "r2_tm_canon.u64",
        EXCL_BASE_DIR / "r2_tu_canon.u64",
    ])
    print(f"Loaded {len(excl):,} unique excluded canonical keys.", flush=True)

    tb = chess.syzygy.open_tablebase(str(SYZ_DIR))
    used_canon = set()
    extra_excl_keys = []
    manifest = {"seed": SEED, "labeler_bin": SF_BIN, "labeler_name": SF_NAME, "labeler_sha256": SF_SHA256, "labeler_nodes": 50_000, "excl_input_keys": len(excl)}

    # 1. V3-endgame (9,100: 14 classes x 650, balanced STM)
    eg_rows = []
    eg_skipped_excl = 0
    for cls, wp, bp in ENDGAME_CLASSES:
        for stm_i, stm_w in enumerate((True, False)):
            want = 325
            got = 0
            while got < want:
                b = random_legal_board(rng, wp, bp, stm_w)
                if b is None:
                    continue
                ck = canon_key(b)
                if ck in excl or ck in used_canon:
                    eg_skipped_excl += 1
                    continue
                wdl = probe_wdl_safe(tb, b)
                used_canon.add(ck)
                extra_excl_keys.append(ck)
                eg_rows.append({
                    "id": f"v3eg-{cls}-{'s' if stm_w else 'w'}-{got:03d}",
                    "class": cls,
                    "fen": b.fen(),
                    "stronger_to_move": stm_w,
                    "wdl": wdl,
                })
                got += 1
        print(f"  V3-endgame {cls}: 650 ok", flush=True)
    manifest["v3_endgame"] = {"n": len(eg_rows), "skipped_excl": eg_skipped_excl, "wdl_counts": dict(Counter(r["wdl"] for r in eg_rows))}

    # 2. V3-defence TB draws (720: 6 classes x 120)
    def_rows = []
    def_tb_skip = 0
    for cls, wp, bp in SYM_DRAW_CLASSES:
        same_b = (cls == "KBBK_same_draw")
        for stm_w in (True, False):
            got = 0
            while got < 60:
                b = random_legal_board(rng, wp, bp, stm_w, same_color_b=same_b)
                if b is None:
                    continue
                wdl = probe_wdl_safe(tb, b)
                if wdl != 0:
                    continue
                if same_b and not b.is_insufficient_material():
                    continue
                ck = canon_key(b)
                if ck in excl or ck in used_canon:
                    def_tb_skip += 1
                    continue
                used_canon.add(ck)
                extra_excl_keys.append(ck)
                def_rows.append({
                    "id": f"v3def-{cls}-{'s' if stm_w else 'w'}-{got:02d}",
                    "class": cls,
                    "fen": b.fen(),
                    "stronger_to_move": stm_w,
                    "wdl": 0,
                })
                got += 1
        print(f"  V3-defence {cls}: 120 ok", flush=True)
    tb.close()

    # Load extracted puzzle candidates (buckets 2, 3, 4)
    b2_by_m = {2: [], 3: [], 4: [], 5: []}
    b3_rows = []
    b4_rows = []
    with open(PUZ_TSV) as f:
        hdr = f.readline()
        for line in f:
            bk, pid, gid, fen, moves, rating, themes = line.rstrip("\n").split("\t")
            row = (pid, gid, fen, moves.split(), int(rating), themes)
            if bk in ("2", "5"):
                ths = set(themes.split(","))
                for m in (2, 3, 4, 5):
                    if f"mateIn{m}" in ths:
                        b2_by_m[m].append(row)
                        break
            elif bk == "3":
                b3_rows.append(row)
            elif bk == "4":
                b4_rows.append(row)
    for m in (2, 3, 4, 5):
        rng.shuffle(b2_by_m[m])
    rng.shuffle(b3_rows)
    rng.shuffle(b4_rows)

    # 3. V3-mates (bucket 2, EXACT ply count M2..M5, 250 each attacker + 250 defender mirror = 2,000)
    mate_rows = []
    mate_skip_excl = 0
    mate_skip_ply = 0
    mate_att_classes = Counter()
    for m in (2, 3, 4, 5):
        got = 0
        for pid, gid, fen, moves, rating, themes in b2_by_m[m]:
            if got >= 250:
                break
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
                b1 = b0.copy(); b1.push(mv0)
                mv1 = chess.Move.from_uci(moves[1])
                if mv1 not in b1.legal_moves:
                    continue
                b2 = b1.copy(); b2.push(mv1)
                line_boards = [b0, b1, b2]
                if len(moves) >= 3:
                    mv2 = chess.Move.from_uci(moves[2])
                    if mv2 in b2.legal_moves:
                        b3 = b2.copy(); b3.push(mv2)
                        line_boards.append(b3)
            except Exception:
                continue
            lks = [canon_key(bx) for bx in line_boards]
            if any(k in excl or k in used_canon for k in lks):
                mate_skip_excl += 1
                continue
            for k in lks:
                extra_excl_keys.append(k)
            used_canon.add(lks[1])
            used_canon.add(lks[2])
            att_mc = move_class(b1, mv1)
            mate_att_classes[att_mc] += 1
            mate_rows.append({
                "id": f"v3m-M{m}-{got:03d}-A",
                "puzzle_id": pid,
                "role": "attacker",
                "exact_mate_in": m,
                "fen": b1.fen(),
                "att_move_class": att_mc,
                "solution_uci": moves[1:],
                "themes": themes,
            })
            mate_rows.append({
                "id": f"v3m-M{m}-{got:03d}-D",
                "puzzle_id": pid,
                "role": "defender",
                "mate_in_against": m - 1,
                "exact_mate_in": m,
                "fen": b2.fen(),
                "in_check": b2.is_check(),
                "themes": themes,
            })
            got += 1
        assert got == 250, f"only got {got} exact M{m} puzzles"
        print(f"  V3-mates exact M{m}: 250 pairs ok", flush=True)
    manifest["v3_mates"] = {"n_total": len(mate_rows), "n_pairs": len(mate_rows) // 2, "skipped_excl_or_1ply": mate_skip_excl, "skipped_wrong_exact_ply": mate_skip_ply, "attacker_move_classes": dict(mate_att_classes)}

    # 4. V3-defence tactical refutations (bucket 3, 600 rows)
    tac_got = 0
    tac_skip_excl = 0
    for pid, gid, fen, moves, rating, themes in b3_rows:
        if tac_got >= 600:
            break
        if len(moves) < 2:
            continue
        try:
            b0 = chess.Board(fen)
            mv0 = chess.Move.from_uci(moves[0])
            if mv0 not in b0.legal_moves:
                continue
            blunder_cap = b0.is_capture(mv0)
            b1 = b0.copy(); b1.push(mv0)
            blunder_chk = b1.is_check()
            if not (blunder_cap or blunder_chk):
                continue
            mv1 = chess.Move.from_uci(moves[1])
            if mv1 not in b1.legal_moves:
                continue
            b2 = b1.copy(); b2.push(mv1)
            line_boards = [b0, b1, b2]
        except Exception:
            continue
        lks = [canon_key(bx) for bx in line_boards]
        if any(k in excl or k in used_canon for k in lks):
            tac_skip_excl += 1
            continue
        for k in lks:
            extra_excl_keys.append(k)
        used_canon.add(lks[1])
        def_rows.append({
            "id": f"v3def-tac-{tac_got:03d}",
            "class": "tactical_refutation",
            "puzzle_id": pid,
            "fen": b1.fen(),
            "blunder_was_capture": blunder_cap,
            "blunder_was_check": blunder_chk,
            "ref_move_class": move_class(b1, mv1),
            "themes": themes,
        })
        tac_got += 1
    assert tac_got == 600, f"only got {tac_got} tac refutations"
    manifest["v3_defence"] = {"n_total": len(def_rows), "n_tb_draw": 720, "n_tac_ref": 600, "tb_skipped_excl": def_tb_skip, "tac_skipped_excl_or_1ply": tac_skip_excl}

    # 5. V3-general (bucket 4 pre-blunder FENs, Stockfish 19 50k nodes, skip mates)
    gen_cands = []
    gen_skip_excl = 0
    for pid, gid, fen, moves, rating, themes in b4_rows:
        if len(gen_cands) >= 3400:
            break
        try:
            b0 = chess.Board(fen)
            if not b0.is_valid() or b0.is_game_over():
                continue
        except Exception:
            continue
        ck = canon_key(b0)
        if ck in excl or ck in used_canon:
            gen_skip_excl += 1
            continue
        used_canon.add(ck)
        gen_cands.append((pid, fen, ck))
    print(f"Labeling {len(gen_cands)} V3-general candidates with persistent {SF_NAME} (50k nodes)...", flush=True)
    sf_res = run_sf_labeler([x[1] for x in gen_cands], nodes=50_000)
    gen_rows = []
    gen_skip_mate = 0
    gen_classes = Counter()
    for (pid, fen, ck), sr in zip(gen_cands, sf_res):
        if sr["mate"] is not None or sr["cp"] is None or abs(sr["cp"]) > 10_000:
            gen_skip_mate += 1
            continue
        if len(gen_rows) >= 3000:
            break
        b = chess.Board(fen)
        bm = chess.Move.from_uci(sr["bestmove"])
        mc = move_class(b, bm) if bm in b.legal_moves else "unknown"
        gen_classes[mc] += 1
        extra_excl_keys.append(ck)
        gen_rows.append({
            "id": f"v3gen-{len(gen_rows):04d}",
            "puzzle_id": pid,
            "fen": fen,
            "sf_cp_stm": int(sr["cp"]),
            "sf_depth": sr["depth"],
            "sf_bestmove": sr["bestmove"],
            "sf_move_class": mc,
            "men": len(b.piece_map()),
        })
    assert len(gen_rows) == 3000, f"only got {len(gen_rows)} non-mate V3-general rows"
    manifest["v3_general"] = {
        "n": len(gen_rows),
        "skipped_excl": gen_skip_excl,
        "skipped_mate_or_limit": gen_skip_mate,
        "move_classes": dict(gen_classes),
        "mean_depth": round(sum(r["sf_depth"] for r in gen_rows) / len(gen_rows), 2),
        "disclosure": "Pre-blunder Lichess puzzle positions (bucket 4), Stockfish 18 50k nodes (shallower than holdout.bf mean depth 25.5); skews sharper than uniform game positions.",
    }

    # Write JSONLs + extra exclusion u64 + SHA256SUMS + manifest
    for fname, rows in [
        ("v3-endgame.jsonl", eg_rows),
        ("v3-mates.jsonl", mate_rows),
        ("v3-defence.jsonl", def_rows),
        ("v3-general.jsonl", gen_rows),
    ]:
        p = OUT_DIR / fname
        with open(p, "w") as f:
            for r in rows:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
    sums = []
    for fname in ("v3-endgame.jsonl", "v3-mates.jsonl", "v3-defence.jsonl", "v3-general.jsonl"):
        sums.append(f"{sha256_file(OUT_DIR / fname)}  {fname}")
    (OUT_DIR / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    extra_arr = np.unique(np.array(extra_excl_keys, dtype="<u8"))
    extra_path = EXCL_BASE_DIR / "r3_extra_excl_canon.u64"
    extra_arr.tofile(extra_path)
    print(f"DONE! Wrote 4 V3 JSONLs + SHA256SUMS + manifest.json + {len(extra_arr):,} extra excl keys.", flush=True)
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
