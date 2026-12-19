# Empyrean I: distribution, licensing and backup readiness

Date: 2026-12-20. Status: record for the owner. The licence reading is an engineering reading of licence texts and not legal advice. Owner decisions are listed here and not made.

Network: `empyrean-1.nnue`, 394,828 bytes, SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, stored name `vex-own-1` (`docs/architecture/research/nnue/empyrean-1.md`, Identity).

Candidate jars (frozen): both were built from commit `e5db07c7289506002ce59486c43006277ab71f1d` on branch `fix/empyrean-output-layer-v8`.

| Jar | SHA-256 |
|---|---|
| Bundled, `vex-v8-e5db07c7-bundled.jar` | `aa49aa650b5d753ad3b372685d6fc31da8f99ffc885f5dec90ed0eab6eda0c71` |
| Plain | `e575d61151ed89758b5461cda1e6e984f3cbff2b7c70f62deb41786514f60729` |

Compared entry by entry, leaving out `META-INF/MANIFEST.MF` and `META-INF/maven/*`, all 824 shared entries are byte-identical. The only extra entry is `nnue/empyrean-1.nnue` in the bundled jar.

## 1. Result

The frozen bundled jar loads the network, reports its identity, plays, and refuses to play Classical in place of an NNUE request that cannot be met. Thirteen packaging cases were run on the frozen jars and all gave the expected result (section 4). The recovery folder verifies, 20 of 20 entries, and the anchor hash of its manifest is unchanged (section 6).

Nothing here makes the jar ready to ship. The production PR is open for review and is not merged. The tactical gate and the peak memory gate fail on this candidate (section 7). The release workflow cannot produce a bundled jar. The licence of the network file, the attribution wording and the authorization to distribute are open owner decisions. The off-machine backup has not been made.

## 2. Licences

### What a distributed jar would contain

| Component | Licence | Obligations | Evidence |
|---|---|---|---|
| Vex source and any jar that bundles the network | GPL-3.0 | Corresponding source for any distributed jar, GPL-3.0 terms for recipients. The README has no licence section and the Java sources carry no licence header, so the licence is stated only by the `LICENSE` file and the repository metadata. | `LICENSE` (first line "GNU GENERAL PUBLIC LICENSE Version 3, 29 June 2007"); GitHub reports `gpl-3.0` for the public repository; no SPDX identifier in the Java sources |
| Empyrean I weights (`empyrean-1.nnue`), inside a bundled jar | Not yet decided by the owner | A jar that bundles the file is part of the GPL-3.0 project. A separate licence for the file alone is undecided. | `docs/architecture/research/nnue/empyrean-1.md`, last paragraph of "Attribution and licences" |
| SLF4J API 2.0.13 (`engine-core`, compile scope) | MIT | MIT notice with copies. Neither the shade configuration nor the repository adds a third-party notice file. | `engine-core/pom.xml`; `engine-uci/pom.xml`; https://www.slf4j.org/license.html ("distributed under the MIT license") |
| Logback classic and core 1.4.14 (`engine-uci`, version from the Spring Boot 3.2.12 bill of materials) | Dual licence: EPL 2.0 or LGPL 2.1, at the licensee's choice | Notice and source-availability terms of the chosen licence apply to the redistributed classes. The logback-classic jar in the local Maven cache has no licence file. The logback-core jar carries `META-INF/LICENSE.txt` (1,178 bytes). | `engine-uci/pom.xml`; `pom.xml` (`spring-boot.version` 3.2.12); https://logback.qos.ch/license.html |

Not in a UCI jar: Spring Boot, Tomcat and the rest of the REST stack belong to `chess-engine-api` only (their licences were not read here), and JUnit 5 is test scope. The Docker image does not include the UCI jar.

### Training side

The licence of each training source (Lichess evaluations under CC0 1.0, the bullet trainer under MIT, the trainer's Rust dependencies and the NVIDIA CUDA libraries, which were not reviewed) is already recorded in `docs/architecture/research/nnue/empyrean-1.md`, section "Attribution and licences", and is not repeated here. None of it is in a jar.

One point from the earlier reading remains open. The Lichess evaluations were produced with Stockfish (GPL-3.0). The Lichess page says they were "Produced by, and for, the Lichess analysis board, running various flavours of Stockfish within user browsers" (https://database.lichess.org/), and Stockfish `Copying.txt` is GPL version 3. No source read says that program output carries the program's licence, and none says it does not. It is listed so the owner can decide knowingly.

### Leorik

The plan for the run says "The Leorik network is not used for labels, starting weights, filtering or selection", and names Leorik and Calvin only as earlier projects that trained networks of this shape with bullet (`docs/superpowers/plans/2026-12-17-first-own-network.md`, trainer row and the "Changed from the example" paragraph). A case-insensitive search of every program and record under `docs/engineering/investigations/2026-12-17-first-own-network-data/` (`.py`, `.sh`, `.rs`, `.json`, `.toml`) finds no reference to Leorik. The training data is the pinned Lichess revision, and the frozen record ties the network to its own quantised file (`frozen.json` in the recovery folder). Leorik 3.0 appears in two other places: the separate earlier feasibility match (+446 Elo, `docs/engineering/investigations/2026-12-17-playing-strength-direction.md`) and a quoted offline comparison (`docs/engineering/investigations/2026-12-17-first-own-network.md`, "The two matches do not compare the networks"). Neither contributed to the weights. The absence of the name in the programs shows only that they read no Leorik file. The statement that the weights were trained from random weights is the plan's, and nothing in the recovery folder contradicts it. Leorik's weights did not contribute to Empyrean I.

### Attribution wording (proposal for the owner to edit)

"Empyrean I (vex-own-1) was trained by the Vex project with the bullet trainer (MIT, Copyright (c) 2023 Jamie Whiting) on evaluations from the Lichess evaluations database (CC0 1.0), which were produced with Stockfish."

The MIT notice duty attaches to copies of the Software, here bullet, and Vex distributes no copy of bullet, so the notice is optional. The README has no licence line, and whether to add one is a separate owner decision.

### Release route

The release workflow builds with a plain `mvn -B clean verify` on a hosted runner, uploads `engine-uci-<version>.jar`, a `.sha256` file, a manifest and release notes, and publishes them (`.github/workflows/release.yml`). The bundling profile is opt-in (`-Dvex.networkDir`) and the network is not in the repository. As the workflow stands, a release cannot contain Empyrean I and a runner could not build one. Shipping a bundled jar needs a deliberate new route: a separate build with a private store for the file, or committing the file. Each of those is a decision for the owner.

## 3. Provenance

Provenance of the weights is recorded in `docs/architecture/research/nnue/empyrean-1.md` (Identity, "What is established", "Training another network this way") and in `docs/engineering/investigations/2026-12-17-first-own-network.md`, and is not repeated. In short: pinned Lichess data revision, bullet at commit `d8a6bee2`, one run with seed 20261217, bit-exact conversion (2,000 of 2,000 positions in `parity.txt`), output scale 444, frozen at 2026-12-17 21:02 UTC. The run cannot be repeated bit for bit, so the file can be copied and never recomputed.

Strength evidence on the frozen candidate, each item with its own limit:

- Internal match: 200 games at 20+0.2 against Classical on the same bundled jar, 164 wins, 14 draws, 22 losses, score 0.855, +308 Elo (95 percent interval +251 to +383). The match is accepted through a documented protocol deviation and its original void verdict is preserved. It is self-play against Vex's own evaluator and is no measure of strength against other engines. Source: `docs/engineering/investigations/2026-12-19-empyrean-1-informational-match.md`.
- External matches: the same jar, 100 games each at 10+0.1, paired by opening with the published v0.8.1 Classical baselines. chess22k 1.14: 48 wins, 23 draws, 29 losses, score 0.595, +67 Elo (+9 to +128). Carballo 1.8: 83 wins, 8 draws, 9 losses, score 0.870, +330 Elo (+247 to +462). The registered paired rule was met: +0.4225 points per game over 100 pairs, 95 percent interval 0.350 to 0.495. Source: `docs/engineering/investigations/2026-12-20-empyrean-1-external-matches.md`.

## 4. Packaging and UCI behaviour on the frozen jars

The cases were run with the committed script `docs/engineering/investigations/2026-12-18-empyrean-1-qualification-data/packaging.sh`, unchanged (SHA-256 `d582502f823f037a3864c16dffd7ea18c84de539b489bda1db1166b6166b6d89`), as `packaging.sh v8-bundled.jar v8-plain.jar empyrean-1.nnue`. It ran under WSL OpenJDK 21.0.13 and not under the native Zulu runtime. Each case is a fresh engine in a new empty folder. The full output is `2026-12-20-empyrean-1-distribution-readiness-data/packaging-e5db07c7.txt`.

| Case | Jar | Setting | Exit | Result |
|---|---|---|---|---|
| clean-install-default | bundled | defaults | 0 | Advertises `EvalType` (default Classical) and `EvalFile` (default `<empty>`), `readyok`, plays `bestmove b1c3` on Classical. No network line. |
| clean-install-nnue | bundled | `EvalType=NNUE` | 0 | Prints `NNUE network loaded: vex-own-1` and the checksum with `(bundled)`, `readyok`, clears the table, plays `bestmove c2c4`. |
| empty-marker | bundled | `EvalType=NNUE`, `EvalFile` set to the literal `<empty>` | 0 | Loads the bundled network, prints the same two lines, `readyok`. |
| no-vector-module | bundled | `EvalType=NNUE`, no `--add-modules jdk.incubator.vector` | 0 | Loads, prints the line that NNUE runs without the vector module and is slower, `readyok`, plays `bestmove c2c4`. |
| plain-jar-nnue | plain | `EvalType=NNUE`, no `EvalFile` | 2 | `NNUE network unavailable: EvalType=NNUE was requested, EvalFile is not set and this jar has no bundled network (nnue/empyrean-1.nnue)`. No `readyok`, no move. |
| plain-jar-named-file | plain | `EvalType=NNUE`, `EvalFile` set to the network on disk | 0 | Loads `vex-own-1`, checksum line without `(bundled)`, `readyok`, plays `bestmove c2c4`. |
| named-missing-file | bundled | `EvalType=NNUE`, `EvalFile` set to a file that does not exist | 2 | `NNUE network unavailable: cannot load EvalFile ...`. No fall back to Classical. |
| corrupt-network | bundled with one changed byte | `EvalType=NNUE` | 2 | Reports the bundled file's SHA-256 (`968308a0...`) and the expected one (`490f8216...`). |
| bench (bundled, NNUE) | bundled | `--bench 13 --eval-type NNUE` | 0 | Loads the network with `(bundled)`, evaluator NNUE (vex-own-1), 4,511,289 nodes. |
| bench (bundled, NNUE, EvalFile `<empty>`) | bundled | same, with `--eval-file '<empty>'` | 0 | Same result, 4,511,289 nodes. |
| bench (bundled, Classical) | bundled | `--bench 13` | 0 | Evaluator Classical, 4,393,349 nodes. |
| bench (plain, NNUE) | plain | `--bench 13 --eval-type NNUE` | 2 | Same "no bundled network" refusal as plain-jar-nnue. No bench output. |
| bench (plain, NNUE, EvalFile `<empty>`) | plain | same, with `--eval-file '<empty>'` | 2 | Same refusal. |

**After the independent review (2026-12-20).** The review found a case the table lacks:
- A GUI that clears `EvalFile` sends `setoption name EvalFile value` with nothing after `value`, and the parser dropped that command.
- On the frozen bundled jar, `EvalFile` set to a missing file and then cleared this way still ended the engine with status 2, naming the stale file.

The fix is `9b354335` on #541. On jars built from it (bundled `22e3a03c...`, plain `bb9d6699...`), the same commands load the bundled network and play. The 13 cases above give byte-identical output on those jars: SHA-256 `64f43892...`, the file `packaging-e5db07c7.txt`.

Behaviour change against develop. A named `EvalFile` that fails to load ends the engine with status 2. On develop the engine fell back to Classical with one info line. The named-missing-file case shows the new behaviour. Every explicit NNUE request now either loads the network it names or ends the engine with a reason.

Limits of this run:
- It covers the frozen jars on one WSL runtime.
- It makes no speed or memory claim. Those gates are in section 7.
- The 4,511,289 node count of the bundled NNUE bench differs from the 3,791,685 recorded for the earlier jars of `b0591ede`. The network file is the same. The difference comes from the network path's search since then: razoring applies only where Classical scores the node, and a different set of endings is handed to Classical (`2026-12-19-empyrean-1-reliability-fixes.md`). The two counts describe different searches and are not compared.

## 5. Gaps that remain

1. CI never builds or exercises a bundled jar. `theBundledNetworkLoadsWithItsChecksum` runs only when the test build itself bundles the network, and CI never does. Commit `0a1abb9d` fixed an earlier problem where a bundled build could not run the test suite at all, so a local bundled build is now testable, but no automation does it.
2. No real GUI was tried. Every case above is a scripted UCI session. A GUI that sends `<empty>` literally, or that offers `EvalType=NNUE` in a menu with a plain jar, has not been observed. With a plain jar such a GUI sees the engine end, with the reason in an `info string`. That is the cost of never falling back silently, and the owner may judge it.
3. Notice files in the shaded jar.
   - The jar contains SLF4J (MIT) and Logback (EPL 2.0 or LGPL 2.1). The repository has no NOTICE or THIRD_PARTY file, and the shade configuration does not merge licence files.
   - The frozen bundled jar carries exactly one licence file, `META-INF/LICENSE.txt` (1,178 bytes). It is an MIT permission notice beginning "Copyright (c) 2004-2022 QOS.ch Sarl (Switzerland)".
   - The jar carries no copy of the GPL-3.0, no Logback EPL or LGPL text and no NOTICE file.
4. The release workflow cannot ship the network (section 2, Release route).
5. The `StrictNnue` option is still advertised as `option name StrictNnue type check default false` (`UciApplication.java` at `e5db07c7`), although every explicit NNUE request now fails closed whatever its value. The option now only adds a check on unknown `EvalType` values. A user who sees it in a GUI's option list may read it as a stricter NNUE mode that no longer exists. The README describes the fail-closed rule.
6. The packaging run used WSL OpenJDK 21.0.13. A native-runtime repeat of the same script has not been done.
7. The strength evidence is a mix of self-play against Classical and two external engines, at 20+0.2 and 10+0.1. No evidence exists at longer time controls.

## 6. Recovery bundle

Location: the folder `empyrean-1` inside `vex-networks` in the native host's tools folder, outside the repository, on a second physical disk of the same machine (`docs/architecture/research/nnue/empyrean-1.md`, Preservation). The folder holds 21 files, 11,227,453 bytes in total, none over 2 GB. Twenty are listed in `SHA256SUMS`. `SHA256SUMS` is the 21st and cannot cover itself.

Fresh check, read-only, run 2026-12-19T22:33:09Z (UTC) from inside the folder (`2026-12-20-empyrean-1-distribution-readiness-data/recovery-check.txt`):

- `sha256sum -c SHA256SUMS`: 20 of 20 OK, 0 FAILED, exit status 0.
- `SHA256SUMS` is `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`. This equals the anchor hash recorded in the earlier draft, so it still holds.
- `empyrean-1.nnue` is `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`, equal to the network hash above.

The anchor hash of `SHA256SUMS` is not recorded in the repository documentation, so a copy of the folder can be verified against its own manifest and not against an independent record of the manifest. Recording it in `docs/architecture/research/nnue/empyrean-1.md` closes that gap, if the owner wants it.

Restoring the exact network needs `empyrean-1.nnue` alone, checked against the hash. The `final-checkpoint/` files, `calibration.txt`, `parity.txt`, `accumulators.txt` and `frozen.json` support further work from the same point. The bullet git bundle, the scorer jar, the dataset fetch log with per-file hashes, the filter audit and the CUDA release manifest let the recipe be re-created in kind. Not in the folder: the 44 GB of dataset files (re-fetchable from the pinned revision), the CUDA libraries, the `vexnet` source and `Cargo.lock` (in git), and the 39 other checkpoints. Retraining would not give the same weights. `recipe/SHA256SUMS` lists `train.bf` and `holdout.bf`, which are absent by design, so `sha256sum -c` run inside `recipe/` reports two missing files. The check is to be run from the top level only.

Single point of failure: the working copy and this recovery copy are inside one computer. Nothing has been copied off the machine.

## 7. Release blockers, trade-offs and owner decisions

### Blockers (engineering, open)

1. The tactical gate fails. The practical failures are `mates-60` and `src-3`. `mates-438` is a position no game can reach. Under the proposed tactical policy the candidate still fails, on `mates-60` (`docs/engineering/investigations/2026-12-19-empyrean-1-reliability-fixes.md`, `docs/engineering/investigations/2026-12-19-empyrean-1-v8-full-engine.md`, `docs/engineering/investigations/2026-12-20-empyrean-1-adoption-policies.md`). The replacement policies are proposed and not approved.
2. Peak memory fails: +53.3 MiB against a limit of 32 MB (30.52 MiB) (same sources).
3. Nothing is on develop. The production PR from `fix/empyrean-output-layer-v8` into develop is open for review and is not merged.
4. The release route does not exist (section 2).

### Documented trade-offs (not blockers)

- Simple mates, KPK and the endgame assessment pass. Speed, start-up and time to depth pass.
- The `StrictNnue` option remains in the option list with a meaning narrower than its name suggests (section 5, gap 5). Keeping, renaming or retiring it is a small decision for a later change.
- The engine exits with status 2 on a failed explicit NNUE request, by design, in place of a silent Classical fall back.
- The network is an opt-in choice and Classical stays the default, so the failed gates do not by themselves forbid shipping a clearly labelled experimental option. Any release note would have to state the failed gates.

### Decisions only the owner can make

1. Authorization to distribute at all. The current approval says no release is published and no bundled jar is distributed without a separate authorization (`docs/superpowers/plans/2026-12-18-empyrean-1-qualification.md`, "Boundaries set by the owner").
2. The licence of the network file (the GPL-3.0 of the jar, a separate licence, or CC0), and whether the Stockfish origin of the labels changes anything.
3. Whether the network may be committed to the public repository, which would publish it and its history permanently, or attached to a release as a separate asset, or offered as a separate download.
4. Attribution and notice wording, and whether a NOTICE file or a README licence line is added.
5. Whether and where to make an off-machine copy (section 8).
6. How the network is described to users, and whether the proposed adoption policies are approved.

## 8. Off-machine backup procedure (for the owner to execute, not executed)

What to copy: the whole recovery folder, 11,227,453 bytes. It is small enough that no tiering is useful.

1. Pick storage the owner controls that is not this computer: an external drive, or a private cloud folder that is not shared by link and not public. Keep it private until the distribution terms are decided. The folder holds a trainer git bundle, a scorer jar and training logs, none of them secret, but the network must not become public by accident.
2. Copy the folder as a whole with a plain recursive copy, keeping the sub-folders `final-checkpoint/optimiser_state/` and `recipe/`. Nothing is unpacked or recompressed.
3. From inside the top-level folder of the copy, run `sha256sum -c SHA256SUMS`. Expect 20 lines ending in OK and no FAILED. On Windows, `Get-FileHash -Algorithm SHA256` on `empyrean-1.nnue` gives the file hash for comparison.
4. Confirm separately that the SHA-256 of `empyrean-1.nnue` on the copy equals `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`. The same value is stored in `frozen.json`, in `docs/architecture/research/nnue/empyrean-1.md` and in the build file and code of the packaging branch.
5. Confirm that the SHA-256 of the copy's `SHA256SUMS` is `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`.
6. Repeat step 3 after the next copy or media change and note the date. A copy that was never re-verified is not a backup.
7. If a cloud service is used, confirm in its settings that sharing is off. Uploading is publication to a third party, and the owner's rule is that nothing goes out without a decision.

## 9. Not verified in this record

- The licence texts and the Lichess and Stockfish pages were read for the earlier draft and not fetched again.
- The jar hashes, the 824-entry comparison and the match and gate figures are taken from the cited records and were not recomputed for this record.
- The `META-INF` listing of the frozen bundled jar and the `StrictNnue` line of the source at `e5db07c7` were checked when this record was finalized. The licence files of the plain jar were not listed separately, because its other 824 entries are byte-identical to the bundled jar's.
- No Java, Maven or match was run for this record. The fresh checks are the recovery folder verification (section 6) and the two inspections above.
