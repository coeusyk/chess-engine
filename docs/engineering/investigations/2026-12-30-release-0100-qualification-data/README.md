# Scripts for the qualification of v0.10.0

The rules are in [v0.10.0-readiness.md](../../../releases/v0.10.0-readiness.md). No qualification run has been made with these scripts.

The independent review and what it changed are in [review.md](review.md).

| File | Use |
|---|---|
| `prepare_run.sh`, `verify_run.sh` | build and check the run folder, and compare it again before every step |
| `checks.sh`, `release_checks.py` | the checks before the matches, and their verdicts. `python release_checks.py check` tests the verdicts without an engine |
| `memory_session.sh`, `memory_variants.py`, `mem-series.ps1` | start-up, peak memory and the cost of tables, and the session that also runs `heap_growth.py`. `python3 memory_variants.py check`. `mem-series.ps1` is that of 2026-12-19 with the peak in bytes |
| `heap_growth.py` | growth of the retained heap. `python3 heap_growth.py check` |
| `LeakControl.java` | known memory behaviour beside the engine, for the controls of `heap_growth.py` |
| `launch.ps1`, `run_match.sh` | match A, B or C, by the name of its folder. `run_match.sh` is that of 2026-12-29 with a check of the run folder and with the score kept off the terminal |
| `judge_match.py`, `release_outcome.py` | outcome of match A, B or C. `python3 release_outcome.py --self-test`, and `python3 judge_cases.py` for every branch of the judge and of `verify_run.sh` on made-up run folders |
| `heap-method/` | the five runs of 2026-12-30 that show what `heap_growth.py` tells apart, all on the published v0.9.0. The collector log of the garbage control is left out for its size |
| `growth-diagnostic/` | records of 2026-12-30 that show why no build could meet the older growth rule: two-minute searches of v0.9.0 (jar SHA-256 `edd825ba...`), 101-second searches of develop `c6a06c81` (`a91f1171...`), and the collector logs of both during `go movetime 420000`. One run each |
