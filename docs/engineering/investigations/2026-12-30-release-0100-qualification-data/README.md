# Scripts for the qualification of v0.10.0

The rules are in [v0.10.0-readiness.md](../../../releases/v0.10.0-readiness.md). No qualification run has been made with these scripts.

| File | Use |
|---|---|
| `memory_session.sh`, `memory_variants.py` | start-up, memory, growth and the cost of tables, the new jar against v0.9.0. `python3 memory_variants.py check` tests the logic without an engine |
| `judge_match.sh`, `release_outcome.py` | outcome of match A, B or C. `python3 release_outcome.py --self-test` tests the limits |
| `growth-diagnostic/` | records of 2026-12-30 that show why no build can meet the growth limit as it is written: two-minute searches of v0.9.0 (jar SHA-256 `edd825ba...`), 101-second searches of develop `c6a06c81` (`a91f1171...`), and the collector logs of both during `go movetime 420000`. One run each |
