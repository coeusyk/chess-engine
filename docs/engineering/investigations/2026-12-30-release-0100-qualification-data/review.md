# Independent review of the qualification scripts and the preregistration

2026-12-30. Reviewer: GPT 6.3 Astra at medium effort through Codex, in a read-only sandbox, session `01a2c5d2-e60c-7261-a0a6-de01b8c4895e`. The model and the effort were read from the record of the session for all four rounds. It got a clean clone and the raw output of the function tests. The agreed acceptance policy and the engine were outside the review.

| Round | Commit | Result |
|---|---|---|
| Review | `8bfe28a8` | changes needed: 15 findings. Match configurations, counts, seeds, pair statistics and the three outcomes were found sound |
| Follow-up on the corrections | `5e9e8e8d` | changes needed: 10 closed, 5 open, 6 new |
| Confirmation | `b8fb2e7d` | changes needed: all 11 closed, 1 new |
| Last confirmation | `64103a59` | **approve** |

Every finding was checked in the code before it was corrected, and none was rejected. No threshold, count, margin, seed or check was changed.

| Subject | What was wrong | What it is now |
|---|---|---|
| Artifacts | Preparation accepted swapped jars, because it looked for a hash anywhere in the list. Tables beyond the 40 were copied | Each file is compared with the hash of its own name. Only the 40 files are copied |
| Run folder | The clone and the match scripts were outside the checks. The jars of A and B were not compared after play | `verify_run.sh` before every step, after a match and before a verdict |
| Faults | A match with a loss on time by the own fault of new could print PASS, or end as VOID. Two attributions for one game were accepted | One readable line for each loss before anything else is said. BLOCKED comes before VOID |
| Match evidence | The judge trusted the saved state and any PGN beside it. A failed judge returned success | Log, PGN, record and hashes are compared again. A changed file holds the match. Status and output are saved |
| Score | The running score was on the terminal before the attribution | It goes to a file |
| Short mates | A mate score of Stockfish or of the network cleared a missed mate. Positions listed by the comparison of old and new were not searched again | Only a proof clears it. The same command searches both lists on both builds, and a larger budget judges everything again, with all findings kept |
| Judge engine | Its hash was printed and not enforced | Checked before each use |
| Memory | Both limits were judged on rounded figures. An engine that failed made the session void | Bytes. The session is held |
| Endgames | A request, a timeout or an error in a game of old made the comparison easier for new | The comparison stays open |
| Double start | Two starts at once could share a result folder | The second one is refused |

**Not covered.** The tactical command was not rehearsed at full size after the last corrections. Its flow was tested with stand-in programs and its choice of positions on the committed records of 2026-12-23. An earlier form of the same searches and proofs ran on 131 positions with stand-in jars. Somebody who changes files on purpose, with write access to the run folder, is outside the threat model: the hashes guard against mistakes.
