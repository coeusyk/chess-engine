# Data of the search studies of 2026-12-28

Compact records behind [Where the search effort goes](../2026-12-28-where-the-search-effort-goes.md). `SHA256SUMS` covers every other file of this folder. Raw rows, decision records and run artifacts are not committed, apart from the per position rows behind the calls of the two stopped rules (`probcut/calls.json`, `multicut/depth-classical.json`, `multicut/depth-nnue.json`).

## What is here

Each folder holds the preregistration of one study, the independent check of its result where one was made, the tables it printed and the analysis scripts. The preregistrations, checks, tables and scripts are copied unedited from the working folders and the lab branches, with descriptive file names. Some of them therefore name a study by its lab branch key, refer to "the common brief" (the shared instructions of the studies) or name files that are not committed. The studies' own reports are not copied, because the record replaces them with the readings that survived the checks. Three files were written for this folder: `mate-cost/moves-played.txt`, which is the printed output of `mate-cost/verify.py`; `mate-cost/move-bound-arm.txt`, which is the printed output of `mate-cost/analyse_rounds.py` with the after-mate ratios of the same arm; and `move-order-null/screen-at-1m.tsv`, which counts the raw rows of run 52161408315 at 1,000,000 calls. Two more came with the correction of the later sections: `clock/composition.py`, which rebuilds the clock study's sample, and its printed output `clock/sample-composition.txt`. The script reads the match file and probe rows of `lab/g1-clock`.

Some figures of the record have no committed table and are named as such there: the calls per reported node without the double count at the horizon (from the check of its study), and definition 1 of a played mate (from the record of #598, on its own branch). The same holds for these figures of the ProbCut, multicut and clock sections, which come from the text of those studies' independent checks: the re-run of the two test classes without their singular assertions (run 52186049258); the ProbCut bootstrap under other seeds and with 60,000 draws; the intervals of the multicut's share of skipped loops, its trimmed means and its sign and rank tests; the sweep of clock constants from 0.8 to 2.0; the clock figure with the other half's curve; and the intervals of the stage profile. The committed rows of the two stopped rules allow their call figures to be computed again, with the bootstrap intervals, the trimmed means and the sign and rank tests, but no script here does it.

The scripts are kept to show how a table was made. They read the raw run artifacts in the layout the lab wrote and do not run from this folder.

| Folder | Study | Lab branch | Runs (commit) |
|---|---|---|---|
| `effort/` | Where the search calls go | `lab/b1-effort` | 52161377223 (`3a61eec9`, no usable result), 52162003229 (`995406bd`), 52163257096 (`ac5b19fd`), 52165266113 (`125be307`). Table scripts: `6c88435b` |
| `late-discovery/` | Why known mates are found late | `lab/b2-late-discovery` | 52161519839 (`b31c100b`), 52164004953 (`ad6d58f4`), 52165678845 (`c5a0d68d`), 52167102656 (`4a7051b9`) |
| `table-research/` | Repeated work, the table and a quiescence probe | `lab/b3-table-research` | 52161406093 (`aba5db79`), 52162188825 (`296a0b2f`), 52162353284 (`cf77bde9`), 52164430101 (`c3802d8b`) |
| `eval-or-search/` | Evaluation noise, evaluator or selectivity | `lab/b4-eval-or-search` | 52161596517 (`173fa760`, three shards ended in a print error after the searches), 52162601621 (`9babe928`), 52164456216 (`1a29499a`), 52165849617 (`d88bb435`), 52166403517 (`501274b5`, repeat of the previous one) |
| `mate-cost/` | Bounds from the mate distance | `lab/c1-mate-cost` | 52161299244 (`99fda0c8`, five shards failed), 52162696092 (`48b981ac`, cancelled after the screen shards), 52162839084 (`b22bb1ca`), 52166128786 (`5ec94190`, cancelled), 52166588256 (`5e0461b6`), 52167568278 (`14725fed`) |
| `move-order-null/` | What the known mate screen cannot see | `lab/c2-blind-spot` | 52161408315 (`e8f13780`), 52163920531 (`a2de77cd`), 52164823759 (`8aff0964`) |
| `blocked-by-mates/` | Whether candidates were stopped by the cost of mate search | `lab/f1-blocked-by-mates` | 52169891723 (`844f1e56`), 52173835381 (`024f3c8c`), 52175080863 (`be284713`), 52176646408 (`92c8672a`) |
| `redesign/` | How the search decides what to search | `lab/d2-search-redesign` | 52161489015 and 52161536316 (cancelled), 52161976254 (`ba054968`, parity passed, fits failed), 52163277635 (`5bfbbf7b`), 52163842855 (cancelled), 52163914382 (`ffea12c8`) |
| `hybrid/` | Hybrid and neural search, from saved records | none | none |
| `baselines/` | The simple routes to strength, from repository records and a simulation | none | none |
| `architecture-judgement/` | One judgement of the three architecture studies above | none | none |
| `probcut/` | ProbCut as one candidate | `lab/h1-probcut`, check on `lab/h1-probcut-verify` | 52182426182 (`21e341ab`, calls and audit failed on a field index), 52183047927 (`b30d6bd3`), 52184165494 (`398d23a4`), 52184243331 (`238323e6`); check: 52185613999 (failed in the lab script), 52186049258 |
| `multicut/` | The multicut of the singular search | `lab/h2-multicut` | 52182345184 (`80a928a5`), 52182643210 (`9e8671af`) |
| `clock/` | The base clock rule | `lab/g1-clock` | 52178906750 (`08a2036e`, failed in the parser), 52179420614 (`ad4f64e5`), 52182882292 (`f08c8502`), 52183502472 (`5ba0d27c`) |

Run artifacts are kept by GitHub Actions for 14 days. The lab branches are temporary and are never merged.

`probcut/candidate-d03b78c4.patch` and `multicut/candidate-8a6d852c.patch` are the two stopped candidates as `git format-patch` wrote them, on `22735a51`, with the address in the author line removed. `probcut/mates-and-margins.txt` is the printed output of `screen.py` and `margins.py`. In `clock/corrected-analysis.txt` the runner's warning lines, which held its file paths, were replaced by one note.

## Develop commits

The lab branches compare with develop `63c497ad`. The studies of candidates stopped on mate expectations, of ProbCut, of the multicut and of the clock used `22735a51`, whose search is the same.

## Labels in the tables

| Label | Meaning |
|---|---|
| `classical`, `C` | the Classical evaluator |
| `nnue`, `N`, Empyrean | the network Empyrean I |
| `C16`, `C128`, `N16`, `N128` | evaluator and table size in MiB |
| `off`, `base`, `ref`, `dev` | develop |
| `noq` | bound from the mate distance at the node |
| `checks` | the node bound and the move bound that skips non-checking moves |
| `mdp` | the node bound also in quiescence |
| `stop`, `prune` | end the search at the first mate; keep pruning on in mate windows |
| `490`, `493`, `494`, `587`, `593`, `hist`, `razor` | the candidate of that number, the history reductions, razoring off |
| `lq`, `nt`, `ntall`, `t1` to `t4` | #588, #593, #593 without its node type condition, permutations of equally ordered moves |
| `n16`, `n64`, `pst`, `off-<rule>`, `off-static4` | noise of that standard deviation on the static value, material and piece-square values only, one rule off, reverse futility, razoring, futility and null move off |
| mate TSV columns | index, mate length, solved within that length, any mate, depth |
| `pc200`, `pc320`, `lab`, `pure`, `laboff`, `pureoff` | ProbCut at margin 200 or 320, the instrumented and plain candidate builds with the key on and off |
| `nocut`, `pvguard` | the two mutants of the multicut tests |
