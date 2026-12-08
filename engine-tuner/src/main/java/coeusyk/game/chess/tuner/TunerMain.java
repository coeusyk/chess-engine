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
     * TEMPO-anchored active-position Fisher sensitivity threshold for coverage audit (A-2).
     * Defined as TEMPO_FISHER / 10 = 1.753763e-7 / 10.
     * Evaluates both activation support and conditional sensitivity when active
     * ({@code fisherDiag * N / activations}) so sparse features that carry clear
     * signal when exercised are not starved merely for firing in fewer than 10% of positions.
     */
    static final double COVERAGE_STARVED_THRESHOLD = 1.753763e-8;

    static double computeConditionalFisher(double fisherDiag, long activationCount, int totalPositions) {
        if (activationCount <= 0 || totalPositions <= 0) return 0.0;
        return fisherDiag * ((double) totalPositions / activationCount);
    }

    static boolean isStarved(long activationCount, long minActivations, double conditionalFisher) {
        return activationCount < minActivations || conditionalFisher < COVERAGE_STARVED_THRESHOLD;
    }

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
        boolean evalTest      = false; // --eval-test: opt-in once-only held-out test MSE evaluation
        boolean verifyProdEval = false; // --verify-production-eval: evaluate compiled production Evaluator on val/test
        boolean skipSmoke      = false; // --skip-smoke
        boolean balancedCorpus  = false; // --balanced-corpus: augment EPD corpus with color-flipped copies
        int smokeGames         = 100;  // --smoke-games N
        int smokeDepth         = 3;    // --smoke-depth N
        double trainFrac       = 0.80; // --train-frac
        double valFrac         = 0.10; // --val-frac
        long   splitSeed       = 42L;  // --split-seed
        Path   selectionProvenance = null; // --selection-provenance: per-position game ids; turns on checkpoint selection (#411)
        int    selectionPercent = SelectionProtocol.DEFAULT_SELECTION_PERCENT; // --selection-percent
        long   selectionSeed   = SelectionProtocol.DEFAULT_SELECTION_SEED;     // --selection-seed
        int[]  checkpoints     = SelectionProtocol.DEFAULT_CHECKPOINTS;        // --checkpoints a,b,c
        Path   validationCorpus = null; // --validation-corpus: EPD used for K calibration instead of an internal val slice (#411)
        boolean selectionParityOnly = false; // --selection-parity-only: carve, check parity, write the report, stop
        int    minIterations   = 0;     // --min-iterations N: experiment-specific, Adam may not converge-stop before iteration N (#411)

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
            } else if ("--eval-test".equals(args[i])) {
                evalTest = true;
            } else if ("--verify-production-eval".equals(args[i])) {
                verifyProdEval = true;
            } else if ("--balanced-corpus".equals(args[i])) {
                balancedCorpus = true;
            } else if ("--selection-provenance".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--selection-provenance requires a path"); System.exit(1); }
                selectionProvenance = Paths.get(args[++i]);
                if (!selectionProvenance.toFile().exists()) {
                    LOG.error("--selection-provenance file not found: {}", selectionProvenance.toAbsolutePath());
                    System.exit(1);
                }
            } else if ("--selection-percent".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--selection-percent requires a number"); System.exit(1); }
                selectionPercent = Integer.parseInt(args[++i]);
            } else if ("--selection-seed".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--selection-seed requires a number"); System.exit(1); }
                selectionSeed = Long.parseLong(args[++i]);
            } else if ("--checkpoints".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--checkpoints requires comma-separated iteration numbers"); System.exit(1); }
                checkpoints = java.util.Arrays.stream(args[++i].split(",")).mapToInt(s -> Integer.parseInt(s.trim())).toArray();
            } else if ("--validation-corpus".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--validation-corpus requires a path"); System.exit(1); }
                validationCorpus = Paths.get(args[++i]);
                if (!validationCorpus.toFile().exists()) {
                    LOG.error("--validation-corpus file not found: {}", validationCorpus.toAbsolutePath());
                    System.exit(1);
                }
            } else if ("--selection-parity-only".equals(args[i])) {
                selectionParityOnly = true;
            } else if ("--min-iterations".equals(args[i])) {
                if (i + 1 >= args.length) { LOG.error("--min-iterations requires a number"); System.exit(1); }
                minIterations = Integer.parseInt(args[++i]);
                if (minIterations < 0) { LOG.error("--min-iterations must not be negative, got {}", minIterations); System.exit(1); }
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

        if (minIterations > 0 && !"adam".equals(optimizer)) {
            LOG.error("--min-iterations applies to the adam optimizer only, got --optimizer {}", optimizer);
            System.exit(1);
        }
        try {
            SelectionProtocol.checkOptions(selectionProvenance, validationCorpus, augmentPath, balancedCorpus);
        } catch (IllegalArgumentException refused) {
            LOG.error("[Selection] {}", refused.getMessage());
            System.exit(1);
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

        if (balancedCorpus) {
            if ("auto".equals(corpusFormat) && corpusPath == null) {
                corpusFormat = "epd";
            } else if (!"epd".equals(corpusFormat)) {
                LOG.error("--balanced-corpus is only valid for EPD corpora (got format={})", corpusFormat);
                System.exit(1);
            }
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
        if (validationCorpus != null) {
            // #411: K is calibrated on the corpus's own validation file. The internal val and test slices of the
            // primary corpus go back into train (the selection carve still holds games out of the fit), and no test
            // positions are read at all.
            List<LabelledPosition> fitAll = new java.util.ArrayList<>(partition.train());
            fitAll.addAll(partition.val());
            fitAll.addAll(partition.test());
            List<LabelledPosition> validation = PositionLoader.loadEpd(validationCorpus, Integer.MAX_VALUE);
            partition = new CorpusPartition(fitAll, validation, List.of());
            Files.writeString(outDir.resolve("validation-corpus.txt"),
                    "validation_corpus_sha256=" + computeFileSha256(validationCorpus) + "\nvalidation_positions=" + validation.size()
                    + "\ntest_positions_read=0\n");
            LOG.info("[TunerMain] K calibrated on the validation corpus ({} positions); test partition is empty", validation.size());
        }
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
        // --- Candidate selection (#411): carve a held-out selection set from train by game, gate on parity ---
        SelectionProtocol.Carve carve = null;
        if (selectionProvenance != null) {
            try {
                SelectionProtocol.Prepared prepared = SelectionProtocol.prepare(partition.train(), partition.val(),
                        SelectionProtocol.loadProvenance(selectionProvenance), selectionSeed, selectionPercent,
                        EvalParams.roundToIntegers(EvalParams.extractFromCurrentEval()), outDir,
                        "provenance_sha256=" + computeFileSha256(selectionProvenance) + "\ncorpus_sha256=" + primarySha256 + "\n");
                carve = prepared.carve();
                LOG.info("[Selection] fit {} positions, selection {} positions ({} games), dropped {} mixed and {} unknown",
                        carve.fit().size(), carve.selection().size(), carve.manifest().selectionGames(),
                        carve.manifest().droppedMixed(), carve.manifest().droppedNoProvenance());
                LOG.info("[Selection] parity on the selection set: compared {}, differing {}, max abs difference {} cp",
                        prepared.parity().compared(), prepared.parity().differing(), prepared.parity().maxAbsDifference());
            } catch (SelectionProtocol.SelectionRefused refused) {
                LOG.error("[Selection] {} See the selection files in the output directory.", refused.getMessage());
                System.exit(refused.exitCode);
            }
            partition = new CorpusPartition(carve.fit(), partition.val(), partition.test());
            if (selectionParityOnly) {
                return;
            }
        }
        LOG.info("[TunerMain] Partition sizes — train: {}, val: {}, test: {}",
                partition.train().size(), partition.val().size(), partition.test().size());

        // --- Extract initial parameters from hardcoded engine constants ---
        double[] params = EvalParams.extractFromCurrentEval();
        LOG.info("[TunerMain] Parameter count: {}", params.length);
        boolean[] groupMask = buildEffectiveGroupMask(paramGroup, freezeParamTokens);

        // --- Build precomputed feature vectors (test built only when --eval-test is explicitly requested) ---
        LOG.info("[TunerMain] Building precomputed feature vectors...");
        Instant featStart = Instant.now();
        TuningData data = TuningData.of(partition);
        List<PositionFeatures> features = data.trainFeatures();
        List<PositionFeatures> trainFeatures = data.trainFeatures();
        List<PositionFeatures> valFeatures = data.valFeatures();
        List<PositionFeatures> testFeatures = (evalTest && !partition.test().isEmpty())
                ? PositionFeatures.buildList(partition.test())
                : java.util.Collections.emptyList();
        long featMs = Duration.between(featStart, Instant.now()).toMillis();
        LOG.info(String.format("[TunerMain] Feature vectors built in %,d ms", featMs));
        String valSplitId = computeCorpusFingerprint(partition.val());
        String testSplitId = computeCorpusFingerprint(partition.test());
        int[] overlap = computePartitionOverlap(partition);
        LOG.info("[TunerMain] Feature split — train: {} | val (K-only): {} (id={}) | test: {} (id={}, evalTest={})",
                trainFeatures.size(), valFeatures.size(), valSplitId.substring(0, 12),
                partition.test().size(), testSplitId.substring(0, 12), evalTest);
        LOG.info("[TunerMain] Partition overlap — exact(val∩train={}, test∩train={}, test∩val={}) twin(val∩train={}, test∩train={}, test∩val={})",
                overlap[0], overlap[1], overlap[2], overlap[3], overlap[4], overlap[5]);

        // --- Find optimal K using val features only (never training data) ---
        double k;
        if (!Double.isNaN(initialK)) {
            k = initialK;
            LOG.info("[TunerMain] K supplied via --k: {}", k);
        } else {
            LOG.info("[TunerMain] Finding optimal K (on val features)...");
            k = KFinder.findKFromFeatures(valFeatures, params);
        }

        // --- Coverage audit: evaluate activation support and per-active-position Fisher sensitivity, exit ---
        if (coverageAudit) {
            LOG.info("[CoverageAudit] Computing Fisher diagonal and activation counts over {} positions...", features.size());
            double[] fisherDiag = GradientDescent.computeFisherDiagonal(features, params, k);
            long[]   activationCounts = GradientDescent.computeActivationCounts(features, EvalParams.TOTAL_PARAMS);
            long     minActivations = Math.min(1000L, Math.max(1L, features.size() / 100L));
            Integer[] indices = new Integer[EvalParams.TOTAL_PARAMS];
            for (int i = 0; i < indices.length; i++) indices[i] = i;
            java.util.Arrays.sort(indices,
                    (a, b) -> Double.compare(fisherDiag[a], fisherDiag[b]));
            int starvedCount = 0;
            int lockedCount  = 0;
            System.out.printf("%-32s  %4s  %10s  %10s  %12s  %8s  %8s  %s%n",
                    "PARAMETER", "IDX", "FISHER", "COND_FISH", "ACTIVATIONS", "VALUE", "MIN", "STATUS");
            System.out.println("-".repeat(102));
            for (int idx : indices) {
                boolean locked  = !EvalParams.isActive(idx, groupMask);
                double condFisher = computeConditionalFisher(fisherDiag[idx], activationCounts[idx], features.size());
                boolean starved = !locked && isStarved(activationCounts[idx], minActivations, condFisher);
                if (locked)  lockedCount++;
                if (starved) starvedCount++;
                String statusLabel = locked ? "*** LOCKED ***" : starved ? "*** STARVED ***" : "ok";
                System.out.printf("%-32s  %4d  %10.3e  %10.3e  %12d  %8.1f  %8.1f  %s%n",
                        EvalParams.getParamName(idx), idx, fisherDiag[idx], condFisher,
                        activationCounts[idx], params[idx], EvalParams.PARAM_MIN[idx],
                        statusLabel);
            }
            System.out.println("-".repeat(102));
            LOG.info("[CoverageAudit] LOCKED parameters (inactive): {} / {}", lockedCount, EvalParams.TOTAL_PARAMS);
            LOG.info("[CoverageAudit] STARVED parameters (acts < {} or condFisher < {}): {} / {}",
                    minActivations, String.format("%.3e", COVERAGE_STARVED_THRESHOLD),
                    starvedCount, EvalParams.TOTAL_PARAMS - lockedCount);
            // Write CSV report file (A-1 acceptance criterion)
            Path reportPath = outDir.resolve("coverage-audit-report.csv");
            try {
                StringBuilder sb = new StringBuilder();
                sb.append("param_name,idx,fisher_diagonal,activation_count,value,min_value,max_value,status,conditional_fisher\n");
                for (int idx : indices) {
                    boolean locked  = !EvalParams.isActive(idx, groupMask);
                    double condFisher = computeConditionalFisher(fisherDiag[idx], activationCounts[idx], features.size());
                    boolean starved = !locked && isStarved(activationCounts[idx], minActivations, condFisher);
                    String csvStatus = locked ? "LOCKED" : starved ? "STARVED" : "ok";
                    sb.append(EvalParams.getParamName(idx)).append(',')
                      .append(idx).append(',')
                      .append(String.format("%.6e", fisherDiag[idx])).append(',')
                      .append(activationCounts[idx]).append(',')
                      .append(String.format("%.1f", params[idx])).append(',')
                      .append(String.format("%.1f", EvalParams.PARAM_MIN[idx])).append(',')
                      .append(String.format("%.1f", EvalParams.PARAM_MAX[idx])).append(',')
                      .append(csvStatus).append(',')
                      .append(String.format("%.6e", condFisher)).append('\n');
                }
                Files.writeString(reportPath, sb.toString());
                LOG.info("[CoverageAudit] Report written to: {}", reportPath.toAbsolutePath());
            } catch (java.io.IOException e) {
                LOG.warn("[CoverageAudit] Failed to write report file: {}", e.getMessage());
            }
            System.exit(0);
        }

        // --- Optional standalone production Evaluator verification mode ---
        if (verifyProdEval) {
            double prodValMse = computeProductionEvaluatorMse(partition.val(), k);
            double staticValMse = TunerEvaluator.computeStaticMse(partition.val(), params, k);
            double prodTestMse = evalTest ? computeProductionEvaluatorMse(partition.test(), k) : Double.NaN;
            double staticTestMse = evalTest ? TunerEvaluator.computeStaticMse(partition.test(), params, k) : Double.NaN;
            String report = String.format(java.util.Locale.ROOT,
                    "primary_sha256=%s%nval_split_id=%s%ntest_split_id=%s%nk=%.6f%n"
                    + "production_eval_val_mse=%.8f%nstatic_tuner_val_mse=%.8f%n"
                    + "production_eval_test_mse=%s%nstatic_tuner_test_mse=%s%n",
                    primarySha256, valSplitId, testSplitId, k,
                    prodValMse, staticValMse,
                    evalTest ? String.format(java.util.Locale.ROOT, "%.8f", prodTestMse) : "NOT_EVALUATED",
                    evalTest ? String.format(java.util.Locale.ROOT, "%.8f", staticTestMse) : "NOT_EVALUATED");
            Path prodPath = outDir.resolve("production-eval-verification.txt");
            Files.writeString(prodPath, report);
            LOG.info("[VerifyProdEval] Production Evaluator MSE — val: {} (static: {}) | test: {} (static: {})",
                    String.format("%.8f", prodValMse), String.format("%.8f", staticValMse),
                    evalTest ? String.format("%.8f", prodTestMse) : "NOT_EVALUATED",
                    evalTest ? String.format("%.8f", staticTestMse) : "NOT_EVALUATED");
            return;
        }

        // --- Baseline MSE diagnostics at calibrated K (test evaluated only when --eval-test is set) ---
        double baselineTrainMse = TunerEvaluator.computeMseFromFeatures(trainFeatures, params, k);
        double baselineValMse   = TunerEvaluator.computeMseFromFeatures(valFeatures,   params, k);
        double baselineExportedValMse = TunerEvaluator.computeStaticMse(partition.val(), EvalParams.roundToIntegers(params), k);
        double baselineTestMse  = (evalTest && !testFeatures.isEmpty())
                ? TunerEvaluator.computeMseFromFeatures(testFeatures, params, k)
                : Double.NaN;
        double baselineExportedTestMse = (evalTest && !partition.test().isEmpty())
                ? TunerEvaluator.computeStaticMse(partition.test(), EvalParams.roundToIntegers(params), k)
                : Double.NaN;
        LOG.info(String.format("[TunerMain] Baseline MSE (K=%.6f) — train: %.8f | val_feat: %.8f | val_int: %.8f | test: %s",
                k, baselineTrainMse, baselineValMse, baselineExportedValMse,
                evalTest ? String.format("%.8f (int=%.8f)", baselineTestMse, baselineExportedTestMse) : "NOT_EVALUATED"));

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
        metrics.minIterationsBeforeConvergence = minIterations;
        if (minIterations > 0) {
            LOG.info("[TunerMain] --min-iterations {}: the convergence rule may not stop the run before that iteration", minIterations);
        }
        if (carve != null) {
            metrics.setCheckpointIterations(checkpoints);
            LOG.info("[Selection] checkpoints fixed in advance at iterations {}", java.util.Arrays.toString(checkpoints));
        }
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

        // --- Train / Val / Exported-Integer MSE diagnostics (test only with --eval-test) ---
        double[] roundedTuned = EvalParams.roundToIntegers(tuned);
        double trainMse = TunerEvaluator.computeMseFromFeatures(trainFeatures, tuned, finalK);
        double valMse   = TunerEvaluator.computeMseFromFeatures(valFeatures,   tuned, finalK);
        double exportedValMse = TunerEvaluator.computeStaticMse(partition.val(), roundedTuned, finalK);
        double testMse  = (evalTest && !testFeatures.isEmpty())
                ? TunerEvaluator.computeMseFromFeatures(testFeatures, tuned, finalK)
                : Double.NaN;
        double exportedTestMse = (evalTest && !partition.test().isEmpty())
                ? TunerEvaluator.computeStaticMse(partition.test(), roundedTuned, finalK)
                : Double.NaN;
        double msGap    = valMse - trainMse;
        LOG.info(String.format("[TunerMain] Final MSE — train: %.8f | val_feat: %.8f | val_int: %.8f | test: %s | gap: %.8f",
                trainMse, valMse, exportedValMse,
                evalTest ? String.format("%.8f (int=%.8f)", testMse, exportedTestMse) : "NOT_EVALUATED",
                msGap));
        if (msGap > 0.002) {
            LOG.warn(String.format("[TunerMain] WARN: possible overfitting — val MSE exceeds train MSE by %.8f", msGap));
        }

        // --- Post-run validation gate (Convergence, MaterialBounds, Sanity, Smoke) ---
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
                augmentResult, fingerprint, valSplitId, testSplitId, overlap, partition, trainFrac, valFrac, splitSeed,
                optimizer, maxIters, k, finalK, baselineTrainMse, baselineValMse, baselineExportedValMse,
                baselineTestMse, baselineExportedTestMse, trainMse, valMse, exportedValMse, testMse, exportedTestMse,
                evalTest, groupMask, params, tuned, roundedTuned, vResult.passed());

        // --- Candidate selection report (#411): the selected checkpoint beside the final iterate ---
        Path outputPath = outDir.resolve("tuned_params.txt");
        if (carve != null) {
            // One K for every candidate: the K calibrated on the validation corpus at the starting parameters, not the final iterate's.
            SelectionProtocol.Candidate exported = writeSelectionReport(outDir, carve, params, tuned, metrics, k, finalK, vConfig);
            if (exported == null) {
                LOG.error("[TunerMain] The selected candidate failed the validation gates — tuned_params.txt NOT written. See selection-report.txt.");
                System.exit(2);
            }
            // With selection active the exported file is the selected checkpoint, not the final iterate (which is
            // written beside it as final_iterate_params.txt). writeSelectionReport wrote both; the header is added here.
            appendFingerprintToOutput(outputPath, fingerprint, trainFrac, valFrac,
                    partition.train().size(), partition.val().size(), partition.test().size(),
                    TunerEvaluator.computeMseFromFeatures(trainFeatures, exported.rounded(), k),
                    TunerEvaluator.computeMseFromFeatures(valFeatures, exported.rounded(), k));
            LOG.info("[TunerMain] Selected candidate {} written to: {} (the final iterate is in final_iterate_params.txt)",
                    exported.label(), outputPath.toAbsolutePath());
            return;
        }

        // --- Write results (only on validation pass; export the exact rounded integers evaluated above) ---
        if (vResult.passed()) {
            EvalParams.writeToFile(roundedTuned, finalK, outputPath);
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

    /**
     * Scores the start, the fixed checkpoints and the final iterate on the selection set, writes the report, and re-scores the
     * selected candidate and the final iterate with the production evaluator ({@link SelectionProtocol#productionMse}). The
     * candidate with the lowest selection-set MSE is the one to export: it is written here as {@code tuned_params.txt} (the caller adds the header). The
     * final iterate is written here as {@code final_iterate_params.txt}, beside it and under a different name, and the report
     * says which file is which. The selected candidate has to pass the convergence, material and sanity gates (the smoke match
     * is run for the final iterate only); the return value is that candidate, or null when it failed them and nothing is exported.
     */
    static SelectionProtocol.Candidate writeSelectionReport(Path outDir, SelectionProtocol.Carve carve, double[] start, double[] finalIterate,
                                     TunerRunMetrics metrics, double selectionK, double finalK,
                                     TunerPostRunValidator.ValidatorConfig finalConfig) throws java.io.IOException {
        SelectionProtocol.Selection sel = SelectionProtocol.select(start, metrics.checkpoints, metrics.checkpointIterations(),
                finalIterate, metrics.itersCompleted, carve.selection(), selectionK);
        StringBuilder report = new StringBuilder(sel.toText());
        double[] production = EvalParams.roundToIntegers(start);
        TunerPostRunValidator.ValidatorConfig gates = new TunerPostRunValidator.ValidatorConfig(
                true, finalConfig.smokeGames(), finalConfig.smokeDepth(), finalConfig.losRejectThreshold());
        TunerPostRunValidator.ValidationResult gate = TunerPostRunValidator.validate(start, sel.selected().rounded(), metrics, gates);
        report.append("selected_passes_gates=").append(gate.passed()).append(" (smoke match not run for the selected candidate)\n");
        report.append(String.format(java.util.Locale.ROOT, "checkpoint_iterations_fixed_in_advance=%s%n",
                metrics.checkpointIterations()));
        if (metrics.minIterationsBeforeConvergence > 0) {
            report.append("min_iterations_before_convergence=").append(metrics.minIterationsBeforeConvergence)
                    .append(" (experiment-specific: the convergence rule could not stop the run earlier)\n");
        }
        // Production re-score of the selected candidate and of the final iterate, after every tuner-side score is computed.
        report.append(rescoreLine("selected", sel.selected(), production, carve.selection(), selectionK, outDir));
        report.append(rescoreLine("final_iterate", sel.finalIterate(), production, carve.selection(), selectionK, outDir));
        // The final iterate is written beside the export under its own name, whether or not it is the selected one.
        EvalParams.writeToFile(sel.finalIterate().rounded(), finalK, outDir.resolve("final_iterate_params.txt"));
        if (gate.passed()) {
            EvalParams.writeToFile(sel.selected().rounded(), selectionK, outDir.resolve("tuned_params.txt"));
            report.append(String.format(java.util.Locale.ROOT,
                    "exported=tuned_params.txt is the selected candidate (%s), the lowest selection-set MSE, not the final iterate%n",
                    sel.selected().label()));
        } else {
            report.append("exported=none: the selected candidate failed the validation gates, so tuned_params.txt is not written\n");
        }
        report.append("final_iterate=final_iterate_params.txt is the final iterate (iteration ").append(sel.finalIterate().iteration())
                .append("), written beside the export for comparison and not exported\n");
        Files.writeString(outDir.resolve("selection-report.txt"), report.toString());
        LOG.info("[Selection] selected {} (selection MSE {}), final iterate selection MSE {}",
                sel.selected().label(), String.format("%.8f", sel.selected().selectionMse()),
                String.format("%.8f", sel.finalIterate().selectionMse()));
        if (!gate.passed()) {
            LOG.error("[Selection] the selected candidate failed the validation gates: nothing is exported.");
            return null;
        }
        return sel.selected();
    }

    /**
     * One report line: the production evaluator's MSE on the selection set with {@code c} loaded into it, beside the tuner's
     * integer static MSE. The tuner score is taken on the basis production can carry (see
     * {@link SelectionProtocol#productionCanCarry}), so the two are comparable; the score of every parameter is also given.
     */
    private static String rescoreLine(String role, SelectionProtocol.Candidate c, double[] production,
                                      List<LabelledPosition> set, double k, Path scratch) throws java.io.IOException {
        double tuner = TunerEvaluator.computeStaticMse(set, SelectionProtocol.onProductionBasis(c.rounded(), production), k);
        double prod = SelectionProtocol.productionMse(set, c.rounded(), k, scratch);
        return String.format(java.util.Locale.ROOT,
                "production_rescore_%s=%s production_selection_mse=%.8f tuner_selection_mse=%.8f production_minus_tuner=%.3e"
                + " tuner_selection_mse_all_parameters=%.8f changed_parameters_production_cannot_carry=%s%n",
                role, c.label(), prod, tuner, prod - tuner, c.selectionMse(), SelectionProtocol.notCarried(c.rounded(), production));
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

    static double computeProductionEvaluatorMse(List<LabelledPosition> positions, double k) {
        return computeProductionEvaluatorMse(positions, k, coeusyk.game.chess.core.eval.Evaluator.DEFAULT_CONFIG);
    }

    /** Same with the production evaluator built on {@code config} for its bishop pair, rook, outpost and pawn terms. */
    static double computeProductionEvaluatorMse(List<LabelledPosition> positions, double k,
                                                coeusyk.game.chess.core.eval.EvalConfig config) {
        if (positions.isEmpty()) return 0.0;
        ThreadLocal<coeusyk.game.chess.core.eval.Evaluator> tls =
                ThreadLocal.withInitial(() -> new coeusyk.game.chess.core.eval.Evaluator(config));
        return positions.parallelStream()
                .mapToDouble(lp -> {
                    coeusyk.game.chess.core.models.Board board =
                            new coeusyk.game.chess.core.models.Board(lp.pos().fen());
                    int stmEval = tls.get().evaluate(board);
                    int whiteEval = coeusyk.game.chess.core.models.Piece.isWhite(board.getActiveColor())
                            ? stmEval : -stmEval;
                    double sig = TunerEvaluator.sigmoid(whiteEval, k);
                    double err = lp.outcome() - sig;
                    return err * err;
                })
                .average()
                .orElse(0.0);
    }

    static int[] computePartitionOverlap(CorpusPartition partition) {
        java.util.Set<String> trainExact = new java.util.HashSet<>();
        java.util.Set<String> valExact   = new java.util.HashSet<>();
        java.util.Set<String> trainTwin  = new java.util.HashSet<>();
        java.util.Set<String> valTwin    = new java.util.HashSet<>();
        for (LabelledPosition lp : partition.train()) {
            trainExact.add(PositionLoader.positionKey(lp.pos().fen()));
            trainTwin.add(PositionLoader.twinKey(lp.pos().fen()));
        }
        int valTrainExact = 0, valTrainTwin = 0;
        for (LabelledPosition lp : partition.val()) {
            String ek = PositionLoader.positionKey(lp.pos().fen());
            String tk = PositionLoader.twinKey(lp.pos().fen());
            valExact.add(ek);
            valTwin.add(tk);
            if (trainExact.contains(ek)) valTrainExact++;
            if (trainTwin.contains(tk))  valTrainTwin++;
        }
        int testTrainExact = 0, testValExact = 0, testTrainTwin = 0, testValTwin = 0;
        for (LabelledPosition lp : partition.test()) {
            String ek = PositionLoader.positionKey(lp.pos().fen());
            String tk = PositionLoader.twinKey(lp.pos().fen());
            if (trainExact.contains(ek)) testTrainExact++;
            if (valExact.contains(ek))   testValExact++;
            if (trainTwin.contains(tk))  testTrainTwin++;
            if (valTwin.contains(tk))    testValTwin++;
        }
        return new int[]{ valTrainExact, testTrainExact, testValExact, valTrainTwin, testTrainTwin, testValTwin };
    }

    private static void writeRunProvenance(
            Path outPath,
            Path datasetPath,
            String primarySha256,
            Path augmentPath,
            String augmentSha256,
            PositionLoader.AugmentResult augmentResult,
            String fingerprint,
            String valSplitId,
            String testSplitId,
            int[] overlap,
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
            double baselineExportedValMse,
            double baselineTestMse,
            double baselineExportedTestMse,
            double finalTrainMse,
            double finalValMse,
            double finalExportedValMse,
            double finalTestMse,
            double finalExportedTestMse,
            boolean evalTest,
            boolean[] groupMask,
            double[] initialParams,
            double[] finalParams,
            double[] roundedParams,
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
        sb.append("val_split_id=").append(valSplitId).append('\n');
        sb.append("test_split_id=").append(testSplitId).append('\n');
        sb.append(String.format("overlap_exact val_train=%d test_train=%d test_val=%d | overlap_twin val_train=%d test_train=%d test_val=%d%n",
                overlap[0], overlap[1], overlap[2], overlap[3], overlap[4], overlap[5]));
        sb.append(String.format(java.util.Locale.ROOT,
                "split=train:%.2f/val:%.2f/test:%.2f seed=%d sizes=%d/%d/%d%n",
                trainFrac, valFrac, 1.0 - trainFrac - valFrac, splitSeed,
                partition.train().size(), partition.val().size(), partition.test().size()));
        sb.append(String.format(java.util.Locale.ROOT,
                "optimizer=%s max_iters=%d initial_k=%.6f final_k=%.6f validation_passed=%s eval_test=%s%n",
                optimizer, maxIters, initialK, finalK, validationPassed, evalTest));
        sb.append(String.format(java.util.Locale.ROOT,
                "baseline_mse train=%.8f val_feat=%.8f val_int=%.8f test_feat=%s test_int=%s%n",
                baselineTrainMse, baselineValMse, baselineExportedValMse,
                evalTest ? String.format(java.util.Locale.ROOT, "%.8f", baselineTestMse) : "NOT_EVALUATED",
                evalTest ? String.format(java.util.Locale.ROOT, "%.8f", baselineExportedTestMse) : "NOT_EVALUATED"));
        sb.append(String.format(java.util.Locale.ROOT,
                "final_mse    train=%.8f val_feat=%.8f val_int=%.8f test_feat=%s test_int=%s%n",
                finalTrainMse, finalValMse, finalExportedValMse,
                evalTest ? String.format(java.util.Locale.ROOT, "%.8f", finalTestMse) : "NOT_EVALUATED",
                evalTest ? String.format(java.util.Locale.ROOT, "%.8f", finalExportedTestMse) : "NOT_EVALUATED"));
        int activeCount = 0;
        for (int i = 0; i < EvalParams.TOTAL_PARAMS; i++) {
            if (EvalParams.isActive(i, groupMask)) activeCount++;
        }
        sb.append("active_param_count=").append(activeCount).append('\n');
        sb.append("idx\tname\tactive\tmin\tmax\tinitial\tfinal\trounded_export\n");
        for (int i = 0; i < EvalParams.TOTAL_PARAMS; i++) {
            boolean active = EvalParams.isActive(i, groupMask);
            if (active || initialParams[i] != finalParams[i]) {
                sb.append(String.format(java.util.Locale.ROOT, "%d\t%s\t%s\t%.1f\t%.1f\t%.2f\t%.2f\t%.0f%n",
                        i, EvalParams.getParamName(i), active,
                        EvalParams.PARAM_MIN[i], EvalParams.PARAM_MAX[i],
                        initialParams[i], finalParams[i], roundedParams[i]));
            }
        }
        Files.writeString(outPath, sb.toString());
    }
}
