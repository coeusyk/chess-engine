package coeusyk.game.chess.tuner;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * Entry point for the Texel tuning pipeline.
 *
 * <p>Usage:
 * <pre>
 *   java -jar engine-tuner.jar &lt;dataset&gt; [maxPositions] [maxIterations] [--optimizer adam|coordinate|lbfgs] [--freeze-k]
 * </pre>
 *
 * <ul>
 *   <li>{@code dataset}           — path to the EPD / annotated-FEN file</li>
 *   <li>{@code maxPositions}      — optional: cap on positions loaded (default: all)</li>
 *   <li>{@code maxIterations}     — optional: optimizer iteration cap
 *                                   (default: optimizer-specific DEFAULT_MAX_ITERATIONS)</li>
 *   <li>{@code --optimizer adam|coordinate|lbfgs} — optional: choose optimizer (default: adam).
 *                                   {@code lbfgs} uses limited-memory BFGS with m=10 history pairs
 *                                   and gradient norm convergence (Issue #137).</li>
 *   <li>{@code --freeze-k}          — optional: disable K recalibration after each pass
 *                                   (default: enabled; K is always fitted on the val split only)</li>
 *   <li>{@code --coverage-audit}   — compute Fisher diagonal, print starved parameters, exit</li>
 * </ul>
 *
 * <p>Output is written to {@code tuned_params.txt} in the working directory.
 * Copy values from that file manually into the engine-core source constants.
 * Never inject tuned parameters at runtime into the live Evaluator.
 */
public final class TunerMain {

    private static final Logger LOG = LoggerFactory.getLogger(TunerMain.class);

    /**
     * TEMPO-anchored Fisher threshold for coverage audit (A-2).
     * Defined as TEMPO_FISHER / 10 = 1.753763e-7 / 10.
     * Params below this threshold have less than 10% of the sensitivity of a term
     * that fires every position — treated as STARVED.
     * Params with PARAM_MIN == PARAM_MAX are intentionally fixed and reported as LOCKED,
     * never STARVED, regardless of their Fisher value.
     */
    static final double COVERAGE_STARVED_THRESHOLD = 1.753763e-8;

    private TunerMain() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 1) {
        LOG.error("Usage: engine-tuner <dataset> [maxPositions] [maxIterations] [--optimizer adam|coordinate|lbfgs] [--param-group material|pst|pawn-structure|king-safety|mobility|scalars] [--corpus-format csv|epd] [--freeze-k] [--k <value>] [--freeze-params] [--corpus <csv>] [--coverage-audit] [--balanced-corpus]");
            System.exit(1);
        }

        Path   datasetPath    = Paths.get(args[0]);
        int    maxPositions   = Integer.MAX_VALUE;
        int    maxIters       = -1; // sentinel: use optimizer default
        String optimizer      = "adam";
        boolean recalibrateK  = true;
        boolean freezeK       = false; // --freeze-k:      Phase B — keep K fixed during Adam
        boolean freezeParams  = false; // --freeze-params: Phase A — calibrate K only, skip optimizer
        double  initialK      = Double.NaN; // --k <value>: supply K directly, skipping KFinder
        boolean coverageAudit = false;
        Path   corpusPath     = null;  // #130: optional Stockfish-annotated CSV
        String corpusFormat   = "auto"; // #140: "auto", "csv", "epd"
        String paramGroup     = null;  // --param-group: restrict optimizer to one parameter group
        List<String> freezeParamTokens = new ArrayList<>(); // --freeze-param: freeze specific params
        Path   augmentPath    = null;  // --augment-corpus: EPD appended to train only after split
        Path   outDir         = Paths.get("."); // --out-dir: separate output directory
        boolean skipSmoke      = false; // --skip-smoke
        boolean balancedCorpus  = false; // --balanced-corpus: augment EPD corpus with color-flipped copies
        int smokeGames         = 100;  // --smoke-games N
        int smokeDepth         = 3;    // --smoke-depth N
        double trainFrac       = 0.80; // --train-frac
        double valFrac         = 0.10; // --val-frac
        long   splitSeed       = 42L;  // --split-seed

        // Parse remaining positional args and named flags
        for (int i = 1; i < args.length; i++) {
            if ("--optimizer".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--optimizer requires a value: adam|coordinate");
                    System.exit(1);
                }
                optimizer = args[++i].toLowerCase();
                if (!"adam".equals(optimizer) && !"coordinate".equals(optimizer) && !"lbfgs".equals(optimizer)) {
                    LOG.error("Unknown optimizer: {} (valid: adam, coordinate, lbfgs)", optimizer);
                    System.exit(1);
                }
            } else if ("--freeze-k".equals(args[i])) {
                freezeK = true;
                recalibrateK = false;
            } else if ("--k".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--k requires a numeric value, e.g. --k 1.145");
                    System.exit(1);
                }
                initialK = Double.parseDouble(args[++i]);
                if (initialK <= 0) {
                    LOG.error("--k value must be positive, got: {}", initialK);
                    System.exit(1);
                }
            } else if ("--freeze-params".equals(args[i])) {
                freezeParams = true;
            } else if ("--coverage-audit".equals(args[i])) {
                coverageAudit = true;
            } else if ("--param-group".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--param-group requires a value: material|pst|pawn-structure|king-safety|mobility|scalars");
                    System.exit(1);
                }
                paramGroup = args[++i];
                // Validate early so the user gets a clear error message before loading data.
                try {
                    EvalParams.buildGroupMask(paramGroup);
                } catch (IllegalArgumentException e) {
                    LOG.error("--param-group: {}", e.getMessage());
                    System.exit(1);
                }
            } else if ("--corpus-format".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--corpus-format requires a value: csv|epd");
                    System.exit(1);
                }
                corpusFormat = args[++i].toLowerCase();
                if (!"csv".equals(corpusFormat) && !"epd".equals(corpusFormat)) {
                    LOG.error("Unknown corpus format: {} (valid: csv, epd)", corpusFormat);
                    System.exit(1);
                }
            } else if ("--corpus".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--corpus requires a path argument: --corpus <csv_path>");
                    System.exit(1);
                }
                corpusPath = Paths.get(args[++i]);
                if (!corpusPath.toFile().exists()) {
                    LOG.error("--corpus file not found: {}", corpusPath.toAbsolutePath());
                    System.exit(1);
                }
            } else if ("--freeze-param".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--freeze-param requires comma-separated parameter names or indices");
                    System.exit(1);
                }
                for (String tok : args[++i].split(",")) {
                    if (!tok.isBlank()) freezeParamTokens.add(tok.trim());
                }
            } else if ("--augment-corpus".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--augment-corpus requires a path argument");
                    System.exit(1);
                }
                augmentPath = Paths.get(args[++i]);
                if (!augmentPath.toFile().exists()) {
                    LOG.error("--augment-corpus file not found: {}", augmentPath.toAbsolutePath());
                    System.exit(1);
                }
            } else if ("--out-dir".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--out-dir requires a directory path");
                    System.exit(1);
                }
                outDir = Paths.get(args[++i]);
            } else if ("--balanced-corpus".equals(args[i])) {
                balancedCorpus = true;
            } else if ("--skip-smoke".equals(args[i])) {
                skipSmoke = true;
            } else if ("--skip-sanity".equals(args[i]) || "--skip-convergence".equals(args[i])) {
                LOG.warn("[TunerMain] {} is no longer supported — convergence and sanity checks are mandatory.", args[i]);
            } else if ("--train-frac".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--train-frac requires a numeric value"); System.exit(1); }
                trainFrac = Double.parseDouble(args[++i]);
            } else if ("--val-frac".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--val-frac requires a numeric value"); System.exit(1); }
                valFrac = Double.parseDouble(args[++i]);
            } else if ("--split-seed".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--split-seed requires a numeric value"); System.exit(1); }
                splitSeed = Long.parseLong(args[++i]);
            } else if ("--smoke-games".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--smoke-games requires a numeric value");
                    System.exit(1);
                }
                smokeGames = Integer.parseInt(args[++i]);
            } else if ("--smoke-depth".equals(args[i])) {
                if (i + 1 >= args.length) {
                    LOG.error("--smoke-depth requires a numeric value");
                    System.exit(1);
                }
                smokeDepth = Integer.parseInt(args[++i]);
            } else if (maxPositions == Integer.MAX_VALUE) {
                maxPositions = Integer.parseInt(args[i]);
            } else if (maxIters == -1) {
                maxIters = Integer.parseInt(args[i]);
            }
        }

        // Apply optimizer-specific defaults for maxIters
        if (maxIters == -1) {
            if ("coordinate".equals(optimizer)) {
                maxIters = CoordinateDescent.DEFAULT_MAX_ITERATIONS;
            } else {
                maxIters = GradientDescent.DEFAULT_MAX_ITERATIONS;
            }
        }

        LOG.info("[TunerMain] Dataset:       {}", datasetPath.toAbsolutePath());
        LOG.info("[TunerMain] Max positions: {}",
                maxPositions == Integer.MAX_VALUE ? "all" : String.format("%,d", maxPositions));
        LOG.info("[TunerMain] Max iters:     {}", maxIters);
        LOG.info("[TunerMain] Optimizer:     {}", optimizer);
        LOG.info("[TunerMain] Recalibrate K: {}", recalibrateK ? "yes" : "no (--freeze-k)");
        LOG.info("[TunerMain] Freeze K:      {}", freezeK      ? "yes (--freeze-k, Phase B)"      : "no");
        LOG.info("[TunerMain] Freeze params: {}", freezeParams ? "yes (--freeze-params, Phase A)"  : "no");
        LOG.info("[TunerMain] Coverage audit: {}", coverageAudit ? "yes (will exit after audit)" : "no");
        LOG.info("[TunerMain] Corpus format: {}", corpusFormat);
        LOG.info("[TunerMain] Balanced corpus: {}", balancedCorpus ? "yes (--balanced-corpus)" : "no");
        LOG.info("[TunerMain] Param group:   {}", paramGroup != null ? paramGroup : "all (no mask)");
        if (corpusPath != null) {
            LOG.info("[TunerMain] Corpus CSV:    {} (overrides dataset for training data)", corpusPath.toAbsolutePath());
        }

        // --- Load positions (streaming with early stop at maxPositions) ---
        Instant loadStart = Instant.now();
        List<LabelledPosition> positions;
        if ("epd".equals(corpusFormat)) {
            // #140: load quiet-labeled.epd-compatible file with in-check and material filters
            positions = balancedCorpus
                    ? PositionLoader.loadBalanced(datasetPath, maxPositions)
                    : PositionLoader.loadEpd(datasetPath, maxPositions);
        } else if ("csv".equals(corpusFormat) || corpusPath != null) {
            // #130: load Stockfish-annotated CSV; sf_cp converted to pseudo-WDL via sigmoid(cp/340)
            Path src = (corpusPath != null) ? corpusPath : datasetPath;
            positions = PositionLoader.loadCsv(src, maxPositions);
        } else {
            positions = PositionLoader.load(datasetPath, maxPositions);
        }
        long loadMs = Duration.between(loadStart, Instant.now()).toMillis();
        LOG.info(String.format("[TunerMain] Loaded %,d positions in %,d ms", positions.size(), loadMs));

        // --- Corpus fingerprint (fast: first 1000 FENs, SHA-256) ---
        String fingerprint = computeCorpusFingerprint(positions);
        LOG.info("[TunerMain] Corpus fingerprint: {}", fingerprint);

        Files.createDirectories(outDir);
        String primarySha256 = computeFileSha256(datasetPath);
        LOG.info("[TunerMain] Primary SHA-256: {}", primarySha256);

        // --- Train / Val / Test split (frozen held-out sets from primary corpus) ---
        LOG.info(String.format(java.util.Locale.ROOT,
                "[TunerMain] Splitting corpus: train=%.0f%% val=%.0f%% test=%.0f%% seed=%d",
                trainFrac * 100.0, valFrac * 100.0, (1.0 - trainFrac - valFrac) * 100.0, splitSeed));
        CorpusPartition partition = PositionLoader.split(positions, trainFrac, valFrac, splitSeed);
        String augmentSha256 = null;
        PositionLoader.AugmentResult augmentResult = null;
        if (augmentPath != null) {
            augmentSha256 = computeFileSha256(augmentPath);
            List<LabelledPosition> augPositions = balancedCorpus
                    ? PositionLoader.loadBalanced(augmentPath, Integer.MAX_VALUE)
                    : PositionLoader.loadEpd(augmentPath, Integer.MAX_VALUE);
            augmentResult = PositionLoader.augmentTrainOnly(partition, augPositions);
            partition = augmentResult.partition();
            LOG.info("[TunerMain] Augmented train-only from {} (sha256={}): kept={}, droppedHeldOut={}, droppedTrainDup={}",
                    augmentPath.toAbsolutePath(), augmentSha256,
                    augmentResult.kept(), augmentResult.droppedHeldOut(), augmentResult.droppedTrainDup());
        }
        LOG.info("[TunerMain] Partition sizes — train: {}, val: {}, test: {}",
                partition.train().size(), partition.val().size(), partition.test().size());

        // --- Extract initial parameters from hardcoded engine constants ---
        double[] params = EvalParams.extractFromCurrentEval();
        LOG.info("[TunerMain] Parameter count: {}", params.length);
        boolean[] groupMask = buildEffectiveGroupMask(paramGroup, freezeParamTokens);

        // --- Precompute feature vectors: train partition for the optimiser, val for K, test for held-out eval ---
        LOG.info("[TunerMain] Building precomputed feature vectors...");
        Instant featStart = Instant.now();
        TuningData data = TuningData.of(partition);
        List<PositionFeatures> features = data.trainFeatures();
        List<PositionFeatures> trainFeatures = data.trainFeatures();
        List<PositionFeatures> valFeatures = data.valFeatures();
        List<PositionFeatures> testFeatures = partition.test().isEmpty()
                ? java.util.Collections.emptyList()
                : PositionFeatures.buildList(partition.test());
        long featMs = Duration.between(featStart, Instant.now()).toMillis();
        LOG.info(String.format("[TunerMain] Feature vectors built in %,d ms", featMs));
        LOG.info("[TunerMain] Feature split — train: {} | val (K-only): {} | test (held-out): {}",
                trainFeatures.size(), valFeatures.size(), testFeatures.size());

        // --- Find optimal K using val features only (never training data) ---
        double k;
        if (!Double.isNaN(initialK)) {
            k = initialK;
            LOG.info("[TunerMain] K supplied via --k: {}", k);
        } else {
            LOG.info("[TunerMain] Finding optimal K (on val features)...");
            k = KFinder.findKFromFeatures(valFeatures, params);
        }

        // --- Coverage audit: compute Fisher diagonal, report starved params, exit ---
        if (coverageAudit) {
            LOG.info("[CoverageAudit] Computing Fisher diagonal over {} positions...", features.size());
            double[] fisherDiag = GradientDescent.computeFisherDiagonal(features, params, k);
            long[]   activationCounts = GradientDescent.computeActivationCounts(features, EvalParams.TOTAL_PARAMS);
            Integer[] indices = new Integer[EvalParams.TOTAL_PARAMS];
            for (int i = 0; i < indices.length; i++) indices[i] = i;
            java.util.Arrays.sort(indices,
                    (a, b) -> Double.compare(fisherDiag[a], fisherDiag[b]));
            int starvedCount = 0;
            int lockedCount  = 0;
            System.out.printf("%-32s  %4s  %10s  %12s  %8s  %8s  %s%n",
                    "PARAMETER", "IDX", "FISHER", "ACTIVATIONS", "VALUE", "MIN", "STATUS");
            System.out.println("-".repeat(90));
            for (int idx : indices) {
                boolean locked  = !EvalParams.isActive(idx, groupMask);
                boolean starved = !locked && fisherDiag[idx] < COVERAGE_STARVED_THRESHOLD;
                if (locked)  lockedCount++;
                if (starved) starvedCount++;
                String statusLabel = locked ? "*** LOCKED ***" : starved ? "*** STARVED ***" : "ok";
                System.out.printf("%-32s  %4d  %10.3e  %12d  %8.1f  %8.1f  %s%n",
                        EvalParams.getParamName(idx), idx, fisherDiag[idx],
                        activationCounts[idx], params[idx], EvalParams.PARAM_MIN[idx],
                        statusLabel);
            }
            System.out.println("-".repeat(90));
            LOG.info("[CoverageAudit] LOCKED parameters (inactive): {} / {}", lockedCount, EvalParams.TOTAL_PARAMS);
            LOG.info("[CoverageAudit] STARVED parameters (Fisher < {}): {} / {}",
                    String.format("%.3e", COVERAGE_STARVED_THRESHOLD), starvedCount, EvalParams.TOTAL_PARAMS - lockedCount);
            // Write CSV report file (A-1 acceptance criterion)
            Path reportPath = outDir.resolve("coverage-audit-report.csv");
            try {
                StringBuilder sb = new StringBuilder();
                sb.append("param_name,idx,fisher_diagonal,activation_count,value,min_value,max_value,status\n");
                for (int idx : indices) {
                    boolean locked  = !EvalParams.isActive(idx, groupMask);
                    boolean starved = !locked && fisherDiag[idx] < COVERAGE_STARVED_THRESHOLD;
                    String csvStatus = locked ? "LOCKED" : starved ? "STARVED" : "ok";
                    sb.append(EvalParams.getParamName(idx)).append(',')
                      .append(idx).append(',')
                      .append(String.format("%.6e", fisherDiag[idx])).append(',')
                      .append(activationCounts[idx]).append(',')
                      .append(String.format("%.1f", params[idx])).append(',')
                      .append(String.format("%.1f", EvalParams.PARAM_MIN[idx])).append(',')
                      .append(String.format("%.1f", EvalParams.PARAM_MAX[idx])).append(',')
                      .append(csvStatus).append('\n');
                }
                Files.writeString(reportPath, sb.toString());
                LOG.info("[CoverageAudit] Report written to: {}", reportPath.toAbsolutePath());
            } catch (java.io.IOException e) {
                LOG.warn("[CoverageAudit] Failed to write report file: {}", e.getMessage());
            }
            System.exit(0);
        }

        // --- Baseline MSE diagnostics at calibrated K ---
        double baselineTrainMse = TunerEvaluator.computeMseFromFeatures(trainFeatures, params, k);
        double baselineValMse   = TunerEvaluator.computeMseFromFeatures(valFeatures,   params, k);
        double baselineTestMse  = testFeatures.isEmpty()
                ? Double.NaN
                : TunerEvaluator.computeMseFromFeatures(testFeatures, params, k);
        LOG.info(String.format("[TunerMain] Baseline MSE (K=%.6f) — train: %.8f | val: %.8f | test: %.8f",
                k, baselineTrainMse, baselineValMse, baselineTestMse));

        // --- Phase A: --freeze-params — K calibrated, params untouched, optimizer skipped ---
        if (freezeParams) {
            LOG.info(String.format("[TunerMain] --freeze-params: Phase A complete. K = %.6f  (optimizer skipped)", k));
            LOG.info("[TunerMain] Re-run with --freeze-k to begin Phase B parameter tuning.");
            Path outputPath = outDir.resolve("tuned_params.txt");
            EvalParams.writeToFile(params, k, outputPath);
            LOG.info("[TunerMain] Initial parameters written to: {}  (K calibrated, params unchanged)",
                    outputPath.toAbsolutePath());
            return;
        }

        // --- Run chosen optimizer ---
        double[] tuned;
        TunerRunMetrics metrics = new TunerRunMetrics();
        LOG.info(String.format("[TunerMain] Running %s (K=%.6f, maxIters=%d)...", optimizer, k, maxIters));
        tuned = optimize(optimizer, data, params, k, maxIters, recalibrateK, groupMask, metrics);

        // Final K — fitted on val features only (or unchanged when --freeze-k is active)
        double finalK;
        if (recalibrateK) {
            LOG.info("[TunerMain] Computing final K (on val features)...");
            finalK = KFinder.findKFromFeatures(valFeatures, tuned);
        } else {
            finalK = k;
        }
        LOG.info(String.format("[TunerMain] Final K = %.6f", finalK));

        // --- Train / Val / Test MSE diagnostics ---
        double trainMse = TunerEvaluator.computeMseFromFeatures(trainFeatures, tuned, finalK);
        double valMse   = TunerEvaluator.computeMseFromFeatures(valFeatures,   tuned, finalK);
        double testMse  = testFeatures.isEmpty()
                ? Double.NaN
                : TunerEvaluator.computeMseFromFeatures(testFeatures, tuned, finalK);
        double msGap    = valMse - trainMse;
        LOG.info(String.format("[TunerMain] Final train MSE: %.8f  |  val MSE: %.8f  |  test MSE: %.8f  |  gap: %.8f",
                trainMse, valMse, testMse, msGap));
        if (msGap > 0.002) {
            LOG.warn(String.format("[TunerMain] WARN: possible overfitting — val MSE exceeds train MSE by %.8f", msGap));
        }

        // --- Post-run validation gate (uses held-out test partition for smoke test) ---
        TunerPostRunValidator.ValidatorConfig vConfig = new TunerPostRunValidator.ValidatorConfig(
                skipSmoke, smokeGames, smokeDepth, 0.30);
        TunerPostRunValidator.ValidationResult vResult =
                TunerPostRunValidator.validate(params, tuned, metrics, vConfig);

        // Always write the validation report and run provenance (pass or fail)
        Path reportPath = outDir.resolve("validator-report.txt");
        Files.writeString(reportPath, vResult.reportText());
        LOG.info("[TunerMain] Validation report written to: {}", reportPath.toAbsolutePath());
        Path provenancePath = outDir.resolve("run-provenance.txt");
        writeRunProvenance(provenancePath, datasetPath, primarySha256, augmentPath, augmentSha256,
                augmentResult, fingerprint, partition, trainFrac, valFrac, splitSeed,
                optimizer, maxIters, k, finalK, baselineTrainMse, baselineValMse, baselineTestMse,
                trainMse, valMse, testMse, groupMask, params, tuned, vResult.passed());

        // --- Write results (only on validation pass) ---
        Path outputPath = outDir.resolve("tuned_params.txt");
        if (vResult.passed()) {
            EvalParams.writeToFile(tuned, finalK, outputPath);
            // Append corpus fingerprint, split info, and MSE diagnostics to tuned_params.txt header
            appendFingerprintToOutput(outputPath, fingerprint, trainFrac, valFrac,
                    partition.train().size(), partition.val().size(), partition.test().size(),
                    trainMse, valMse);
            LOG.info("[TunerMain] Tuned parameters written to: {}", outputPath.toAbsolutePath());
            LOG.info("[TunerMain] Copy values manually from tuned_params.txt into engine-core source files.");
        } else {
            LOG.error("[TunerMain] Validation FAILED — tuned_params.txt NOT written. See validator-report.txt.");
            System.exit(2);
        }
    }

    // -----------------------------------------------------------------------
    // Corpus fingerprint helpers
    // -----------------------------------------------------------------------

    /**
     * Computes a fast corpus fingerprint: SHA-256 over the first 1000 FEN strings
     * concatenated with newline separators.
     *
     * @return hex-encoded SHA-256 digest (64 characters), or "unavailable" on error
     */
    static String computeCorpusFingerprint(List<LabelledPosition> positions) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            int limit = Math.min(1000, positions.size());
            for (int i = 0; i < limit; i++) {
                String fen = positions.get(i).pos().fen();
                md.update(fen.getBytes(java.nio.charset.StandardCharsets.UTF_8));
                md.update((byte) '\n');
            }
            byte[] digest = md.digest();
            StringBuilder sb = new StringBuilder(64);
            for (byte b : digest) sb.append(String.format("%02x", b));
            return sb.toString();
        } catch (Exception e) {
            return "unavailable";
        }
    }

    /**
     * What the optimisers may see. The train partition drives the objective and the val partition is used only
     * to calibrate K, for every optimiser. The test partition never enters.
     */
    record TuningData(List<LabelledPosition> trainPositions, List<LabelledPosition> valPositions,
                      List<PositionFeatures> trainFeatures, List<PositionFeatures> valFeatures) {
        static TuningData of(CorpusPartition partition) {
            if (partition.train().isEmpty() || partition.val().isEmpty()) {
                throw new IllegalArgumentException("train and val partitions must both be non-empty, got "
                        + partition.train().size() + " / " + partition.val().size());
            }
            return new TuningData(partition.train(), partition.val(),
                    PositionFeatures.buildList(partition.train()), PositionFeatures.buildList(partition.val()));
        }
    }

    /** Runs the chosen optimiser on {@code data}; the single place the CLI hands data to an optimiser. */
    static double[] optimize(String optimizer, TuningData data, double[] params, double k, int maxIters,
                             boolean recalibrateK, boolean[] groupMask, TunerRunMetrics metrics) {
        if ("adam".equals(optimizer)) {
            return GradientDescent.tuneWithFeatures(data.trainFeatures(), params, k, maxIters, recalibrateK,
                    groupMask, data.valFeatures(), metrics);
        } else if ("lbfgs".equals(optimizer)) {
            return GradientDescent.tuneWithFeaturesLBFGS(data.trainFeatures(), params, k, maxIters, recalibrateK,
                    groupMask, data.valFeatures(), metrics);
        }
        return CoordinateDescent.tune(data.trainPositions(), data.valPositions(), params, k, maxIters,
                recalibrateK, groupMask, metrics);
    }

    /** Prepends fingerprint, split metadata, and MSE diagnostics as comment lines in tuned_params.txt. */
    private static void appendFingerprintToOutput(Path outputPath, String fingerprint,
            double trainFrac, double valFrac,
            int nTrain, int nVal, int nTest,
            double trainMse, double valMse) {
        try {
            String existing = Files.readString(outputPath);
            String header = String.format(
                    "# corpus_fingerprint=%s%n"
                    + "# split=train:%.0f%%/val:%.0f%%/test:%.0f%%  sizes=%d/%d/%d%n"
                    + "# train_mse=%.8f  val_mse=%.8f  gap=%.8f%n",
                    fingerprint,
                    trainFrac * 100, valFrac * 100, (1.0 - trainFrac - valFrac) * 100,
                    nTrain, nVal, nTest,
                    trainMse, valMse, valMse - trainMse);
            Files.writeString(outputPath, header + existing);
        } catch (java.io.IOException e) {
            LOG.warn("[TunerMain] Could not prepend fingerprint to {}: {}", outputPath, e.getMessage());
        }
    }

    static boolean[] buildEffectiveGroupMask(String paramGroup, List<String> freezeTokens) {
        if (paramGroup == null && (freezeTokens == null || freezeTokens.isEmpty())) {
            return null;
        }
        boolean[] mask;
        if (paramGroup != null) {
            mask = EvalParams.buildGroupMask(paramGroup);
        } else {
            mask = new boolean[EvalParams.TOTAL_PARAMS];
            java.util.Arrays.fill(mask, true);
        }
        if (freezeTokens != null) {
            for (String token : freezeTokens) {
                int idx = EvalParams.findIndexByName(token);
                mask[idx] = false;
            }
        }
        return mask;
    }

    static String computeFileSha256(Path file) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[65536];
            try (java.io.InputStream in = Files.newInputStream(file)) {
                int read;
                while ((read = in.read(buf)) != -1) {
                    md.update(buf, 0, read);
                }
            }
            byte[] digest = md.digest();
            StringBuilder sb = new StringBuilder(64);
            for (byte b : digest) sb.append(String.format("%02x", b));
            return sb.toString();
        } catch (Exception e) {
            return "unavailable";
        }
    }

    private static void writeRunProvenance(
            Path outPath,
            Path datasetPath,
            String primarySha256,
            Path augmentPath,
            String augmentSha256,
            PositionLoader.AugmentResult augmentResult,
            String fingerprint,
            CorpusPartition partition,
            double trainFrac,
            double valFrac,
            long splitSeed,
            String optimizer,
            int maxIters,
            double initialK,
            double finalK,
            double baselineTrainMse,
            double baselineValMse,
            double baselineTestMse,
            double finalTrainMse,
            double finalValMse,
            double finalTestMse,
            boolean[] groupMask,
            double[] initialParams,
            double[] finalParams,
            boolean validationPassed) throws java.io.IOException {
        StringBuilder sb = new StringBuilder();
        sb.append("primary_corpus=").append(datasetPath.toAbsolutePath()).append('\n');
        sb.append("primary_sha256=").append(primarySha256).append('\n');
        if (augmentPath != null && augmentResult != null) {
            sb.append("augment_corpus=").append(augmentPath.toAbsolutePath()).append('\n');
            sb.append("augment_sha256=").append(augmentSha256).append('\n');
            sb.append(String.format("augment_kept=%d augment_dropped_heldout=%d augment_dropped_train_dup=%d%n",
                    augmentResult.kept(), augmentResult.droppedHeldOut(), augmentResult.droppedTrainDup()));
        }
        sb.append("corpus_fingerprint=").append(fingerprint).append('\n');
        sb.append(String.format(java.util.Locale.ROOT,
                "split=train:%.2f/val:%.2f/test:%.2f seed=%d sizes=%d/%d/%d%n",
                trainFrac, valFrac, 1.0 - trainFrac - valFrac, splitSeed,
                partition.train().size(), partition.val().size(), partition.test().size()));
        sb.append(String.format(java.util.Locale.ROOT,
                "optimizer=%s max_iters=%d initial_k=%.6f final_k=%.6f validation_passed=%s%n",
                optimizer, maxIters, initialK, finalK, validationPassed));
        sb.append(String.format(java.util.Locale.ROOT,
                "baseline_mse train=%.8f val=%.8f test=%.8f%n",
                baselineTrainMse, baselineValMse, baselineTestMse));
        sb.append(String.format(java.util.Locale.ROOT,
                "final_mse    train=%.8f val=%.8f test=%.8f%n",
                finalTrainMse, finalValMse, finalTestMse));
        int activeCount = 0;
        for (int i = 0; i < EvalParams.TOTAL_PARAMS; i++) {
            if (EvalParams.isActive(i, groupMask)) activeCount++;
        }
        sb.append("active_param_count=").append(activeCount).append('\n');
        sb.append("idx\tname\tactive\tmin\tmax\tinitial\tfinal\n");
        for (int i = 0; i < EvalParams.TOTAL_PARAMS; i++) {
            boolean active = EvalParams.isActive(i, groupMask);
            if (active || initialParams[i] != finalParams[i]) {
                sb.append(String.format(java.util.Locale.ROOT, "%d\t%s\t%s\t%.1f\t%.1f\t%.1f\t%.1f%n",
                        i, EvalParams.getParamName(i), active,
                        EvalParams.PARAM_MIN[i], EvalParams.PARAM_MAX[i],
                        initialParams[i], finalParams[i]));
            }
        }
        Files.writeString(outPath, sb.toString());
    }
}
