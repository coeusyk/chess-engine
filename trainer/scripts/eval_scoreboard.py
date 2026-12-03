"""Zero-game evaluation scoreboard: does an evaluator know what material is worth, and how noisy is it between equal positions?

No training and no match. Every evaluator is scored on the same positions: float NNUE checkpoints through the trainer model, and
Classical through the engine's `eval` command (EvalType=Classical, side-to-move relative centipawns). Two position sets:

  holdout  the common clean holdout of the corrected-label ladder, rows with a non-mate label within 150 cp and 24 or more pieces
           (the removal probe) and rows with equal material and a label within 30 cp (the noise probe)
  games    positions from the stored Stage 1 games (see extract_stage1_game_positions.py), the distribution the engine plays

Per evaluator and set: the mean drop in evaluation when the mover loses one of its own pieces (pawn, knight, bishop, rook, queen), the share
of positions where losing a pawn raises the evaluation, the SD of the output over equal-material rows by phase, the piece drop over that SD
(the numerator pools all probe rows, so only the 24 or more pieces phase is like for like), the side-to-move term, and on the game positions the correlation with Classical.

The gates at the end are PROVISIONAL. They come from the failure-mechanism investigation (docs/engineering/investigations/
2026-12-02-nnue-ladder-failure-mechanism.md, section 10 and its errata) and are printed next to Classical's own values so that they can be
calibrated. Nothing here validates them, and a pass is not a strength claim.

Run from trainer/ on one thread at low priority:

    nice -n 19 uv run --extra train python scripts/eval_scoreboard.py --out OUT.json \\
        --net control=outputs/ladder-2026-12-02/control-e3-repaired/checkpoint.pt --classical-jar JAR [--games-fens FENS.txt]
"""
from __future__ import annotations

import argparse
import json
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

VALUE = {"p": 100, "n": 320, "b": 330, "r": 500, "q": 900, "k": 0}
PIECES = "pnbrq"
MIN_PIECES_PROBE = 24
PROBE_ROWS = 4000
PHASES = {"24_plus": (24, 99), "24_27": (24, 27), "28_plus": (28, 99)}
# Provisional gates, see the module docstring. Each is evaluated per evaluator and reported with Classical beside it.
PROVISIONAL = {"pawn_error_max": 0.05, "knight_over_sd_min": 1.5, "phase": "24_plus"}
_FINAL = re.compile(r"final\s+([+-]?\d+)\s+cp")


def sanitize(fen: str) -> str:
    """Castling rights and the en passant square cleared: neither evaluator reads them and a removed piece can orphan them."""
    parts = fen.split(" ")
    parts = (parts + ["w", "-", "-"][len(parts) - 1:])[:4] if len(parts) < 4 else parts
    parts[2] = "-"
    parts[3] = "-"
    # The ladder datasets store four-field FENs and the engine rejects those, so the move counters are always present.
    parts = (parts + ["0", "1"])[:6] if len(parts) < 6 else parts
    return " ".join(parts)


def piece_count(fen: str) -> int:
    return sum(1 for c in fen.split(" ")[0] if c.isalpha())


def material(fen: str) -> int:
    """Mover-relative material in 100/320/330/500/900 units."""
    parts = fen.split(" ")
    white = sum(VALUE[c.lower()] * (1 if c.isupper() else -1) for c in parts[0] if c.isalpha())
    return white if parts[1] == "w" else -white


def flip_side(fen: str) -> str:
    parts = fen.split(" ")
    parts[1] = "b" if parts[1] == "w" else "w"
    return " ".join(parts)


def _expand(board: str) -> List[str]:
    cells: List[str] = []
    for c in board:
        if c == "/":
            continue
        cells.extend([""] * int(c) if c.isdigit() else [c])
    return cells


def _collapse(cells: List[str]) -> str:
    rows = []
    for r in range(8):
        s, run = "", 0
        for c in cells[r * 8:(r + 1) * 8]:
            if c == "":
                run += 1
            else:
                s += (str(run) if run else "") + c
                run = 0
        rows.append(s + (str(run) if run else ""))
    return "/".join(rows)


def remove_own_piece(fen: str, letter: str) -> Optional[str]:
    """The FEN with the first of the mover's own `letter` pieces removed, or None when the mover has none."""
    parts = fen.split(" ")
    own = letter.upper() if parts[1] == "w" else letter.lower()
    cells = _expand(parts[0])
    if own not in cells:
        return None
    cells[cells.index(own)] = ""
    parts[0] = _collapse(cells)
    return " ".join(parts)


class ClassicalEngine:
    """The engine's own Classical evaluator over UCI `eval`, pipelined in chunks. Single thread, tiny hash."""

    def __init__(self, jar: str):
        # stderr is merged into stdout so that a rejected position (an exception in the engine) can never pass as a stale evaluation
        self.p = subprocess.Popen(["java", "-Xmx256m", "-XX:-UsePerfData", "-jar", jar], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.q: "queue.Queue[Optional[str]]" = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        for c in ("uci", "setoption name Threads value 1", "setoption name Hash value 1", "setoption name EvalType value Classical", "isready"):
            self.p.stdin.write(c + "\n")
        self.p.stdin.flush()
        while self.q.get(timeout=60) != "readyok":
            pass

    def _read(self) -> None:
        for line in self.p.stdout:
            self.q.put(line.rstrip("\n"))
        self.q.put(None)

    def __call__(self, fens: Sequence[str]) -> np.ndarray:
        out: List[float] = []
        for i in range(0, len(fens), 400):
            chunk = fens[i:i + 400]
            self.p.stdin.write("".join(f"position fen {f}\neval\n" for f in chunk))
            self.p.stdin.flush()
            got = 0
            while got < len(chunk):
                line = self.q.get(timeout=120)
                if line is None:
                    raise RuntimeError("engine exited during eval")
                if "Exception" in line or "invalid fen" in line.lower():
                    raise RuntimeError(f"the engine rejected a position: {line}")
                m = _FINAL.search(line)
                if m:
                    out.append(float(m.group(1)))
                    got += 1
        return np.asarray(out, float)

    def close(self) -> None:
        try:
            self.p.stdin.write("quit\n")
            self.p.stdin.flush()
            self.p.wait(timeout=3)
        except Exception:
            self.p.kill()


def net_evaluator(checkpoint: str) -> Callable[[Sequence[str]], np.ndarray]:
    import torch
    from trainer.model.batching import encode_fens
    from trainer.model.network import NnueNet

    torch.set_num_threads(1)
    model = NnueNet(256, 127, 64, 400)
    model.load_state_dict(torch.load(checkpoint, weights_only=False)["model_state_dict"])
    model.eval()

    def evaluate(fens: Sequence[str]) -> np.ndarray:
        out = []
        for i in range(0, len(fens), 8192):
            b = encode_fens(list(fens[i:i + 8192]))
            with torch.no_grad():
                out.append(model(b.us_indices, b.us_offsets, b.them_indices, b.them_offsets).numpy())
        return np.concatenate(out) if out else np.zeros(0)

    return evaluate


def removal_probe(evaluate: Callable[[Sequence[str]], np.ndarray], fens: Sequence[str]) -> Dict:
    base_all = evaluate(fens)
    if len(fens) > 1 and float(base_all.std()) == 0.0:
        raise ValueError("the evaluator returned one value for every position, which means it did not read them")
    result: Dict = {"positions": len(fens), "pieces": {}}
    for letter in PIECES:
        idx, removed = [], []
        for i, f in enumerate(fens):
            r = remove_own_piece(f, letter)
            if r:
                idx.append(i)
                removed.append(r)
        drops = base_all[idx] - evaluate(removed)
        result["pieces"][letter] = {"n": len(idx), "mean_drop": round(float(drops.mean()), 1), "sd_drop": round(float(drops.std()), 1),
                                    "wrong_sign_share": round(float((drops < 0).mean()), 4)}
    m = {k: result["pieces"][k]["mean_drop"] for k in PIECES}
    result["order_ok"] = bool(m["p"] < m["n"] <= m["b"] < m["r"] < m["q"])
    result["pawn_wrong_sign_share"] = result["pieces"]["p"]["wrong_sign_share"]
    result["side_to_move_sum"] = round(float((base_all + evaluate([flip_side(f) for f in fens])).mean()), 1)
    return result


def noise_probe(evaluate: Callable[[Sequence[str]], np.ndarray], equal_fens: Sequence[str]) -> Dict:
    pred = evaluate(equal_fens)
    pc = np.array([piece_count(f) for f in equal_fens])
    out = {}
    for name, (lo, hi) in PHASES.items():
        sel = (pc >= lo) & (pc <= hi)
        out[name] = {"rows": int(sel.sum()), "sd": round(float(pred[sel].std()), 1) if sel.sum() > 2 else None}
    return out


def ratios(removal: Dict, noise: Dict) -> Dict:
    out = {}
    for name, v in noise.items():
        sd = v["sd"]
        out[name] = {"knight_over_sd": round(removal["pieces"]["n"]["mean_drop"] / sd, 2) if sd else None,
                     "rook_over_sd": round(removal["pieces"]["r"]["mean_drop"] / sd, 2) if sd else None}
    return out


def gates(removal: Dict, ratio: Dict) -> Dict:
    r = ratio[PROVISIONAL["phase"]]["knight_over_sd"]
    return {"provisional": True,
            "piece_order": removal["order_ok"],
            "pawn_error_under_limit": removal["pawn_wrong_sign_share"] < PROVISIONAL["pawn_error_max"],
            "knight_over_sd_at_least_min": bool(r is not None and r >= PROVISIONAL["knight_over_sd_min"]),
            "limits": {"pawn_error_max": PROVISIONAL["pawn_error_max"], "knight_over_sd_min": PROVISIONAL["knight_over_sd_min"],
                       "phase": PROVISIONAL["phase"]}}


def pearson(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def select_holdout(holdout) -> Dict[str, List[str]]:
    """From the clean holdout records: the removal probe rows and the equal-material noise rows (all FENs sanitized)."""
    probe, equal = [], []
    for r in holdout:
        if r.label.eval_mate is not None or r.label.eval_cp is None:
            continue
        fen = sanitize(r.fen)
        cp = r.label.eval_cp
        if abs(cp) <= 150 and piece_count(fen) >= MIN_PIECES_PROBE and len(probe) < PROBE_ROWS:
            probe.append(fen)
        if abs(cp) <= 30 and material(fen) == 0:
            equal.append(fen)
    return {"probe": probe, "equal": equal}


def score(name: str, evaluate, sets: Dict[str, Dict[str, List[str]]], classical=None) -> Dict:
    out: Dict = {}
    for set_name, s in sets.items():
        removal = removal_probe(evaluate, s["probe"])
        entry: Dict = {"removal": removal}
        if s.get("equal"):
            noise = noise_probe(evaluate, s["equal"])
            entry["noise"] = noise
            entry["ratios"] = ratios(removal, noise)
            entry["gates"] = gates(removal, entry["ratios"])
        if classical is not None and set_name == "games":
            a, b = evaluate(s["probe"]), classical(s["probe"])
            entry["corr_with_classical"] = round(pearson(a, b), 4)
            entry["mean_abs_diff_to_classical_cp"] = round(float(np.abs(a - b).mean()), 1)
        out[set_name] = entry
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--net", action="append", default=[], metavar="NAME=CHECKPOINT")
    ap.add_argument("--classical-jar", type=Path, default=None)
    ap.add_argument("--games-fens", type=Path, default=None, help="one FEN per line, from extract_stage1_game_positions.py")
    ap.add_argument("--dataset-dir", type=Path, default=Path("outputs/datasets/stage1-lichess-ladder-1p3m"))
    ap.add_argument("--datasets-root", type=Path, default=Path("outputs/datasets"))
    args = ap.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} already exists; refusing to overwrite a scoreboard")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ladder_corrected_labels as L

    rows = L.read_rows(args.dataset_dir, L.SKIP_ROWS + L.HOLDOUT_ROWS)
    holdout, _ = L.common_holdout(rows, L.historical_keys(args.datasets_root))
    sets: Dict[str, Dict[str, List[str]]] = {"holdout": select_holdout(holdout)}
    if args.games_fens:
        games = [sanitize(l.strip()) for l in args.games_fens.read_text().splitlines() if l.strip()]
        sets["games"] = {"probe": [f for f in games if piece_count(f) >= MIN_PIECES_PROBE][:PROBE_ROWS]}
    classical = ClassicalEngine(str(args.classical_jar)) if args.classical_jar else None
    report: Dict = {"holdout_sha256": L.holdout_sha256(holdout), "rows": {k: {kk: len(vv) for kk, vv in v.items()} for k, v in sets.items()},
                    "provisional_note": "gates are provisional and unvalidated, see the module docstring", "evaluators": {}}
    try:
        if classical is not None:
            report["evaluators"]["classical"] = score("classical", classical, sets)
        for spec in args.net:
            name, _, path = spec.partition("=")
            report["evaluators"][name] = score(name, net_evaluator(path), sets, classical)
    finally:
        if classical is not None:
            classical.close()
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="ascii")
    print_summary(report)
    return 0


def print_summary(report: Dict) -> None:
    print("rows", report["rows"])
    for set_name in ("holdout", "games"):
        if not any(set_name in e for e in report["evaluators"].values()):
            continue
        print(f"\n== {set_name}: mean drop when the mover loses its own piece (cp), pawn error share, order, knight over SD at 24 or more pieces, gates (provisional)")
        for name, e in report["evaluators"].items():
            s = e[set_name]
            pcs = s["removal"]["pieces"]
            drops = " ".join(f"{k}={pcs[k]['mean_drop']:>6}" for k in PIECES)
            ratio = s.get("ratios", {}).get("24_plus", {}).get("knight_over_sd")
            g = s.get("gates")
            tag = "" if g is None else " gates " + "".join("Y" if g[k] else "n" for k in ("piece_order", "pawn_error_under_limit", "knight_over_sd_at_least_min"))
            extra = f" corr_classical={s['corr_with_classical']}" if "corr_with_classical" in s else ""
            print(f"  {name:12} {drops} pawn_err={s['removal']['pawn_wrong_sign_share']:.3f} order={s['removal']['order_ok']} knight/SD={ratio}{tag}{extra}")


if __name__ == "__main__":
    raise SystemExit(main())
