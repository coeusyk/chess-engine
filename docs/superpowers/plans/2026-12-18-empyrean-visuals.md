# Empyrean visual artifacts

Status: **approved by the owner on 2026-12-18**, with the requirements below added to the proposal that follows. The proposal is kept as it was approved, apart from the scope reminder, which was corrected. A throwaway feasibility check (a two-slide HTML printed to PDF by headless Chromium) was the only file made before approval and is not in the repository.

## Requirements added at approval

- Produce the research presentation, the architecture diagram, the benchmark report and the roadmap.
- Use the visual design guidance of the UI UX Pro Max skill where it helps, but not its implementation, which loads scripts from a CDN.
- One consistent, understated visual identity across every Empyrean artifact.
- Charts, architecture diagrams and clear numerical comparisons come before text-heavy slides.
- Keep four kinds of evidence apart everywhere: the Leorik feasibility match, Empyrean I's own training, self-play strength against Classical, and the production qualification.
- Self-play Elo is never presented as a demonstrated improvement against external engines.
- Every quantitative claim is traceable to the final evidence, including the corrections that followed the independent review.
- Editable or regenerable sources are kept. Relevant figures are embedded in GitHub issues, and the full artifacts are linked from the issues they belong to.
- Every rendered artifact is inspected for readability, factual accuracy and layout defects before publication.

## Proposal as approved

Scope reminder, corrected: in 400-game matches against Classical in the v0.8.1 jar at 5+0.05, Empyrean I gained 312 Elo and a borrowed network (Leorik 3.0) gained 446. Both are self-play results against Vex's own evaluator. The production qualification failed registered gates (missed mates, simple mates, the endgame assessment, KPK compatibility), the three approved matches were not played, there is no Elo figure for the production build and no external competitive measurement, and Classical stays the default. Every artifact below must say so itself, and none may imply otherwise.

The titles use a colon where the request had an em dash: "Empyrean I: Research and Results", "Empyrean: System Architecture", "Empyrean: Benchmark Report", "Empyrean: Development Roadmap".

## 1. Summary of the proposal

1. Build one small stdlib-only Python generator that reads committed records and writes every SVG, one self-contained HTML report and the deck's chart content. One chart source for the three data artifacts, so a number cannot differ between the deck, the report and an issue.
2. The deck is a static HTML file (hand-written text, charts inlined from the generator) printed to PDF by headless Chromium. Nothing needs installing. The HTML is the editable source, the PDF is the viewing copy.
3. The architecture diagram is a hand-authored SVG (the file is its own source) with a small lint check. It needs no generator.
4. The roadmap is cut as a stand-alone artifact. It becomes one slide in the deck, rendered from a small status file, and the same SVG is linked from the Synapse tracker (#405). It earns a separate file only if the owner wants it, and the reasons are in section 6.
5. The benchmark report is split in time. Version 1 uses only evidence already merged to develop (PR #532, commit `bfc08c9b`). The qualification figures (tactics, simple mates, drawn games, speed) wait until the qualification report and its data folder are committed and its two unfinished sections ("Endgame assessment" and "Speed and memory on native Windows" still read "Results are added after the run finishes") are filled.
6. None of this should start before the owner approves it, and none of it should take host time from the qualification. All of it is CPU-light and runs in seconds, so there is no host conflict, but the work should not be started while another writer is editing the same tree.

## 2. Tool decision

### What is installed (checked on this host)

| Capability | State |
|---|---|
| Python 3.15 (Homebrew) | present, no numpy, no matplotlib, no cairosvg, no weasyprint, no reportlab, no python-pptx |
| Python 3.12 (pyenv) | present, with numpy 2.4.4 (used by the committed `gate.py`) |
| uv | present (`uv run --with <pkg>` is possible but would add a dependency) |
| Node 24 and npx | present |
| Chromium | Playwright cache, "Google Chrome for Testing" 151.0.7922.34 (headless works; builds 1217 and 1234 are cached). Not a project dependency |
| LaTeX | `pdflatex` and `lualatex` with beamer, tikz, pgfplots, fontspec |
| Fonts | DejaVu Sans, Serif and Mono only (no Inter, no Plex, no JetBrains) |
| Not installed | LibreOffice (`soffice`), Inkscape, `rsvg-convert`, Graphviz `dot`, mermaid CLI (`mmdc`), Marp, Typst, tectonic, xelatex |

### Feasibility check that was run

A two-slide HTML (1280 by 720 px pages, dark background, an inline SVG) was printed with `chrome --headless=new --print-to-pdf`. It produced a two-page PDF of 13 KB with DejaVu Sans embedded. HTML with inline SVG to PDF therefore works with nothing new installed.

### UI UX Pro Max (version 2.6.2): is its slides capability suitable?

No. Reasons, from reading `slides/SKILL.md` and its four reference files:

- Its HTML template loads Chart.js from a CDN (`https://cdn.jsdelivr.net/npm/chart.js@4.4.1/...`). That is both a script and an external request, which `CLAUDE.md` section 11 forbids for issue artifacts, and it would make the deck depend on a network at view time.
- It targets persuasion decks. Its strategy table is built on a pitch-deck canon (a 10-slide investor pitch, a "Sales Pitch" structure, copywriting formulas). A research deck that must carry confidence intervals, limits and failures is the opposite genre.
- It has no PDF path. A search of its references for "pdf" and "print" returned nothing. The output is a keyboard-navigated browser page with opacity transitions.
- Its charts are Chart.js canvases, which cannot be committed as SVG and cannot be embedded in GitHub markdown.

The other four UI UX Pro Max capabilities (`design`, `design-system`, `brand`, `ui-ux-pro-max`) are catalogued as product UI, brand and token generators. They were judged from their descriptions and not read in depth, because the identity here is inherited from Vex's existing tokens (section 3) and nothing they produce is needed. They would only add a second token system.

### Other candidates

| Option | Verdict |
|---|---|
| `anthropic-skills:pptx` | Rejected. `python-pptx` is not installed, `soffice` is absent so a PDF could not be rendered, and PPTX is a binary format that diffs badly in git |
| `pdf` or `anthropic-skills:pdf` | Not needed. They manipulate existing PDFs. The PDF here is a print of the HTML |
| LaTeX beamer with pgfplots | Works offline and is a good typesetter, but LaTeX cannot include SVG without Inkscape, `rsvg-convert` or similar, none of which is installed. It would force a second chart stack (pgfplots) beside the SVGs GitHub needs. Rejected on that ground, not on quality |
| Marp, Typst, mermaid CLI, Graphviz | Not installed. Not needed |
| Mermaid in markdown (the existing `ENGINE_OVERVIEW.md` convention) | Fine for small structure diagrams, but not for this: no control over typography, zones, chip labels or dashed branch-only paths, and GitHub renders it in its own theme. Not proposed for these artifacts |
| `dataviz` skill | Adopted as the method: choose the form, assign colour by role, validate the palette, mark specs, direct labels, anti-pattern check, then render and look. Its validator was run on the proposed palette (section 3) |
| `design-doc-mermaid` | Not used (see the mermaid row) |

### Decision

| Need | Tool | Installs |
|---|---|---|
| Charts (SVG) | A stdlib-only Python generator, following the precedent of `docs/engineering/investigations/2026-12-06-v070-parameter-quality-assessment-data/x1_report.py` (hand-built inline SVG, CSS variables, no dependencies, no scripts) | none |
| Architecture diagram (SVG) | Hand-authored SVG, with a lint step in the same Python file | none |
| Benchmark report | The same generator writes one self-contained HTML (inline SVG, tables, hash table, no scripts, no external requests) per `CLAUDE.md` section 11, plus the individual figure SVGs for GitHub embedding | none |
| Deck | Static HTML and CSS, one section per slide, `@page` sized 1280 by 720 px, printed to PDF by headless Chromium (`--print-to-pdf`, `--no-pdf-header-footer`) | none |

Two limits to state openly:

- Chromium is Playwright's cached build, not a pinned project dependency. The generator should record the Chromium version string in the manifest next to the PDF it produced. If the cache is ever cleaned, any recent Chrome or Chromium reproduces the PDF, with small layout differences.
- The PDF is not byte-reproducible (Chromium writes a creation date). Only the SVGs, the HTML and the manifest are byte-reproducible. The manifest records their hashes and, for the PDF, the HTML hash, the Chromium version and the page count.

Font decision for the owner: the default is no installation. SVG text uses a system stack (`system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif` and `ui-monospace, "DejaVu Sans Mono", Consolas, monospace` for numbers and hashes), because an SVG shown through an image tag on GitHub cannot load a font. The PDF on this host will embed DejaVu Sans and DejaVu Sans Mono, which are plain but legible and tabular. If the owner wants a more distinctive deck face, the alternative is to vendor Inter and a monospace face under their SIL Open Font Licence 1.1 as woff2 inside the deck folder, with the licence texts beside them. That adds roughly a few hundred KB of binary assets and a licence note, and is optional.

## 3. Visual identity

### What exists

The repository holds no logo, SVG, PNG or HTML file. The only committed visual identity is the token set in the existing issue-artifact generator `x1_report.py` and the dark and light tokens of the `dataviz` reference palette, which are identical to it:

| Token | Light | Dark |
|---|---|---|
| surface | `#ffffff` | `#191919` |
| panel | `#f4f4f4` | `#232323` |
| text | `#191919` | `#efefef` |
| secondary text | `#666666` | `#9c9c9c` |
| grid | `#d9d9d9` | `#3a3a3a` |
| Vex blue (`--vex`) | `#257de0` | `#338ced` |
| reference orange (`--ref`) | `#f47230` | `#e76624` |

Typeface: `system-ui, sans-serif`, 14px body. The proposal reuses these tokens and invents no Empyrean hue. Empyrean is a family inside Vex, so it should read as Vex, restrained and dark.

### Empyrean palette (dark, fixed for all four artifacts)

| Role | Hex | Contrast on `#191919` | Use |
|---|---|---|---|
| Surface | `#191919` | | background of every SVG and deck slide |
| Panel | `#232323` | 1.12 to surface (fill only) | zones, cards, table bands |
| Grid hairline | `#303030` | | gridlines |
| Axis and baseline | `#474747` | | axes, zero line |
| Text | `#efefef` | 15.29 | titles, values, labels |
| Secondary text | `#9c9c9c` | 6.40 (5.72 on panel) | captions, units, sources |
| Empyrean I | `#338ced` (blue) | 5.12 | the network under study |
| Classical | `#e76624` (orange) | 5.29 | the baseline evaluator |
| Leorik 3.0 (borrowed) | `#00a888` (aqua) | 5.82 | the other engine's network |
| Earlier own networks | `#8a8a8a` plus 45 degree hatch | 5.09 | "17 earlier networks", identified by texture and label, outside the categorical slots |
| Status pass | `#0aac23` | 5.81 | always with a check icon and the word PASS |
| Status fail | `#dc3c3d` | 3.98 | always with a cross icon and the word FAIL, mark only, never text |
| Not run or pending | `#9c9c9c` dashed outline, no fill | 6.40 | "not run", "pending", "not committed" |

Colour follows the entity everywhere (Empyrean I is always blue, Classical always orange, Leorik always aqua) and never its rank. Status colours are never reused as series colours.

### Accessibility check (the dataviz method)

Run on this host with the skill's validator, categorical slots 1 to 3 on the dark surface, all-pairs mode (the strictest):

| Check | Result |
|---|---|
| Lightness band | pass (all inside L 0.48 to 0.70) |
| Chroma floor | pass |
| Colour-vision separation | pass, worst pair aqua against orange, 12.8 (deuteranopia); tritan 3.9 noted, so identity is also carried by direct labels and by position |
| Normal-vision separation | pass, worst pair aqua against blue, 19.4 (floor 15) |
| Contrast against the surface | pass, all three at least 3:1 (5.12 to 5.82) |

Text contrast computed separately: text 15.29, secondary text 6.40 on the surface and 5.72 on the panel (both above 4.5). The fail red (3.98) clears 3:1 for a graphic mark only, which is why it never colours text.

The set was also checked against a darker `#121212` surface and passes identically, so a darker deck background remains possible, but the proposal keeps `#191919` so SVGs and slides match.

Slide and figure text sizes: no body text under 18 px on a 1280 by 720 slide, no figure label under 12 px at the figure's native width.

### Typography and layout

Title 40 px bold, section label 14 px uppercase letter-spaced secondary text, body 20 to 22 px, figure labels 12 to 14 px, numbers in the mono face with tabular figures, left aligned, one idea per slide, 64 px outer margin, 12-column grid. No gradients, glows, shadows, 3-D, icons beyond the two status glyphs and the CPU and GPU chips, or animation. The only decorative element is one thin Vex-blue rule under the section label.

### Chart conventions (from the dataviz mark specs)

- One axis per chart, never dual-axis. Different units go to separate small panels.
- Hairline recessive grid, baseline stronger, thin marks (2 px lines, markers at least 8 px, bars with 4 px rounded data-ends anchored on the baseline, 2 px surface gap between adjacent fills).
- Direct labels on the marks for the headline values, one legend only when two or more series need it, no number on every point.
- Intervals are drawn as a thin whisker with end caps and always labelled "95% interval" with the method named in the caption. A figure that has no interval in its records shows no whisker, and its caption says "no interval recorded".
- Every figure carries a caption with: what is measured, the evaluator and jar, the sample size, the source record file names, and the sentence of limits that applies.
- SVG background: an opaque `#191919` panel inside the SVG (rounded 6 px), so it reads the same in GitHub light and dark themes and through an image tag. `prefers-color-scheme` inside an SVG follows the operating system and not the GitHub theme setting, so it is not relied on. This should be checked in the first build by rendering the SVG in headless Chromium under both colour-scheme emulations and as an image on a white page.
- Each SVG has a `<title>` and `<desc>` and `role="img"`, so it has an accessible name. A "data table" appears in the HTML report beside each figure, which also serves as the non-colour reading path.
- Architecture diagram conventions: three zone panels with a zone label and a processor chip (GPU or CPU), 1.5 px arrows in secondary text colour, solid for data flow, dashed for a path that exists only on a branch, one dashed-bordered document shape for the hand-off file, process boxes as rectangles, data artifacts as rounded document shapes, never colour alone (every distinction also has a label or a line style).

## 4. The four artifacts

Common to all: built only from committed records, an "as of commit" line, a "what this does not show" panel, and the sentence "Classical remains the default evaluator; production qualification is not finished".

### 4.1 Empyrean I: Research and Results (deck, PDF with editable source)

Purpose: tell the whole Empyrean story in one sitting, in order, with the failures. The issue text and the investigation reports are accurate but are spread over four long documents and one open tracker whose body is still out of date. A deck is the only place where the order (why, earlier failures, feasibility, own network, what was and was not shown) is the content.

Audience: the owner and any technical reader of the repository who has not followed the project, for example a chess-programming peer or a future contributor. Not a pitch.

Outline (13 slides, 16 by 9):

1. Title. "Empyrean I: Research and Results". A status line under it: research result, production qualification unfinished, Classical remains the default. As-of commit.
2. Why. The Classical evaluator's ceiling: of the error between Classical and a good network, refitting existing terms was worth 675 after a depth-8 search, missing knowledge of the tested kinds at most 501, and the rest is representation. Source: `docs/engineering/investigations/2026-12-17-playing-strength-direction.md` (section "What this says about the three directions").
3. Earlier failures. The best of 17 distinct networks trained in this project scored 46,876 static error against 32,279 for Classical (and the report states it is no better than counting material, 45,524). Those networks saw at most 1 million positions, mostly unfiltered, against 250 million and 622 million for two other engines' first networks, and were selected by a correlation on which a material count already scores 0.555. Sources: same report, and `docs/engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism.md`. No chart of the "material count" bar, see risks.
4. Leorik feasibility experiment. A borrowed network (Leorik 3.0, MIT) re-encoded and loaded into the unchanged v0.8.1 jar beat Classical by 446 Elo (95% interval 394 to 517) over 400 games, 356 wins, 31 draws, 13 losses. It shows the engine side can use a good network. It is not a trained result and not a ranking of networks. Figure: panel 1 of benchmark figure F1.
5. System architecture. The architecture diagram (4.2), trimmed to the two lanes, with the GPU and CPU zones marked.
6. Training pipeline. Data (Lichess evaluations, 253,793,559 positions after filtering, CC0 1.0), label and target (deepest evaluation, sigmoid of score over 400), schedule (40 superbatches of 6,104 batches of 16,384, 15.8 passes, AdamW, learning rate 0.001 divided by 10 after superbatches 18 and 36), seed 20261217, one run, last checkpoint. Source: `2026-12-17-first-own-network.md` section "Recipe".
7. GPU training performance. Full run 471 s on the trainer's timer (460 s on the launcher's) on an RTX 4060, about 7.6 to 8 million positions per second, 4,000,317,440 presentations, against a 12-hour limit (92,600 positions per second would have sufficed). This is training throughput only. The slide says in one line that inference runs on the CPU in Java and its speed is a separate, diagnostic number (about 0.90 of Classical's nodes per second, medians of 3, with different node counts, so not a speed claim). A stat strip and a table, not a chart. Source: first-own-network "Cost" and "Training and validation", `run/accepted.json`, `match/native-nps.txt`.
8. Training curve. Holdout loss by checkpoint (40 points, from 0.008314 to 0.007215, constant prediction 0.025189), the learning-rate drops marked, the training loss per superbatch as a thin second line. One run, one seed, no spread known, not bit-repeatable. Figure F4.
9. Evaluation accuracy. Offline error on 41,045 positions with Stockfish 19 labels kept out of training: Empyrean I 19,050 static and 10,501 after 10,000 nodes, Classical 32,279 and 18,495, Leorik 3.0 20,123 and 10,994, best earlier own network 46,876 and 28,093. Differences against Classical with recorded intervals. Figure F3.
10. Verified playing strength. Empyrean I beat Classical by 312 Elo (270 to 362), 326 wins, 34 draws, 40 losses, 400 games, 5+0.05, one thread, v0.8.1 jar. Two panels, each "against Classical", with the sentence that the two matches do not rank the networks. Figure F1 and the pair-points figure F2.
11. What this does not show. Strength against other engines (not measured), longer time controls and several threads (not tested), current develop (the matches used the v0.8.1 jar), whether the recipe is good or only worked once (one seed), scale fitted on Lichess positions (the network's centipawns run about 1.3 times Classical's on Vex's own positions), the Leorik-versus-Empyrean comparison. Source: first-own-network "What this does and does not show".
12. Production qualification, as of the commit. Step 1 on develop failed on two rules fixed in advance: missed mates (4 mates in 3 or less still missed at 10,000,000 nodes) and simple mates (the network has no mop-up term). The three matches were not run, so there is no Elo figure for a production build, no external measurement, and Classical stays the default. Figures F6 to F8 wait for the evidence commit; until then this slide is text only and states the same facts. Source: the qualification report (uncommitted today).
13. Roadmap and production direction. The roadmap SVG (4.4): completed research, active production qualification, uncommitted future research, each marked by status, with no dates for anything not committed.
14. Reproduction and evidence. The recipe in six steps, the file identity (SHA-256 `490f8216...b8748`, 394,828 bytes), where the evidence and the recovery bundle are, the licence position (distribution terms not decided, network neither committed nor distributed). This slide is the appendix, so the deck is 13 content slides and one appendix.

Source evidence, file by file (all under `docs/`):

- `engineering/investigations/2026-12-17-first-own-network.md` (recipe, gates, match, limits, cost) and its data folder `2026-12-17-first-own-network-data/`: `run/loss.csv` (7,680 rows of training loss), `run/holdout-by-checkpoint.txt` (holdout loss per checkpoint), `run/accepted.json` (460 s, 244,160 batches, mean loss by superbatch), `candidate/offline-gate.txt` (the two gate lines with intervals), `candidate/frozen.json`, `match/result.json` (games, wins, draws, losses, `elo`, `elo_95`, `score_95`, `pair_points`, endings), `match/native-nps.txt`.
- `engineering/investigations/2026-12-17-playing-strength-direction.md` and `2026-12-17-playing-strength-direction-data/match/result.json` and `offline-scores.zip`.
- `architecture/research/nnue/empyrean-1.md` (identity, attribution, recovery).
- `engineering/investigations/2026-12-02-nnue-ladder-failure-mechanism.md` and `2026-12-02-nnue-eval-scoreboard-and-data-ablation.md` (earlier failures).
- `architecture/research/phase15-nnue-closeout.md` (the earlier Phase 15 retraining experiments, text only).
- `engineering/investigations/2026-12-18-empyrean-1-qualification.md` and `2026-12-18-empyrean-1-qualification-data/` (slide 12, once committed).

Format and generator: `deck/slides.html` and `deck/deck.css` are authored by hand. Numbers that exist in a record are written as placeholders (`{{match.new.elo}}` and so on) that the generator resolves from the records, and a lint step fails on any unresolved placeholder. This keeps the deck and the report on one set of numbers. Figures are inlined from the generator's SVGs. `python build.py --pdf` prints the PDF.

Repository path: `docs/architecture/empyrean/deck/` for the source, `docs/architecture/empyrean/empyrean-research-and-results.pdf` for the viewing copy.

Issue associations: linked, not copied. The Synapse tracker #405 (the home), PR #532 (training evidence, merged), #353 and #272 as context only. No qualification issue number exists, so none is named; if the owner creates one, it links the same files.

Maintenance: regenerate with `python build.py`; the deck is rebuilt when the manifest records change. Slide 12 and slide 13 change whenever the qualification or the owner's direction changes, so they carry an as-of date and commit and are the only hand-edited slides after approval.

Limits the deck must state (on slide 11 and in the footer of slides 4, 10 and 12): internal matches against Classical only; one run, one seed; the v0.8.1 jar and 5+0.05 with one thread; no external strength; production not qualified; the 312 and 446 are separate experiments and do not rank the two networks.

### 4.2 Empyrean: System Architecture (SVG)

Purpose: show, in one picture, what is trained and where, what is shipped as a file, and what the engine does at run time, with the GPU and CPU boundaries explicit. The existing module diagram in `docs/architecture/ENGINE_OVERVIEW.md` shows a "Python trainer" feeding a ".nnue artifact", which describes the older PyTorch trainer in `trainer/` and not the bullet-based `vexnet` pipeline that produced Empyrean I. No issue text conveys this pipeline as a picture. The diagram should be linked from that document, but the document is not edited by this proposal.

Audience: contributors and reviewers who need to know what runs where, what the hand-off file is and what is not on develop yet.

Content, three zones left to right with the hand-off file between the second and third:

1. Zone "Offline data preparation (CPU)". Lichess evaluations (Hugging Face dataset, CC0 1.0, revision `8c52852...`, 416,442,401 positions, 20 parquet files, 44 GB) to `fetch.py`, to the preparation program (filter, remove duplicates, split, shuffle; 4 minutes, 12 GB of memory), to `train.bf` (253,793,559 positions) and `holdout.bf` (1,000,000 positions).
2. Zone "Offline training (GPU)". The bullet trainer driven by `run.py` through the `vexnet` crate (CUDA 13.0, an NVIDIA GPU with 8 GB, an RTX 4060 in the run), 40 superbatches, then `qualify.sh`: convert the last checkpoint to the Vex container, independent integer check, scale fit on the holdout (CPU steps, drawn as such), freeze. Output: `empyrean-1.nnue`, 394,828 bytes, identified by SHA-256, kept outside the repository.
3. A dashed-border document node on the boundary: `empyrean-1.nnue`, "the only thing that crosses from offline to runtime".
4. Zone "Run time, chess search (CPU, Java)". UCI client to `UciApplication` (options `EvalType`, `EvalFile`, `StrictNnue`) to the network loader (`NnueNetwork`, VNUE container, checks), to `NnueEvaluator` (768 inputs per side to 256, two perspectives to 1 output, clipped ReLU, quantisation QA 255 and QB 64, output scale 444, incremental accumulators updated on make and unmake, optional Vector API acceleration) to `Searcher` (iterative deepening, PVS, transposition table, quiescence, Lazy SMP threads) to `bestmove`. Classical evaluator drawn as the other branch into the search, labelled "default". A note on the zone: "no GPU at run time".
5. Offline validation, drawn as side boxes linked to the file: the offline gate (41,045 positions, Stockfish 19 labels, scored by the Vex jar), parity check (2,000 of 2,000 exact) and the accumulator check (100 of 100 searches, 0 desync). Each with its source record.
6. Branch-only items, dashed and labelled "feature branch, not on develop, not pushed": the bundled-network loader (`BundledNetwork`, SHA-256 check, explicit selection by `EvalType=NNUE` with an empty `EvalFile`) and the exact king-pawn-king table applied to the network's score (`Kpk.adjust`). On develop the network is loaded only through `EvalFile`. This must be re-checked at build time against the then-current develop, because the branch may merge.

Format and generator: one hand-authored `architecture.svg`. A `build.py --check` lint verifies: ASCII only, no `<script>`, no `href` or `src` to an external URL, no absolute path, a `<title>` and `<desc>`, every `<text>` inside the viewBox, and that the numbers named in a short `data-source` map (shape, scale, sizes, hash) equal the values in `empyrean-1.md` and `candidate/frozen.json`. The file is its own editable source (readable SVG with CSS classes), so a generator would be more machinery than the diagram needs.

Repository path: `docs/architecture/empyrean/architecture.svg`, embedded by a reference in `docs/architecture/research/nnue/empyrean-1.md` and the deck's slide 5 (a trimmed copy produced by the generator from the same SVG, not a second drawing).

Issue associations: #405, PR #532.

Maintenance: edit the SVG when the pipeline or runtime changes. The branch-only items move to solid lines the day they are on develop. The lint runs before every commit that touches the file.

Limits to state: it shows the Empyrean I path (bullet, `vexnet`), not the older PyTorch trainer; the bundled path exists only on an unpushed branch at the time of proposal; no GPU is used at run time; drawing is structure, not performance.

### 4.3 Empyrean: Benchmark Report (HTML report plus SVG figures)

Purpose: the one place where every measurement behind the claims is drawn from its record, with its interval where the record has one and a stated absence where it does not. Issue text quotes numbers; it cannot show 40 checkpoints, 200 game pairs or two networks' errors side by side, and it cannot guarantee that the figure was generated from the file.

Audience: a reviewer who wants to check the claims, and the owner when deciding what Empyrean I may be called.

Content and sources, figure by figure:

| Fig | Content | Form | Source records (hash-listed) | Interval in the record |
|---|---|---|---|---|
| F1 | Elo against Classical, two separate panels: Empyrean I +312 (270 to 362), Leorik 3.0 +446 (394 to 517). Caption: the two matches are separate and do not rank the networks (different openings and output scale, a desktop application ran beside the first match only) | Dot with whisker on a zero-based Elo axis, one panel per match | `2026-12-17-first-own-network-data/match/result.json` (`elo`, `elo_95`), `2026-12-17-playing-strength-direction-data/match/result.json` | Yes: `elo_95` and `score_95` in both |
| F2 | Points per colour-reversed pair for each match (2, 1.5, 1, 0.5, 0): 134, 27, 33, 3, 3 and 160, 27, 10, 2, 1 pairs of 200 | Two single stacked bars with gaps, shared scale | the same two `result.json` (`pair_points`) | No (counts of pairs) |
| F3a | Offline error, static and after 10,000 nodes, in millionths, lower is better: Empyrean I, Leorik 3.0, Classical, best earlier own network | Horizontal dots on one axis per search setting, direct labels | `candidate/offline-scores.zip` and `2026-12-17-playing-strength-direction-data/offline-scores.zip` (recomputed with the committed `err.py` and `gate.py` logic), `candidate/offline-gate.txt` | No interval is recorded for an absolute level, so none is drawn |
| F3b | The same errors as a difference against Classical with its interval: Empyrean I -13,229 (-13,884 to -12,554) static, -7,994 (-8,449 to -7,513) after 10,000 nodes; Leorik +12,154 gain (11,709 to 12,592) static, 7,501 (7,201 to 7,802) after the search | Forest plot, zero line | `candidate/offline-gate.txt` for Empyrean I; the Leorik intervals exist only in the prose of the direction report, so they are marked "transcribed from the report" in the manifest and the caption | Yes for the differences against Classical |
| F4 | Holdout loss by checkpoint (1 to 40) with the constant-prediction level 0.025189 and the learning-rate drops after superbatches 18 and 36, plus the per-superbatch training loss | Two thin lines on one axis (same unit) | `run/holdout-by-checkpoint.txt`, `run/accepted.json` (`mean_loss_by_superbatch`), `run/loss.csv` if a raw-batch ghost line is wanted | No (single run, single seed). The caption says so |
| F5 | Cost and speed of training (471 s, about 7.6 to 8 million positions per second, 4,000,317,440 presentations) | A table, not a chart (a single run has nothing to plot) | `run/accepted.json`, `2026-12-17-first-own-network.md` | None |
| F6 | Qualification, missed mates: of 1,050 known mates Classical found 730 and the network 708; both 662, Classical only 68, network only 46; the network found 59 of the 68 at 10,000,000 nodes and still missed 9, four of them mates in 3 or less. Sign-test p = 0.0244 | Butterfly (diverging) bar of the two "only" counts with the shared count as a single bar, plus a status mark for the registered rule | `2026-12-18-empyrean-1-qualification-data/step1-results.zip` (`tactics-develop.jsonl`, `research-develop.jsonl`) | No interval; the p value is printed. Not drawn as an interval |
| F7 | Qualification, simple mates, rules run: KQK 25 and 24 of 25, KRK 25 and 25, KBBK 25 and 13, KBNK 17 and 0 (Classical and network), with the fifty-move-rule counts | Grouped bars of counts out of 25 with status marks, first run shown as a lighter second row | `step1-results.zip` (`simple-develop-rules.jsonl`, `simple-develop.jsonl`) | No (25 positions per ending, counts shown as counts) |
| F8 | Qualification, the 34 drawn games: 16 with a peak of +3.00 or more for Empyrean I, of which 1 failed conversion, 1 theoretical draw scored as won, 14 not decidable by the tablebase | One stacked bar and the 16-row table | `draws-classification.json`, `draws-tablebase-cache.zip` | No |
| F9 | Speed on native Windows and start-up memory | A table only, never a bar of NPS (node counts differ: 4,360,731 against 3,776,737, and `CLAUDE.md` section 4 makes NPS diagnostic) | `native-nps.txt` for the training match; the qualification speed section once it exists | No (medians of 3 runs) |

Version 1 of the report contains F1 to F5 only (all in records already merged with PR #532). F6 to F9 are added in version 2, after the qualification evidence is committed, and F9 only after "Speed and memory on native Windows" has results. The report must not carry a placeholder for them in the meantime.

Format and generator: `build.py` writes the `figures/*.svg` and one self-contained `benchmark-report.html` (inline SVG, a table view beside each figure, a hash table of every record, an "as of commit" line, no scripts, no external requests). A short `README.md` in the folder embeds the SVGs so GitHub renders them without opening the HTML. Issue artifacts, if the owner wants them, are the same HTML file attached by `gh issue artifact` (or the REST route in `CLAUDE.md` section 11 if `gh` is older than 2.103.0), pinned to a commit.

Repository path: `docs/architecture/empyrean/figures/` and `docs/architecture/empyrean/benchmark-report.html`.

Issue associations: #405 and PR #532, plus a qualification issue if one is created. The report links to records; it duplicates none.

Maintenance: a new record means one row in `records.manifest.json` (path, SHA-256, what it provides, whether the value is read from a record or transcribed) and one figure function. `python build.py` refuses to run if a listed record's hash differs from the manifest (unless `--update-manifest` is given, which prints the changed files), and `python build.py --check` regenerates everything in memory and fails if a committed output differs.

Limits it must state: every Elo figure is an internal match against Classical in one jar at one time control; intervals are those of the records and nothing newer was computed; the loss curve is one run; the offline error levels have no interval and no claim about Empyrean I against Leorik is made from them; NPS is diagnostic.

### 4.4 Empyrean: Development Roadmap (cut as a stand-alone, kept as one slide and one SVG)

Verdict: of the four, this earns the least as a separate artifact. It would duplicate the Synapse tracker (#405) and the phase log, and it is the artifact that goes stale first, since the owner's direction after step 1 is open. Merged into the deck as the final content slide it costs one SVG, and it can be linked from #405 without a second document. It should be built last, only after the owner has decided the direction, and it needs no separate build step beyond a status file.

Purpose: show three states at a glance, which issue lists cannot do. Completed research, active production qualification, and uncommitted future research, with the evidence for each.

Audience: the owner and contributors planning work.

Content (three columns; each item has a status mark and a source reference; nothing in the third column has a date or an owner):

| Column | Items |
|---|---|
| Completed research | Earlier ladder and failure analysis (17 networks, no better than a material count); Leorik feasibility match, +446 (394 to 517); Empyrean I trained and gated, +312 (270 to 362); evidence merged (PR #532); recovery bundle written (not yet copied off the computer) |
| Active production qualification | Step 1 on develop: failed (missed mates, simple mates); endgame assessment and speed and memory: pending; bundled-network and exact KPK integration: on a local branch, not pushed; the three matches: not run; default evaluator: Classical |
| Uncommitted, not decided | Endgame technique for the network (a mop-up term or equivalent); quiescence margins against the network's larger scores; playing the matches as informational measurements; KPK variant choice; distribution terms and an off-computer copy of the network; strength against other engines; recipe variation, scale, a second network |

Format and generator: `roadmap.json` (item, status, evidence reference, as-of) rendered by `build.py` to `roadmap.svg`. The status vocabulary is fixed (done, in progress, failed, not run, pending, not committed), shown with a text label and a line style, never colour alone. A lint fails if an item in the third column has a date or if an item in the first lacks an evidence reference.

Repository path: `docs/architecture/empyrean/roadmap.svg` and `roadmap.json`; also deck slide 13.

Issue associations: #405 (the tracker is its home), #353 and #272 (its two children, context only). The tracker's body (about 11 networks, Phase and "deferred" wording) is out of date relative to the evidence, which is part of the milestone reconciliation and not changed here. The 11 against 17 count of networks must be reconciled by the owner before the roadmap or the deck prints a number (the investigations say 17 distinct networks).

Maintenance: a hand edit of `roadmap.json` and `python build.py`. It is the one artifact with a short life, so it carries an as-of date and commit and is regenerated whenever #405 changes status.

## 5. Repository layout

One folder, one generator, one manifest, so there is no new documentation infrastructure. It sits beside the existing Empyrean report and follows two existing conventions: generated artifacts come from a committed script (as `x1_report.py` does), and record hashes are listed in a committed manifest (as the `*-data/MANIFEST.md` and `manifest.json` files do).

```
docs/architecture/empyrean/
  README.md                 index, how to regenerate, how to check (about 30 lines)
  build.py                  stdlib only: reads records, writes outputs, --check, --update-manifest, --pdf
  records.manifest.json     every input record: path, sha256, what it provides, read or transcribed;
                            the output hashes; the Chromium version and the PDF page count
  roadmap.json              roadmap items (status, evidence, as-of)
  architecture.svg          hand-authored source and output
  roadmap.svg               generated
  figures/                  generated SVGs (F1 to F4, later F6 to F8)
  benchmark-report.html     generated, self-contained
  deck/slides.html          hand-authored text with {{placeholders}}
  deck/deck.css             deck styling (tokens as CSS variables)
  empyrean-research-and-results.pdf   printed from the deck
```

The records stay where they are (under `docs/engineering/investigations/` and `docs/architecture/research/nnue/`) and are never copied. The folder holds no absolute path: records are named by repository-relative path, and the manifest stores no local path, only the relative ones. Binary files committed: the PDF (expected under a few hundred KB) and nothing else. The SVGs and HTML are text.

Dev log: the build decisions go into `dev-entries/misc.md` (no phase is active for engine work) in the existing format.

Required checks before a commit, all in `build.py`: ASCII-only text (the project forbids typographic dashes and curly quotes), no `<script>`, no external URL other than the SVG namespace, no absolute path, all placeholders resolved, record hashes match the manifest, regenerated outputs equal the committed ones, and a rendered look at every SVG in headless Chromium (light and dark page background) because the validator checks colour and not layout.

## 6. Cuts and merges

- Roadmap: cut as a separate artifact, kept as deck slide 13 and one linked SVG (reasons in 4.4).
- Benchmark report and deck: merged at the source (one generator, one set of figures). They stay two outputs because a reviewer wants the full figures and tables while the deck needs only the headline cut.
- Not proposed: a poster, an animation, a per-issue artifact, a dashboard, a GPU performance chart (one run, nothing to plot), a "network comparison" or ranking figure (the records forbid it), a fifth artifact for licences or recovery.
- Order of work if approved: architecture SVG, then the generator with F1 to F5 and the report, then the deck, then the roadmap, and version 2 (F6 to F9, slide 12 figures) after the qualification evidence is committed. Architecture first because nothing pending can change it except the branch-only items.

## 7. Risks and what must wait

1. The qualification evidence is not committed. `2026-12-18-empyrean-1-qualification.md` and its data folder are untracked, on a local branch (`feat/empyrean-bundled-network`) that has not been pushed, with two sections still unwritten ("Endgame assessment" and "Speed and memory on native Windows"). `CLAUDE.md` section 11 requires results only from work that has run, no placeholders and links pinned to a commit. F6 to F9 and slide 12's figures therefore wait. The scratch brief of measured facts is not a record and must not be cited.
2. Develop and the branch differ. The bundled loader and `Kpk.adjust` for the network exist only on the unpushed branch, so the diagram marks them branch-only, and the claim must be re-checked at build time. Numbers from the branch (KPK variant table, packaging table) are not charted in version 1.
3. Claims the records cannot support, which no figure may make:
   - Empyrean I against Leorik 3.0: the two matches are separate, the openings differed, the output scales differ and one match ran beside a desktop application. F1 uses separate panels, and the error figures carry no interval for the Leorik-against-Empyrean difference. A new paired bootstrap on the two score archives would be a new analysis and would have to be labelled as such; it is not proposed.
   - Any strength against other engines, any rating, any Elo for a production or bundled build, any statement that Empyrean I is "stronger than" a version of Vex other than the v0.8.1 jar with Classical as the opponent.
   - Any confidence interval on a quantity whose record has none: absolute offline errors, loss curves, node rates, GPU throughput (one 4-second probe and one run), tactics and simple-mate counts.
   - A "material count" bar: 45,524 appears only in the prose of the direction report and its frozen decision record, with no score file behind it. It can be quoted in text with its source and must not be drawn as a generated bar.
   - The Leorik difference intervals exist only as prose. If they are drawn, the manifest marks them "transcribed" and the caption says so; otherwise they are omitted.
   - "GPU performance" means training throughput on the training machine. Inference is CPU Java. The deck and the diagram must keep the two apart, and no GPU number may be offered as engine speed.
   - Speed: the training match's native NPS (410,000 against 456,000, medians of 3) comes from searches with different node counts, so it is a diagnostic and not a speed or time-to-depth claim. The time-to-depth gate in `CLAUDE.md` section 4 has not been run for Empyrean I.
   - `pilot-loss.csv` comes from the 21.4 million-position pilot sample and not from the Empyrean I run; the training curve uses `run/loss.csv`, `run/holdout-by-checkpoint.txt` and `run/accepted.json`.
4. Stale text elsewhere: the Synapse tracker body (#405) still says 11 networks and treats NNUE as deferred and unstarted; the module diagram in `ENGINE_OVERVIEW.md` shows a Python trainer. Neither is edited here. The deck must not copy their wording.
5. The direction after step 1 is open (mop-up, quiescence margins, whether to play the informational matches, KPK variant, distribution terms). Until the owner decides, the roadmap's third column states questions and not plans, and its text must not read as commitments.
6. Reproducibility limits: the PDF is not byte-reproducible; Chromium and the font set are host-dependent; SVG text widths vary with the viewer's fonts, so layouts keep slack and are checked rendered. The Chromium build is outside the repository.
7. The network's distribution terms are undecided and the network is neither committed nor distributed. Nothing in an artifact may link to a download of it or imply publication; slide 14 states the hash, the licence position and that the recovery bundle has not been copied off the computer.
8. Writing rules: all text ASCII only, no dashes substituted by double hyphens, impersonal report voice, no absolute local path anywhere (including the Chromium build location, which is recorded only as a version string).

## 8. Questions for the owner

1. Approve the tool choice (HTML to PDF with Chromium, stdlib generator, no installs)? Or install Inter and a monospace face (OFL) for a more distinctive deck face?
2. Approve folding the roadmap into the deck and linking its SVG from #405?
3. Which count of earlier networks is authoritative for public text, 11 (the tracker) or 17 (the investigations)?
4. Version 1 (F1 to F5, architecture, deck without qualification figures) now, version 2 after the qualification evidence is committed?
5. Whether the Leorik intervals may be shown as "transcribed from the report", or only intervals that a record file carries.
