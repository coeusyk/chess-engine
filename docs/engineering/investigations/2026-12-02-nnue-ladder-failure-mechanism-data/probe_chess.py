"""Read-only. Needs python-chess and numpy only. Run from the repository root, after dump_stage2.py has written STAGE2.csv:

    uv run --no-project --with chess --with numpy python docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism-data/probe_chess.py . STAGE2.csv OUT.json

Part 1: how quiet the Lichess ladder rows are against the Stage 2 quiet rows, and how well material explains the label in each.
Part 2: when the NNUE side loses material in the stored Stage 1 games.
"""
import csv
import io
import json
import re
import statistics as st
import sys

import chess
import chess.pgn
import numpy as np

REPO, STAGE2, OUT_PATH = sys.argv[1], sys.argv[2], sys.argv[3]
VALUE = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def material(board, color):
    return sum(VALUE[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values())


def non_quiet(board):
    """(in_check, winning_capture_or_promotion). A capture counts as winning when the victim is worth more than the
    attacker or nothing defends the victim's square. This is a proxy for 'stand pat would be wrong', not a full SEE."""
    in_check = board.is_check()
    winning = False
    for move in board.legal_moves:
        if move.promotion:
            winning = True
            break
        if board.is_capture(move):
            victim = board.piece_at(move.to_square)
            victim_value = VALUE[victim.piece_type] if victim else 100
            attacker_value = VALUE[board.piece_at(move.from_square).piece_type]
            if victim_value > attacker_value or not board.attackers(not board.turn, move.to_square):
                winning = True
                break
    return in_check, winning


def pearson(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and a.std() > 0 and b.std() > 0 else float("nan")


def quietness(rows, limit):
    recs = []
    for fen, cp, mate in rows[:limit]:
        board = chess.Board(fen if len(fen.split(" ")) >= 6 else fen + " 0 1")
        in_check, winning = non_quiet(board)
        recs.append((in_check, winning, material(board, board.turn), cp, mate))
    n = len(recs)
    out = {"rows": n, "share_in_check": round(sum(r[0] for r in recs) / n, 4),
           "share_winning_capture_or_promotion": round(sum(r[1] for r in recs) / n, 4),
           "share_non_quiet_either": round(sum(r[0] or r[1] for r in recs) / n, 4),
           "share_mate_label": round(sum(r[4] is not None for r in recs) / n, 4)}
    for label, keep in (("quiet", lambda r: not (r[0] or r[1])), ("non_quiet", lambda r: r[0] or r[1])):
        sel = [r for r in recs if keep(r) and r[4] is None and r[3] is not None and abs(r[3]) <= 1000]
        mat, lab = [r[2] for r in sel], [r[3] for r in sel]
        imbalanced = [(m, l) for m, l in zip(mat, lab) if abs(m) >= 200]
        out[label] = {"nonmate_rows_abs_label_le_1000": len(sel), "pearson_material_label": round(pearson(mat, lab), 4),
                      "label_cp_per_material_cp": round(float(np.polyfit(mat, lab, 1)[0]), 4) if len(sel) > 2 else None,
                      "share_mate_label_in_subset": round(sum(1 for r in recs if keep(r) and r[4] is not None) / max(1, sum(1 for r in recs if keep(r))), 4),
                      "material_imbalance_200_plus_rows": len(imbalanced),
                      "share_label_sign_matches_material_when_imbalanced": round(sum(1 for m, l in imbalanced if m * l > 0) / max(1, len(imbalanced)), 4)}
    return out


def read_rows(path, start, stop):
    rows = []
    with open(path, newline="") as f:
        for i, row in enumerate(csv.reader(f)):
            if i < start:
                continue
            if i >= stop:
                break
            rows.append((row[0], float(row[1]) if row[1] != "" else None, int(row[2]) if len(row) > 2 and row[2] != "" else None))
    return rows


COMMENT = re.compile(r"([+-]?[\d.]+|[+-]?M\d+)/(\d+) ([\d.]+)s")


def games_report(path, skip_first):
    text = open(path, encoding="utf-8").read()
    handle = io.StringIO(text)
    rows = []
    index = 0
    while True:
        game = chess.pgn.read_game(handle)
        if game is None:
            break
        index += 1
        if index <= skip_first:
            continue
        nnue_white = game.headers["White"] == "NEW"
        nnue_color = chess.WHITE if nnue_white else chess.BLACK
        board = game.board()
        balance, scores = [], []
        own = 0
        for node in game.mainline():
            mover = board.turn
            board.push(node.move)
            if mover == nnue_color:
                own += 1
                m = COMMENT.search(node.comment or "")
                scores.append((own, None if not m or "M" in m.group(1) else float(m.group(1)), int(m.group(2)) if m else None))
            balance.append((own, material(board, nnue_color)))
        result = game.headers["Result"]
        lost = (result == "0-1") == nnue_white and result != "1/2-1/2"

        def first_stable(threshold):
            for i, (k, b) in enumerate(balance):
                if b <= -threshold and all(b2 <= -threshold for _, b2 in balance[i:i + 6]):
                    return k
            return None

        pawn, piece = first_stable(100), first_stable(300)
        score_before = None
        if piece is not None:
            prior = [s for k, s, _ in scores if k <= piece and s is not None]
            score_before = prior[-1] if prior else None
        rows.append({"lost": lost, "own_moves": own, "pawn_down_at": pawn, "piece_down_at": piece,
                     "nnue_score_at_piece_loss": score_before, "final_balance": balance[-1][1] if balance else 0})
    lost = [r for r in rows if r["lost"]]
    pawn = [r["pawn_down_at"] for r in lost if r["pawn_down_at"] is not None]
    piece = [r["piece_down_at"] for r in lost if r["piece_down_at"] is not None]
    seen = [r["nnue_score_at_piece_loss"] for r in lost if r["nnue_score_at_piece_loss"] is not None]
    return {
        "games_used": len(rows), "lost": len(lost),
        "lost_with_stable_pawn_deficit": len(pawn), "median_own_move_pawn_deficit": st.median(pawn) if pawn else None,
        "lost_with_stable_300cp_deficit": len(piece), "median_own_move_300cp_deficit": st.median(piece) if piece else None,
        "quartiles_own_move_300cp_deficit": [round(q, 1) for q in st.quantiles(piece, n=4)] if len(piece) > 3 else None,
        "share_300cp_deficit_by_own_move_10": round(sum(1 for p in piece if p <= 10) / max(1, len(lost)), 3),
        "share_300cp_deficit_by_own_move_20": round(sum(1 for p in piece if p <= 20) / max(1, len(lost)), 3),
        "median_nnue_own_score_when_300cp_down": st.median(seen) if seen else None,
        "share_nnue_own_score_above_minus_half_pawn_when_300cp_down": round(sum(1 for s in seen if s > -0.5) / max(1, len(seen)), 3),
        "median_final_material_balance_in_losses": st.median(r["final_balance"] for r in lost) if lost else None,
        "median_own_moves_in_losses": st.median(r["own_moves"] for r in lost) if lost else None,
    }


def main():
    out = {}
    ladder = read_rows(f"{REPO}/trainer/outputs/datasets/stage1-lichess-ladder-1p3m/stage1.csv", 100_000, 150_000)
    stage2 = read_rows(STAGE2, 0, 10**9)
    out["quietness"] = {"lichess_ladder_holdout_first_20000": quietness(ladder, 20_000),
                        "stage2_quiet_sf_20000": quietness(stage2, 20_000)}
    base = f"{REPO}/tools/output/nnue-ladder-stage1-2026-12-02"
    out["games_excluding_first_6_per_run"] = {
        arm: games_report(f"{base}/{arm}/match.pgn", 6)
        for arm in ("control-e3-repaired", "arm-100000-k62", "arm-100000-k400", "arm-1000000-k62", "arm-1000000-k400")}
    with open(OUT_PATH, "w", encoding="ascii") as f:
        f.write(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
