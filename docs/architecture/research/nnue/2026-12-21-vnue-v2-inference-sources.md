# VNUE v2 inference arithmetic and design facts from primary sources

Status: source-grounded fact sheet for the H=256 comparison of {CReLU, SCReLU} x {1 output, 8 material-count output buckets}. It records what the primary sources say, what was derived from them by arithmetic, and what could not be verified. It does not contain measurements of Vex.

## Sources and pins

- bullet: the pinned bullet revision d8a6bee2 (commit d8a6bee2654fa47c2ac826a5562d72287d703016, "Add configurable zero point to FauxQuantise (#574)", committed 2026-11-28). The local clone was confirmed at that revision with a clean tree. Paths below are relative to the bullet repository root.
- Serendipity (Java, Vector API): repository xu-shawn/Serendipity at commit 74d96da65320febe33d0840da3284a252f5a6257, files under `Serendipity/src/main/java/org/shawn/games/Serendipity/NNUE/`. The file headers credit the author as Shawn Xu. The attribution "Brandon Li" used when the question was raised was not found in any source and is not used here.
- Stormphrax (C++): repository Ciekce/Stormphrax at commit 7ab17a8dc8334e870da051a3d05a68ed9e71179b.
- Viridithas (Rust): repository cosmobobak/viridithas at commit 9c1dc8811b58550ba30543461c4ada64f22cebe8.
- Akimbo (Rust): repository jw1912/akimbo, commits cited by hash in the evidence section.
- Stockfish: repository official-stockfish/Stockfish at commit 358d194869379c360bc59992efd73783fbd203ee.
- OpenJDK 21: repository openjdk/jdk21u at tag jdk-21.0.5-ga, plus the published JDK 21.0.9 javadoc mirror for the constant list, plus the Java Language Specification, Java SE 21 edition.

Engine files were read at the default-branch head on the fetch date, so line numbers refer to those commits and can move later.

## 1. SCReLU quantised inference and overflow bounds

### 1.1 The integer formula (verified)

bullet's own scalar reference is `examples/simple.rs`, lines 122-181 (constants at lines 19-22: `SCALE = 400`, `QA = 255`, `QB = 64`):

- `screlu(x: i16) -> i32`: `y = clamp(x, 0, QA)` as i32, return `y * y` (lines 126-129).
- Accumulate over the side-to-move accumulator against the first half of the output weights, then the other accumulator against the second half: `output += screlu(input) * weight` in i32 (lines 158-165).
- `output /= QA` (line 168), `output += output_bias` (line 171), `output *= SCALE` (line 174), `output /= QA * QB` (line 177).

Quantisation units, derived from that code: the sum is in units QA*QA*QB, the division by QA brings it to QA*QB, the bias is stored in QA*QB units (`SavedFormat::id("l1b")...quantise::<i16>(QA * QB)`, `examples/simple.rs:38`), and the final division removes QA*QB. Division is truncating toward zero in Rust, Java and C alike.

The vectorised form used by Stormphrax is the "(v*w) first, then times v" trick. In `src/eval/nnue/activation.h` lines 139-161, `SquaredClippedReLU` clamps the accumulator values to [0, kMax], computes `mulLo(clipped, weights)` (an int16 product, low 16 bits kept), then `mulAddAdjAcc(sum, crelu, clipped)` (pairwise multiply-add into int32 lanes), and its `output` is `value / kMax`. In `src/eval/nnue/arch/singlelayer.h` lines 110-115 the horizontal sum is followed by `bias + output(...)` and `out * kScale / kQ`. The AVX2 primitives are `_mm256_mullo_epi16` (`src/util/simd/avx2.h:167-168`) and `_mm256_madd_epi16` (`src/util/simd/avx2.h:184-185`), with an optional VNNI `_mm256_dpwssd_epi32` fused form (`src/util/simd/avx2.h:279-285`). The same sequence matches the bullet reference above exactly, except that the order of integer operations differs only in association, which is exact for integers.

Serendipity (Java) reaches the same arithmetic without a pairwise multiply-add; see section 4.

### 1.2 Bounds worked out

Definitions: v is the clamped activation, 0 <= v <= 255. w is an int16 output weight. n = 2H is the number of terms (both perspectives). The clip range of bullet's default AdamW is [-1.98, 1.98] (`crates/trainer/src/optimiser/adam.rs:29`, applied at line 61 to every weight, and the same default in `crates/trainer/src/optimiser/clip.rs:40`). The saved output weight is `round(w_float * 64)` (see section 2), so the largest saved magnitude is round(1.98 * 64) = round(126.72) = 127. The saved quantisation call returns an error instead of saturating when a value does not fit (`crates/trainer/src/model/weights.rs:311-317`), so a quantised file is never silently clipped.

Step A: the int16 product v*w in the trick.

- |v*w| <= 255 * |w|. This fits int16 (<= 32767) exactly when |w| <= 32767/255 = 128.498, so |w| <= 128.
- At |w| = 128 the product is 32,640. At |w| = 129 it is 32,895 and wraps. At |w| = 127 (clipped) it is 32,385.
- Holds for any weights with |w| <= 128, which the 1.98 clip guarantees (127). It does not hold for unclipped int16 weights, so the trick must not be used on an export that was not clipped.

Step B: the pairwise multiply-add of Step A's product with v.

- Each term is (v*w) * v, at most 32,385 * 255 = 8,258,175 for |w| = 127 (8,323,200 for |w| = 128). This equals v*v*|w| exactly, so it is the same magnitude as the scalar form.
- The pair sum is at most 16,516,350 (|w| = 127) or 16,646,400 (|w| = 128). int32 holds 2,147,483,647, so the pair sum is 0.77% of the range. Holds unconditionally once Step A holds. (The only int32 saturation case of the x86 instruction, both pairs equal to -32768 times -32768, cannot occur because v >= 0 and |v*w| <= 32,640.)

Step C: the accumulated int32 sum over n = 2H terms. The sum is signed, and the worst case below assumes every activation saturated at 255 and every weight at the same sign and maximum magnitude. That is the theoretical bound, not a property of a trained network.

| H | n = 2H | worst case, |w| <= 127 (clip 1.98) | ratio to 2^31-1 | worst case, |w| <= 128 | ratio |
|---|---|---|---|---|---|
| 128 | 256 | 2,114,092,800 | 0.984 (fits) | 2,130,739,200 | 0.992 (fits) |
| 256 | 512 | 4,228,185,600 | 1.969 (can overflow) | 4,261,478,400 | 1.984 (can overflow) |
| 384 | 768 | 6,342,278,400 | 2.953 (can overflow) | 6,392,217,600 | 2.977 (can overflow) |
| 512 | 1024 | 8,456,371,200 | 3.938 (can overflow) | 8,522,956,800 | 3.969 (can overflow) |
| 1024 | 2048 | 16,912,742,400 | 7.876 (can overflow) | 17,045,913,600 | 7.938 (can overflow) |

Per-term worst case 65,025 * 127 = 8,258,175. At most 260 terms (|w| = 127) or 258 terms (|w| = 128) fit before the theoretical sum can exceed int32.

Unclipped int16 weights: one term is 65,025 * 32,767 = 2,130,674,175 (fits), two terms of the same sign already exceed int32, and Step A already fails. Unclipped weights are therefore outside the scope of any of these formulas.

Largest integer |w| that guarantees no int32 overflow even in the all-saturated, same-sign case: H=128: 129; H=256: 64 (float clip 1.0); H=384: 43 (0.67); H=512: 32 (0.5); H=1024: 16 (0.25). For H=256 a clip of 0.99 (saved magnitude <= 63) gives a worst case of 2,097,446,400, which fits.

Comparison with CReLU and a single output (product v*w with no second factor): per term at most 255 * 127 = 32,385, so the worst case is 16,581,120 at H=256 (0.77% of int32) and 66,324,480 at H=1024 (3.1%). CReLU single-output int32 accumulation is safe by a wide margin at every width listed.

Bucketing does not change any bound: one bucket's weights are used per evaluation, and the bounds above are per bucket.

### 1.3 What the bounds mean for 32-bit accumulation (derived)

- Step A and Step B hold for any clipped network. Step C does not: at H=256 with the default 1.98 clip, the theoretical worst case is 1.97 times the int32 range, so "all clipped weights are safe" is false for SCReLU at H=256. The largest width where the default clip is safe by the theoretical bound is H=128, at 98.4% of the range. bullet's own example uses H=128 (`examples/simple.rs:19`).
- Overflow behaviour is benign only in a narrow sense. Java integer addition wraps to the low-order bits of the mathematical sum (JLS SE 21 section 15.18.2) and integer operators "do not indicate overflow or underflow in any way" (JLS section 4.2.2). Two's-complement wrap is modular, so partial sums and the horizontal reduction may wrap harmlessly as long as the final true sum fits in int32. Only the final signed sum matters. The lane-wise `add` of the Vector API follows the Java `int` addition semantics (inference from the lanewise definition, not separately quoted).
- A sufficient, checkable condition per bucket, derived: the sum of |w_i| over that bucket's 2H weights times 65,025 must not exceed 2,147,483,647, which is the same as the sum of |w_i| <= 33,025 (average |w| <= 64.5 at H=256). This is conservative, because it ignores the sign cancellation and the fact that activations are rarely all saturated. It can be evaluated once at export for every bucket and every checkpoint. It is cheap, deterministic and exact for the worst case that can ever occur in the file.
- The final scale step also has a bound: `(sum / QA + bias) * SCALE` needs |sum/QA + bias| <= 2,147,483,647 / 400 = 5,368,709, which corresponds to a float network output of about 329 (131,600 cp). Not a practical constraint, listed for completeness.
- Practice in other engines: Akimbo accumulates 1,536 terms in i32 at H=768 (`activate` returns `i32::from(x.clamp(0, QA)).pow(2)`, commit 378010bc) and Serendipity accumulates 3,072 terms in a Java `int` at H=1536 (`SIMDInference.java:43-73`, `NNUE.java:32`). Neither is shown to guarantee the bound; both rely on trained weights being far below the worst case. This was not checked against their networks.
- Options when the guarantee is wanted at H>=256 (inference, not verified in a source): tighten the weight clip so the integer bound holds (clip <= 1.0 at H=256), divide each vector chunk by QA before accumulating (changes the rounding relative to the reference formula, so the scalar reference would need to match), or accumulate in 64-bit lanes (halves the lane count). The export-time check above allows deciding per checkpoint instead.
- The first layer is a separate bound. bullet's clip also bounds the feature weights and biases: 1.98 * 255 = 504.9, saved as at most 505. Up to 32 active Chess768 features plus the bias give at most 33 * 505 = 16,665, which fits int16, so the int16 accumulator is safe for the existing Chess768 design with either activation.

## 2. How bullet defines things at d8a6bee2

### 2.1 `screlu` (verified)

- Model-builder method: `crates/compiler/src/model/builder.rs:384-386`, which adds an `SCReLU` op.
- Differentiable definition: `crates/compiler/src/tensor/operation/autograd/dfo.rs:77-89`. `SCReLU.forward` is `CReLU.forward(input)` multiplied by itself, and `CReLU` is `min(max(input, 0), 1)` (lines 61-75). The float clamp range is therefore [0, 1], which corresponds to [0, QA] after quantisation by QA=255, and the output is in [0, 1].
- Two peephole rules rewrite `crelu(x) * crelu(x)` (and the `relu` equivalent) into the fused op: `crates/compiler/src/tensor/transform/foldrules.rs:204-232`.
- Every dual-perspective example applies `.screlu()` to both perspectives and then `.concat(...)` with the side-to-move half first (`examples/simple.rs:52-54`, `examples/progression/2_output_buckets.rs:42-45`). The first H output weights therefore belong to the side to move and the next H to the opponent, which is the order the reference inference reads them (`examples/simple.rs:158-165`).

### 2.2 `MaterialCount<N>` (verified)

`crates/bullet_lib/src/game/outputs.rs:9-27`:

```
let divisor = 32usize.div_ceil(N);
(pos.occ().count_ones() as u8 - 2) / divisor as u8
```

`pos.occ()` is the occupancy bitboard of the training position, so it counts all pieces including both kings (`bulletformat` 1.8.0, `src/chess.rs:79-81`). The same formula appears for `MarlinFormat` at lines 20-27.

For N = 8: divisor = ceil(32/8) = 4, bucket = (pieces - 2) / 4, with integer division. Piece count to bucket (derived by evaluating the formula for 2..32 pieces):

| bucket | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| pieces | 2-5 | 6-9 | 10-13 | 14-17 | 18-21 | 22-25 | 26-29 | 30-32 |

A bucket starts at piece counts 6, 10, 14, 18, 22, 26 and 30. Bucket 7 holds three counts because 32 is the maximum. For N = 1 the divisor is 32 and (pieces - 2) / 32 = 0 for every legal position, so single-output training needs no bucket function.

Stormphrax uses `kDiv = 32 / kCount` (`src/eval/nnue/output.h:44-55`), which equals bullet's ceil divisor for N = 8 (both 4) and requires N to be a power of two (static assertion at line 46).

### 2.3 Output weight layout in `quantised.bin` and `raw.bin` (verified)

- `docs/4-saved-networks.md` lines 5-10: a checkpoint contains `quantised.bin` (the quantised network, padded to a multiple of 64 bytes) and `raw.bin` (the raw float weights per the save format, no transformations or quantisation applied, no padding). If quantisation overflows, the quantised file is not written and training continues.
- Lines 19-29: little-endian primitives; every weight matrix of shape M x N is written column-major. An affine layer's weight has shape `output_size x input_size` and its bias `output_size x 1` (lines 31-37).
- For the output layer `l1 = new_affine("l1", 2 * hl_size, NUM_OUTPUT_BUCKETS)` (`examples/progression/2_output_buckets.rs:39`), the shape is `NUM_OUTPUT_BUCKETS x 2H`. Without a transform the file order is, for each of the 2H inputs, the N bucket weights in a row (input-major, bucket varies fastest).
- With `.transpose()` (`crates/trainer/src/model/weights.rs:236-239`, implementation at 263-277: `new_buf[cols * i + j] = weights[rows * j + i]`), the order becomes, for each bucket, 2H contiguous input weights (bucket-major): the side-to-move H, then the opponent H. This is what the example does: `SavedFormat::id("l1w").round().quantise::<i16>(64).transpose()` with the comment "output-bucketed weights in a format that is suitable for fast cpu inference" (`examples/progression/2_output_buckets.rs:30-32`).
- The output bias (`l1b`) has N entries, saved without a transform (line 33).
- `raw.bin` differs from `quantised.bin`. `save_unquantised` (`crates/bullet_lib/src/value/save.rs:45-67`) takes each saved-format entry that has a weight id, reads that weight's host f32 values in the model's native layout, and writes them as little-endian f32 with `QuantTarget::Float`, so no transpose, no rounding and no padding is applied (the docs agree: "none of the transformation or quantisations applied"). `save_quantised` (lines 69-83) goes through `to_quantised_buffer(saved_format, true)`, which applies the transforms (the transpose) and the quantisation, with padding. Consequence: for a bucketed network, `raw.bin` holds `l1w` input-major (column-major `N x 2H`), while `quantised.bin` holds it bucket-major when `.transpose()` is in the save format. Entries without a weight id (custom byte blobs) are not written to `raw.bin`.
- A failure in either save is reported and does not stop training (`crates/bullet_lib/src/value/save.rs:34-42`).
- For N = 1 the matrix is 1 x 2H and transposing is the identity, so single-output nets need no transpose.
- Engines consume both layouts. Serendipity reads input-major (an outer loop over 2H inputs and an inner loop over 8 buckets, then re-slices per bucket in memory): `NNUE.java:89-97`. Akimbo stores bucket-major (`output_weights: [[Accumulator; 2]; OUTPUT_BUCKETS]`, commit 3941ed13). Stormphrax indexes `weightOffset = bucket * kL1Size * 2` with the opponent half at `kL1Size + weightOffset + inputIdx` (`src/eval/nnue/arch/singlelayer.h:79-80, 92, 105`). Any reader must be matched to the save-format that wrote the file.

### 2.4 Example inference code (verified)

- Single output, SCReLU: `examples/simple.rs:113-211` (accumulator struct with 64-byte alignment, `screlu`, `evaluate`, add/remove feature). It is the scalar reference quoted in 1.1. The load is a `transmute` of the `quantised.bin` bytes into the `#[repr(C)]` struct (commented lines 115-120), so the byte layout of `quantised.bin` is exactly the struct field order: feature weights (768 columns of H), feature bias (H), output weights (2H), output bias (1).
- Output buckets: no inference code exists in the examples for buckets. `examples/progression/2_output_buckets.rs` is training only; the in-tree bucket inference is not provided at this revision. The engines in section 3 are the references.

### 2.5 `round` and `quantise` in the saved format (verified)

- `SavedFormat::id("l0w").round().quantise::<i16>(255)`, `l0b` likewise at 255, `l1w` at 64 (QB), `l1b` at 255 * 64 (`examples/simple.rs:34-39`).
- `quantise::<T>(m)` multiplies the float by m; without `round()` it truncates toward zero, with `round()` it uses `f64::round` (`docs/4-saved-networks.md:53-59`, `crates/trainer/src/model/weights.rs:221-232, 290-292, 311-317`). The order of `.round()` and `.quantise()` does not matter (docs line 65).

### 2.6 Weight clipping defaults (verified)

AdamW defaults: `decay: 0.01, beta1: 0.9, beta2: 0.999, min_weight: -1.98, max_weight: 1.98` (`crates/trainer/src/optimiser/adam.rs:27-31`), applied as `.max(min_weight).min(max_weight)` after every update (line 61). `examples/simple.rs:29` states "the default AdamW params include clipping to range [-1.98, 1.98]". The clip applies to every weight tensor, so the feature weights and biases are bounded by 1.98 * 255 = 504.9, and the output weights by 1.98 * 64 = 126.72 (saved 127). The output bias is bounded by 1.98 * 16,320 = 32,313.6, which fits int16.

## 3. Output-bucket selection in real engines

### 3.1 The bucket is a function of the position being evaluated (verified in four engines)

- Serendipity: `NNUE.java:35` defines `DIVISOR = (32 + OUTPUT_BUCKETS - 1) / OUTPUT_BUCKETS`, lines 109-112 `return (Long.bitCount(board.getBitboard()) - 2) / DIVISOR;`, and `evaluate(Board board, ...)` at lines 114-120 calls `chooseOutputBucket(board)` and then `INFERENCE.forward(accumulators.refreshAndGet(board), board.getSideToMove(), network.L2Weights[chosenBucket], network.outputBiases[chosenBucket])`.
- Viridithas: `src/nnue/network.rs:136-141`: `const DIVISOR: usize = usize::div_ceil(32, OUTPUT_BUCKETS); (pos.state.bbs.occupied().count() as usize - 2) / DIVISOR`, with `OUTPUT_BUCKETS = 8` (line 118). It is called with the board at line 1796.
- Stormphrax: `src/eval/nnue/output.h:51-54` `getBucket(const Position& pos) { return (pos.occ().popcount() - 2) / kDiv; }`, called inside `PerspectiveNetwork::propagate(const Position& pos, ...)` (`src/eval/nnue/network.h:47`) and reached from `evaluateNetwork(..., const Position& pos, Color stm)` (`src/eval/nnue_state.cpp:396-438`). `MaterialCount<8>` is the configured bucketing (`src/eval/arch.h:69`).
- Akimbo: `Network::out(boys, opps, occ)` computes `(occ.count_ones() - 2) as usize / 4` at the call (commit 3941ed13 diff).
- Stockfish uses a different, richer layer-stack selector computed from the position in `Network::layer_stack(const Position& pos)` (`src/nnue/network.cpp:122-140`), whose piece-count part is `(pos.count<ALL_PIECES>() - 1) / 4` (line 124). It is called from `evaluate` with the position being evaluated (lines 142-157). It is not bullet's formula (it subtracts 1, not 2, and has further selector terms), so it is listed only as a design reference that also selects from the evaluated position.

### 3.2 Consequences (derived)

- The bucket only selects which output weights the final dot product uses. The feature-transformer accumulator does not depend on it, so a capture needs no incremental bucket state: the bucket is recomputed from the current occupancy popcount at evaluation time, one `popcount` per evaluation.
- Capture: occupancy drops by one, so the bucket can step down at the boundaries (a position with 6, 10, 14, 18, 22, 26 or 30 pieces falls to the previous bucket after a capture). The next evaluation reads the new position's own popcount, so there is no transition logic.
- En passant: the captured pawn is not on the destination square, but it is removed from the occupancy, so a popcount of the post-move board is correct. A hazard exists only for an implementation that derives the piece count incrementally from the destination square (inference; none of the cited engines do this).
- Promotion: a pawn is replaced by a piece, so the count is unchanged; the bucket does not change. Castling and null moves also leave the count unchanged.
- Evaluated position versus parent accumulator: the accumulator may be lazily updated from an older ancestor (Stormphrax, Serendipity refresh paths), but the bucket must always come from the position being evaluated, which is what all four engines pass (`pos` or `board` argument). A cached evaluation keyed by the position hash is consistent because the bucket is a pure function of the position.
- The minimum occupancy is 2 (two kings), so `count - 2` is never negative on legal positions. In a signed language like Java there is no unsigned wrap, but a position with a corrupt board would produce a negative index, so a bounds check or assertion on the index is needed in debug builds (inference).
- Training consistency: bullet buckets the training position by its own occupancy (section 2.2), so the engine formula must be identical to be consistent with training: `(popcount(occupied) - 2) / 4` for N=8.

## 4. Java Vector API on JDK 21: multiply and multiply-add

### 4.1 No public pmaddwd equivalent (verified)

- The JDK 21 `VectorOperators` source (`src/jdk.incubator.vector/share/classes/jdk/incubator/vector/VectorOperators.java` at tag jdk-21.0.5-ga) defines conversions `S2I` (line 714) and `ZERO_EXTEND_S2I` (line 734) and the binary operators `ADD`, `SUB`, `MUL`, `MIN`, `MAX`, shifts, bitwise operations, `FMA` and transcendental functions. A case-insensitive search for `mulhi`, `madd`, `dot` and `multiply-add` finds nothing relevant (the only hit for "dot" is an unrelated string at lines 898-905). The JDK 21.0.9 javadoc mirror lists the same set of constants (no `MULHI`, no multiply-add, no dot product). The same search of the main-branch source at the time of the check also found none.
- `ShortVector.mul` is a lane-wise short multiply keeping the low 16 bits. HotSpot lowers `MulVS` on x86 to `pmullw` / `vpmullw` (`src/hotspot/cpu/x86/x86.ad:5723-5739`, `instruct vmulS` and `vmulS_reg`).
- The hardware instruction exists in the compiler, but it is reachable only from the C2 SuperWord auto-vectoriser, not from the Vector API. `x86.ad:8721-8735` lowers `MulAddVS2VI` to `pmaddwd` / `vpmaddwd`; `src/hotspot/share/opto/vectornode.cpp:258-259` maps the scalar `Op_MulAddS2I` to `Op_MulAddVS2VI`; and `src/hotspot/share/opto/vectorIntrinsics.cpp` (the file that implements the Vector API intrinsics) contains no reference to `MulAddVS2VI`. The jtreg test `test/hotspot/jtreg/compiler/loopopts/superword/Vec_MulAddS2I.java` (bug 8214751) shows the scalar loop shape that C2 recognises:

```
out[i] += ((in1[2*i] * in2[2*i]) + (in1[2*i+1] * in2[2*i+1]));
```

  with `short[]` inputs and an `int[]` output. This is auto-vectorisation of plain Java code, with no API guarantee. Whether the SCReLU dot product, which is a reduction rather than an element-wise `out[i] +=`, matches the recognised shape in a way that C2 vectorises was not tested and is not claimed.

### 4.2 What Serendipity does instead (verified)

`SIMDInference.java:34-82` (species `ShortVector.SPECIES_PREFERRED`, loop bound `loopBound(HIDDEN_SIZE)`):

```
usInputs = usInputs.max(ShortVector.zero(SHORT_SPECIES)).min(ShortVector.broadcast(SHORT_SPECIES, NNUE.QA));
ShortVector usWeightedTerms = usInputs.mul(usWeights);
Vector<Integer> usInputsLo = usInputs.convert(S2I, 0);
Vector<Integer> usInputsHi = usInputs.convert(S2I, 1);
Vector<Integer> usWeightedTermsLo = usWeightedTerms.convert(S2I, 0);
Vector<Integer> usWeightedTermsHi = usWeightedTerms.convert(S2I, 1);
sum = sum.add(usInputsLo.mul(usWeightedTermsLo)).add(usInputsHi.mul(usWeightedTermsHi)) ... (same for the opponent half)
int eval = sum.reduceLanes(VectorOperators.ADD);
eval /= NNUE.QA; eval += bias; eval *= NNUE.SCALE; eval /= NNUE.QA * NNUE.QB;
```

(lines 52-73 and 75-79). This is the "(v*w) in int16, then widen both and multiply by v in int32" form of section 1: one 16-bit `mul`, then `convert(S2I, 0/1)` to widen the activation and the product into two int vectors each, then 32-bit lane multiplies and adds into an int accumulator, with a single `reduceLanes` at the end. It uses a 32-bit accumulator for all 3,072 terms at H=1536. The scalar reference is a 65,536-entry int lookup table of `screlu` and the same division order (`ScalarInference.java:26-60`).

The per-iteration cost compared with the x86 sequence (`mullo`, `madd`, `add`) is more instructions: eight widening conversions, four 32-bit multiplies and four adds per iteration (two perspectives times two halves) instead of two `mullo`, two `madd` and two adds. The 32-bit multiplies lower to `pmulld`, which is generally a heavier instruction than `pmaddwd`. This cost comparison is inference from the instruction mix and was not measured.

The (v*w) in int16 step is only correct for |w| <= 128 (section 1.2). Serendipity's nets come from a bullet-style pipeline with the default clip, so this is satisfied there, but no check for it was found in its loader (`NNUE.java:67-107`; not verified beyond reading the loader).

### 4.3 Other options (inference, not verified in a source)

- Widen first and multiply in int lanes only: this is a pure Vector API path, at the cost of twice the lanes and no 16-bit multiply.
- Emulate `madd` on int lanes by reinterpreting a short vector pair as int lanes and computing `(a << 16 >> 16) * (b << 16 >> 16) + (a >> 16) * (b >> 16)` with `LSHL`, `ASHR`, `MUL`, `ADD`. This needs five or six int operations per output lane pair and has not been measured.
- Relying on C2 auto-vectorisation of a scalar loop of the shape in 4.1, which is fragile (depends on loop shape, unroll limits and the CPU) and cannot be guaranteed by the API.

All of these need a measurement on the target JVM before being chosen.

## 5. Published Elo evidence (engine commit messages)

Only commit messages with an embedded test result and a link are counted. None of the figures below transfers to Vex: different engine, different data, different nets, different time control, and in each case the network was retrained together with the architectural change, so the figure is the effect of the whole package, not of the one change.

| Change | Engine and commit | Test result in the commit message | Confounds visible in the diff |
|---|---|---|---|
| CReLU to SCReLU | Akimbo, commit 378010bc591f7126264fd1a4b4dffbafc45f3e8b, "SCReLU Net (#170)", 2023-11-15 | ELO 30.58 +- 9.95 (95%), SPRT 8.0+0.08s, Threads=1, Hash=32MB, LLR 2.89 (-2.25, 2.89) [0.00, 3.00], 2848 games (W 987 L 737 D 1124), run on https://chess.swehosting.se/test/4709/ | The same commit changes `HIDDEN` from 512 to 768, changes the activation from `x.clamp(0, QA)` to its square, and replaces the net file. Width and SCReLU are not separated. 8 output buckets are present before and after. |
| 1 to 8 output buckets | Akimbo, commit 3941ed1360e809f4d24898e8aef0854fe9cedaa6, "Output Buckets (#155)", 2023-10-14 | ELO 19.76 +- 9.81 (95%), SPRT 8.0+0.08s, Threads=1, Hash=32MB, LLR 2.93 (-2.25, 2.89) [0.00, 5.00], 2816 games (W 901 L 741 D 1174), https://chess.swehosting.se/test/4310/ | H=512, CReLU, bucket `(occ.count_ones() - 2) / 4`. The net file is replaced, so the net was retrained with the buckets. |
| 8 output buckets back to 1 output plus material scaling | Akimbo, commit 98ccad42f3b2e9e2d20707c4014313d8beced04b, "Replace Output Buckets with Material Scaling (#185)", 2024-01-02 | ELO 4.34 +- 3.12 (95%), SPRT 8.0+0.08s, Threads=1, Hash=32MB, LLR 2.90 (-2.25, 2.89) [0.00, 3.00], 24,720 games, https://chess.swehosting.se/test/5224/ | `QA` is 181 after the change, `search.rs` and `position.rs` change, and the net is replaced. The comparison is between a bucketed net and a single-output net with a search-side material scaling term, not between a bucketed and an unbucketed net alone. |

Reading the three together (inference): in the one engine that published all three tests, 8 buckets gained roughly +20 Elo in the first test and were later replaced by single-output plus material scaling at no loss (+4 Elo for the replacement, with other changes). That is consistent with the bucketing gain being obtainable by other means, but it does not show it, and it does not establish anything about H=256.

Two further commit messages were checked and give no figure:

- Viridithas commit fe2096558ee1d62739bd6305898e4e7408d7e774, "SCReLU activation + net-v49 (#19)", 2023-04-03: the message lists "add preliminary screlu implementation", "factor out activation functions" and "net-v49" with no Elo or test link.
- Stormphrax commit dd748d82da416953e28f026345c9c3d977fef6e7, "replace material scaling with output buckets (#49)", 2023-11-18, and commit 03288f7fe0a69a0a8f44c0709aa18aa632b9f7a3, "output bucket support + small nnue refactor": the messages carry only a bench count.

No published result was found for either change at H=256, and none that isolates the activation from the net width or from retraining. The cited tests are SPRTs with Elo bounds [0, 3] and [0, 5], played at 8 seconds plus 0.08 seconds per move on one thread, a time control far shorter than the one the Vex plan would use.

## 6. Not verified or open

- Alexandria's, Obsidian's and other engines' bucket code was not read (the Alexandria lookup returned no matching file). Four engines plus Stockfish are cited.
- The bullet `raw.bin` and `quantised.bin` layouts were read from source and docs, not from an actual checkpoint file. A first conversion or loader for a bucketed network should be checked against a real checkpoint (for example by recomputing one evaluation in float from `raw.bin` and in integers from `quantised.bin`).
- The actual maximum |w| and the per-bucket sum of |w| of any existing Vex H=256 checkpoint, and whether it was trained with the 1.98 clip, were not measured. Section 1.3's export-time check was not run.
- The int16 `mul` of a clipped activation and weight, and the int32 sums, were not run in the Vex runtime. All numbers in section 1 are arithmetic from the definitions.
- Whether C2 auto-vectorises a SCReLU reduction loop into `pmaddwd` was not tested. The auto-vectorisation fact in 4.1 is for the `out[i] +=` pattern in the cited test only.
- The cost comparison of the Serendipity-style widening sequence against `madd` is an instruction-mix argument, not a measurement. No Java engine was found that reports a different workaround or a benchmark for it.
- The Elo figures are from commit messages and a linked public test page that was not opened; the numbers quoted are the ones in the messages.
- The JDK sources were read at tag jdk-21.0.5-ga, and the javadoc constant list from the 21.0.9 mirror. The JDK used by the Vex runtime was not checked against them.
- Stockfish's layer-stack selector is shown only for its piece-count term. Its other terms (queens, pawn layout, officers) were read but are not relevant to this comparison.
