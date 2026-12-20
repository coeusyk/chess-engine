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

## 10. Revision 7: licence proposal, release route and preservation (2026-12-20)

Plan revision 7 of `docs/superpowers/plans/2026-12-18-empyrean-1-reliability-investigations.md`. #541 is merged (`ea4ea189`), so the evaluator and the bundling profile are on develop. This section records the distribution work that followed. Sections 1 to 9 stay as they were written, except where 10.1 corrects them.

### 10.1 Corrections to section 2

- **The jar's MIT file belongs to SLF4J.** The `META-INF/LICENSE.txt` that section 2 assigned to logback-core comes from `slf4j-api`. The logback-core and logback-classic 1.4.14 jars carry no licence file.
- **SLF4J version.** The jar shades SLF4J API 2.0.16 (its `META-INF/maven/org.slf4j/slf4j-api/pom.properties`), not 2.0.13. `engine-core` declares 2.0.13, and `engine-uci` resolves 2.0.16 through the Spring Boot bill of materials.
- **Logback's licence.** All 366 source headers of logback-core 1.4.14 and all 155 of logback-classic say "dual-licensed under either the terms of the Eclipse Public License v1.0 ... or (per the licensee's choosing) under the terms of the GNU Lesser General Public License version 2.1", with copyright years up to 1999-2023, QOS.ch. The project website (https://logback.qos.ch/license.html, read 2026-12-20) now names EPL v2.0 for current releases. Section 2 said EPL 2.0.
- **The Stockfish question is answered by the GPL-3.0 text itself.** Section 2 left open whether labels produced with Stockfish carry Stockfish's licence. GPL-3.0 section 2 (`LICENSE`, lines 159 to 161) says: "The output from running a covered work is covered by this License only if the output, given its content, constitutes a covered work." The labels are scores and moves and contain no Stockfish code.

### 10.2 The weights' licence: MIT proposed, no conflict found

**Superseded by 10.9.** The owner chose GPL-3.0 for the weights on 2026-12-20, and MIT was not approved. This section stays as the review that was written. Its finding that no source conflicts holds for GPL-3.0 as well.

The owner prefers MIT for the weights if the provenance and the applicable terms allow it. Each source was read again on 2026-12-20, apart from the two noted at the end:

| Source | What it says | Effect on MIT for the weights |
|---|---|---|
| Training data: Lichess evaluations | https://database.lichess.org/: "Database exports are released under the Creative Commons CC0 license." The evaluations were "Produced by, and for, the Lichess analysis board, running various flavours of Stockfish within user browsers." The dataset card at the pinned revision declares `cc0-1.0` (`docs/architecture/research/nnue/empyrean-1.md`) | none: CC0 sets no condition |
| Labels from Stockfish (GPL-3.0) | GPL-3.0 section 2, quoted in 10.1 | none: the labels are not a covered work |
| Trainer: bullet at `d8a6bee2` | https://github.com/jw1912/bullet/blob/main/LICENSE: MIT, "Copyright (c) 2023 Jamie Whiting". The notice must be kept in "all copies or substantial portions of the Software" | none: the weights contain no part of bullet. Credited in `NOTICE` all the same |
| Trainer source in this repository (`vexnet/`, `run.py`), GPL-3.0 | GPL-3.0 section 2 | none: the weights are the trainer's output |
| Starting weights and selection | random initialisation; no Leorik weight or output was used (section 2, Leorik) | none |
| A bundled jar: an MIT file inside a GPL-3.0 work | MIT's one condition is to keep the notice. GPL-3.0 section 7(b) (`LICENSE`, lines 368 to 370) allows "Requiring preservation of specified reasonable legal notices or author attributions" in added material | none: the jar carries the MIT text beside the network (10.3) |

Not read: the trainer's Rust dependencies and the CUDA terms, which were used only for training and are in no Vex file, and GNU's licence list and GPL FAQ, which did not answer from this host or from the fetch tool. No obligation from those was found or assumed.

Proposal, as drafted in `licenses/Empyrean-1-MIT.txt`: the weights `empyrean-1.nnue` (SHA-256 `490f8216...b8748`) under the MIT licence, "Copyright (c) 2026 coeusyk". Questions the owner still has to settle, none of them a conflict:
1. **The copyright line.** The draft names the GitHub account that owns the repository. A legal name or "the Vex authors" would also work.
2. **Copyright in weights.** Whether trained weights are protected by copyright at all differs between jurisdictions. The MIT text still grants permission and disclaims warranty either way.
3. **The training checkpoint, and the network as separate material.** The final checkpoint and its optimiser state are not published. Someone who redistributes a bundled jar owes the Corresponding Source of the jar's GPL parts (GPL-3.0 section 6). This reading treats the network as separate material on these grounds:
   - it is a data file, under its own MIT licence;
   - it is not built from the GPL sources;
   - the program reads it as input;
   - other programs can read it too;
   - it travels inside the jar in the form in which it is used and changed.

   GPL-3.0 does not settle that reading for model weights, and the reading is not legal advice. Publishing the final checkpoint would remove any doubt about a "preferred form for making modifications". That is a separate owner decision and is not needed for MIT.

**Logback, revised after the independent review (10.8).** Logback is offered under EPL v1.0 or LGPL 2.1. The first draft of this section took it under the LGPL 2.1 and shipped the LGPL text, while citing section 3 of that licence. Section 3 lets a copy be distributed under the ordinary GPL instead, with a later version named, but it requires the copy's notices to say so. The jar now does that:
- `NOTICE` states that the copy of Logback in an engine-uci jar is distributed under the GPL-3.0 through LGPL 2.1 section 3, like the rest of the jar.
- `NOTICE` names the corresponding source: the sources jars on Maven Central and the `v_1.4.14` tag.
- The LGPL text was removed from the repository and the jar.

GPL-3.0 section 6(d) allows the Corresponding Source to sit on a third-party server, with clear directions next to the object code, and it leaves the distributor obliged to keep it available. Relying on Maven Central meets the first part. Attaching the SLF4J and Logback sources jars to each release would remove the reliance on a third party. That is an option for the owner, not a gap. The EPL branch was not used, and its compatibility was not assessed. Every earlier published Vex jar shaded Logback with no notice at all, so the question is not new with Empyrean I.

### 10.3 Licence material and reproducible jars

Built on branch `infra/empyrean-distribution`:

| Jar entry | Content | In plain jar | In bundled jar |
|---|---|---|---|
| `META-INF/LICENSE` | the repository's GPL-3.0 text | yes | yes |
| `META-INF/NOTICE` | `NOTICE`: the third-party parts, their licences and source locations, and the network's attribution | yes | yes |
| `META-INF/licenses/SLF4J-MIT.txt` | SLF4J's MIT text, the same words as its jar's `META-INF/LICENSE.txt` | yes | yes |
| `nnue/empyrean-1.nnue` | the network | no | yes |
| `nnue/Empyrean-1-MIT.txt` | the network's MIT licence | no | yes |
| `META-INF/LICENSE.txt` | SLF4J's MIT text, unattributed | removed by a shade filter | removed |

The network's licence sits under `nnue/`, so the existing exclude for plain builds drops it together with the network. A plain build over a stale bundled `target/` carries neither, and its jar is byte-identical to a clean plain build. The resources plugin copies with `overwrite` on, so a newer, different file already in `target/classes/nnue/` is replaced and never packaged: a staged copy with byte 1,000 changed and a time stamp an hour ahead was replaced in a build without `clean`, and that jar equals the clean one. The plugin's default (`overwrite` false) keeps a newer destination, as the review pointed out. That was not reproduced here before the change.

Reproducible jars: `project.build.outputTimestamp` in the parent POM, `maven-jar-plugin` 3.4.2 and `maven-resources-plugin` 3.3.1 pinned (Maven's defaults, 2.4 and 2.6, predate the property), and `maven-shade-plugin` 3.6.0. `maven-artifact-plugin` `check-buildplan` flagged shade 3.5.1, which needs at least 3.5.3. Before the change, two clean builds gave different jars. After it, repeated builds on this host (WSL, OpenJDK 21.0.13, Maven 3.8.7, LF checkout) gave the same jar each time:

| Jar (head after the review fixes) | SHA-256 |
|---|---|
| plain, two clean builds | `f04ec605950d2ea9...` |
| bundled, one clean and one non-clean build | `a70c9ed7689a6e2f...` |

Before the review fixes, three builds each gave plain `53ee3323...` and bundled `12c0589b...`. The bundled jar's `nnue/empyrean-1.nnue` is `490f8216...b8748`. This shows repeatability on one setup, not byte identity everywhere:
- The compiled classes depend on the JDK.
- Text files such as `LICENSE` take the checkout's line endings.
- The release runner's Temurin 21 floats with its patch release.

The release manifest therefore records the jar's own hash.

### 10.4 The release route

`.github/workflows/release.yml` gains a `network` input with the choices `none` (the default) and `empyrean-1`:
- **`none`**: the release is the Classical-only jar, built as before. The jar check now also requires the three licence entries and refuses any `nnue/` entry.
- **`empyrean-1`**:
  - The build job reads the pinned hash from the bundling profile of `engine-uci/pom.xml`.
  - It fetches the file over HTTPS from the private location in the repository secret `EMPYREAN_NETWORK_URL`, with no other step seeing the secret, a 1 MiB size cap, and a hard failure when the secret is empty. The URL reaches curl on standard input (`--config -`), not on its command line, and a failed download is reported without curl's own message.
  - It builds with `-Dvex.networkDir`. engine-uci's validate refuses a missing or different file before engine-uci's tests and packaging. engine-core is built and tested before that, in the same reactor. The bundled-network test runs inside `mvn clean verify`.
  - The jar check requires `nnue/empyrean-1.nnue` with the pinned hash and `nnue/Empyrean-1-MIT.txt`.
- **Smoke test, both flavours.** Two fresh engines. On the defaults, Classical must be the advertised default and play a move without loading a network. With `EvalType=NNUE`, a bundled jar must print `info string NNUE network sha256 <pinned> (bundled)`, answer `readyok` and play. A plain jar must end with status 2 and a reason and play nothing.
- **Manifest.**
  - The release manifest gains `network_sha256` (null for `none`), and the publish job holds it to the build's value.
  - The publish job uploads the manifest first. A retry therefore always finds the draft's provenance, network included, before it replaces the jar.
  - It refuses to resume a draft built with another network, and a draft that has assets but no manifest.
- **Asset names** are unchanged: a release carries one `engine-uci-<version>.jar`, and its manifest says whether a network is inside.

**A run with `empyrean-1` distributes the network.** The build job hands the jar to the publish job as an Actions artifact, kept for 7 days. GitHub lets any signed-in user download the artifacts of a public repository, so the network is downloadable from the moment the build job finishes, before and whether or not the draft is published (finding 1 of the review, 10.8). The workflow input says so, and such a run needs the owner's authorization to distribute. The draft itself still waits for the maintainer to publish it.

CI (`.github/workflows/ci.yml`) cannot build a bundled jar, because the file is not in the repository. A new step checks the plain jar's licence entries and the absence of `nnue/`, and runs the bundling profile twice: once with no file, refused with "does not exist", and once with a 394,828-byte file of zeros, refused with "is not the network the jar must carry". It runs `compile`, not `validate`. On a clean runner engine-uci's validate check needs engine-core from the reactor, and a validate-only reactor produces nothing. The first CI run of this branch failed on exactly that, reporting "failed for another reason". The same failure and the fix were reproduced locally with a Maven repository that holds none of the project's own artifacts.

Tests: `tools/tests/test_release_workflow.py` runs the workflow's own step scripts with stub commands. It covers the input, the selection, the secret-only fetch, the conditional build, the jar check (7 cases), the smoke test (7 cases, among them a silent fall back and a different network), the manifest and publisher (4 cases), and the CI step (4 cases). Every new test failed before the workflow change (11 failures and 5 errors), and 33 of 33 pass after it.

The same jar-check and smoke-test scripts, run by hand on real jars from this branch:

| Jar | As its own flavour | As the other flavour |
|---|---|---|
| plain (`53ee3323...`) | jar check passes; Classical plays `bestmove d2d4`; `EvalType=NNUE` ends with status 2, "NNUE network unavailable" | refused: no `nnue/empyrean-1.nnue` |
| bundled (`12c0589b...`) | jar check passes; Classical plays `bestmove d2d4`; `EvalType=NNUE` loads `vex-own-1`, `490f8216... (bundled)`, plays `bestmove c2c4` | refused: carries `nnue/` entries |

The bundling profile was also checked directly: a folder without the file fails at validate with "does not exist, so the jar would carry no network", and a copy with byte 1,000 changed (SHA-256 `99445dff...`) fails with "is not the network the jar must carry (SHA-256 490f8216...)".

### 10.5 Gaps of section 5, now

| Gap | Now |
|---|---|
| 1. CI never builds a bundled jar | Narrowed. CI checks both refusals and the licence entries. A positive bundled build runs where the file is: locally, or in a release run with the secret set |
| 2. No real GUI tried | open |
| 3. No NOTICE or third-party licence file | closed on this branch (10.3) |
| 4. The release workflow cannot ship the network | closed on this branch (10.4); using it is the owner's decision |
| 5. `StrictNnue` still advertised | open and unchanged. The README states its narrow meaning. Retiring it would also change the launchers that send it (the `empyrean-1-v8` profile and the evaluator check), so it belongs in its own change |
| 6. Packaging not repeated on the native runtime | open |
| 7. No evidence at longer time controls | open, and not authorized in this batch |

### 10.6 Preservation: fresh check and backup

A read-only check of the recovery folder ran at 2026-12-20T06:15:02Z (UTC), from inside the folder:
- `sha256sum -c SHA256SUMS`: 20 of 20 OK, exit status 0.
- `SHA256SUMS` is still `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`.
- `empyrean-1.nnue` is `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.
- 21 files, 11,227,453 bytes.
- The trainer bundle's head is `d8a6bee2654fa47c2ac826a5562d72287d703016`, the pinned bullet commit. `git bundle verify` reports a complete history and exits with status 0.

| Needed to recover | Where |
|---|---|
| The exact network | `empyrean-1.nnue` in the folder |
| The final training checkpoint | `final-checkpoint/raw.bin` and `quantised.bin` |
| Its optimiser state | `final-checkpoint/optimiser_state/weights.bin`, `momentum.bin`, `velocity.bin` |
| The training configuration | in git: `docs/engineering/investigations/2026-12-17-first-own-network-data/run.py` with the recorded arguments, `vexnet/` with `Cargo.lock`, `run/environment.json`, `run/accepted.json`; in the folder: `final-checkpoint/accepted.json`, `log.txt` and `console.log` |
| The calibration records | `calibration.txt`, `parity.txt`, `accumulators.txt` |
| The provenance manifests | `frozen.json`, `SHA256SUMS`, `recipe/SHA256SUMS`, `recipe/fetch.log`, `recipe/tree.json` (size and LFS SHA-256 of every file of the pinned dataset revision), `recipe/audit.txt`, `recipe/redistrib_13.0.2.json` |
| The trainer revision | `recipe/bullet-d8a6bee2.bundle`, and `Cargo.lock` in git |

**The smallest sufficient off-machine set is the whole recovery folder, 11,227,453 bytes (10.7 MiB).** The network alone (394,828 bytes) restores the shipped file. The rest is under 11 MB and keeps training resumable from the exact final state, so leaving any of it out saves nothing worth having. Nothing else needs a copy:
- The parts held in git are already off this machine in the GitHub repository.
- The 44 GB of training data can be fetched again from the pinned Hugging Face revision and checked file by file against `recipe/tree.json` and `recipe/fetch.log`.
- The CUDA libraries are pinned by `recipe/redistrib_13.0.2.json`.
- The 39 earlier checkpoints and the working copy are not needed.

Storage: about 11.2 MB for one copy, 22.5 MB for two independent copies, for example an external drive and a private cloud folder.

Copy: follow section 8, steps 1 to 5 and 7, unchanged. Then two additions to the restore check:
- **The restored network works.** On a checkout of develop at or after `ea4ea189`, build with `mvn -pl engine-core,engine-uci -am package -DskipTests -Dvex.networkDir=<restored folder>`. The build itself refuses a file with any other SHA-256. Then start the jar and send `uci`, `setoption name EvalType value NNUE` and `isready`. Expect `info string NNUE network sha256 490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748 (bundled)` and `readyok`.
- **The trainer bundle is intact.** `git bundle verify recipe/bullet-d8a6bee2.bundle` must pass, and `git bundle list-heads` must show `d8a6bee2654fa47c2ac826a5562d72287d703016`.

Repeat the check after every copy or media change, and note the date. Nothing was uploaded or copied off the machine in this revision. The anchor hash of `SHA256SUMS` is now recorded in `docs/architecture/research/nnue/empyrean-1.md`, so a copy can be checked against an independent record and not only against its own manifest.

### 10.7 What still stands between Empyrean I and users

Engineering work for the opt-in is complete on two open PRs: the distribution branch and the evaluator check (#543). What remains is decisions and the release itself:
1. **Licence.** Confirm MIT for the weights and the copyright line (10.2), or choose another licence. The files change in one place each.
2. **Merge the distribution PR** into develop.
3. **Network source for the runner.** Choose a private HTTPS location for `empyrean-1.nnue` and set `EMPYREAN_NETWORK_URL`. Attaching a locally built jar to a draft by hand would bypass the checksum file, the manifest and the publisher's checks, so the workflow is the route.
4. **Authorization to distribute.** It is needed before the workflow is run with `empyrean-1`, because the run's Actions artifact already makes the network downloadable (10.4). A release with the network makes the file public for good, because anyone can extract it from the jar.
5. **The release itself.** A version, a `CHANGELOG.md` section that states the opt-in and its costs (the release workflow refuses a release without one), the release commit on `master`, a tag, a run with `network: empyrean-1`, and review and publication of the draft.

The failed tactical and memory gates are accepted trade-offs for the opt-in (`2026-12-20-empyrean-1-adoption-policies.md`, owner decisions). They block only a change of default.

### 10.8 Independent review

One read-only review by Codex covered this branch at `5ea064e2` and the evaluator check's commits `a4b8a3ad` and `7b463c68` (#543). The session record confirms GPT-6.2 Sol at medium effort. The review returned ten findings. Its confirmations are not repeated here:
- the jar check;
- the publisher's digest binding;
- the CI refusals;
- the pipe handling of the smoke test;
- the SLF4J and Logback notices;
- the GPL section 2 reading;
- the README figures.

The first CI run of this branch also failed on its own (10.4, the bundling refusals), and that is fixed with the findings.

| # | Finding | Disposition |
|---|---|---|
| 1 | high: a run with `empyrean-1` exposes the bundled jar as a 7-day Actions artifact of a public repository, before any draft is published | Confirmed. The release route keeps the artifact, because the publish job verifies exactly the bytes the build job made. The workflow input and 10.4 now say that such a run distributes the network, so it needs the owner's authorization first (10.7, step 4) |
| 2 | high: the jar used Logback under the LGPL 2.1 without its section 3 notice change or section 6 relinking material | Confirmed. The copy is now distributed under the GPL-3.0 through section 3, which `NOTICE` states together with the corresponding source. The LGPL text was removed (10.2) |
| 3 | medium (#543): `EvalType=NNUE ` with a trailing space escaped the network pin | Confirmed and fixed in `dfd797b1` on #543 |
| 4 | medium: an interrupted draft could be resumed with the other flavour, because the manifest was uploaded last; the "attach by hand" route skipped every check | Confirmed. The manifest is now uploaded first, a draft with assets but no manifest is refused, and the hand route is withdrawn (10.4, 10.7) |
| 5 | medium (#543): the probe sends `isready` and `quit` together, so an arm that obeys only `quit` was recorded unavailable | Confirmed and fixed in `dfd797b1`: only a non-zero exit counts, and the hash is read only before `readyok` |
| 6 | medium: a build without `clean` could package a newer, different network already in `target/classes` | Confirmed against the plugin's documented default. `overwrite` is now on, and a planted newer copy was replaced (10.3) |
| 7 | medium: no test held the selection, build output and publisher together | Confirmed. A test now checks the hash's path through every step and into the publisher, and another refuses a draft of another network |
| 8 | low: the network's URL was visible in curl's arguments | Confirmed. It now reaches curl on standard input, and a failure prints no curl message |
| 9 | low: "before any test" overstated the bundling check | Confirmed and reworded: engine-core is built and tested first |
| 10 | low: three claims too broad (repeatable jars everywhere; the mate in 3 "turned into a draw"; the README stating MIT as decided) | The first two are narrowed (10.3, README). The third was kept. The README describes the state after this branch merges, and merging it adopts MIT for the weights. The PR says so, and a different licence would have to be chosen before the merge |

Verification after the fixes:
- `tools.tests.test_release_workflow`: 35 tests. The six new or changed assertions failed on the reviewed workflow and pass now.
- Full `mvn -B clean verify`, plain and bundled, after the fixes: BUILD SUCCESS both, engine-core 970, engine-uci 174, chess-engine-api 45, engine-tuner 210, with no failures or errors.
- Real jars of both flavours, built after the fixes: the plain jar is repeatable, and the bundled jar of a non-clean build equals the clean one (10.3).
- #543: the tools suite runs 985 tests, all OK, with 37 skipped. Real-jar preflight passes all nine cases, the padded value included.

The review was not repeated.

### 10.9 Owner decision: GPL-3.0 for the weights (2026-12-20)

The owner licensed Empyrean I under the GNU General Public License, version 3, the same designation Vex uses: "version 3" with no "or later" clause, as in `README.md` and `NOTICE`. MIT was not approved, and no further comparison of licences was requested. The copyright line is "Copyright (c) 2026 Yash Karecha (coeusyk)". The network file itself is unchanged: the same bytes, the same stored name `vex-own-1`, and the same SHA-256 `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.

What changed on the distribution branch:
- `licenses/Empyrean-1-MIT.txt` is removed, and so is the bundling profile's copy of it into `nnue/`. A bundled jar now carries exactly `nnue/empyrean-1.nnue` under `nnue/`, covered by the jar's `META-INF/LICENSE` and `META-INF/NOTICE`.
- `NOTICE` states the copyright line and GPL-3.0 for the network. It also names the programs that produced it: they are part of Vex's source, with the data revision and the bullet commit they pin.
- The release workflow's jar check requires that a bundled jar holds exactly the network under `nnue/`. A leftover MIT file, or any other file there, is refused. The tests cover both, and they failed before the change.
- `README.md` and `docs/architecture/research/nnue/empyrean-1.md` state the licence and the copyright line.
- The release manifest needed no change, because it never named a licence. Its `source_commit` and `tag` identify the corresponding source, and its `network_sha256` identifies the network.

Statements of 10.2, 10.3 (the `nnue/Empyrean-1-MIT.txt` row), 10.4 (the jar check's licence file) and 10.7 (step 1) that assume MIT no longer hold.

**Corresponding source.** GPL-3.0 section 1 defines source code as "the preferred form of the work for making modifications to it", and section 6 requires anyone who conveys object code to provide the Corresponding Source. For a release jar:

| Part | Corresponding source | Status |
|---|---|---|
| Vex | the source archive of the release tag | provided by every tag; `NOTICE` points to it |
| SLF4J, Logback | sources jars on Maven Central and the upstream tags (10.2) | directions in `NOTICE`, allowed by section 6(d) on a third-party server; the obligation to keep it available stays |
| The programs that trained the network | `docs/engineering/investigations/2026-12-17-first-own-network-data/` in the tag | provided by the tag |
| The training data | revision `8c528525...` of the CC0 dataset `Lichess/chess-position-evaluations` | named and checksummed; held by a third party, 44 GB, not copied |
| The network's weights in their preferred form for modification | open, see below | not published |

The `.nnue` file is bullet's quantised integer output, `final-checkpoint/quantised.bin`, re-encoded by `convert.py` (called from `qualify.sh`) with the weights unchanged. bullet quantised those integers from the float weights in `final-checkpoint/raw.bin` (789,508 bytes). Further training or fine-tuning would start from the float weights, not from the quantised file. On that reading `raw.bin` is the preferred form, and the optimiser state (three files of 789,556 bytes) is what exact resumption needs. Neither is published, and the boundaries of this batch forbid publishing a checkpoint without separate authorization.

**Material obligation, flagged for the owner.** The owner is the only author of the weights and licenses them. The GPL's conditions bind the recipients who redistribute, not the licensor's own distribution of its own work. Anyone who passes on a bundled release jar, however, must convey its Corresponding Source, and can only pass on what the release provides. If the float weights are the preferred form, releasing the bundled jar without them would leave redistributors unable to comply fully. Publishing `raw.bin` (under 1 MB) with any bundled release would close that question, at the cost of publishing a checkpoint. This is an owner decision, needed before the first bundled release. It does not block anything else in this batch. This reading is not legal advice.

### 10.10 Backup commands

The same procedure as section 8, as commands. `SRC` is the recovery folder (`TOOLS\vex-networks\empyrean-1`, reached from WSL under `/mnt/`), and `DEST` is a new folder on the backup medium. All commands run in WSL bash. Nothing here was executed against a backup medium. The verification commands were run read-only against `SRC` on 2026-12-20T07:06:54Z and gave the expected values below.

Copy:
```bash
cd "$SRC" && sha256sum -c --quiet SHA256SUMS && echo "source verified"
mkdir -p "$(dirname "$DEST")" && cp -a "$SRC" "$DEST"
```

Verify the copy (each line must give the value shown):
```bash
cd "$DEST"
sha256sum -c SHA256SUMS                                        # 20 lines, each OK, no FAILED
sha256sum SHA256SUMS empyrean-1.nnue                           # 3ce87bd9185e254c... and 490f82163824db48...
find . -type f -printf '%s\n' | awk '{s+=$1} END {print NR, s}' # 21 11227453
git bundle verify recipe/bullet-d8a6bee2.bundle                # "records a complete history"
git bundle list-heads recipe/bullet-d8a6bee2.bundle            # d8a6bee2654fa47c2ac826a5562d72287d703016
```

A single-file form, for storage that takes one file better than a folder:
```bash
cd "$(dirname "$SRC")" && tar -cf "$OUT/empyrean-1-recovery.tar" empyrean-1
cd "$OUT" && sha256sum empyrean-1-recovery.tar > empyrean-1-recovery.tar.sha256
# restore: sha256sum -c empyrean-1-recovery.tar.sha256 && tar -xf empyrean-1-recovery.tar, then verify as above
```

Restore check, on a checkout of develop that includes the distribution branch:
```bash
mvn -B -pl engine-core,engine-uci -am clean package -DskipTests -Dvex.networkDir="$DEST"
printf 'uci\nsetoption name EvalType value NNUE\nisready\nquit\n' \
  | java --add-modules jdk.incubator.vector -jar engine-uci/target/engine-uci-0.8.1.jar \
  | grep -E 'NNUE network sha256|readyok'
# info string NNUE network sha256 490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748 (bundled)
# readyok
```
The build refuses a file with any other SHA-256 before it packages anything. Storage: 11,227,453 bytes for each copy, and the tar file is a few kilobytes larger. Two copies on two independent media are recommended. The 44 GB of training data stays out of the backup: `recipe/tree.json` and `recipe/fetch.log` pin it file by file to the public revision.

### 10.11 The backup made for v0.9.0 (2026-12-20)

**Owner decision.** The owner revised the backup condition for v0.9.0: a copy on a second internal drive of the same machine, on a physically separate NVMe device and outside the WSL virtual disk, is accepted as sufficient preservation for this release. It protects against the failure of one drive. It does not protect against the loss of the whole machine (theft, fire, a power fault that damages both drives, or a fault in the operating system that reaches both). An additional off-machine copy remains recommended and is no longer a release blocker.

**Drives.** Windows reports the source volume `C:` on physical disk 0, a Samsung SSD 990 PRO 1TB, and the backup volume `D:` on physical disk 1, a Crucial CT1000P310SSD8. Both are NVMe, both healthy, with different serial numbers. The WSL distribution's virtual disk is in a folder on `D:`, and the backup is a separate NTFS folder beside it, not inside the virtual disk.

**Copy.** `robocopy` of the recovery folder (`TOOLS\vex-networks\empyrean-1` on `C:`) to `D:\vex-backup\empyrean-1` at 2026-12-20T08:46Z: 4 folders and 21 files copied, none failed.

**Verification of the copy, run in WSL against `D:`:**
- `sha256sum -c SHA256SUMS`: 20 of 20 OK.
- `SHA256SUMS` `3ce87bd9185e254c9a21c7ce01844f6f577e298a64041e6ac18210f4b3c7205f`, `empyrean-1.nnue` `490f82163824db48f332f514c056e5e3e424c09f1312a4e713c7153238bb8748`.
- 21 files, 11,227,453 bytes; the SHA-256 of every file equals the source's.
- `git bundle verify recipe/bullet-d8a6bee2.bundle`: "records a complete history", head `d8a6bee2654fa47c2ac826a5562d72287d703016`.
- Restore: the network copied out of the backup and loaded through `EvalFile` by the 0.9.0 jar printed `NNUE network loaded: vex-own-1` and `NNUE network sha256 490f8216...8748`, then `readyok`.
- `final-checkpoint/` holds `raw.bin`, `quantised.bin` and `optimiser_state` with the logs, so the network, the final checkpoint with its optimizer state, the calibration and provenance records and the trainer revision are all recoverable from this copy.
