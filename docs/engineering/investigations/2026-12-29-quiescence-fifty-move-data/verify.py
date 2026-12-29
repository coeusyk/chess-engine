"""Check every mate claim that fuzz.py recorded.

Usage: python3 verify.py REFERENCE.jar MateProver.java SYZYGY_DIR FALSE.jsonl MATES.jsonl [MATES.jsonl ...]

A claim is proved or refuted under the fifty-move rule by tools/MateProver.java, which must be given an unchanged build
as REFERENCE.jar. A winning claim holds only when the first move of its line forces mate within the claimed distance, a
losing claim only when every reply is mated within it. Claims the first budget leaves open are searched again with a
larger one. The printed line of each claim is replayed with python-chess. False and unresolved claims go to
FALSE.jsonl.
"""
import json
import subprocess
import sys

import chess
import chess.syzygy

FIRST_BUDGET, SECOND_BUDGET = 600_000, 30_000_000


def line_problem(board, mate, pv):
    """The first way the printed line contradicts its claim, or None. A shortened line is not a problem."""
    want = 2 * mate - 1 if mate > 0 else -2 * mate
    board = board.copy()
    for index, uci in enumerate(pv):
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            return "illegal move in the line"
        if board.halfmove_clock >= 100 or board.is_insufficient_material() or board.is_repetition(3):
            return "line continues after a draw"
        board.push(move)
    if len(pv) > want:
        return "line longer than the claim"
    if len(pv) == want and not board.is_checkmate():
        return "line of the claimed length does not mate"
    if len(pv) < want and board.is_checkmate():
        return "line mates sooner than claimed"
    return None


def prove(jar, prover, claims, budget):
    queries = "".join("\t".join(("move" if mate > 0 else "mated", fen, "", move, str(abs(mate)))) + "\n"
                      for fen, mate, move in claims)
    out = subprocess.run(["java", "-Xmx1g", "-cp", jar, prover, str(budget)], input=queries, capture_output=True,
                         text=True, check=True).stdout.splitlines()
    return [tuple(int(field) for field in line.split("\t")[:2]) for line in out]


def main(jar, prover, syzygy, out, files):
    records = [json.loads(line) for name in files for line in open(name)]
    claims = {}
    for record in records:
        move = (record["pv"] or [record["best"]])[0] if record["mate"] > 0 else "-"
        claims.setdefault((record["fen"], record["mate"], move), record)
    tables = chess.syzygy.open_tablebase(syzygy)
    verdicts, open_claims = {}, []
    for claim in claims:
        fen, mate = claim[0], claim[1]
        board = chess.Board(fen)
        if mate == 0:
            verdicts[claim] = "true" if board.is_checkmate() else "false"
        else:
            if chess.popcount(board.occupied) <= 4:
                dtz = tables.probe_dtz(board)
                # A mate needs a tablebase win within the count. Values at the boundary are left to the prover.
                if dtz * mate <= 0 or abs(dtz) + board.halfmove_clock > 101:
                    verdicts[claim] = "false"
                    continue
            open_claims.append(claim)
    for budget in (FIRST_BUDGET, SECOND_BUDGET):
        unresolved = []
        for start in range(0, len(open_claims), 200):
            batch = open_claims[start:start + 200]
            for claim, (proved, refuted) in zip(batch, prove(jar, prover, batch, budget)):
                if proved:
                    verdicts[claim] = "true"
                elif refuted >= abs(claim[1]):
                    verdicts[claim] = "false"
                else:
                    unresolved.append(claim)
        open_claims = unresolved
    for claim in open_claims:
        verdicts[claim] = "unresolved"
    problems = {claim: line_problem(chess.Board(claim[0]), claim[1], record["pv"]) for claim, record in claims.items()}
    problems = {claim: problem for claim, problem in problems.items() if problem}
    with open(out, "w") as handle:
        for claim, verdict in verdicts.items():
            if verdict != "true" or claim in problems:
                handle.write(json.dumps({"verdict": verdict, "line": problems.get(claim), **claims[claim]}) + "\n")
    count = {name: sum(verdict == name for verdict in verdicts.values()) for name in ("true", "false", "unresolved")}
    print(f"mate lines {len(records)} claims {len(claims)} true {count['true']} false {count['false']} "
          f"unresolved {count['unresolved']} line problems {len(problems)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:])
