#!/usr/bin/env python3
"""Disables one check of tools/mate_moves.py or tools/MateProver.java at a time, in a scratch copy, and prints the first
test that fails. SURVIVED means no test noticed.

    python mutate.py [NAME ...]

Run it with a python that has python-chess, after building the engine-uci jar. It takes several minutes."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[4]
BOXES = Path(tempfile.mkdtemp(prefix="mutate-"))
M, J = "mate_moves.py", "MateProver.java"

MUTATIONS = [
 ("checker: fifty-move rule", M, 'return board.halfmove_clock >= 100 or board.is_repetition(3)', 'return board.is_repetition(3)'),
 ("checker: repetition", M, 'return board.halfmove_clock >= 100 or board.is_repetition(3)', 'return board.halfmove_clock >= 100'),
 ("tree: every reply present", M, 'set(tree) != set(replies)', 'not set(tree) <= set(replies)'),
 ("tree: leaf is checkmate", M, 'return None if board.is_checkmate() else f"a leaf that is not checkmate: {board.fen()}"', 'return None'),
 ("tree: draw at defender node", M, '    if is_drawn(board):\n        return f"a draw at {board.fen()}"\n', ''),
 ("tree: draw at mating node", M, 'if moves < 1 or is_drawn(board):\n        return f"no mate within the bound, or a draw, at {board.fen()}"\n    if not', 'if moves < 1:\n        return f"no mate within the bound, or a draw, at {board.fen()}"\n    if not'),
 ("tree: bound at mating node", M, 'if moves < 1 or is_drawn(board):\n        return f"no mate within the bound, or a draw, at {board.fen()}"\n    if not', 'if is_drawn(board):\n        return f"no mate within the bound, or a draw, at {board.fen()}"\n    if not'),
 ("tree: mating move is legal", M, ' and tree[0] in {m.uci() for m in board.legal_moves}):', '):'),
 ("certificate: queried position drawn", M, 'if is_drawn(board) or query.move not in', 'if query.move not in'),
 ("certificate: queried move legal", M, 'if is_drawn(board) or query.move not in {m.uci() for m in board.legal_moves}:', 'if is_drawn(board):'),
 ("refuter: draw at mating node", M, 'if moves == 0 or is_drawn(board):\n        return False\n    candidates', 'if moves == 0:\n        return False\n    candidates'),
 ("refuter: draw at defender node", M, 'if moves == 0 or is_drawn(board):\n        return False\n    for move in replies', 'if moves == 0:\n        return False\n    for move in replies'),
 ("checker: game history replayed", M, '    for move in history:\n        board.push_uci(move)\n', '    for move in history:\n        pass\n'),
 ("prover: proof tree checked", M, 'fault = check_certificate(query, verdict.proved, json.loads(fields[3]))', 'fault = None'),
 ("prover: proof within the bound", M, 'if fault or verdict.proved > query.bound:', 'if fault:'),
 ("prover: refutations decided again", M, 'if moves and decide_again(query, moves):', 'if False:'),
 ("prover: refutations beside a proof", M, 'moves = min(verdict.refuted, CROSS_CHECK)', 'moves = 0 if verdict.proved else min(verdict.refuted, CROSS_CHECK)'),
 ("checker: refutation of a drawn root", M, '    if is_drawn(board):\n        return False\n    board.push_uci(query.move)', '    board.push_uci(query.move)'),
 ("prover: answer complete", M, 'if len(fields) != 4:', 'if False:'),
 ("cache: same prover and jar", M, 'if e["prover"] == self.version:', 'if True:'),
 ("cache: larger budget retries", M, '\n                or self.known[q][0].within(q.bound) is None and self.known[q][1] < self.budget', ''),
 ("rows: stopped run", M, 'if "stop" in row:', 'if False:'),
 ("rows: duplicate", M, 'if key in rows:', 'if False:'),
 ("rows: empty file", M, 'if not rows:', 'if False:'),
 ("rows: same set", M, 'if set(reference) != set(candidate):', 'if False:'),
 ("rows: same position", M, 'if position(a) != position(b) or a.get("mate") != b.get("mate"):', 'if False:'),
 ("rows: reference has a move", M, 'if "bestmove" not in a:', 'if False:'),
 ("rows: same node limit", M, 'if a.get("nodes_limit") != b.get("nodes_limit"):', 'if False:'),
 ("rows: node limit printed", M, 'print(f"node limit of the rows: ', 'str(f"'),
 ("rows: game history", M, 'return row["fen"], tuple(moves.split() if isinstance(moves, str) else moves)', 'return row["fen"], ()'),
 ("claim: shortest looked for beyond the label", M, '"-", label + EXPLORATION)', '"-", label)'),
 ("claim: move bound from the position", M, 'bound = (shortest[key[1]].proved or row["mate"]) + EXPLORATION', 'bound = row["mate"] + EXPLORATION'),
 ("distance: proofs of both sides", M, 'for (_, key), q in moves.items() if key[1] == i', 'for (side, key), q in moves.items() if side == "reference" and key[1] == i'),
 ("cache: checker in the version", M, 'for path in (PROVER, CHECKER, self.jar))', 'for path in (PROVER, self.jar))'),
 ("cache: history in the key", M, 'tuple(e["history"]), e["move"]', '(), e["move"]'),
 ("exit: one evaluator is enough", M, 'undetermined = any(', 'undetermined = all('),
 ("list: short by the proved distance", M, '(high if low == high else positions[i][2])', 'positions[i][2]'),
 ("list: unresolved short mate marked", M, 'entry["short_unresolved"].append(i)', 'pass'),
 ("list: only unresolved short mate marked", M, 'if not solves[1] and results["candidate"][i][0].startswith("unresolved"):', 'if not solves[1]:'),
 ("rows: one name one position", M, '!= (*position(a), a["mate"]):', '== 0:'),
 ("block: no move", M, '            if "bestmove" not in row:\n                findings', '            if "bestmove" not in row:\n                continue\n                findings'),
 ("block: illegal move", M, 'if not is_legal(row):', 'if False:'),
 ("block: line starts with the move", M, 'if not pv or pv[0] != row["bestmove"]:', 'if False:'),
 ("block: line goes on after a draw", M, '        if is_drawn(board):\n            return f"the line goes on', '        if False:\n            return f"the line goes on'),
 ("block: illegal move in line", M, 'if uci not in {m.uci() for m in board.legal_moves}:\n            return f"illegal move {uci} in the line"', 'if False:\n            pass'),
 ("block: line length at mate", M, 'return None if i + 1 == plies else f"the line mates after', 'return None if True else f"the line mates after'),
 ("block: full line without mate", M, 'return "truncated" if len(pv) < plies else', 'return "truncated" if True else'),
 ("block: mate 0", M, 'elif not board_of(fen, history).is_checkmate():', 'elif False:'),
 ("claim: bound without a label", M, 'row["bestmove"], max(mate, bound))', 'row["bestmove"], bound or 1)'),
 ("block: false report", M, 'elif not holds:', 'elif False:'),
 ("report: unresolved is not false", M, 'if holds is None:', 'if False:'),
 ("report: returned move of a mated report", M, 'if mate < -1 and row["bestmove"]', 'if False and row["bestmove"]'),
 ("report: bound after the returned move", M, '"-", -mate - 1)', '"-", -mate)'),
 ("report: sooner mate after the move is listed", M, 'if early:', 'if False:'),
 ("report: unresolved after the move is listed", M, 'elif early is None:', 'elif False:'),
 ("report: a sooner mate is no false report", M, 'sooner[side].append((key, f"{text}, after the returned', 'findings[side].append(("report", key, f"{text}, after the returned'),
 ("report: an unresolved diagnostic leaves the status", M, 'sooner[side].append((key, f"{text}, unresolved whether', 'unresolved[side].append((key, f"{text}, unresolved whether'),
 ("report: sooner mates printed", M, 'for _, text in result["sooner"][side]:', 'for _, text in []:'),
 ("block: false mated report", M, 'elif mate < 0:', 'elif False:'),
 ("distance: proof below refuted", M, 'if high is not None and high < low:', 'if False:'),
 ("distance: proofs of the moves", M, 'proofs = [verdicts[q].proved for', 'proofs = [] and [verdicts[q].proved for'),
 ("category: shortest needs proved distance", M, 'if low == high == verdict.proved:', 'if verdict.proved == high:'),
 ("category: longer needs proved distance", M, '"longer" if verdict.proved > high else', '"longer" if verdict.proved > low else'),
 ("category: unresolved is not unproved", M, 'if verdict.refuted >= bound:', 'if True:'),
 ("accept: tolerance over the smallest distance", M, 'if verdict.proved <= low + longer:', 'if verdict.proved <= high + longer:'),
 ("accept: longer can be unresolved", M, 'return False if verdict.proved > high + longer else None', 'return False'),
 ("accept: unproved can be unresolved", M, 'return False if high is not None and verdict.refuted >= high + longer else None', 'return False'),
 ("pairs: same move turns out once", M, 'if same:', 'if False:'),
 ("pairs: unresolved in no count", M, 'if a is True and b is False]', 'if a and not b]'),
 ("pairs: undetermined", M, '"verdict": "undetermined" if len(readings) > 1 else readings.pop(),', '"verdict": reading(len(lost), len(gained)),'),
 ("pairs: side counts over resolved pairs", M, 'sum(a is True and b is not None', 'sum(a is True'),
 ("judge: drawn move is not judged", M, 'drawn = board.is_stalemate() or board.is_insufficient_material() or is_drawn(board)', 'drawn = False'),
 ("judge: centipawn threshold", M, 'else self.value >= threshold', 'else self.value > 0'),
 ("judge: sign of a mate score", M, 'return self.value > 0 if self.kind == "mate"', 'return True if self.kind == "mate"'),
 ("judge: score from the mover", M, 'return Score("cp", -result.eval_cp)', 'return Score("cp", result.eval_cp)'),
 ("judge: hash cleared each move", M, 'self.config, moves=history + (move,))', 'self.config, moves=history + (move,), new_game=False)'),
 ("prover: proof right above the refuted bound", M, ' or verdict.proved not in (0, verdict.refuted + 1):', ':'),
 ("prover: refuted within the bound", M, 'if not 0 <= verdict.refuted <= query.bound or', 'if'),
 ("origin: inherited needs the same direction", M, '"wins" if mate > 0 else', '"wins" if True else'),
 ("origin: mate 0 is a direction of its own", M, '"is mated" if mate < 0 else "checkmate"', '"is mated"'),
 ("origin: no move is a kind of its own", M, 'append(("no move", key,', 'append(("move", key,'),
 ("origin: inherited needs the same row", M, 'return kind, key, says', 'return kind, key[1], says'),
 ("origin: inherited needs the same kind of finding", M, 'return kind, key, says', 'return "", key, says and says == "wins"'),
 ("origin: inherited is told from new", M, '"inherited" if same in there else', '"new" if same in there else'),
 ("origin: unresolved is not new", M, '"origin unresolved" if same in open_there else "new"', '"new"'),
 ("origin: a true report is not inherited", M, 'for kind, key, _ in findings["reference"]}', 'for kind, key in [("report", k) for k in reference]}'),
 ("origin: an inherited finding blocks", M, 'if result["findings"]["candidate"]:', 'if "new" in result["origins"]:'),
 ("origin: printed with the finding", M, 'f"BLOCKING, {ORIGINS[result[\'origins\'][k]]}"', '"BLOCKING"'),
 ("exit: candidate finding", M, 'if result["findings"]["candidate"]:', 'if False:'),
 ("exit: undetermined", M, 'undetermined = any(e["primary"]["verdict"] == "undetermined" for e in result["evaluators"].values())', 'undetermined = False'),
 ("exit: unresolved report", M, 'return 3 if result["unresolved"]["candidate"] or undetermined else 0', 'return 3 if undetermined else 0'),
 ("exit: candidate jar refused", M, 'if args.candidate_jar and sha256(args.candidate_jar) == sha256(args.reference_jar):', 'if False:'),
 ("exit: an error is no pass", M, 'print(f"NO VERDICT: {e!r}")\n        return 2', 'print(f"NO VERDICT: {e!r}")\n        return 0'),
 ("list: short mates", M, 'if reports[0] and not reports[1] or solves[0] and not solves[1]:', 'if False:'),
 ("list: short means three or less", M, '> SHORT_MATE:', '> 99:'),
 ("list: wrong labels", M, 'if known[i][0] > label or known[i][1] is not None and known[i][1] < label]', 'if False]'),
 ("list: changed positions", M, 'changed = [i for i in e["moves"] if kinds[0][i] != kinds[1][i]]', 'changed = []'),
 ("prover: fifty-move rule", J, 'return board.getHalfmoveClock() >= 100\n                    ||', 'return'),
 ("prover: repetition", J, '|| history.getOrDefault(board.getZobristHash(), 0) >= (ply == 0 ? 3 : 2);', ';'),
 ("prover: queried position needs three", J, '>= (ply == 0 ? 3 : 2);', '>= 2;'),
 ("prover: game history replayed", J, '                board.makeMove(find(board, played));\n                history.merge(board.getZobristHash(), 1, Integer::sum);\n', '                board.makeMove(find(board, played));\n'),
 ("prover: checkmate before draw", J, '            if (count == 0) {\n                boolean mated', '            if (drawn(board, ply)) {\n                store(me, INFINITE, 0);\n                return;\n            }\n            if (count == 0) {\n                boolean mated'),
 ("prover: stalemate at a node", J, 'boolean mated = !attacker && board.isActiveColorInCheck();', 'boolean mated = !attacker;'),
 ("prover: stalemating move", J, 'if (replies == 0 && check) {', 'if (replies == 0) {'),
 ("prover: drawn queried position", J, 'if (drawn(board, 0)) {', 'if (false) {'),
 ("prover: unknown move refused", J, 'throw new IllegalArgumentException("illegal move " + wanted + " in " + board.toFen());', 'return moves[0];'),
 ("table: clock in the key", J, '^ (clock + plies >= 100 ? (clock + 1) * 0xA24BAED4963EE407L : 0L);', ';'),
 ("table: half moves in the key", J, '^ plies * 0x9E3779B97F4A7C15L\n', '\n'),
 ("table: cleared for each query", J, 'Arrays.fill(keys, 0);', ''),
 ("prover: unsolved is not refuted", J, 'if (slot < 0 || disproofNumbers[slot] != 0) {', 'if (slot < 0) {'),
 ("prover: budget", J, '|| makes > limit)', ')'),
]

def one(n, name, file, old, new):
    box = BOXES / f"{n:02d}"
    shutil.rmtree(box, ignore_errors=True)
    (box / "tools/tests").mkdir(parents=True)
    for f in (M, J, "uci_driver.py"):
        shutil.copy(SRC / "tools" / f, box / "tools" / f)
    shutil.copytree(SRC / "tools/pgn_pipeline", box / "tools/pgn_pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / "tools/tests/test_mate_moves.py", box / "tools/tests")
    (box / "docs/engineering").mkdir(parents=True)      # the protocol's own test reads it, and must not fail for its absence
    shutil.copy(SRC / "docs/engineering/search-development.md", box / "docs/engineering")
    (box / "engine-uci").symlink_to(SRC / "engine-uci")
    target = box / "tools" / file
    text = target.read_text()
    assert text.count(old) == 1, (name, text.count(old))
    target.write_text(text.replace(old, new))
    env = dict(os.environ, REQUIRE_JAVA_INTEGRATION="1", REQUIRE_PYTHON_CHESS="1", PYTHONDONTWRITEBYTECODE="1")
    try:
        r = subprocess.run([sys.executable, "-m", "unittest", "-f", "tools/tests/test_mate_moves.py"], cwd=box, env=env,
                           capture_output=True, text=True, timeout=600)
        out, code = r.stderr, r.returncode
    except subprocess.TimeoutExpired:
        out, code = "", "timeout"
    failed = re.findall(r"^(?:ERROR|FAIL): (\w+) \((?:[\w.]*\.)?(\w+)", out, re.M)
    if code == 0:
        what = "SURVIVED"
    elif failed:
        what = failed[0][0]
    else:
        what = f"exit {code}, no test named: " + out.strip().splitlines()[-1][:200]
    print(f"{name} | {what}", flush=True)
    shutil.rmtree(box)

wanted = sys.argv[1:]
one(99, "control: nothing disabled, has to say SURVIVED", M, "EXPLORATION = 4  ", "EXPLORATION = 4  ")
for n, m in enumerate(MUTATIONS):
    if not wanted or m[0] in wanted:
        one(n, *m)
