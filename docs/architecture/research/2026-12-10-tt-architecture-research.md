# Transposition-table architecture for Vex: an assessment of Prism and a proposed experiment

Date: 2026-12-10. Base: develop at `e7dedb9`. Research only.

## Scope and status

This is a design study. Nothing in it was built or run, because the production SPSA of #480 holds the host. Each number below is either quoted from a repository record named beside it, or derived with the assumptions stated. No strength claim is made.

Where it matters, a statement is labelled as evidence (located in the repository or in a cited source) or as a derivation. Ideas and predictions are named as such. The companion file `2026-12-10-tt-architecture-prior-art.md` in this directory holds the prior-art survey with its sources and its own limits. It is called the prior-art file below.

The hypotheses in section 3 were written from the repository before the prior-art survey returned. One anchor was present from the start: the Prism proposal was part of the brief. Every idea here is AI-assisted and none has been tested.

The study belongs to no phase. Phase 24 covers parameter optimization, and its entry of 2026-12-10 lifts the replacement-policy restriction for one four-way candidate only. Anything proposed here needs its own roadmap decision before work starts, and no initiative name is assigned.

## Revision of 2026-12-10, after owner review and an independent source review

The first version of this document recommended the context-tagged entries of sections 6 and 7. The owner did not accept that design as a production architecture. A matching nine-bit fingerprint would authorize history-sensitive reuse without verifying the history, and a collision would change a search result, where a Prism collision only costs a load. Recovering a small amount of blocked work does not justify weakening the present guards.

An independent read-only review then checked sections 1, 4.2, 6 and 7.6 against the source. It refuted Lemma 1 in one case and the corollary of Lemma 2 in two, and it listed design deficiencies in section 7. The corrections are made in place where the text was wrong, and sections 6.10 and 7.8 record what the review found.

What stands now:

- Sections 1 to 4 are kept with corrections.
- Sections 5 to 7 are kept as the record of a design that was not accepted. The campaign of section 7 is not scheduled.
- The clean-context rule is preserved as a hypothesis under #287 in `docs/engineering/investigations/2026-12-10-clean-context-mate-reuse-hypothesis.md`.
- Sections 10 to 13 are new: a source check of the score-range premise, two further layouts, and the conclusion. Section 13 replaces the recommendation of section 5.

The owner accepted the outcome of section 13 on 2026-12-10. Conventional associativity is the preferred candidate for empirical qualification, and it is not yet a demonstrated improvement.

## 1. What the repository already establishes

| Fact | Source |
| --- | --- |
| The table is direct-mapped with 16 bytes per entry in an `AtomicLongArray`. Word 0 is `key ^ data`, word 1 is the data word: score 30 bits, move 16, depth 8, bound 2, generation 8. A probe accepts a slot when `check ^ data` equals the full 64-bit key. | `TranspositionTable.java` on develop |
| The index is `(int) (key ^ (key >>> 32)) & mask`, with at most 2^24 entries. | same file, `indexFor` |
| `alphaBeta` probes once per node, after the draw tests and before the static evaluation. The root probes once for move ordering. There is one store site, after the move loop. Quiescence neither probes nor stores. | `Searcher.java` |
| A different key always overwrites the slot. Depth preference applies only to the same key. | `TranspositionTable.store` |
| #290 kept a fresh deeper resident on a one-slot collision. Cold bench, depth 13: nodes fell 43.9 percent at 1 MB and 17.5 percent at 16 MB. In a warm shared 4 MB table the saving was 7 percent and the hit rate fell from 27.2 to 24.2 percent of probes. The native SPRT ended at H0 with -1.66 Elo over 3,552 games. | PR #290 body, `dev-entries/phase-21.md`, evidence index of 2026-12-04 |
| The associative control (widths 1, 2 and 4, one implementation, equal entry count) is written and not yet compiled. Its probe reads every slot of the bucket, hit or miss, and returns the deepest matching copy. Its own notes say a width 4 bucket generally spans two cache lines because the array data starts 16 bytes into the object. | working tree of `perf/tt-four-way-bucket` on `407a1b4`, and the experiment section it adds to the chess22k assessment |
| A stored score in the mate range never cuts, for either sign and every bound (#287, #305). The singular-extension test still reads such a score. On the bench this guard changed 24 of 31 positions and moved the total from 23,222,204 to 22,431,869 nodes (-3.40 percent). In the native conversion runs the base had 2 mates and 1 repetition at 1T, the guard 3 and 0. The first-round move time was 6.24 s for the base and 6.77 s for the guard. | `docs/superpowers/plans/2026-11-27-mate-tt-repetition.md` |
| A score is neither stored nor trusted when `halfmoveClock + depth + MAX_CHECK_EXTENSIONS >= 100` (#259). | `Searcher.fiftyMoveSensitive` at the probe and at the store. A third call gates reverse futility. |
| The one pinned history failure is an EXACT mate entry stored at game ply 105 and hit at ply 109 under a different reversible history. With the hit bypassed, a third occurrence is reached in a descendant. | same plan, execution record |
| The four-ply-cycle probe for ordinary scores found cross-context divergence about as often as its same-context controls. No deterministic positive control exists. | `2026-11-24-tt-repetition-history-contamination.md` |
| A JFR profile (WSL2, before #371) names move generation at 35.2 percent, quiescence at 19.4, evaluation at 16.2 and four more items down to 7.6 percent. The table is not on the list. | `2026-12-05-post-v070-performance-research.md`, section on archived profiles |
| The bench at depth 13 counts 4,439,253 nodes for 19,500,605 makes (4.39 per node). The LMP milestone ran it in about 14.5 s native for 4,269,228 nodes. | chess22k assessment (PR #473), performance research summary |
| `engine-core` caches pawn-structure evaluation in a pawn hash. It has no cache of the full static evaluation. | `eval/Evaluator.java`, and a search of the main sources for the usual names |

## 2. Limits of the existing designs

### 2.1 How much time a layout can recover

Derivation. At about 14.5 s for 4.27 million counted nodes and 4.39 makes per node, the bench makes roughly 18.7 million moves at about 0.77 microseconds each. Every counted node probed first, and no node probes more than once, so the probe count lies between 4.3 and 18.7 million. If every probe paid one full memory miss of 100 ns, which is an assumed figure for a table larger than the caches, the probes would cost 0.43 to 1.87 s. That is 3 to 13 percent of the run. Stores are fewer than counted nodes and often find the line still cached.

This range bounds what any layout can recover on the probe side at Hash 16. It is not measured. The profile in section 1 agrees with the low end, since the table does not appear among items of 7.6 percent and more.

The share that bucket width adds is smaller. In the default object layout the two words of a slot sit in one cache line, because slots are 16 bytes and the array data starts 16 bytes into the object (prior-art file, D10, where the offset is given from memory). Scanning three more slots therefore costs loads from lines that are already fetched or being fetched. A layout change that only removes such loads works inside a budget of a few cycles per probe, against roughly 2,300 cycles per make at an assumed 3 GHz.

Java adds two constraints that C++ engines do not have. No supported API for software prefetch was located (prior-art file, D11), so the miss cannot be started during the make as Stockfish does. The array header also shifts the data by 16 bytes, so an eight-long bucket that starts at index `8k` is not line-aligned.

### 2.2 Five limits

L1, the cost sits in the miss. Associativity and tag filters change work done after the line arrives. Only fewer lines per probe or a table that fits a nearer cache changes the miss.

L2, key bits are stored twice. The bucket address already fixes `b = log2(buckets)` bits of the key, between 14 and 24 here, and the check word spends 64 bits on verification anyway. Compact hashing calls the remedy quotienting (prior-art file, B6, unverified there).

L3, the score field is wider than its content. Scores of the shipped evaluators are expected to fit 21 bits, and section 10 shows what that expectation rests on. Nine bits of the data word carry no information. They are not zero today: `pack` writes a negative score with its sign bits set across the 30-bit field, so freeing the nine bits needs a repack to a masked 21-bit field.

L4, replacement ranks by proxies. Depth stands for the work a hit saves and age for the chance of a hit. #290 shows the proxy failing in one direction: protecting depth cut nodes on a cold bench and lost hits in a warm table.

L5, the key is the position and the value is not. A stored score depends on the position together with the repetition history and the halfmove clock. Vex answers with two blanket guards (rows 7 and 8 of section 1) and accepts the rest. Stockfish answers with a key adjusted by a rule50 bucket and a cutoff ban at high rule50, which its own comments call a partial workaround (prior-art file, A1 and A5).

## 3. Hypotheses

Each row is an idea with the observation it predicts. None is a finding.

| ID | Idea | Predicted observation | Strongest objection | Disposition |
| --- | --- | --- | --- | --- |
| H1 | Context tag. Spend the constant score bits on a short hash of the history context of the storing node. A history-sensitive entry cuts when the prober has the same context. | Mate-range hits that the guard blocks today become cutoffs on revisits by the same reversible path, with no new failure on the ply 109 fixture. | The guard cost nothing measurable on the bench, so the gain may be near zero outside conversions. | Finalist 1 |
| H2 | Clean-context rule. A stored forced mate is valid for a prober whose halfmove clock is 0, whatever context stored it. Needs no table change. | A share of blocked mate-range hits sits at nodes entered by a capture or a pawn move and can cut safely. | Rests on the stored mate being a real proof under its own context. | Part of finalist 1 |
| H3 | Front tier with admission. A small cache-resident table takes shallow stores. Entries enter the main table above a depth threshold or after a re-probe. | Most stores are shallow and are never probed again, so main-table evictions of deep entries fall sharply at equal memory. | A shallow node must still look in the main table for deeper entries, so probe cost does not fall unless those hits are given up. | Finalist 2, gated on a trace |
| H4 | Tag summary in a nearer cache. One small word per bucket held in an array that fits L2 or L3 tells a probe that the bucket cannot hold the key. | A large share of probe misses skip the memory access. | Section 2.1 bounds the whole prize at a few percent, and the summary adds a second structure to keep consistent. | Dropped on the cost model |
| H5 | One-line bucket. Start buckets at long index `6 + 8k`, or keep the table in aligned off-heap memory. | Identical node counts and a small drop in time at width 4. | Alignment of an on-heap array is an inference for humongous arrays only (prior-art file, D10). Off-heap storage changes the access path the JMM analysis covers. | Offered to the control as a same-nodes test |
| H6 | Quotient coding. Drop the address-implied key bits from the check word and carry 14 more payload bits, for example a static evaluation. | Identical node counts and fewer evaluation calls on hits that do not cut. | It rewrites the publication protocol to save a few percent. A separate evaluation cache would also cover quiescence, where 7.4 of the 16.2 percent is spent. | Dropped, with the cache noted as ordinary follow-up work |
| H7 | Irreversibility stamp. Store the piece count and evict first any entry with more pieces than the root, since it can never be reached again. | Fewer live-looking dead entries under pressure. | Generation aging already retires most of them, and the stamp misses dead entries with an equal count. | Dropped |
| H8 | Twelve-byte entries, five per line, using quotienting. | A quarter more entries at equal memory. | Full-width verification survives only at 64 MB and above. Mixed-width atomic access is awkward on the JVM. | Dropped |
| P | Prism, as given in the brief. | Fewer loads per associative probe at unchanged verification strength. | Section 4. | Finalist 3 |

## 4. Assessment of Prism

### 4.1 The claim

If the stored score fits 21 bits and `pack` is changed to mask it to 21 bits, the top nine bits of the data word are zero. Today they are ones for every negative score. The check word is `key ^ data`, so its top nine bits equal the top nine bits of the key. A probe can compare those bits and skip the data word of a slot that cannot match, then verify candidates at full width as today.

### 4.2 The arithmetic holds

Score range, corrected. The first version argued that the largest stored magnitude is 1,000,127 because every value stays inside the root window. The review and the source check of section 10 show that argument is incomplete. Singular-search windows lie outside the root window, the evaluator has no bound in the code, and a store happens at ply 118 at most. The practical conclusion survives in a weaker form: for the shipped evaluators a 21-bit signed field is expected to hold every stored score with a wide margin, and that expectation must be enforced by a guard at the store, which section 10 specifies. Legitimate scores end at MATE_SCORE = 100,000 and would fit 18 bits under the same guard.

Derivation, filter. For a slot holding a consistent pair for the probed key the nine bits match, so the filter has no false negative as long as every stored data word has zero top bits. A slot holding another key passes with probability 2^-9, about 0.2 percent. The index fold uses the low bits of `lo ^ hi`, which stay independent of key bits 55 to 63 for random keys even at 2^24 entries. An empty slot passes only when the key's own top bits are zero, and the existing `derivedKey != 0` test then rejects it.

Concurrency. A torn pair either fails the filter or reaches the unchanged full-width comparison. The set of accepted pairs is exactly the set accepted today, so the semantics of the class comment carry over.

### 4.3 What it saves

Prediction from the cost model of section 2.1, not a measurement. At width 4 the control's probe reads four check words and four data words. Prism reads four check words and, on average, about one data word on a hit and almost none on a miss. It removes up to four loads from lines that the probe has already brought in. If those loads overlap as assumed, that is four to eight cycles out of roughly 2,300 per make, a few tenths of a percent. The warn line of the time to depth gate is 3 percent. The model's inputs are an assumed clock rate and an assumed overlap, so the figure is an estimate and no upper bound has been measured.

It saves nothing on a store, because victim selection needs the depth and generation of every slot. At width 1 it saves one load on a miss. It does not reduce the number of lines a probe touches, which is where section 2.1 puts the cost.

Stockfish's current table also matches tags before reading entries, but it packs the tags of a cluster into one separate word (prior-art file, A1). Tags help most when they sit apart from the payload and can stand in for it. Prism's tag sits in the same sixteen bytes as the word it guards.

### 4.4 What it costs

The nine bits are the only free payload in the entry. Used as a fingerprint they repeat information the full comparison already has. Section 6 uses the same bits for information the table does not have at all.

The zero-bit invariant also becomes load-bearing. Today a wrong width costs range. Under Prism a data word with a non-zero top bit makes its own entry invisible.

### 4.5 Verdict

Prism is correct once `pack` masks the score and a store guard enforces the range. As an architecture it is rejected: the loads it removes come from lines the probe has already fetched, so its predicted benefit is small, and it spends the entry's spare bits on redundancy. Its criticism points to a more interesting variant, in which the check words live apart from the data words so that the filter saves a line. Section 11 examines that variant. No prior description of the exact trick was located (prior-art file, C8), so its novelty is not in dispute here, only its value for Vex.

The cheapest decisive test, should anyone want one, is a same-nodes pair. Prism changes no search decision, so candidate and control at width 4 must produce identical bench signatures, and `tools/bench_gate.py` then reads the time ratio as a cost per node. A ratio inside the pair noise ends the question.

## 5. Finalists

Superseded. This ranking is the first version's and is kept as a record. Finalist 1 was not accepted, and section 13 gives the present conclusion.

| Rank | Finalist | What it changes | Expected effect | Main risk | What a null result teaches |
| --- | --- | --- | --- | --- | --- |
| 1 | Context-tagged entries (H1 with H2) | Nine score bits become a context tag. Two blanket guards become rules with stated conditions. | Mate-range and high-clock reuse on same-context revisits. No effect on ordinary positions is predicted. | A 9-bit tag is matched by an unrelated context once in 511 tries. | How often the guards block a hit that was safe, which #287 has asked for since it was opened. |
| 2 | Front tier with admission (H3) | A second small table and a promotion rule. | Lower pressure on the main table at long time controls and with helpers. Would also give quiescence entries a home. | Extra probe on the miss path. Depends on a search feature Vex does not have. | Store and re-probe distributions by depth, which no record holds today. |
| 3 | Prism (P) | Probe order inside a slot. | A few tenths of a percent at most. | Opportunity cost of the bits. | Little. |

The recommendation is finalist 1. It is the only one that adds information to the entry. Entry size and entry count stay as they are, and the rule works at any bucket width, so the associative control stays a clean control. Its first stage is a census that can end the work in minutes of compute. The expected strength effect is small, and a null result is a plausible outcome.

Finalist 2 should start, if at all, with a recorded trace of probes and stores replayed offline. Two numbers decide it: the share of stores at depth 2 or less, and the share of probes at such nodes that hit a deeper entry. If the first is below one half or the second above a few percent, the tier cannot pay for its extra probe.

## 6. Context-tagged entries: specification

Status: not accepted as a production architecture. The section is kept as a record, with the review's corrections in 6.2 and 6.10.

### 6.1 Definitions

For a node N, let `current` be the stack index of its position and `first = max(repetitionFloor, current - halfmoveClock)`, exactly as in `Board.isRepetitionDraw`. The window W(N) is the set of stack indices `i` with `first <= i < current`. These are the positions since the last irreversible move or null move on the way to N.

The context C(N) is the pair made of the halfmove clock at N and the multiset, over W(N), of pairs `(key_i, pre_i)` where `pre_i` is true when `i < searchRootIndex`.

### 6.2 Two lemmas

Lemma 1, determinism. For a fixed position at N, every draw adjudication that `isRepetitionDraw` or `isFiftyMoveRuleDraw` makes inside the subtree of N is a function of the moves played from N and of C(N).

Sketch. A descendant reached by reversible moves scans the subtree path and then W(N), down to the same lowest index, because the clock grows by one per reversible ply. The scan returns true on a match at or after the search root, or on the second match before it. That outcome depends on which window entries equal the descendant's key and on their `pre` flags, and on nothing about their order. The Zobrist key includes the side to move, so the step of two in the scan is implied by key equality. An irreversible move or a null move in the subtree cuts the window off in the same way under every context. The fifty-move test reads the clock, which is the clock at N plus the reversible plies since N.

Lemma 2, monotonicity of forced mates. Let D(C) be the set of subtree nodes adjudicated as drawn under context C. If D(C2) is a subset of D(C1), a forced mate proven under C1 is a forced mate under C2 with the same distance.

Sketch. A proof tree of a forced mate has no drawn node, since a drawn node would be a leaf worth a draw. Under C2 fewer nodes are drawn, so every node of the tree keeps its status and every line still ends in mate.

Corollary. When the halfmove clock at the prober is 0 its window is empty. D then holds only repetitions between two nodes of the subtree and fifty-move draws counted from 0. Every other context contains both. A stored forced mate is therefore valid at any node entered by an irreversible move.

Corrections from the review. Lemma 1 is false as stated for a node entered by a null move. `makeNullMove` pushes no key, so the null child is not on the stack and none of its descendants can repeat it, while a node with the same key and clock that was entered by a real move can be repeated. The two have equal contexts by the definition of 6.1 and different adjudications. The lemma holds when C(N) also records whether N is on the stack.

Lemma 2 holds as stated. Its corollary does not transfer to Vex's entries, for two reasons. The null-child case above gives a stored context that lacks a repetition the prober has. More importantly, a mate-range score in Vex is not always a proof: losing-capture pruning has no mate-window guard and can skip the only saving move, or skip every move so that the node returns its mate-range `alpha`. The corollary is true for a genuine proof and says nothing about a mate-range bound produced by selective search.

The lemmas assume four things. The key includes the side to move, which holds (`Board.java` toggles `getKeyForBlackToMove`). Helper threads of one search share a root index, which the review confirmed: every thread builds its board from one snapshot. Contempt is constant between store and probe, which is not guaranteed, since `setContempt` can change between `go` commands while the table persists. The stored mate-range bound was a proof under its own context, which fails as described above.

### 6.3 Memory representation

The entry stays at 16 bytes and the entry count is unchanged, so every comparison is at equal memory by construction.

```
data word
  bits 63-55: context tag  (9 bits; 0 means the entry is not bound to a context)
  bits 54-34: score        (21-bit signed)
  bits 33-18: bestMove     (unchanged)
  bits 17-10: depth        (unchanged)
  bits  9- 8: bound        (unchanged)
  bits  7- 0: generation   (unchanged)
check word = key ^ data    (unchanged)
```

An entry that is neither in the mate range nor fifty-move sensitive has tag 0 and decodes to the same fields as today.

### 6.4 Context signature

```java
// On Board, beside isRepetitionDraw, using the same window bounds.
int contextTag() {
    int current = zobristSP - 1;
    int first = Math.max(repetitionFloor, current - Math.max(0, halfmoveClock));
    long sum = C_CLOCK * (halfmoveClock + 1L);
    for (int i = current - 1; i >= first; i--) {
        sum += mix(zobristStack[i] ^ (i >= searchRootIndex ? K_IN : K_PRE));
    }
    int tag = (int) (mix(sum) >>> 55);
    return tag == 0 ? 1 : tag;
}
```

`mix` is a 64-bit finalizer and the three constants are fixed odd numbers. The sum is a multiset hash: it ignores order and counts multiplicity, so a position seen twice before the root differs from one seen once. A plain XOR would cancel exactly that case, which is the one behind the ply 109 failure.

The scan is computed on demand. It runs when a history-sensitive score is stored and when a probe finds a tagged entry, and its length is at most the halfmove clock. An incremental signature in make and unmake would remove the scan at the price of work on every move, and is left out until a profile asks for it.

### 6.5 Store

```java
int scoreTT = scoreToTT(bestScore, ply);
boolean mate  = Math.abs(scoreTT) >= MATE_SCORE - MAX_PLY;
boolean fifty = fiftyMoveSensitive(board.getHalfmoveClock(), effectiveDepth);
if (fifty && !FIFTY_CLASS) {
    // today's behaviour: no store
} else {
    int tag = ((mate && R2) || fifty) ? board.contextTag() : 0;
    transpositionTable.store(zobrist, bestMove, searchedDepth, scoreTT, bound, tag);
}
```

`R1`, `R2` and `FIFTY_CLASS` are experiment switches in the manner of `-Dvex.off`. With all three off the search is the reference search.

### 6.6 Probe

The hash move orders the moves in every branch, as today. Only the cutoff decision changes.

```java
int tag    = TranspositionTable.tagOf(ttData);
int stored = TranspositionTable.scoreOf(ttData);
boolean mate = Math.abs(stored) >= MATE_SCORE - MAX_PLY;

if (tag != 0 && tag == board.contextTag()) {
    // R2 and the fifty class: same window and clock as the storing node (Lemma 1).
    // Cut by the ordinary bound rules, mate range included.
} else if (R1 && mate && board.getHalfmoveClock() == 0) {
    // Clean context (Lemma 2). Use the result in its proof direction only:
    // stored > 0 cuts as a lower bound (EXACT or LOWER_BOUND, score >= beta),
    // stored < 0 cuts as an upper bound (EXACT or UPPER_BOUND, score <= alpha).
} else if (mate || tag != 0 || fiftyMoveSensitive(board.getHalfmoveClock(), depthOf(ttData))) {
    // No cutoff. This is today's result for all three conditions.
} else {
    // Ordinary entry: cut by the ordinary bound rules, as today.
}
```

The proof-direction restriction in the second branch matters. "No faster mate exists" is the other half of an exact mate score, and it is not monotone: a context with fewer draws can open a shorter mate.

### 6.7 Replacement and concurrency

Replacement is untouched. The tag takes no part in victim selection, at any width.

The tag lives in the data word, so the XOR check covers it. A torn pair is caught by the check and reads as a miss, with the same small chance of a false pass that the protocol has today. Under the control's duplicate rule two copies of a key can carry different tags, which is correct: each copy is a complete entry with its own context, and the probe applies 6.6 to the copy it returns. A copy whose tag does not match yields no cutoff even if the shallower copy would have. That loss is accepted and counted.

Helper threads compute tags from their own boards. Their tags agree with the main thread's only if they share the root index, which is the fourth assumption of 6.2.

### 6.8 Invariants and the tests that detect a failure

| ID | Invariant | Test |
| --- | --- | --- |
| I1 | Every score passed to `store` has a magnitude below 2^20. | Round trip of `pack` and `scoreOf` over the range -1,000,127 to 1,000,127 at its ends and around zero and the mate threshold. A stats-gated counter of out-of-range stores that must read 0 after the full regression run. |
| I2 | An unbound entry decodes as today. | With all switches off the 31 bench rows equal the reference rows, node counts included. |
| I3 | Storing tags without acting on them changes nothing. | Observe-only build (tags written, R1 and R2 not applied, fifty class off): the 31 rows equal the reference rows. This is the placebo arm. |
| I4 | Lemma 1. | Property test: build one position through two histories with equal context, enumerate all lines to a small depth, require equal adjudications at every node. Repeat with unequal contexts and require at least one known difference, so the test can fail. |
| I5 | Lemma 2 and its corollary. | Same enumeration from a position entered by a capture: its drawn set must be a subset of the drawn set under each other history tried. |
| I6 | The pinned history cases hold. | `MateTtRepetitionRegressionTest` unchanged in every arm, ply 109 and ply 123 included. |
| I7 | A tag collision is the only way R2 accepts across contexts. | Test hook that forces equal tags for two different contexts and shows the acceptance, then removes the hook and shows the refusal. |
| I8 | Publication is unchanged. | The existing torn-read, ABA and concurrent stress tests, at widths 1 and 4. |

### 6.9 Expected advantages and unavoidable trade-offs

Advantages, all predictions:

- Mate-range entries cut again on revisits by the same reversible path, which is what iterative deepening and re-searches produce.
- Mate-range entries cut at nodes entered by captures and pawn moves.
- High-clock positions get stored entries at all. Today a deep search at clock 70 stores nothing.
- The two guards become special cases of one rule with a stated proof obligation.

Trade-offs that cannot be removed:

- A 9-bit tag accepts a different context once in 511 comparisons. Each such acceptance is what the engine did on every comparison before #305. Widening the tag means an 18-bit score with a store-side refusal, or bits from the generation field, and both change behavior elsewhere.
- The fifty class adds stores where there were none, so trees at high clocks change.
- When the root advances, window entries move from the in-search class to the pre-root class and the tag changes. Most bound entries are then lost across moves. Lemma 2 says many of them were still valid, since leaving the search shrinks the drawn set, but a hash cannot test a subset. Stage 1 measures the size of this loss against an oracle.
- A scan of up to 100 keys on each bound store and each tagged hit.
- Soundness is relative. The rules add no exposure to history beyond what the stored result already had under its own context. They do not repair a mate score that was wrong when stored.

### 6.10 What the review found in this section

- Lemma 1 and the corollary of Lemma 2 fail as described in 6.2.
- The pseudo-code of 6.6 changes more than the cutoff decision. The singular-extension test reads the stored score on its own path, gated only by the fifty-move test on the prober's clock. With the fifty class on, a low-clock prober would feed a clock-specific score into that test with no tag check. A tagged entry would have to be unusable there unless the tag matches.
- "Ordinary bound rules" in 6.6 stands for three steps the pseudo-code leaves out: the depth test, `scoreFromTT`, and the exclusion of an exact score inside the window at a PV node. The mate test should be made on the adjusted score, because at a deep prober the adjusted value can fall below the mate threshold.
- Tests I4 and I5 enumerate legal lines, so they contain no null move and no pruning and could not have found either failure. A null-edge fixture and a fixture with a pruned saving capture in a mate window are the missing cases.
- The helper-thread assumption of 6.7 holds within one `go`.

## 7. Experimental design

Status: not scheduled. The owner has ruled out the eight-arm campaign. The design is kept as a record, and 7.8 lists the deficiencies the review found in it.

### 7.1 Question and responses

The question is whether R1, R2 and the fifty class each reduce search work in history-sensitive positions without producing a wrong decisive result.

The experimental unit is one position with its full game history, searched at Threads=1 to a fixed depth from a stated table state. Node counts are deterministic at one thread, so one run per unit and arm suffices for counts. Timings need the paired, order-rotated runs of `tools/native-bench-pairs.ps1`.

| Response | Kind | Definition |
| --- | --- | --- |
| Refuted mates | primary, safety | Units where an arm reports a mate-range root score and the reference arm, cold and with full history at two plies more, reports none. |
| Nodes to depth | primary, efficiency | Counted nodes at the fixed depth. |
| Accept counts | secondary | Cutoffs granted by R1 and by R2, tag scans and their total length, fifty-class stores. |
| Time to depth | secondary | Median paired ratio on the bench. |

### 7.2 Positions

Three frozen sets, each committed as a list with a hash before any arm runs:

- S1: the 31 bench positions.
- S2: positions with their game histories from existing game records, stratified by halfmove clock (0 to 9, 10 to 39, 40 to 69, 70 and above) and by whether the root evaluation is decided. The ply 109 and ply 123 histories and the 17 probe positions are included.
- S3: move sequences from existing games replayed on one persistent table, with the generation advanced per move as `UciApplication` does.

Position is the block. Every arm runs every position, and effects are read as paired differences within a position. The size of S2 comes from a pilot estimate of the spread. For illustration only: if the standard deviation of the per-position log node ratio were 0.3, detecting a 5 percent change at 80 percent power and a two-sided 0.05 level would need about (2.8 x 0.3 / 0.05)^2 = 282 positions.

### 7.3 Arms

The three switches form a full 2^3 factorial, eight arms, with arm 000 as the reference behavior. Each switch is isolated by the contrast between arms that differ in it alone.

Width is crossed afterwards for two arms only: 000 and the best surviving arm, each at widths 1 and 4 of the control. The prediction is that the effects add. An effect that changes sign at width 4 is a finding against composing the two.

### 7.4 Equal-memory comparisons

| Build | Entry | Entries at Hash 16 | Role |
| --- | --- | --- | --- |
| develop reference | 16 bytes | 2^20 | reference |
| control at width 1 | 16 bytes | 2^20 | must equal the reference row for row |
| control at widths 2 and 4 | 16 bytes | 2^20 | conventional associativity |
| candidate, arm 000, width 1 | 16 bytes | 2^20 | must equal the reference row for row |
| candidate, best arm, widths 1 and 4 | 16 bytes | 2^20 | the comparison of interest |

Hash 64 repeats the table. Hash 256 is run once for the best arm, where no pressure effect is expected.

### 7.5 Stages and compute bounds

All stages wait for #480 to finish and for the coordination lock. None runs beside a match.

| Stage | Work | Bound | Ends the project if |
| --- | --- | --- | --- |
| 0 | Layout change, `contextTag`, switches, counters, tests I1 to I8. No acceptance yet. | Unit tests, seconds. | I1 fails, or I4 or I5 finds a counterexample to a lemma. |
| 1 | Census on the observe-only build over S1 to S3: hits blocked by each guard, split by the rule that would accept them, with an oracle (a test-only map from key to the stored window) counting what an exact subset test would accept. | Fixed depth, about ten CPU minutes. | I3 fails, or R1 and R2 together would accept fewer than 1 blocked hit per 1,000 probes in every stratum of S2 and S3. |
| 2 | The eight arms on S2 at fixed depth, then the width crossing. | About one CPU hour. | Any refuted mate that traces to an R1 acceptance, or to an R2 acceptance with different contexts and equal tags at a rate above 1 in 511. |
| 3 | The #305 conversion replay for arm 000 and the best arm, in alternating order. Then the time to depth gate on S1. | The #305 run shape, native. | The best arm repeats where arm 000 does not, or the gate fails. |
| 4 | Strength. No SPRT is authorized. If one is, the exact `tools/sprt.ps1` command is produced and the work stops there. | Frozen in a preregistration. | The preregistered criterion. |

The thresholds in stages 1 and 2 are proposals. They are frozen with the owner before stage 1 produces data.

### 7.6 Acceptance and rejection

A switch is accepted when all of the following hold for the arms that contain it:

1. I1 to I8 pass, and arm 000 and the observe-only build reproduce the reference rows.
2. No refuted mate in S2 or S3, and no repetition in the conversion replay where arm 000 has none.
3. Total nodes on the decided stratum of S2 fall by at least 5 percent against arm 000 with a paired sign test below 0.05, and no stratum rises by more than 5 percent.
4. The bench time ratio against the reference is 1.03 or less.
5. The effect keeps its sign at width 4.

A switch is rejected when criterion 2 fails for it, whatever the efficiency result. It is recorded as a null when criterion 3 fails. The blanket guards stay in both cases. The factorial allows R1 to be accepted alone, which would need no change to the table.

### 7.7 Threats to validity

- Tree noise. Any change in cutoffs moves node counts in both directions. The #305 guard moved single bench positions by up to 350,000 nodes while the total moved 3.4 percent. Paired positions and a suite sized from the pilot address this. A single position proves nothing.
- Selection of S2. Positions drawn from Vex's own games over-represent what Vex reaches. The strata are fixed before sampling.
- Open-loop census. Stage 1 counts hits that would have been accepted in a search that did not accept them. Stage 2 is the closed-loop check.
- Oracle scope. The stage 1 oracle allocates and belongs in test code only.
- Evidence already seen. The bench and conversion numbers of section 1 shaped this design. Tests on those same positions are exploratory. S2 and S3 beyond the pinned fixtures are new data.

### 7.8 Deficiencies found by the review, with the corrected rule

| Where | Deficiency | Corrected rule |
| --- | --- | --- |
| 7.1, refuted mates | The cold reference arm shares the pruning that manufactures false mates, so a phantom mate both arms report is invisible. | Verify every reported root mate with a search that has pruning off, or with a mate verifier. |
| 7.5 stage 2 against 7.6 criterion 2 | Stage 2 tolerates tag collisions at 1 in 511 while criterion 2 demands zero refuted mates. | State that a refuted mate traced to a collision counts against R2. That is the owner's objection in numerical form. |
| 7.6 rejection rule | Judging a switch on every arm that contains it lets R1's failures reject R2 and the fifty class. | Judge each switch by attribution of the accepting rule, or by the contrast of arms that differ in it alone. |
| 7.6 criterion 3 | A 5 percent threshold is paired with a sign test, with no control for three switches over eight arms. | Name one primary contrast per switch and correct for three tests. |
| 7.6 criterion 4 | Time is checked on S1 only, where the clock is low and the context scan is short. | Add a time criterion on the high-clock strata of S2. |
| 7.6 criterion 5 | It depends on a control that is not yet compiled. | Make it wait for the control's own acceptance. |
| 6.8, I4 and I5 | See 6.10. | Add the two fixtures named there. |

## 8. Observations for the associative control

These came out of reading the control and are passed on as ideas.

The control's two-line span at width 4 can be isolated without changing a search decision. Starting buckets at long index `6 + 8k` moves no entry between buckets, so the bench signature must be identical and the time ratio reads as the cost of the second line. The alignment it relies on is an inference for humongous arrays (prior-art file, D10) and should be confirmed with an address read before anyone depends on it.

The control reads every slot on every probe to resolve duplicates. Prism would shorten exactly that scan, and section 4.3 predicts a saving of a few tenths of a percent, which has not been measured.

## 9. Prior art and limits of this study

From the prior-art file: tags compared before payload are established practice (Stockfish, Swiss tables, MemC3). Context carried in the key is established for the fifty-move counter (Stockfish's rule50 bucket). Full solutions to the graph history interaction exist for proof search and were read at abstract level only. No alpha-beta chess engine was found that stores a repetition or path-dependence mark in table entries. That search was bounded, and it did not look specifically for a window signature stored as an entry tag or for the clean-context rule. Both are therefore unsearched as stated here, and no novelty is claimed for them.

Limits. No code was run, so every behavioral statement is a reading of the source. The cost model rests on an assumed miss time and an assumed clock rate. The lemmas were sketches, and the review broke one of them and the corollary of the other by reading the source. Engineering notes (Veyrath export) were searched for the table and concurrency terms and returned nothing applicable.

## 10. The score-range premise, checked against the source

Sections 4.2 and 6 assumed that every score passed to `store` has a magnitude of at most 1,000,127. The premise was checked by reading every path that produces the value. It does not hold as a property of the code.

Evidence. `TranspositionTable.store` has one caller in the main sources of all four modules, `Searcher.java:1883`, and the value is `scoreToTT(bestScore, ply)`. `bestScore` only ever takes the negation of a child's return value. The return values of `alphaBeta` and `quiescence` fall into these classes:

| Class | Where | Magnitude |
| --- | --- | --- |
| Draws and contempt | `alphaBeta` draw tests, `quiescence` repetition test, `contemptScore` | at most 200 |
| Checkmate | `evaluateTerminal`, the fifty-move mate case | at most 100,000 |
| Tablebase | `wdlToScore` | 99,744 |
| Stored scores | the cutoff return after `applyTtBound` | whatever was stored, never in the mate range under the present guard |
| Static evaluation | `quiescence` stand-pat and depth cap, `boundaryScore`, the reverse futility return (`staticEval` minus a margin, after a correction of a few centipawns) | no bound in the code |
| A window bound returned as a score | null-move cutoff (`return beta`), and the return of `alpha` when the move loop searched nothing | see below |
| Abort returns | six sites that return `alpha` with `aborted` set | never stored, the store is skipped when `aborted` is set |

The static evaluation has no bound. `Searcher.evaluate` returns `evaluator.evaluate(board)` unchanged. The evaluator is any `EvaluatorStrategy` installed through `setEvaluatorStrategy`. `NnueEvaluator.evaluate` returns `(int) (sum * outputScale / (qa * qb))` with no clamp, so its range is a property of the network file. The classical parameters can be moved by `--param-overrides`. Nothing between the evaluator and the store limits the value.

Window bounds reach the store in two ways. The null-move cutoff returns `beta`, and `canApplyNullMove` refuses a mate-range `beta`, so that leak stays below 99,872. The other is `if (bestScore == -INF) return alpha` after a loop in which every move was skipped. Late move pruning cannot empty a node, and futility pruning refuses a mate-range window. Losing-capture pruning has neither guard. The `alpha` returned there can be an aspiration bound, which is clamped to INF, or a singular-search bound built as a stored score minus `depth * singularMarginPerPly + singularExtensionMargin`. The override ranges in `EvalParams` allow that margin to be negative, so the bound can also lie above the stored score. A value leaked this way can be stored, serve as the base of a later singular search and leak again with another margin added. Each step is rare, and no line of code stops the chain. The review found the same path independently and showed that it can manufacture a mate score one ply faster than a known mate.

`scoreToTT` adds `ply` to any value at or beyond the mate threshold. A store happens at ply 118 at most, because the search stops at `MAX_SEARCH_PLY`.

A score of INF itself needs a node with `alpha` at -INF to search no move. Only nodes on the first line of a full-window search have that `alpha`. They are PV nodes, and all three pruning predicates refuse PV nodes. With a bounded evaluator, INF is therefore not reachable as a stored score, and the figure of 1,000,127 in section 4.2 was a ceiling on a case that does not arise, resting on a bound the code does not give.

Conclusion. For the shipped classical evaluator the stored magnitudes are expected to stay near or below 100,000, and that expectation is not derived here. As an invariant the range is unproven, and for a pluggable or unclamped evaluator it is false. A narrower score field is lossless only with a guard at the store: a score that the field cannot represent is not stored, and the refusal is counted. A refused store reads as a miss, which is always safe. Truncation would be a silent change of a stored score and is not acceptable. With the guard, 21 bits cover ten times the mate range and 18 bits cover it with a margin of 31,071.

The pruning paths above are tracked in #495, which keeps the mechanisms confirmed in the source apart from their unverified consequences. No false mate has been reproduced.

One pre-existing hazard was seen on the way and is outside this study: an evaluator that returns 99,872 or more would be read as a mate score by `scoreToTT` and `isMateWindow`. No issue was opened for it.

## 11. Split-plane Prism

### 11.1 Layout

The check words move to one region and the data words to another. Entry `i` has its check word at index `i` of the first region and its data word at index `i` of the second. Total storage, entry count and the full-width comparison are unchanged. The data word keeps `z` zero bits at the top, so the check word shows `z` key bits in clear. A probe reads the check words of the bucket, and reads a data word only for a slot whose clear bits match.

A cache line holds eight check words, so a bucket can be eight slots wide and still occupy one line of the check region. The data words of that bucket occupy one line of the data region.

### 11.2 Lines fetched per node

Derivation. Let `h` be the share of probes that find the key and `s` the number of stores per probe. Assume the lines a probe fetched are still cached when the same node stores. The filter passes an unrelated slot with probability 2^-z, so a miss touches the data region about 8 x 2^-9 = 1.6 percent of the time, which is ignored below.

| Layout | Probe | Store | Lines per probed node |
| --- | --- | --- | --- |
| Interleaved, width 4, line-aligned | 1 | same line | 1 |
| Interleaved, width 4 as built in the control, or width 8 | 2 adjacent | same lines | 2 |
| Split-plane, width up to 8 | 1, plus 1 on a hit | data line, new unless the probe hit | 1 + h + s (1 - h) |

The store is what the proposal overlooks. Replacement reads the depth and generation of every slot, and those live in the data words. A node whose probe missed has not fetched its data line, so its store fetches it. The write of the new data word needs the same line.

| h | s | Split-plane lines per probed node |
| --- | --- | --- |
| 0.10 | 0.3 | 1.37 |
| 0.25 | 0.3 | 1.48 |
| 0.25 | 0.5 | 1.63 |
| 0.40 | 0.5 | 1.70 |

The repository gives one value near `h`: 27.2 percent of probes hit in a warm 4 MB table on the #290 baseline. It gives no value for `s`. Nodes that leave by a table cutoff, reverse futility, razoring or a null-move cutoff do not store, so `s` is below 1.

### 11.3 Break-even

Against a line-aligned interleaved bucket of width 4 there is no break-even on line count. Split-plane fetches more lines for every `h` and `s` above zero.

It can still win on where the lines come from. Let `m` be the cost of a line from the whole table and `m_hot` the cost of a line from the check region, which is half the size. Split-plane costs `m_hot + (h + s (1 - h)) m` and the interleaved bucket costs `m`. Split-plane is cheaper when `m_hot / m < (1 - h)(1 - s)`. At `h` = 0.25 and `s` = 0.5 the bound is 0.375.

That holds only in a window of Hash sizes: the check region must fit the last-level cache while the whole table does not. Below the window both layouts are cached and the extra lines are pure cost. Above it both regions miss and split-plane pays `1 + h + s (1 - h)` misses where the interleaved bucket pays one. Tournament settings of 64 to 256 MB sit above the window on any cache size seen in desktop hardware.

Against a two-line layout split-plane saves `1 - h - s (1 - h)` lines per node, about 0.4. The two lines of the interleaved layout are adjacent and can be fetched at once. The two lines of the split layout are on different pages, and the second is requested only after the first has been compared unless the branch is predicted.

### 11.4 Working set and TLB

Misses that are followed by no store touch only the check region, half the bytes and half the pages. Hits and stores touch one page in each region where the interleaved layout touches one page. The total page count is unchanged.

### 11.5 Replacement and stores

Replacement is unchanged in outcome and more expensive in access, as 11.2 shows. Moving depth and generation into the check word would let a store choose its victim from the check line alone. The check word has no free bits unless the key is quotient-coded (section 12), and the store would still write the data line. With the present volatile writes that write waits for the line.

### 11.6 Concurrent publication

Nothing changes. The check word and the data word are already two independent array elements, and the class comment's argument never used their adjacency. A mixed pair is caught by the comparison with the same probability as today.

### 11.7 Verdict

Split-plane Prism is rejected. It keeps misses at one line while widening the bucket to eight, and it pays for that on every hit and every store. An interleaved bucket that is aligned to a line does all three operations in one line at width 4. The benefit window of 11.3 is narrow and moves with the cache size of the host, so the layout would help at one Hash setting and cost at another.

The general technique is established: separating hot fields from cold ones is standard cache-conscious layout, and Stockfish matches packed tags before reading entries (prior-art file, A1 and B6). Using the XOR check word itself as the hot field was not located and may be an original combination. That does not change the verdict.

## 12. Lossless quotient coding

### 12.1 Reversible indexing

The map `p(K) = K ^ (K >>> 32)` is a bijection on 64-bit values and is its own inverse. Today's index is the low `b` bits of `p(K)`, where `2^b` is the number of buckets. A slot in bucket `i` therefore already implies `b` bits of `p(K)`. Storing the other `64 - b` bits identifies the key exactly. No change to the index function is needed, and no rehash is needed on resize because the table is cleared.

### 12.2 Bit budget with 16-byte entries

The fields of today's data word with a 21-bit score need 55 bits. The key needs `64 - b`. A 16-byte entry then has `128 - (64 - b) - 55 = 9 + b` spare bits.

| Hash | Entries | Width 1 | Width 2 | Width 4 | Width 8 |
| --- | --- | --- | --- | --- | --- |
| 1 MB | 2^16 | 25 | 24 | 23 | 22 |
| 16 MB | 2^20 | 29 | 28 | 27 | 26 |
| 64 MB | 2^22 | 31 | 30 | 29 | 28 |
| 256 MB | 2^24 | 33 | 32 | 31 | 30 |

At least 22 bits per entry are free at every size. Position identity stays exact.

The spare bits need a use that helps most searches. The candidate examined was the static evaluation, 16 bits, reused on a hit that does not cut. The archived profile puts evaluation at node entry at 8.8 percent of CPU, and only a fraction of those calls follow such a hit. Quiescence, with the other 7.4 percent, does not probe. The prediction is a gain of one or two percent, and a plain evaluation cache would reach quiescence as well. No other metadata with a broad effect was found. This form is not recommended.

### 12.3 Bit budget with one cache line per bucket

The stronger use is density. Take the bucket to be one 64-byte line, so `b = log2(Hash / 64)`. Move the generation out of the entry into one shared word per bucket and store depth in 7 bits, which holds every depth up to `MAX_PLY - 1`. The entry payload is then 21 + 16 + 7 + 2 = 46 bits.

| Hash | b | Key bits needed | Bits per entry |
| --- | --- | --- | --- |
| 1 MB | 14 | 50 | 96 |
| 16 MB | 18 | 46 | 92 |
| 64 MB | 20 | 44 | 90 |
| 256 MB | 22 | 42 | 88 |

A 96-bit entry fits every size from 1 MB up. Five of them take 480 bits and leave 32 bits for five 6-bit generations. The format can be fixed: store `p(K) >>> 14` in 50 bits at every Hash size, which repeats a few index bits in large tables and keeps one layout.

Six entries do not fit. They would need 85 bits each with no room left for generations, and the payload alone would have to shrink to between 35 and 43 bits.

So the lossless limit for Vex's payload is five entries per line where the interleaved layout has four: a quarter more entries in the same memory, at width 5, with every operation in one line when the bucket is aligned.

### 12.4 Atomic granularity and torn reads

A 96-bit entry is three 32-bit words in an `AtomicIntegerArray`. No word is shared between entries, so writers of different slots do not interfere. A store makes three atomic writes where it makes two today. The shared generation word is updated without a lock, and a lost update there can only misstate the age of a neighbouring slot, which affects replacement and never a probe result.

The XOR binding carries over in a weaker form. Let `r` be the 50 key bits and `q` the 46 payload bits, and store `X = r ^ H(q)` with `H` a fixed bijection on 50-bit values, followed by `q`. A reader recomputes `X ^ H(q)` from the three words it read and compares with its own `r`.

The present protocol is already probabilistic under mixed concurrent reads. A read that pairs the check word of one store with the data word of another passes when `check ^ data` happens to equal the probed key. If the check word came from a store of the probed key, that requires the two data words to be identical, and the result is then correct. If it came from a store of another key, it requires a 64-bit coincidence, and the data returned may belong to a different position. The class comment says as much: a mixed read almost certainly fails the comparison.

In the three-word form a mixed read that takes all payload bits from one store of the probed key is still correct. A mixed read whose payload comes from another key, or from two stores, passes on a coincidence of about 50 bits. The chance of a false pass on a mixed read therefore rises from about 2^-64 to about 2^-50. Mixed reads need a concurrent writer inside the window of three loads, and at one thread there are none. For scale, the full-width comparison already accepts a false match whenever two positions in one bucket share all 64 key bits, about `w x 2^-(64 - b)` per probe, which is 2^-44 at 16 MB.

This is a real change to the publication argument and would need its own review. The same analysis for a 16-byte quotient entry at long granularity gives a coincidence of `64 - b` bits.

### 12.5 What a quarter more entries is worth

A quarter more entries is 0.32 of a doubling. The repository holds one measurement of table-size sensitivity. On the #290 baseline the cold bench at depth 13 searched 44,040,937 nodes at 1 MB and 23,222,204 at 16 MB, which is 14.8 percent fewer nodes per doubling. At that slope 0.32 of a doubling is about 5 percent fewer nodes.

That figure is an upper reading. It comes from a cold table that always replaces, on a build that searched five times today's node count. An associative table loses fewer valuable entries, so more capacity should buy less. Where the table is not under pressure the gain is zero. No timing or strength prediction is made.

### 12.6 Verdict

The five-entry line bucket is the densest layout that keeps exact position identity, and it is the only result of this study that offers more than the associative control at equal memory. Its predicted value is modest and conditional on table pressure. Its costs are certain: a new storage layer at 32-bit granularity, a third atomic write, a 6-bit generation, and a weaker bound on false passes under concurrent writers.

It is recorded as conditional future research and is not to be built now. Its whole benefit is a fraction of what a Hash doubling is worth under an associative policy, and that number does not exist yet. The criterion can be evaluated after conventional associativity has qualified, from the chosen width at Hash 16 and Hash 32, with no extra code. If the node ratio of that doubling is above 0.91, the predicted gain of the five-entry bucket is under 3 percent, which is the warn line of the time to depth gate, and the idea should be dropped. A ratio at or below 0.91 keeps the idea open and authorizes nothing. An implementation would need its own decision.

Quotienting is established in hashing (Cleary, quotient filters; prior-art file, B6, from memory there). No chess table using it was located. Combining it with the XOR lockless check and a shared generation word to reach five exact entries per line may be an original combination.

## 13. Conclusion

Conventional associativity is the preferred candidate for empirical qualification. It is not yet a demonstrated improvement: the control is written and has been neither compiled nor measured, and #290 showed that a retention gain on a cold bench need not carry into games. Nothing examined here improves on it without a cost that the evidence cannot yet justify.

| Candidate | Outcome | Deciding reason |
| --- | --- | --- |
| Context tag (sections 6 and 7) | Not accepted by the owner | A short fingerprint would authorize history-sensitive reuse without verifying the history. A collision changes a search result. |
| Clean-context mate reuse | Kept as a hypothesis under #287, in `docs/engineering/investigations/2026-12-10-clean-context-mate-reuse-hypothesis.md` | Sound for a genuine proof. Vex's mate-range bounds are not known to be proofs. |
| Prism, interleaved | Rejected | Correct. Saves loads from a line that is already fetched. The size of that saving is a prediction and was not measured. |
| Split-plane Prism | Rejected | More lines per node than an aligned bucket for every hit rate, because hits and stores need the data region. |
| Quotient coding, 16-byte entry | Not recommended | Exact identity with 22 or more spare bits, and no broad use for them. |
| Quotient coding, five entries per line | Conditional future research | The only gain over the control at equal memory. Worth at most a fraction of a Hash doubling. Its criterion can be evaluated after associativity qualifies, and passing it authorizes no implementation. |

Two points bear on the control and are recorded here only. Nothing was sent to that worktree. An aligned bucket is what makes width 4 a one-line design, and the control as written spans two lines. The value of a Hash doubling at the chosen width decides whether anything beyond the control is worth building.

The eight-arm campaign of section 7 is not scheduled. No implementation, benchmark or match follows from this document.

## References

- Repository records as named in section 1.
- `2026-12-10-tt-architecture-prior-art.md`, with its own source list.
- Kassis, T., Agarwal, V., He, Y., Patel, D., and Brueckner, A. M. (2026). Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents. arXiv:2609.00065. https://doi.org/10.48550/arXiv.2609.00065 . The brainstorming, critical-thinking and experimental-design procedures of this library shaped sections 3, 4 and 7.
