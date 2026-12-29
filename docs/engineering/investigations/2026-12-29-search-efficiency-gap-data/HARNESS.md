# Harness: search efficiency of Vex against Stockfish 19 and chess22k 1.14

What the instrumented engines count, how they were checked and what the knock-outs replace. Paths are relative to this folder. The patches in `patches/` apply with `patch -p0` to the untouched sources at the commits below and rebuild the measured sources byte for byte.

## Engines

| Key | Source | Commit |
|---|---|---|
| `vex-dev` | repository, `origin/develop` | `629a3abcf7f909573e78e698173ad95c9d59cfa0` |
| `vex-090` | repository, tag `v0.9.0` | `d6e7c94d4842c8c8ec58dae30edf0b13a9a100be` |
| `sf19` | Stockfish, tag `sf_19` | `edb0d9db6731067ec50ce619ff372b463bc4dd5d` |
| `c22k` | chess22k, tag `1.14` | `189434c09dc917bf27026cbfb01c5ca88eb55319` |

Vex is taken with `git archive COMMIT` and gets the three classes of `vex/lab/` beside the patch. Nothing is built from a working checkout.

## One harness contract for all engines

One process, one thread, reads a job file (`id<TAB>fen` per line) and writes JSON lines to a file given by `--out`. Modes:

- `growth --jobs F --out O --max-depth D --max-moves M`: iterative deepening. After each completed iteration write one row with cumulative counters. Stop after the first iteration that ends with `moves >= M`, and abort inside an iteration once `moves >= 3*M` (the aborted iteration writes no row).
- `budget --jobs F --out O --budgets 10000,30000,...`: for each position and each budget a separate search from a cleared state, stopped by the engine's own hard stop path once `moves >= budget`, exactly as a clock running out would stop it. One row per search with the move the engine would play, the last completed depth and the counters at the end.
- `static --jobs F --out O`: the static evaluation of each position, side to move, in the engine's own unit. `null` when the engine does not evaluate it (check in Stockfish).

Common options: `--eval NAME`, `--eval-scale K` (the evaluator's value is multiplied by K and rounded before the search sees it, default 1), `--hash 64` (MiB), `--ko a,b,c` (Stockfish only) or `-Dvex.off=` (Vex).

Before every search: transposition table cleared, all histories and other learned state cleared, no game history before the FEN, no book, no tablebases, no pondering, no time management.

Row fields: `id`, `engine`, `eval`, `mode`, `budget` (budget mode), `depth`, `score` (engine unit, side to move), `mate` (true for a mate score), `move` (UCI), `ns` (wall time of the search so far, monotonic, diagnostic only), then the counters flat in the row.

## Unit

`moves` is the number of moves made on the board by the search: root, main search, singular or excluded search, ProbCut and quiescence. Null moves, legality probes, moves made to print a line and moves made only to look at a table entry are not in it. It is Stockfish's own `nodes`, chess22k's move count and Vex's node accounting `moves`. This is the only unit in which the engines are compared.

## Counters, cumulative over the search

By the place that makes the move, adding up to `moves`:
- `mk_main` root and main move loops (outside the two below)
- `mk_sing` moves made directly by a singular verification node (Vex: the loop of `runSingularitySearch`; Stockfish: the move loop of the node called with `excludedMove` set). chess22k has none: 0
- `mk_pc` ProbCut moves (Stockfish only)
- `mk_qs` moves made by quiescence nodes

Calls: `calls_main` (entries of the main search that do not hand over to quiescence at once), `calls_qs` (entries of quiescence), `evals` (static evaluations computed), `evals_known` (of these, how many were computed although the table held an entry for the same key at that moment. A quiescence node of an engine that does not probe the table there must probe it for this counter only, without changing anything else).

Table: `tt_probe`, `tt_hit`, `tt_cut` in the main search and `tt_qs_probe`, `tt_qs_hit`, `tt_qs_cut` in quiescence.

Early exits: `x_rfp`, `x_razor`, `x_null`, `x_pc` (ProbCut returns, both kinds), `x_mc` (multicut return after the singular search).

Moves made below a kind of search, each kind with its own guard so that a nested occurrence of the same kind is counted once. Different kinds may overlap and are never added up:
- `in_null_cut`, `in_null_fail`: below null move searches that did or did not reach beta (outermost null search decides which)
- `in_sing`: below singular verification
- `in_pc`: below ProbCut moves
- `in_lmr`: below reduced searches (the first, reduced, zero window search of a move)
- `in_lmr_re`: below the repeat at full depth after a reduced search failed high
- `in_pvs_re`: below the full window repeat of a move after a zero window search landed above alpha
- `in_asp_fail`: root passes that ended at or outside their window, so that the iteration was repeated

Numbers of these: `n_null`, `n_sing`, `n_sing_yes`, `n_pc`, `n_lmr`, `lmr_plies` (sum over reduced searches of the full child depth minus the reduced depth), `n_lmr_re`, `n_pvs_re`, `n_pass`, `n_pass_fail`.

Move loops of the main search (nodes that reach the loop, singular verification nodes excluded):
- `n_cut` loops ended by a beta cutoff, `n_cut1` those where the first move made cut
- `n_all` zero window loops that ended at or below alpha with at least one move made, `all_children` the moves made in them (each move once, not its repeats)
- `n_pv` loops with an open window
- `ord_waste`: moves made below (and including) the moves tried before the cutting move, at nodes that end in a cutoff, as a union over the tree. Keep one running total W. At node entry save W0. When the node is cut by its k-th move with k > 1, set W = W0 + (moves made at this node from its first move up to the start of the cutting move, subtrees included) + (growth of W inside the cutting move's subtree). Otherwise leave W as the children left it.
- `ext_plies`: plies added by extensions of any kind (negative ones are not subtracted, they go to `ext_neg`)
- `loop_d` and `child_d`: arrays of 25, index = remaining depth at the loop, capped at 24: number of zero window loops that failed low and the moves made in them

Counters that an engine cannot have are 0. The harness ends with status 1 if `mk_main + mk_sing + mk_pc + mk_qs != moves`.

## Correctness conditions of a harness

1. With counters in place and no knock-out, the search is the original one: same move, score, depth and node count as an unpatched build at a fixed depth on the 31 bench positions (`corpus/bench31.tsv`), at the same hash size. The unpatched build is run and the comparison is saved as `parity.txt`.
2. Two runs of the same job give byte equal output apart from `ns`.
3. `moves` equals the engine's own count where it has one.

## Evaluators

- `own`: Stockfish 19 with its network, chess22k with its handcrafted evaluation.
- `classical`: Vex's handcrafted evaluation.
- `emp1`: Empyrean I, `networks/empyrean-1/empyrean-1.nnue` of the repository, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, (768 -> 256) x 2 -> 1, clipped ReLU, format version 1 (layout in the comment of `NnueNetwork.java`, feature index in `FeatureExtractor.java`, output formula in `NnueEvaluator.networkScore`).
- `sfnet`: Stockfish 19's network with Stockfish's own `Eval::evaluate` at optimism 0, called from Vex.

Inside a foreign search the evaluator is `emp1` or `sfnet` for every position, without Vex's hand-over of bare king endings to Classical. A static check over 2,000 positions shows that the ported `emp1` gives exactly Vex's `networkScore`.

## Knock-outs of Stockfish 19 (`--ko`)

| Key | What happens to the group |
|---|---|
| `lmrgate` | reductions only from depth 3 and the fifth move, never for the table move |
| `lmrctx` | Vex's reduction formula, without history, correction, cut node and earlier principal variation terms, and without the deeper or shallower repeat. Stockfish's shallow pruning reads the same reduction, so it changes with this group |
| `caplmr` | no reduction of captures, of checking moves or in check |
| `nmpvex` | Vex's null move: from depth 4, static value at least beta, reduction 2 or 3 |
| `shallow` | razoring, futility and the pruning in the move loop replaced by Vex's reverse futility, late move count, futility, late quiets on the static value and losing captures |
| `checkext` | Vex's check extension added |
| `singplain` | singular extension of one ply only, no multicut, no negative or double extension |
| `iir` | no internal iterative reduction |
| `probcut` | no ProbCut |
| `qtt` | no table cutoff in quiescence |
| `qsel` | Vex's choice of quiescence moves |
| `corr` | no correction history |
| `hist` | no capture history and no pawn history |
| `ttadj` | static value not refined by the table value, no depth adjustment from the previous ply, no lower depth after alpha was raised |
| `all` | all of these |

The arms `but-KEY` have all groups but `KEY`.

## Checks before and during the runs

| Check | Result |
|---|---|
| Moves of Vex on the 31 bench positions at depth 13: develop Classical 13,914,028 and Empyrean I 12,458,538, v0.9.0 Classical 18,915,192 and Empyrean I 19,392,119 | equal to the recorded totals |
| Stockfish 19: `bench` 2,497,913 nodes, and nodes and move against the unpatched build | equal, 31 of 31 positions |
| chess22k against the unpatched build, 4,895,211 moves | equal, 31 of 31 positions. The counts of evaluations vary by up to 9 percent between runs, because its hash keys are random and it caches evaluations |
| `ord_waste` against a direct union of intervals | equal in 8 of 8 searches (4 Vex, 4 Stockfish) |
| Stockfish's network called from Vex against Stockfish itself, 4,651 positions | 0 differ |
| Empyrean I in chess22k against the one in Stockfish, 5,000 positions | 0 differ |
| 240 searches of three arms and 34 judgements repeated under heavy load | equal in every field but time |

**Evaluations inside a search.** In a temporary copy of each engine the evaluation wrote every fiftieth call to stderr, with the position and the unscaled value, during searches of 100,000 moves on the 31 bench positions. Another implementation evaluated the same positions again.

| Search and evaluator | compared | differ |
|---|---|---|
| Stockfish 19, Empyrean I | 30,524 | 279 |
| chess22k, Empyrean I | 65,140 | 1,468 |
| Vex, Empyrean I | 57,749 | 1,968 |
| Vex, Stockfish's network | 54,230 and 4,155 in check, which Stockfish does not evaluate | 0 |

All differences are endings with a bare king and at most 4 pieces, which Vex hands to Classical. The print is one line per engine and is not part of the patches.
