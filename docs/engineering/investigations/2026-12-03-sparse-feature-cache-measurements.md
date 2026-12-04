# The sparse feature cache for train(): CPU and CUDA measurements (2026-12-03)

Issue #358. `FeatureCache` encodes every training position once, keeps the active feature indices and the label, and lets `train()` build each batch from the cache instead of parsing FENs again. It is opt-in (`train(..., feature_cache=cache)`), so the default path is unchanged. This note records what it costs and what it buys, and what is and is not claimed about equivalence.

## What was measured

100,000 rows of `stage1-lichess-100k-mover-relative-v2`, the 768 to 256 x 2 to 1 net with QA 127, QB 64, K 2.773456, Adam at 0.01, seed 42, about 400,000 samples per run (so about four passes over the rows), one process per run, one run at a time. Each run starts with a 20 step warm-up on a throwaway checkpoint that absorbs CUDA initialisation and first-use kernels, and a CUDA run synchronises the device before it stops the clock. Batch size 256 is the recipe of the existing experiments. 1,024 and 4,096 are throughput probes only. The host is an 8 core Ryzen 7 7700X under WSL2 with an RTX 4060 (driver 621.47, torch 2.13.0 with CUDA 13.0). An unrelated Python test run was using about 20 percent of one core and some of the GPU memory, so the figures carry that noise.

The CPU path is the code in this branch. The CUDA path needs a `device` argument that is not part of this change: the CUDA rows were measured on a temporary integration branch that combines this cache with the CUDA training path of the NNUE research branch (not for merge). They are here as evidence for that later integration, not as something this change delivers.

## Throughput, memory and construction cost

Samples per second of the timed run. "Amortized" divides the samples by the training time plus the cache build time (1.4 s for 100,000 rows, 11.27 MB, the same on both devices), which is what a run that builds the cache once actually sees.

| device | batch | uncached | cached | speedup | cached, amortized | amortized speedup |
|---|---|---|---|---|---|---|
| CPU | 256 | 38,856 | 132,456 | 3.41x | 89,257 | 2.30x |
| CPU | 1,024 | 44,422 | 187,067 | 4.21x | 112,180 | 2.53x |
| CPU | 4,096 | 49,832 | 249,426 | 5.01x | 130,695 | 2.62x |
| CUDA | 256 | 37,434 | 106,714 | 2.85x | 77,645 | 2.07x |
| CUDA | 1,024 | 50,289 | 349,604 | 6.95x | 157,228 | 3.13x |
| CUDA | 4,096 | 58,423 | 685,590 | 11.73x | 202,710 | 3.47x |

Memory: peak resident set 814 to 855 MB uncached and 829 to 867 MB cached on the CPU (the cache adds 11 to 15 MB), 1,290 to 1,302 MB and 1,326 to 1,335 MB on CUDA. Peak CUDA memory allocated is 23 to 48 MB for both modes at the three batch sizes.

At batch 256 the CUDA run is slower than the CPU run (106,714 against 132,456 samples per second cached) on this card under WSL2. I did not look into why. The GPU only pays at larger batches, which would be a different recipe. The cache speeds training up on both devices and more so at larger batches. The uncached rate barely moves with the batch size (38,856 to 49,832 on the CPU), so the growth comes from the cached step, where a fixed cost per step is spread over more samples; I did not measure that split.

The construction cost is paid once per run and was 1.4 s here for 100,000 rows. Against the 10.3 s of an uncached batch 256 run at about 400,000 samples that is about 14 percent, which is why the amortized speedup (2.30x) is smaller than the training-only one (3.41x). It would be a smaller share on longer runs, and a run of a single pass over the rows would see less of the benefit than the amortized column shows. The held-out evaluation inside `train()` does not use the cache, so a run with held-out evaluation gains less than this table; I did not measure that.

## Equivalence

The contract differs by device, and only what was checked is claimed.

- CPU: every cached run is bit for bit identical to the uncached run with the same seed. At batch 256, 1,024 and 4,096 (four passes each) the final weights are equal in every tensor (max absolute difference 0.0) and the per-step loss history is identical (1,562, 390 and 97 steps). The committed `trainer/scripts/measure_feature_cache.py` reproduces this: run it once per mode with the same arguments and compare `losses_sha256` and `state_sha256`. The unit tests pin the same property on small inputs, including a 200 row, 32 wide, batch 64 case with a WDL blend and a mate weight, the auxiliary WDL head, and a WDL-only run. Identity at the 100,000 row batch sizes is therefore an observation from that script, not something the test suite enforces.
- Labels: the cache stores the WDL and mate arrays at build time, so its identity digest covers each record's FEN, WDL value and mate-label presence, and `verify_records()` refuses the same positions with different labels. The centipawn target is not stored, is read from the records on every run, and is not part of the identity. A first version hashed only the FENs, and the review of this PR found that it accepted a cache built with different WDL labels and trained with them silently ignored; it is fixed and tested.
- CUDA: in this measurement each cached run was also identical to the uncached run on the same device (max absolute difference 0.0, identical loss history, at all three batch sizes). That is one observation per pair on one GPU and one driver, so it is evidence and not a guarantee: CUDA kernels are not generally bit-reproducible across runs, driver versions or devices, and a later integration should test the CUDA path with a tolerance and treat bit identity as a bonus.
- Across devices: no claim. The CPU and CUDA final weights of the same uncached run differ (max absolute difference 0.75 at batch 256 after 1,562 steps), as expected from different summation orders, and the final losses differ in the third digit at batch 256 (0.050777 on the CPU, 0.050730 on CUDA).

## Reproduction

`python scripts/measure_feature_cache.py MODE DATASET_DIR OUT_JSON ROWS STEPS BATCH` (from `trainer/`) runs one CPU mode with a 20 step warm-up and writes throughput, memory and the two digests. A rerun of it at the three batch sizes gave 36,373 to 119,539 samples per second at batch 256, 45,616 to 186,768 at 1,024 and 48,531 to 240,067 at 4,096, with equal digests each time (these runs shared the host with the NNUE seed runs, so they sit a little below the table). The device and batch size sweep script behind the CUDA rows is not in this change, because it needs the `device` argument.
