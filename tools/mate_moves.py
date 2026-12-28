#!/usr/bin/env python3
"""Which mating move does each build select? The tactical screen's verdict from the rows of two builds.

    python tools/mate_moves.py REFERENCE.jsonl CANDIDATE.jsonl --reference-jar REFERENCE.jar
                               [--candidate-jar CANDIDATE.jar] [--judge ENGINE] [--budget MOVES] [--cache FILE]

The inputs are the rows `step1.py tactics` writes (data folder of the Empyrean I qualification). Needs python-chess
and Java 21. Protocol: the section "Tactical screen" of docs/engineering/search-development.md.

For every position with a known mate, the move each build selected is put in one category:
  shortest      proved to force mate in the shortest distance. That distance is proved too, the file's label is not used.
  longer        proved to force mate, in more moves than the shortest.
  winning       no mate proved within the exploration bound, and winning by the judge (an engine's opinion, no proof).
                Next to it: judged not winning (the tactical losses), and no mate proved, not judged (no --judge).
  unresolved    the prover's budget ran out, at the shortest distance or at a longer one. Never a success, never a
                failure.
and every reported mate, of either build, is checked. A report of mate in k moves claims that the mate comes within k,
so a winning report is false only when the returned move does not force mate within k, a report of being mated only when
some legal defence is not mated within k, and a mate that comes sooner than k makes neither of them false. A false report
blocks. Where a build reports being mated in k and the returned move is mated in fewer than k, that is listed as "mated
sooner than reported", with the proved distance or as unresolved, and changes no exit status.

Every blocking finding says where it comes from. It is inherited when the reference has the same kind of finding on the
same row (for a false report: also a false one, and of the same direction, winning, being mated or mate 0, whatever the
move and the distance), new when it has not, and of unresolved origin when the reference makes such a report and its proof ran
out. An inherited finding blocks like a new one.

The exploration bound is the shortest distance plus EXPLORATION moves. It is set by cost. It is not a tolerance and not a
threshold: a mate longer than it is not looked for.

The primary comparison is "shortest mating move selected", with the exact two-sided sign test. It is computed over the
positions resolved on both sides, and again for every way the unresolved ones could turn out. If those do not all give
the same verdict, it is "undetermined". Comparisons that also accept mates 1, 2, ... moves longer than the shortest are
sensitivity analyses and decide nothing.

The rules of a forced mate, for the defender who claims every draw available:
  - a checkmate wins, even when the move that gives it brings the halfmove clock to 100;
  - otherwise a position with a halfmove clock of 100 or more is drawn (a claim before the move counts the same);
  - a position that occurs for the third time, counting the game given by the row's FEN and moves, is drawn;
  - stalemate is drawn. A dead position needs no rule of its own: no checkmate can follow from it.
Vex's search differs in one way that matters here: it scores a position that repeats once inside the search as a draw.
The proof uses the rules of chess, because "forces mate" is a claim about the game and not about a search.

Verdicts come from tools/MateProver.java, run on the move generator of the reference jar, never of the candidate.
python-chess checks every proof tree (every reply, legality, checkmates, halfmove clock and repetition before every
move, the game replayed) and decides every refutation again up to CROSS_CHECK moves. A refutation of a longer mate, and
so a shortest distance above CROSS_CHECK + 1, rests on the prover and on the reference jar's move generator.
A cache file is not checked again: its verdicts are read as they stand when they name the same prover, checker and jar.
An independent repeat of a comparison runs without --cache.

Exit status: 0 no blocking finding, 1 a blocking finding in the candidate (illegal move, false mate report, wrong line,
line that does not start with the returned move), 2 no verdict (rows that do not match or were searched at different
node limits, or a check of the prover failed), 3 unresolved (a mate report of the candidate, or the primary comparison: rerun with a larger --budget).
A net loss, a lost short mate and "mated sooner than reported" do not change the status. The protocol says what follows
from them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

import chess

from uci_driver import StockfishLabelConfig, UciEngine

EXPLORATION = 4                 # longer mates are looked for up to the shortest distance plus this
DEFAULT_BUDGET = 20_000_000     # moves made by the prover for one query
CROSS_CHECK = 3                 # python-chess decides refutations again up to this many moves (4 takes far longer)
JUDGE_NODES = 1_000_000
# A judged move is winning at this many centipawns or with a mate score. Stockfish scales its centipawns so that +100 is
# an even chance of winning, which is not "winning". At +200 its model gives a win in more than nine games of ten.
WINNING_CP = 200
OTHER_THRESHOLDS = (100, 500)   # printed beside it, to show what the choice changes
SHORT_MATE = 3
SIGNIFICANCE = 0.01
CHECKER = Path(__file__).resolve()
PROVER = CHECKER.with_name("MateProver.java")

CATEGORIES = {
    "shortest": "1 shortest mating move selected",
    "longer": "2 longer forced mating move selected",
    "winning": "3 winning move without a proven mate (judged)",
    "not_winning": "  judged not winning (tactical losses)",
    "not_judged": "  no mate proved, not judged",
    "unresolved_shortest": "5 unresolved at the shortest distance",
    "unresolved_longer": "5 unresolved at a longer bound",
    "illegal": "  illegal move, or none",
}

# Where a blocking finding of the candidate comes from. No origin takes the block away.
ORIGINS = {
    "new": "NEW IN THE CANDIDATE",
    "inherited": "INHERITED FROM THE REFERENCE",
    "origin unresolved": "ORIGIN UNRESOLVED (the reference's report there is unresolved)",
}


class InvalidEvidence(Exception):
    """The run gives no verdict: bad input, or a check of the prover failed."""


class Query(NamedTuple):
    kind: str                   # "move", "any" or "mated", see MateProver.java
    fen: str
    history: Tuple[str, ...]    # moves played from the FEN before the queried position
    move: str                   # "-" unless kind is "move"
    bound: int


class Verdict(NamedTuple):
    proved: int                 # smallest bound proved, 0 if none
    refuted: int                # largest bound refuted

    def within(self, bound: int) -> Optional[bool]:
        """True: a mate within `bound` moves is forced. False: it is not. None: unresolved."""
        if self.proved and self.proved <= bound:
            return True
        return False if self.refuted >= bound else None


def board_of(fen: str, history: Sequence[str]) -> chess.Board:
    board = chess.Board(fen)
    for move in history:
        board.push_uci(move)
    return board


# The independent side. These functions share no code with the engine or the prover.

def is_drawn(board: chess.Board) -> bool:
    """A draw by the fifty-move rule or the third occurrence. Only meaningful when the position is not checkmate."""
    return board.halfmove_clock >= 100 or board.is_repetition(3)


def forces_mate(board: chess.Board, moves: int) -> bool:
    """The side to move can mate within `moves` of its own moves. Exhaustive, so only for small bounds."""
    if moves == 0 or is_drawn(board):
        return False
    candidates = sorted(board.legal_moves, key=lambda m: not board.gives_check(m))
    if moves == 1:
        candidates = [m for m in candidates if board.gives_check(m)]
    for move in candidates:
        board.push(move)
        mate = is_mated_within(board, moves - 1)
        board.pop()
        if mate:
            return True
    return False


def is_mated_within(board: chess.Board, moves: int) -> bool:
    """The side to move is mated within `moves` of the opponent's moves, whatever it plays."""
    replies = list(board.legal_moves)
    if not replies:
        return board.is_check()
    if moves == 0 or is_drawn(board):
        return False
    for move in replies:
        board.push(move)
        mate = forces_mate(board, moves)
        board.pop()
        if not mate:
            return False
    return True


def check_defender_tree(board: chess.Board, tree: Any, moves: int) -> Optional[str]:
    """None if `tree` proves that the side to move is mated within `moves`, else what is wrong with it."""
    replies = {m.uci(): m for m in board.legal_moves}
    if not isinstance(tree, dict) or set(tree) != set(replies):
        return f"the replies in the tree are not the legal moves of {board.fen()}"
    if not replies:
        return None if board.is_checkmate() else f"a leaf that is not checkmate: {board.fen()}"
    if is_drawn(board):
        return f"a draw at {board.fen()}"
    for uci, move in replies.items():
        board.push(move)
        fault = check_attacker_tree(board, tree[uci], moves)
        board.pop()
        if fault:
            return fault
    return None


def check_attacker_tree(board: chess.Board, tree: Any, moves: int) -> Optional[str]:
    """None if `tree` proves that the side to move mates within `moves`, else what is wrong with it."""
    if moves < 1 or is_drawn(board):
        return f"no mate within the bound, or a draw, at {board.fen()}"
    if not (isinstance(tree, list) and len(tree) == 2 and tree[0] in {m.uci() for m in board.legal_moves}):
        return f"no legal mating move in the tree at {board.fen()}"
    board.push_uci(tree[0])
    fault = check_defender_tree(board, tree[1], moves - 1)
    board.pop()
    return fault


def check_certificate(query: Query, proved: int, tree: Any) -> Optional[str]:
    board = board_of(query.fen, query.history)
    if query.kind == "any":
        return check_attacker_tree(board, tree, proved)
    if query.kind == "mated":
        return check_defender_tree(board, tree, proved)
    if is_drawn(board) or query.move not in {m.uci() for m in board.legal_moves}:
        return f"{query.move} is not a move of a position that is still played"
    board.push_uci(query.move)
    return check_defender_tree(board, tree, proved - 1)


def decide_again(query: Query, moves: int) -> bool:
    board = board_of(query.fen, query.history)
    if query.kind == "any":
        return forces_mate(board, moves)
    if query.kind == "mated":
        return is_mated_within(board, moves)
    if is_drawn(board):
        return False
    board.push_uci(query.move)
    return is_mated_within(board, moves - 1)


# The prover and the judge.

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Prover:
    """Answers queries with tools/MateProver.java on one reference jar, checks the answers, and caches them."""

    def __init__(self, jar: Path, budget: int = DEFAULT_BUDGET, cache: Optional[Path] = None):
        self.jar, self.budget, self.cache = Path(jar), budget, Path(cache) if cache else None
        if not self.jar.is_file():
            raise InvalidEvidence(f"no reference jar at {self.jar}")
        # This file is part of it: a verdict accepted by an older checker is not read by a corrected one.
        self.version = "-".join(sha256(path)[:16] for path in (PROVER, CHECKER, self.jar))
        self.known: Dict[Query, Tuple[Verdict, int]] = {}
        if self.cache and self.cache.exists():
            for line in self.cache.read_text(encoding="utf-8").splitlines():
                e = json.loads(line)
                if e["prover"] == self.version:
                    query = Query(e["kind"], e["fen"], tuple(e["history"]), e["move"], e["bound"])
                    self.known[query] = (Verdict(e["proved"], e["refuted"]), e["budget"])

    def ask(self, queries: Iterable[Query]) -> Dict[Query, Verdict]:
        queries = list(dict.fromkeys(queries))
        todo = [q for q in queries if q not in self.known
                or self.known[q][0].within(q.bound) is None and self.known[q][1] < self.budget]
        if todo:
            print(f"proving {len(todo)} of {len(queries)} queries", file=sys.stderr, flush=True)
            self._run(todo)
        return {q: self.known[q][0] for q in queries}

    def _run(self, queries: Sequence[Query]) -> None:
        java = shutil.which("java")
        if not java:
            raise InvalidEvidence("no java on the PATH")
        lines = "".join(f"{q.kind}\t{q.fen}\t{' '.join(q.history)}\t{q.move}\t{q.bound}\n" for q in queries)
        process = subprocess.Popen([java, "-cp", str(self.jar), str(PROVER), str(self.budget)], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, text=True, encoding="utf-8")
        try:
            # The prover reads all of its input before it writes, so this cannot fill both pipes.
            process.stdin.write(lines)
            process.stdin.close()
            cache = self.cache.open("a", encoding="utf-8") if self.cache else None
            try:
                for query in queries:
                    self._take(query, process.stdout.readline(), cache)
            finally:
                if cache:
                    cache.close()
        finally:
            process.kill()
            process.stdout.close()
            process.wait()

    def _take(self, query: Query, answer: str, cache) -> None:
        fields = answer.rstrip("\n").split("\t")
        if len(fields) != 4:
            raise InvalidEvidence(f"no answer from the prover for {query}")
        verdict = Verdict(int(fields[0]), int(fields[1]))
        # The prover asks for 1, 2, ... moves in turn. So a proof stands right above what was refuted, which makes it the
        # shortest one, and neither lies beyond the bound asked.
        if not 0 <= verdict.refuted <= query.bound or verdict.proved not in (0, verdict.refuted + 1):
            raise InvalidEvidence(f"answer {verdict} to {query} rejected: no such pair can come from a search move by move")
        if verdict.proved:
            fault = check_certificate(query, verdict.proved, json.loads(fields[3]))
            if fault or verdict.proved > query.bound:
                raise InvalidEvidence(f"proof of {query} rejected: {fault}")
        # What was refuted is decided again, also next to a proof: it is what makes a distance the shortest one.
        moves = min(verdict.refuted, CROSS_CHECK)
        if moves and decide_again(query, moves):
            raise InvalidEvidence(f"python-chess finds a mate within {moves} that the prover refuted: {query}")
        self.known[query] = (verdict, self.budget)
        if cache:
            cache.write(json.dumps(dict(query._asdict(), prover=self.version, proved=verdict.proved,
                                        refuted=verdict.refuted, budget=self.budget)) + "\n")
            cache.flush()


class Score(NamedTuple):
    """The judge's opinion of a move, from the side that plays it."""
    kind: str                   # "cp" or "mate"
    value: int

    def winning(self, threshold: int = WINNING_CP) -> bool:
        return self.value > 0 if self.kind == "mate" else self.value >= threshold


class Judge:
    """An external UCI engine: one thread, a fixed node count, `ucinewgame` (which clears the hash) before each move."""

    def __init__(self, path: Path):
        self.engine = UciEngine(Path(path), options=(("Hash", "16"),))
        self.engine.start()
        self.config = StockfishLabelConfig(Path(path), nodes=JUDGE_NODES, timeout_seconds=300)
        self.identity = (f"{self.engine.uci_id_name}, sha256 {self.engine.engine_binary_sha256}, {JUDGE_NODES} nodes, "
                         "1 thread, hash 16 MiB cleared for every move")

    def __call__(self, fen: str, history: Tuple[str, ...], move: str) -> Score:
        result = self.engine.evaluate(fen, self.config, moves=history + (move,))
        if result.eval_mate is not None:
            return Score("mate", -result.eval_mate)
        return Score("cp", -result.eval_cp)

    def close(self) -> None:
        self.engine.close()


# The rows.

Key = Tuple[str, str]           # evaluator, position id


def load_rows(path: Path) -> Dict[Key, Dict[str, Any]]:
    rows: Dict[Key, Dict[str, Any]] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if "stop" in row:
            raise InvalidEvidence(f"{path}: the run stopped early ({row['stop']})")
        key = (row["eval"], row["id"])
        if key in rows:
            raise InvalidEvidence(f"{path}: two rows for {key}")
        rows[key] = row
    if not rows:
        raise InvalidEvidence(f"{path}: no rows")
    return rows


def position(row: Dict[str, Any]) -> Tuple[str, Tuple[str, ...]]:
    moves = row.get("moves") or []
    return row["fen"], tuple(moves.split() if isinstance(moves, str) else moves)


def announced(row: Dict[str, Any]) -> Optional[int]:
    """The reported mate distance, negative when the side to move reports that it is mated."""
    return row.get("value") if row.get("kind") == "mate" else None


def is_legal(row: Dict[str, Any]) -> bool:
    board = board_of(*position(row))
    moves = {m.uci() for m in board.legal_moves}
    return row["bestmove"] in moves if moves else row["bestmove"] in ("0000", "(none)")


def line_fault(row: Dict[str, Any]) -> Optional[str]:
    """What is wrong with the line of a reported mate. 'truncated' is a line that stops early, which is no defect."""
    mate, pv = announced(row), row.get("pv") or []
    if mate is None or mate == 0:
        return None
    if not pv or pv[0] != row["bestmove"]:
        return f"the line starts with {pv[0] if pv else 'nothing'}, the move returned is {row['bestmove']}"
    board, plies = board_of(*position(row)), 2 * mate - 1 if mate > 0 else -2 * mate
    for i, uci in enumerate(pv):
        if is_drawn(board):
            return f"the line goes on after a draw, at ply {i}"
        if uci not in {m.uci() for m in board.legal_moves}:
            return f"illegal move {uci} in the line"
        board.push_uci(uci)
        if board.is_checkmate():
            return None if i + 1 == plies else f"the line mates after {i + 1} plies, the report says {plies}"
    return "truncated" if len(pv) < plies else f"the line of {len(pv)} plies does not end in mate"


# The categories.

def classify(verdict: Optional[Verdict], low: int, high: Optional[int], bound: int) -> str:
    """The category of a move, before the judge. The shortest mate of the position is at least `low` and at most `high`
    (None: no mate is proved in it). `verdict` is None for an illegal move, `bound` the one the move was asked up to.
    "unproved" is the move with no mate within the bound, which the judge then splits."""
    if verdict is None:
        return "illegal"
    if verdict.proved:
        if low == high == verdict.proved:
            return "shortest"
        return "longer" if verdict.proved > high else "unresolved_shortest"
    if verdict.refuted >= bound:
        return "unproved"
    return "unresolved_longer" if high is not None and verdict.refuted >= high else "unresolved_shortest"


def accepts(verdict: Optional[Verdict], low: int, high: Optional[int], longer: int) -> Optional[bool]:
    """Does the move force mate in at most `longer` moves more than the shortest? None: unresolved."""
    if verdict is None:
        return False
    if verdict.proved:
        if verdict.proved <= low + longer:
            return True
        return False if verdict.proved > high + longer else None
    return False if high is not None and verdict.refuted >= high + longer else None


# The comparison.

def sign_test(lost: int, gained: int) -> float:
    """Exact two-sided sign test."""
    n = lost + gained
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(lost, gained) + 1)) / 2 ** n)


def reading(lost: int, gained: int) -> str:
    if sign_test(lost, gained) >= SIGNIFICANCE:
        return "no significant difference"
    return "SIGNIFICANT NET LOSS" if lost > gained else "significant net gain"


def paired(pairs: Dict[str, Tuple[Optional[bool], Optional[bool], bool]]) -> Dict[str, Any]:
    """Lost and gained over {id: (reference, candidate, same move)}. Unresolved pairs are counted nowhere. The two ends
    of p and the verdict run over every way they can turn out, where the same move on both sides turns out once."""
    lost = [i for i, (a, b, _) in pairs.items() if a is True and b is False]
    gained = [i for i, (a, b, _) in pairs.items() if b is True and a is False]
    unresolved = [i for i, (a, b, _) in pairs.items() if a is None or b is None]
    outcomes = {(len(lost), len(gained))}
    for i in unresolved:
        a, b, same = pairs[i]
        if same:
            continue        # both sides turn out alike: neither lost nor gained
        steps = {(int(x and not y), int(y and not x))
                 for x in ((True, False) if a is None else (a,)) for y in ((True, False) if b is None else (b,))}
        outcomes = {(n + dn, m + dm) for n, m in outcomes for dn, dm in steps}
    ordered = sorted(outcomes, key=lambda o: (sign_test(*o), o))
    readings = {reading(*o) for o in outcomes}
    return {"lost": lost, "gained": gained, "p": sign_test(len(lost), len(gained)), "unresolved": unresolved,
            "smallest": (sign_test(*ordered[0]), *ordered[0]), "largest": (sign_test(*ordered[-1]), *ordered[-1]),
            "verdict": "undetermined" if len(readings) > 1 else readings.pop(),
            # The unresolved pairs that can still change the counts.
            "to_resolve": [i for i in unresolved if not pairs[i][2]],
            "reference": sum(a is True and b is not None for a, b, _ in pairs.values()),
            "candidate": sum(b is True and a is not None for a, b, _ in pairs.values()),
            "resolved": len(pairs) - len(unresolved)}


def compare(sides: Dict[str, Dict[Key, Dict[str, Any]]], ask, judge: Optional[Callable] = None) -> Dict[str, Any]:
    """The whole verdict. `sides` holds the rows of "reference" and "candidate". `ask` answers a list of queries.
    `judge` gives the Score of (fen, history, move)."""
    reference, candidate = sides["reference"], sides["candidate"]
    if set(reference) != set(candidate):
        raise InvalidEvidence(f"{len(set(reference) ^ set(candidate))} rows are in one file only")
    positions: Dict[str, Tuple[str, Tuple[str, ...], int]] = {}     # the known mates: id to FEN, history, label
    for key in reference:
        a, b = reference[key], candidate[key]
        if position(a) != position(b) or a.get("mate") != b.get("mate"):
            raise InvalidEvidence(f"the two files hold different positions for {key}")
        if a.get("nodes_limit") != b.get("nodes_limit"):
            raise InvalidEvidence(f"{key} was searched at a node limit of {a.get('nodes_limit')} for the reference and "
                                  f"{b.get('nodes_limit')} for the candidate")
        if "bestmove" not in a:
            raise InvalidEvidence(f"the reference has no move for {key}: {a.get('error')}")
        if a.get("mate") and positions.setdefault(key[1], (*position(a), a["mate"])) != (*position(a), a["mate"]):
            raise InvalidEvidence(f"two positions are called {key[1]}")

    # The shortest mate of every position, asked first because the bound of a move follows from it.
    any_queries = {i: Query("any", fen, history, "-", label + EXPLORATION)
                   for i, (fen, history, label) in positions.items()}
    answers = ask(any_queries.values())
    shortest = {i: answers[q] for i, q in any_queries.items()}

    findings: Dict[str, List[Tuple[str, Key, str]]] = {side: [] for side in sides}
    unresolved: Dict[str, List[Tuple[Key, str]]] = {side: [] for side in sides}
    truncated = {side: 0 for side in sides}
    sooner: Dict[str, List[Tuple[Key, str]]] = {side: [] for side in sides}     # a diagnostic, never part of the status
    moves: Dict[Tuple[str, Key], Query] = {}
    claims: List[Tuple[str, Key, int, Query, Optional[Query]]] = []

    def name(key, row):
        return f"{key[0]} {key[1]} move {row.get('bestmove')} ({row['fen']})"

    for side, rows in sides.items():
        for key, row in rows.items():
            if "bestmove" not in row:
                findings[side].append(("no move", key, f"{name(key, row)}: no move returned ({row.get('error')})"))
                continue
            fen, history = position(row)
            if not is_legal(row):
                findings[side].append(("move", key, f"{name(key, row)}: illegal move"))
                continue
            bound = 0
            if key[1] in positions and row["bestmove"] not in ("0000", "(none)"):
                bound = (shortest[key[1]].proved or row["mate"]) + EXPLORATION
                moves[side, key] = Query("move", fen, history, row["bestmove"], bound)
            mate = announced(row)
            if mate is None:
                continue
            fault = line_fault(row)
            if fault == "truncated":
                truncated[side] += 1
            elif fault:
                findings[side].append(("line", key, f"{name(key, row)}: reports mate {mate}, {fault}"))
            if mate > 0:
                claims.append((side, key, mate, Query("move", fen, history, row["bestmove"], max(mate, bound)), None))
            elif mate < 0:
                after = None        # does the opponent mate in fewer than announced after the returned move?
                if mate < -1 and row["bestmove"] not in ("0000", "(none)"):
                    after = Query("any", fen, history + (row["bestmove"],), "-", -mate - 1)
                claims.append((side, key, mate, Query("mated", fen, history, "-", -mate), after))
            elif not board_of(fen, history).is_checkmate():
                findings[side].append(("report", key, f"{name(key, row)}: reports mate 0, the position is not mate"))

    verdicts = ask(list(moves.values()) + [q for claim in claims for q in claim[3:] if q])

    # A report of mate in k moves claims that the mate comes within k, so a winning report is false only when the
    # returned move does not force mate within k, a report of being mated only when some legal defence is not mated
    # within k, and a mate that comes sooner than k makes neither of them false. A returned move that is mated in fewer
    # than the reported k is listed beside that, proved or unresolved, and takes no part in the status.
    for side, key, mate, query, after in claims:
        holds = verdicts[query].within(abs(mate))
        text = f"{name(key, sides[side][key])}: reports mate {mate}"
        if after:
            early = verdicts[after].within(after.bound)
            if early:
                sooner[side].append((key, f"{text}, after the returned move the opponent mates in "
                                          f"{verdicts[after].proved}"))
            elif early is None:
                sooner[side].append((key, f"{text}, unresolved whether the opponent mates in fewer than {-mate} after "
                                          "the returned move"))
        if holds is None:
            unresolved[side].append((key, f"{text}, unresolved"))
        elif not holds:
            why = "a defence lasts longer"
            if mate > 0:
                other = shortest.get(key[1])
                other = other and other.within(mate)
                why = {True: "the move does not mate in time, another move does",
                       False: "no move mates in time", None: "the move does not mate in time"}[other]
            findings[side].append(("report", key, f"{text}, false ({why})"))

    # Where a finding of the candidate comes from. It blocks in every case. A false report is inherited only when the
    # reference makes a false report of the same direction there, and new only when the reference is known not to.
    def direction(side, kind, key):
        mate = announced(sides[side][key])
        says = "" if kind != "report" else "wins" if mate > 0 else "is mated" if mate < 0 else "checkmate"
        return kind, key, says

    there = {direction("reference", kind, key) for kind, key, _ in findings["reference"]}
    open_there = {direction("reference", "report", key) for key, _ in unresolved["reference"]}
    origins = []
    for kind, key, _ in findings["candidate"]:
        same = direction("candidate", kind, key)
        origins.append("inherited" if same in there else "origin unresolved" if same in open_there else "new")

    # The shortest distance: above what was refuted for the position, at most the smallest mate proved in it.
    known: Dict[str, Tuple[int, Optional[int]]] = {}
    for i, v in shortest.items():
        proofs = [verdicts[q].proved for (_, key), q in moves.items() if key[1] == i and verdicts[q].proved]
        proofs += [v.proved] if v.proved else []
        low, high = v.refuted + 1, min(proofs, default=None)
        if high is not None and high < low:
            raise InvalidEvidence(f"{i}: a mate in {high} is proved where the prover refuted {v.refuted}")
        known[i] = (low, high)

    judged: Dict[Tuple[str, Tuple[str, ...], str], Score] = {}

    def opinion(query: Query) -> Score:
        key = (query.fen, query.history, query.move)
        if key not in judged:
            board = board_of(query.fen, query.history)
            board.push_uci(query.move)
            # A move that stalemates or draws is not winning by the rules, and the judge has nothing to search.
            drawn = board.is_stalemate() or board.is_insufficient_material() or is_drawn(board)
            judged[key] = Score("cp", 0) if drawn else judge(*key)
        return judged[key]

    evaluators = {}
    for ev in dict.fromkeys(key[0] for key in reference):
        ids = [i for e, i in reference if e == ev and i in positions]
        entry: Dict[str, Any] = {"positions": len(ids)}
        results: Dict[str, Dict[str, Tuple[str, Optional[Verdict], Optional[Score]]]] = {side: {} for side in sides}
        for side, rows in sides.items():
            for i in ids:
                query = moves.get((side, (ev, i)))
                verdict = verdicts[query] if query else None
                category = classify(verdict, *known[i], query.bound if query else 0)
                score = None
                if verdict and not verdict.proved and judge:
                    score = opinion(query)
                if category == "unproved":
                    category = "not_judged" if score is None else "winning" if score.winning() else "not_winning"
                results[side][i] = (category, verdict, score)
        # longer = 0 is the primary comparison, the others are sensitivity analyses.
        comparisons = [paired({i: (accepts(results["reference"][i][1], *known[i], longer),
                                   accepts(results["candidate"][i][1], *known[i], longer),
                                   sides["reference"][ev, i].get("bestmove") == sides["candidate"][ev, i].get("bestmove"))
                               for i in ids}) for longer in range(EXPLORATION + 1)]
        entry["primary"], entry["sensitivity"] = comparisons[0], dict(enumerate(comparisons[1:], 1))
        entry["results"] = results
        entry["moves"] = {i: (sides["reference"][ev, i].get("bestmove"), sides["candidate"][ev, i].get("bestmove"))
                          for i in ids}
        # A mate of 3 or less that the reference reports or solves by a mating move and the candidate does not.
        entry["short"], entry["short_unresolved"] = [], []
        for i in ids:
            low, high = known[i]
            if (high if low == high else positions[i][2]) > SHORT_MATE:
                continue
            reports = [(announced(sides[s][ev, i]) or 0) > 0 for s in ("reference", "candidate")]
            solves = [bool(results[s][i][1] and results[s][i][1].proved) for s in ("reference", "candidate")]
            if reports[0] and not reports[1] or solves[0] and not solves[1]:
                entry["short"].append(i)
                if not solves[1] and results["candidate"][i][0].startswith("unresolved"):
                    entry["short_unresolved"].append(i)
        reports = {side: {i for i in ids if (announced(sides[side][ev, i]) or 0) > 0} for side in sides}
        both = reports["reference"] & reports["candidate"]
        entry["reports"] = {
            side: {"mates": len(reports[side]), "nodes": sum(sides[side][ev, i].get("nodes") or 0 for i in both),
                   "depth": sum(sides[side][ev, i].get("depth") or 0 for i in both)} for side in sides}
        entry["reports_lost"] = sorted(reports["reference"] - reports["candidate"])
        entry["reports_gained"] = sorted(reports["candidate"] - reports["reference"])
        entry["both_report"] = len(both)
        evaluators[ev] = entry
    return {"positions": positions, "shortest": known, "evaluators": evaluators, "findings": findings,
            "origins": origins, "unresolved": unresolved, "truncated": truncated, "sooner": sooner,
            "node_limits": list(dict.fromkeys(row.get("nodes_limit") for row in reference.values()))}


def status(result: Dict[str, Any]) -> int:
    if result["findings"]["candidate"]:
        return 1
    undetermined = any(e["primary"]["verdict"] == "undetermined" for e in result["evaluators"].values())
    return 3 if result["unresolved"]["candidate"] or undetermined else 0


def distance(low: int, high: Optional[int]) -> str:
    if low == high:
        return f"mate in {high}"
    return f"shortest not established (at least {low}" + (f", at most {high})" if high else ", no mate proved)")


def describe(result: Tuple[str, Optional[Verdict], Optional[Score]]) -> str:
    category, verdict, score = result
    text = category.replace("_", " ")
    if verdict and verdict.proved and category != "shortest":
        text += f", mates in {verdict.proved}"
    if score:
        text += f", judge {'mate ' if score.kind == 'mate' else ''}{score.value:+d}"
    return text


def show(result: Dict[str, Any], judge_identity: Optional[str]) -> None:
    positions, known = result["positions"], result["shortest"]
    print(f"node limit of the rows: {', '.join(str(n or 'not recorded') for n in result['node_limits'])}")
    print(f"judge: {judge_identity or 'none'}")
    if judge_identity:
        print(f"  winning means a mate score or at least {WINNING_CP:+d} centipawns: an engine's evaluation, no proof")
    print(f"exploration bound for longer mates: the shortest distance plus {EXPLORATION} moves")

    def test(t, label):
        ends = [f"p {p:.3g} (lost {lost}, gained {gained})" for p, lost, gained in (t["smallest"], t["largest"])]
        return (f"resolved on both sides {t['resolved']}: reference {t['reference']}, candidate {t['candidate']}, "
                f"lost {len(t['lost'])}, gained {len(t['gained'])}, p={t['p']:.3g}\n  {len(t['unresolved'])} unresolved. "
                f"Over every way they can turn out: smallest {ends[0]}, largest {ends[1]}. {label}: {t['verdict']}")

    for ev, e in result["evaluators"].items():
        results = e["results"]
        sides = ("reference", "candidate")
        print(f"\n== {ev}: {e['positions']} positions with a known mate")
        print(f"{'selected move':48}{'reference':>10}{'candidate':>11}")
        for category, label in CATEGORIES.items():
            n = [sum(r[0] == category for r in results[s].values()) for s in sides]
            if any(n) or category in ("shortest", "longer", "winning", "not_winning"):
                print(f"{label:48}{n[0]:>10}{n[1]:>11}")
        false = [sum(kind == "report" and key[0] == ev for kind, key, _ in result["findings"][s]) for s in sides]
        print(f"{'4 false mate report (any row)':48}{false[0]:>10}{false[1]:>11}")
        for origin, label in ORIGINS.items():
            n = sum(o == origin and kind == "report" and key[0] == ev
                    for o, (kind, key, _) in zip(result["origins"], result["findings"]["candidate"]))
            if n:
                print(f"{'    ' + label.lower():48}{'':>10}{n:>11}")
        open_reports = [sum(key[0] == ev for key, _ in result["unresolved"][s]) for s in sides]
        print(f"{'5 unresolved mate report (any row)':48}{open_reports[0]:>10}{open_reports[1]:>11}")
        for threshold in OTHER_THRESHOLDS if judge_identity else ():
            n = [sum(r[0] in ("winning", "not_winning") and r[2].winning(threshold) for r in results[s].values())
                 for s in sides]
            at = [sum(r[0] == "winning" for r in results[s].values()) for s in sides]
            print(f"  winning at {threshold:+d} instead of {WINNING_CP:+d}: reference {n[0]} instead of {at[0]}, "
                  f"candidate {n[1]} instead of {at[1]}")

        t = e["primary"]
        print(f"\nPRIMARY, shortest mating move selected: {test(t, 'VERDICT')}")
        for word in ("lost", "gained"):
            for i in t[word]:
                print(f"  {word.upper()} {i}")
        if t["verdict"] == "undetermined":
            for i in t["to_resolve"]:
                a, b = results["reference"][i], results["candidate"][i]
                tag = "POSSIBLE LOSS" if accepts(a[1], *known[i], 0) is not False else "to resolve"
                print(f"  {tag} {i}")
        for longer, s in e["sensitivity"].items():
            print(f"sensitivity, decides nothing: mates up to {longer} longer accepted: {test(s, 'reads as')}")

        print("\nchanged positions (category or distance):")
        kinds = [{i: (r[0], r[1] and r[1].proved) for i, r in results[s].items()} for s in sides]
        changed = [i for i in e["moves"] if kinds[0][i] != kinds[1][i]]
        for i in changed:
            a, b = e["moves"][i]
            print(f"  {i}, {distance(*known[i])}: reference {a} ({describe(results['reference'][i])}), "
                  f"candidate {b} ({describe(results['candidate'][i])}) | {positions[i][0]}")
        if not changed:
            print("  none")
        for i in e["short"]:
            fen, history, _ = positions[i]
            after = " moves " + " ".join(history) if history else ""
            open_proof = " (the candidate's move is unresolved, not disproved)" if i in e["short_unresolved"] else ""
            print(f"  SHORT MATE the reference has and the candidate does not, search again on both builds and explain: "
                  f"{i}: position fen {fen}{after} / go nodes 10000000{open_proof}")
        for word, category in (("tactical losses", "not_winning"), ("unresolved", "unresolved")):
            for side in sides:
                ids = [i for i, r in results[side].items() if r[0].startswith(category)]
                if ids:
                    print(f"{word}, {side}:")
                    for i in ids:
                        move = e["moves"][i][sides.index(side)]
                        print(f"  {i}, {distance(*known[i])}: {move} ({describe(results[side][i])}) | {positions[i][0]}")

        ref, cand = e["reports"]["reference"], e["reports"]["candidate"]
        print(f"reported mates (diagnostic): reference {ref['mates']}, candidate {cand['mates']}, "
              f"lost {len(e['reports_lost'])}, gained {len(e['reports_gained'])}")
        print(f"  cost on the {e['both_report']} positions where both report one (diagnostic): depth {ref['depth']} and "
              f"{cand['depth']}, nodes {ref['nodes']} and {cand['nodes']}")
        for word in ("lost", "gained"):
            if e[f"reports_{word}"]:
                print(f"  report {word}: {', '.join(e[f'reports_{word}'])}")

    wrong = [(i, label) for i, (_, _, label) in positions.items()
             if known[i][0] > label or known[i][1] is not None and known[i][1] < label]
    print(f"\nlabels that are wrong: {len(wrong)}")
    for i, label in wrong:
        print(f"  {i}: labelled mate in {label}, proved {distance(*known[i])} | {positions[i][0]}")
    open_distance = [i for i, (low, high) in known.items() if low != high]
    print(f"shortest distance not established: {len(open_distance)}")
    for i in open_distance:
        print(f"  {i}: {distance(*known[i])}")
    for side in ("reference", "candidate"):
        print(f"{side}: {result['truncated'][side]} truncated mate lines (diagnostic)")
        for k, (_, _, text) in enumerate(result["findings"][side]):
            blocking = side == "candidate" and f"BLOCKING, {ORIGINS[result['origins'][k]]}"
            print(f"  {blocking or 'DEFECT IN THE REFERENCE'}: {text}")
        for _, text in result["unresolved"][side]:
            print(f"  UNRESOLVED MATE REPORT ({side}): {text}")
        for _, text in result["sooner"][side]:
            print(f"  MATED SOONER THAN REPORTED ({side}, diagnostic): {text}")
    print({0: "\nno blocking finding", 1: "\nBLOCKED by a finding in the candidate",
           3: "\nUNRESOLVED: settle it with a larger --budget before a match"}[status(result)])


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--reference-jar", required=True, type=Path, help="the pinned build whose move generator proves")
    p.add_argument("--candidate-jar", type=Path, help="refused if it is the reference jar")
    p.add_argument("--judge", type=Path, help="UCI engine that says whether a move with no proved mate is winning")
    p.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="moves made per query (default %(default)s)")
    p.add_argument("--cache", type=Path, help="keeps the prover's verdicts between runs")
    args = p.parse_args(argv)
    judge = None
    try:
        if args.candidate_jar and sha256(args.candidate_jar) == sha256(args.reference_jar):
            raise InvalidEvidence("the reference jar is the candidate's own build: the build under test must not decide "
                                  "its verdicts (leave --candidate-jar out if the candidate is a -Dvex.off switch of it)")
        sides = {"reference": load_rows(args.reference), "candidate": load_rows(args.candidate)}
        judge = Judge(args.judge) if args.judge else None
        result = compare(sides, Prover(args.reference_jar, args.budget, args.cache).ask, judge)
    except Exception as e:  # anything that stops the run is no verdict, never a pass
        print(f"NO VERDICT: {e!r}")
        return 2
    finally:
        if judge:
            judge.close()
    show(result, judge.identity if judge else None)
    return status(result)


if __name__ == "__main__":
    sys.exit(main())
