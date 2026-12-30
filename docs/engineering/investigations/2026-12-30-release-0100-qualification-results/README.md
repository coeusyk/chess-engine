# Results of the v0.10.0 qualification

Candidate `80d662dc2a739ffa4d549a7613c1c5d38f24cc72`, registration `e7f3d45edb2ef2aa888d1ad0e373cc54715575d9`, reference v0.9.0. The rules are in [v0.10.0-readiness.md](../../../releases/v0.10.0-readiness.md) at the registration. `run-folder.sha256` has the hash of every file in the run folder.

**State on 2026-12-30: stopped at the tactical screen, which is open. No match was played.**

| Check | Result | Class |
|---|---|---|
| Identities | all equal the registered hashes, 40 tables included | pass |
| CI | registration, candidate and v0.9.0 passed | pass |
| Tactical screen | no blocking finding, exit status 0 of `mate_moves.py`. The follow-up is open: two positions wait for an explanation | **inconclusive until they are explained** |
| Endgames, four threads, memory, tables, clock, time to depth | not started | |

The command ran at full size without an operational failure, in 11 minutes 24 seconds: 5 minutes of searches, 6 of proofs and 25 seconds of follow-up.

## Tactical screen

| | Classical | Empyrean I |
|---|---|---|
| Shortest mating move selected, resolved on both sides | 883 to 891 | 907 to 908 |
| Lost and gained | 10 and 18, p = 0.185 | 12 and 13, p = 1 |
| Verdict of the comparison | no significant difference | no significant difference |
| False mate reports, old and new | 1 and **0** | 1 and **0** |
| Judged not winning | the same 3 positions in both builds | the same 3 positions in both builds |

- No illegal move, error, wrong line or unresolved mate report of the candidate in 2,140 searches.
- **Short mates that only Classical reports (9 positions, searched again at 10,000,000 nodes):** none is severe. Seven are proved to mate. `mates-60` and `src-3` are the two accepted exceptions.
- **The 22 lost positions were read.** In 15 the selected move is proved to mate, one to four moves later than the shortest. In 7 the proof ran out of budget. Stockfish 19 calls six of these winning. The seventh is `mates-123` with Empyrean I, a mate in 6, where `g4h3` is judged at +108 centipawns, below the mark of +200. It is above the limit for short mates and no rule binds it.

## The two positions that need an explanation

Proposed on the evidence of the records. **The owner has not accepted them, and `explained.txt` was not written.**

| Position | At 1,000,000 nodes | At 10,000,000 nodes | Proposed explanation |
|---|---|---|---|
| Classical `mates-354`, mate in 3 | old plays `g8g5` and reports mate in 4. New plays `b5b6` and reports +34.77 | old stays at `g8g5`, mate in 4. New finds `a8d8`, the mate in 3 | Both moves are proved to mate in 4, so no win was lost. New had not finished iteration 6 when its nodes ran out. With more nodes it is better than old |
| Empyrean I `src-37`, mate in 3 | both play `g6f8`. Old reports mate in 3, new reports +15.63 | old repeats its report. New finds `c6c5`, the mate in 3 | `g6f8` mates in 4, so the report of old is false. New makes the same move without the false claim. That fits #584, which reduces such claims, and was not traced |

Both searches of new used their whole budget: 0.110 and 0.168 seconds, inside the usual range of searches that end at the limit. The nodes in the last `info` line are fewer, because the limit also counts quiescence and an unfinished iteration prints no line ([node counts](../../node-counting.md)).

## Files

| File | Content |
|---|---|
| `ci-verdict.txt`, `commits.txt`, `run-folder.sha256` | CI gate and identities |
| `tactics/screen.txt`, `tactics/short-mates.txt` | the two verdicts as printed |
| `tactics/again.json`, `tactics/search-again.txt`, `tactics/times.txt`, `tactics/console.txt` | lists, times and console output. Local folders are replaced by `PROJECTS` and `HOME` |
| `tactics/records.zip` | every search and every proof |
