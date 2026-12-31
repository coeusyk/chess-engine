# Scripts for the qualification of the second v0.10.0 candidate

The rules are in [v0.10.0-readiness-2.md](../../../releases/v0.10.0-readiness-2.md). `SHA256SUMS` covers every file here, and `prepare_run.sh` checks it.

The scripts are those of the first registration ([folder](https://github.com/coeusyk/chess-engine/tree/e7f3d45edb2ef2aa888d1ad0e373cc54715575d9/docs/engineering/investigations/2026-12-30-release-0100-qualification-data), commit `e7f3d45e`), whose README says what each one does. These are the only changes:

| File | Change |
|---|---|
| `launch.ps1` | the SHA-256 of the new jar, and the seeds 20261291, 20261292 and 20261293 |
| `checks.sh`, and comments in five others | the name of this folder and of the document |

`LeakControl.java` and the records of the memory method stay in the first folder. No step of the qualification uses them.

**Tests before the freeze:** the known answers of `release_checks.py`, `memory_variants.py`, `heap_growth.py` and `release_outcome.py`, and the 42 cases of `judge_cases.py`, all right.

**Review before the freeze:** Claude Sonnet 5.6 at high effort, without part in the work, compared this registration with the first one, the release rules and the code of the candidate. No limit, count, margin, position set or match configuration had changed, and no logic of a script. It had one blocking finding: the document promised a check for a quiet host before every native step, and three of them had none. That check is now made before them. Two unclear sentences, an incomplete list of the differences and smaller points were corrected as well. A second look at the corrections closed all of them, and added the condition that match A needs every check before it to have run and passed. The runner of the steps, which is not part of this folder, now starts the registered watcher beside each match.
