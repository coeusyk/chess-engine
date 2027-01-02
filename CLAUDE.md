# CLAUDE.md

## 1. Project Overview

Vex is a Java chess engine speaking the UCI protocol.

- `engine-core` — pure chess logic: Board, MoveGenerator, Searcher, Evaluator, EvalParams.
- `engine-uci` — UCI protocol fat-JAR entry point.
- `engine-tuner` — standalone Texel tuning pipeline, depends on `engine-core` only.
- `chess-engine-api` — Spring Boot REST wrapper.
- `tools` — tuning/bench/SPRT scripts.

## 2. Workflow

Branch convention: independent branches named by scope, `fix/`, `perf/`, `feat/`, `research/` or
`infra/` plus a short name (e.g. `fix/tt-collision-policy`). Branch from `develop`, one scope per
branch. Branch creation never allocates a phase. Phase numbers come only from an explicit roadmap
decision, recorded in the phase log (Section 9).

Branch lifecycle: only active development branches are kept. A merged branch is deleted, locally and
on origin, once its integration is verified (ancestry or `git cherry`, not the PR status alone).
Rejected or deferred work with unique commits is first preserved by an annotated `archive/<name>` tag
that cites the issue or PR and the original tip SHA, and only then is its branch deleted. Before that
deletion, verify that the tag is on origin and peels to the exact branch tip, and get the owner's
approval for that branch, because the standing cleanup of merged branches does not cover it. Until
then the branch stays local. A new remote branch is not needed to preserve rejected work.

Do not use `git stash` or `git stash pop` here. The stash list is shared by every worktree and holds
old entries. Compare with `git diff` or a separate worktree.

Merge verification: a change is classified by what it can affect when it runs, not by its file
extensions or the folders it touches.

- Pure documentation, static artwork, presentation assets and any other change that no CI job
  exercises may merge without waiting for CI. Check them in proportion instead: read the rendered
  Markdown, follow the changed links and look at the artwork as GitHub shows it.
- Changes to engine behaviour, executable tooling, tests, dependencies, builds, packaging, release
  automation or CI configuration merge only after the relevant CI checks pass.
- A mixed change takes the requirements of its most consequential part. A promotion whose code
  already passed CI on the identical tree, with only documentation added since, needs no new run.
- CI is never disabled, branch protection is never weakened, and a known relevant failure is never
  merged around. Nothing is automated to enforce this rule unless a real enforcement problem appears.

Current phase: 26, NNUE Qualification and Default Adoption, opened on 2027-01-01 from the released
v0.10.0. It decides whether `h512_s8_a` replaces Empyrean I as the bundled network and whether a network
becomes the default, and it ends with v0.11.0 or without a release. Since 2027-01-02 v0.11.0 has to be measurably
stronger than v0.10.0 with Empyrean I, and the phase includes the memory investigation of `h512_s8_a`. Scope, state and exit are in
`dev-entries/phase-26.md`, and the registered rules are in
`docs/superpowers/plans/2027-01-01-strength-cycle-after-v0100.md`. Empyrean I
is the default evaluator on `develop` by the owner's decision of 2027-01-02 and the qualified incumbent. No release is
in preparation. The released v0.10.0 starts with Classical. `h512_s8_a` is the research incumbent, which missed a memory
ceiling of Phase 26 on 2027-01-01 and is not qualified for production. Phase 25, Empyrean, closed on 2026-12-23 without a new default evaluator. Read the closing
entry and the exit table of `dev-entries/phase-25.md` before NNUE work. Search development is continuous
research outside the phase, and
`docs/engineering/search-development.md` holds its standing protocol, the order of directions and the
ledger of what was tried. Training, matches, evaluator changes, merges and releases each need their own
owner decision. A production-directed network candidate passes the production screening of
`docs/engineering/strength-testing-policy.md` before it plays a match. No phase 27 onward exists
without a roadmap decision.

Phases 22 and 24 are closed too, with their closing decisions in `dev-entries/phase-22.md` and
`dev-entries/phase-24.md`. Phase 23, External Strength Calibration, keeps its historical scope: it
measures the published v0.7.0 jar against engines kept outside this repository and changes no engine
behavior. Its plan, gates, exit criteria and the work already approved under it (the v0.8.0 release,
the #469 SPRT, the runtime qualification of #471, #473 and #474, the Parallax searches) are in
`dev-entries/phase-23.md`.

The phase text in a checkout is only as new as its branch. Before acting on it from a branch behind
`develop`, compare with `git show origin/develop:CLAUDE.md`.

## 3. Build Commands

```
mvn -pl engine-core test                                   # engine-core unit tests
mvn -pl engine-core,engine-tuner -am test                   # engine-core + engine-tuner (reactor; engine-tuner depends on engine-core)
mvn -pl engine-core,engine-uci -am package -DskipTests      # build UCI fat JAR
java -jar engine-uci/target/engine-uci-<version>-SNAPSHOT.jar --bench   # bench suite (31 positions, depth 13 default), Classical unless --eval-type NNUE
```

## 4. Critical Constraints

- `engine-core` must never depend on Spring/HTTP.
- No object allocation in hot paths (Searcher, Evaluator inner loops).
- Performance regression gate: paired native-Windows time to a fixed depth (production `--bench`,
  31 positions, depth 13) against integrated develop, run with `tools/native-bench-pairs.ps1` and
  judged by `tools/bench_gate.py`. The median candidate/reference time ratio above 1.05 fails and
  above 1.03 warns (initial defaults, evidence in `docs/engineering/performance-regression-gates.md`).
  NPS is diagnostic, not a gate, and a throughput claim needs both builds to search the same node
  count. Relative NPS comparisons of two builds are allowed on qualified WSL2 (see SPRT Rule), as
  diagnostics. The gate is advisory in three cases and binds every other change: a search
  candidate that changes the tree on purpose, a correctness correction, and a release. There the time is
  measured and reported, and equal-time strength and the production resource limits decide. A
  correction that costs more than the failure limit needs an explicit owner decision. "What binds a
  change" in `docs/engineering/strength-testing-policy.md` defines the classes and their evidence.
- Perft counts must pass before any Board/MoveGenerator commit.
- Evaluation must remain mirror-symmetric; run the mirror-symmetry test after every Evaluator change.

## 5. Issue Workflow

No GitHub MCP server is configured here — use `gh issue view <N> --json number,title,state,body,labels`.

All acceptance criteria must be checked and evidenced in the commit body before writing
"Closes #N" — never close on partial completion.

## 6. SPRT Rule

SPRTs run on native Windows by default. When an issue needs one, output the exact `sprt.ps1`
command and stop. Never simulate or skip it. A registered match names `EvalType` on both sides and uses `-StrictInputs`
(`--strict-inputs` in `sprt_linux.py` and `fixed_count_match.py`), which verifies the evaluators before the first game.

Threads=1 SPRTs may instead run on the qualified WSL2 setup through `tools/sprt_linux.py`, under
the controls recorded in `docs/engineering/investigations/2026-11-24-wsl2-operational-qualification.md`
(headroom gate, recorded identities and checksums, paired openings, resource monitoring). Record
such a run as "WSL, qualified". A valid qualified run can satisfy a strength-validation gate on its
own, with no native repeat. Normal merge approval and evidence review still apply. Qualified WSL2
also allows relative NPS and fixed-depth comparisons of two builds in one session on one host.
Everything else stays native Windows only: the time to depth gate, release comparisons, Lazy SMP and
thread scaling, and any run whose preregistration freezes the host. WSL is not claimed to be
statistically equivalent to native. The preflight checks free host memory only at the start, and host
memory has dipped during a qualified run, so keep the preflight and the pressure monitoring and
record the host memory minimum with the result. Never run two matches at once, including a WSL job
beside a native one. Preregistrations that name native Windows keep their wording.

An SPRT may instead be played in segments with `tools/segmented_sprt.py`, qualified by the native drill
of 2026-12-15. The ordinary SPRT stays available. For now this is limited to native Windows, bounds
[0, 5], 64-game segments and a cap of at most 10,000 games. Each campaign needs its own approval, and
its preregistration names the supervisor, schedule hash, segment size and time-loss limit before the
first game. Recovery follows `docs/engineering/segmented-sprt.md`: a quarantined segment is never counted.
Never pool segmented and ordinary results, and never convert a running ordinary SPRT.

## 7. Engineering Investigations

If an investigation produces reusable engineering knowledge (performance analysis,
benchmarking methodology, root-cause analysis, statistical/debugging methodology),
preserve it as a standalone case study under `docs/engineering/investigations/`.

Do not leave significant engineering findings only in GitHub issues or chat history.

Prefer preserving the investigation process (including disproven hypotheses), not just the final conclusion.

`.ignore` keeps raw evidence (`*-data` folders, `tools/results`, `data/*.epd`) out of ripgrep searches, except for
Markdown. Use `git grep` or `rg --no-ignore-dot` to search it, and always before removing or renaming a file.

## 8. Commit Format (mandatory)

```
type(scope): summary <72 chars

Why: reason
What: key decisions
Out of scope: scope boundaries
Closes #N Phase: N - name
```

When a phase is active and the work belongs to it, name it in the form
`Phase: 26 - NNUE Qualification and Default Adoption`. Otherwise write `Phase: none`. Use `Refs #N` when the commit does not complete the issue.

## 9. Dev Entries (Decision Log)

`dev-entries/` holds the development log, split one file per phase (`dev-entries/phase-N.md`, with
phases 0 to 9 as `phase-00.md` to `phase-09.md`). Phase 26 is active: work in its
scope goes to `dev-entries/phase-26.md`, and search work and repository-wide decisions go to
`dev-entries/misc.md`. Decisions of the work already approved
under Phase 23 (listed under Workflow) stay in `dev-entries/phase-23.md`. Phases 22, 24 and 25 are closed. The
log follows `dev-entries/README.md`. This is where phase decisions, rationale, and measurements are
recorded — separate from `docs/engineering/investigations/` (Section 7, standalone case studies for
reusable methodology) and separate from GitHub issues (which track task state, not decision
rationale).

Add an entry to the active phase's file, or to `misc.md` while none is active, for every non-trivial decision:
what was built, why a particular approach was chosen over the alternatives considered, what broke
or got fixed, and the measurements that back the decision. Follow the existing per-entry format
(date-stamped heading, `Built:` / `Decisions Made:` / `Broke / Fixed:` / `Measurements:`) — see any
existing `phase-N.md` file for the pattern. Create the phase's file (and add it to the list in
`dev-entries/README.md`) the first time that phase does work, if it does not already exist.

## 10. Public-Facing Writing

Before writing or editing anything a person will actually read outside the terminal, docs under
`docs/`, GitHub issue bodies and comments, PR bodies and comments, run the `human` skill (`/human`)
on the draft first. This applies to research reports (`DR-*.md`), investigation write-ups, commit
message bodies where feasible, and any other text meant for a human reader rather than for the
model's own working notes.

Never use a double hyphen (`--`) as a dash. When a sentence wants a dash, restructure it instead
with a period, a comma, a parenthetical, or two sentences, so the double hyphen is never typed as
punctuation in the first place. A double hyphen used as a literal flag token (`--verbose`) is not
affected by this rule.

Never cap or truncate the length of an issue body, a comment or a commit message body for its own
sake. Write the complete thing: every task, every "do not," every open question, every decision and
its rationale. The issue tracker, the commit history and the dev entries are the project's record of
what was decided and why, and cutting them short destroys that record. This does not license padding.

A PR description is a concise, reviewer-oriented summary that links to those records instead of
repeating them.

## 11. Initiative names and issue artifacts

A significant body of work gets one understated name from mathematics, computer science, physics or
chess (no dramatic names, no "Project" or "Operation", no numbered stages). The GitHub issues are the
inventory: a tracker titled `<Name>: <description>`, labelled `epic` (plus `deferred` while not
queued), with children as native sub-issues. An initiative is not a phase (Section 2). A significant
experiment gets a descriptive title, not a new opaque id; historical ids stay in parentheses. Routine
work keeps plain `type(scope)` titles. Names never go into source identifiers, and old documents are
not rewritten.

Issue artifacts (GitHub preview, not Actions artifacts) present repository files and never hold the
only copy of a measurement. Use Markdown for methodology, findings and decisions; self-contained HTML
(no scripts, no external requests) generated by a committed script from records whose hashes a committed manifest lists; and named
links, pinned to a commit for experimental evidence and to `develop` for living documents. Results
only from work that has run: no placeholders, raw archives or personal paths. `gh` older than 2.103.0
has no `gh issue artifact`: use `POST /repos/{owner}/{repo}/issues/{n}/artifacts` (`type`, `name`,
`body`, header `X-GitHub-Api-Version: 2026-03-10`). Deleting an artifact is permanent.

## 12. Releases

A release is named `Vex vX.Y.Z — <title>`, the form used since v0.7.0. The em dash in that name is an
established exception to the punctuation rule. The title comes from the release card,
`docs/releases/vX.Y.Z-card.json`, which `tools/release_card.py` renders to an SVG following
`DESIGN.md`. The release workflow builds the name from the card and fails without one. The release body
starts with the card image, pinned to a commit. Publishing is the owner's action.
