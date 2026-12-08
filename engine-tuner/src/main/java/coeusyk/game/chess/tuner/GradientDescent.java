package coeusyk.game.chess.tuner;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.time.Duration;
import java.time.Instant;
import java.util.List;

/**
 * Adam gradient descent optimiser for Texel tuning.
 *
 * <p>Uses analytical gradient of the MSE objective with finite-difference
 * approximation for dEval/dParam[i]. The Adam update rule handles sparse
 * gradients well (important for PST entries where each parameter is only
 * active for specific piece/square combinations).
 *
 * <p>After each update step, float accumulators are discretized via
 * {@link Math#round(double)} — PST values remain integers throughout.
 * Parameters are clamped to {@link EvalParams#PARAM_MIN}/{@link EvalParams#PARAM_MAX}
 * bounds and material ordering is enforced via {@link EvalParams#enforceMaterialOrdering}.
 *
 * <p>Gradient computation uses thread-local params clones and {@code evaluateStatic}
 * (not qsearch) for finite difference. Per-position contributions are reduced
 * via a thread-safe collector to avoid mutable-identity bugs in {@code reduce()}.
 */
public final class GradientDescent {

    private static final Logger LOG = LoggerFactory.getLogger(GradientDescent.class);

    /** Default maximum number of iterations (passes over all parameters). */
    public static final int DEFAULT_MAX_ITERATIONS = 500;

    // Adam hyperparameters
    private static final double LR      = 1.0;
    private static final double BETA1   = 0.9;
    private static final double BETA2   = 0.999;
    private static final double EPSILON = 1e-8;

    /** Early-stop if relative MSE improvement falls below this threshold for CONVERGENCE_PATIENCE consecutive iterations. */
    private static final double CONVERGENCE_THRESHOLD = 5e-4;  // 0.05% per iteration
    /** Finer relative MSE threshold for continuous projected L-BFGS line search steps. */
    private static final double LBFGS_CONVERGENCE_THRESHOLD = 1e-6;
    /** Number of consecutive iterations that must see MSE delta below CONVERGENCE_THRESHOLD before stopping. */
    private static final int    CONVERGENCE_PATIENCE   = 10;

    private static final double ARMIJO_C1 = 1e-4;
    private static final int    MAX_BACKTRACK_STEPS = 25;
    private static final double MAX_INIT_STEP_CP = 50.0;

    private GradientDescent() {}

    /**
     * Runs Adam gradient descent and returns the optimised parameter array.
     *
     * <p>The input {@code params} array is not modified; a copy is returned.
     *
     * @param positions    pre-loaded training set
     * @param initialParams starting point (length {@link EvalParams#TOTAL_PARAMS})
     * @param k            sigmoid scaling constant (from {@link KFinder})
     * @param maxIters     iteration cap
     * @return tuned parameter array (same length as {@code initialParams})
     */
    public static double[] tune(List<LabelledPosition> positions,
                                double[] initialParams,
                                double k,
                                int maxIters) {
        return tune(positions, initialParams, k, maxIters, true);
    }

    /**
     * Runs Adam gradient descent and returns the optimised parameter array.
     *
     * <p>The input {@code params} array is not modified; a copy is returned.
     *
     * @param positions     pre-loaded training set
     * @param initialParams starting point (length {@link EvalParams#TOTAL_PARAMS})
     * @param k             sigmoid scaling constant (from {@link KFinder})
     * @param maxIters      iteration cap
     * @param recalibrateK  if {@code true}, re-runs {@link KFinder} after each iteration
     *                      and updates K; skipped when drift &lt; 0.001
     * @return tuned parameter array (same length as {@code initialParams})
     */
    public static double[] tune(List<LabelledPosition> positions,
                                double[] initialParams,
                                double k,
                                int maxIters,
                                boolean recalibrateK) {
        int n = initialParams.length;
        double[] params = initialParams.clone();

        // Clamp initial params to legal bounds
        for (int i = 0; i < n; i++) {
            params[i] = EvalParams.clampOne(i, params[i]);
        }

        // Float accumulators for sub-integer gradient accumulation
        double[] accum = params.clone();

        // Adam moment estimates
        double[] m = new double[n]; // first moment (mean of gradients)
        double[] v = new double[n]; // second moment (mean of squared gradients)

        double currentMse = TunerEvaluator.computeMse(positions, params, k);

        LOG.info(String.format("[Adam] start  MSE=%.8f  params=%d  positions=%d  threads=%d",
                currentMse, n, positions.size(), Runtime.getRuntime().availableProcessors()));

        int belowThresholdCount = 0;
        for (int iter = 1; iter <= maxIters; iter++) {
            Instant iterStart = Instant.now();

            // Compute analytical gradient (box constraints enforced via clamping below)
            double[] grad = computeGradient(positions, params, k);

            // Adam update
            for (int i = 0; i < n; i++) {
                // Skip frozen parameters (min == max)
                if (EvalParams.PARAM_MIN[i] == EvalParams.PARAM_MAX[i]) continue;

                m[i] = BETA1 * m[i] + (1 - BETA1) * grad[i];
                v[i] = BETA2 * v[i] + (1 - BETA2) * grad[i] * grad[i];

                // Bias-corrected estimates
                double mHat = m[i] / (1 - Math.pow(BETA1, iter));
                double vHat = v[i] / (1 - Math.pow(BETA2, iter));

                // Update and project float accumulator onto [PARAM_MIN, PARAM_MAX]
                accum[i] = EvalParams.clampOne(i, accum[i] - LR * mHat / (Math.sqrt(vHat) + EPSILON));

                // Discretize and clamp to [PARAM_MIN, PARAM_MAX].
                params[i] = EvalParams.clampOne(i, Math.round(accum[i]));
            }

            // Enforce material ordering after full update
            EvalParams.enforceMaterialOrdering(params);

            // Sync accumulators with discretized params (avoid drift)
            for (int i = 0; i < n; i++) {
                if (EvalParams.PARAM_MIN[i] == EvalParams.PARAM_MAX[i]) {
                    accum[i] = params[i];
                }
            }

            // K recalibration after each pass
            if (recalibrateK) {
                double newK = KFinder.findK(positions, params);
                double kDrift = Math.abs(newK - k);
                if (kDrift < 0.001) {
                    LOG.info(String.format("[Adam] K stable (drift=%.6f < 0.001), skipping recalibration", kDrift));
                } else {
                    LOG.info(String.format("[Adam] K recalibrated: %.6f \u2192 %.6f (drift=%.6f)", k, newK, kDrift));
                    k = newK;
                }
            }

            double newMse = TunerEvaluator.computeMse(positions, params, k);
            long ms = Duration.between(iterStart, Instant.now()).toMillis();

            LOG.info(String.format("[Adam] iter %3d  K=%.6f  MSE=%.8f  time=%dms",
                    iter, k, newMse, ms));

            // Convergence check (patience window: must hold for CONVERGENCE_PATIENCE consecutive iters)
            if (currentMse > 0 && Math.abs(currentMse - newMse) / currentMse < CONVERGENCE_THRESHOLD) {
                belowThresholdCount++;
                if (belowThresholdCount >= CONVERGENCE_PATIENCE) {
                    LOG.info(String.format("[Adam] converged after %d iterations (MSE delta < %.1e for %d consecutive iters)",
                            iter, CONVERGENCE_THRESHOLD, CONVERGENCE_PATIENCE));
                    currentMse = newMse;
                    break;
                }
            } else {
                belowThresholdCount = 0;
            }
            currentMse = newMse;
        }

        return params;
    }

    /**
     * Convenience overload that uses {@link #DEFAULT_MAX_ITERATIONS}.
     */
    public static double[] tune(List<LabelledPosition> positions,
                                double[] initialParams,
                                double k) {
        return tune(positions, initialParams, k, DEFAULT_MAX_ITERATIONS);
    }

    // =========================================================================
    // Fast path: analytical gradient using precomputed feature vectors
    // =========================================================================

    /**
     * Runs Adam gradient descent using precomputed {@link PositionFeatures}.
     *
     * <p>Each gradient computation is O(N × avgActiveFeatures) instead of
     * O(N × P × 2 × evalCost) — typically 100–1000× faster than the finite-
     * difference path.
     *
     * @param features     precomputed list (build via {@link PositionFeatures#buildList})
     * @param initialParams starting point (length {@link EvalParams#TOTAL_PARAMS})
     * @param k            sigmoid scaling constant (from {@link KFinder})
     * @param maxIters     iteration cap
     * @param recalibrateK if {@code true}, re-runs {@link KFinder} after each iteration
     * @param groupMask    optional mask; if non-null only {@code true} indices are updated
     *                     (null = update all params, fully backward compatible)
     * @return tuned parameter array
     */
    public static double[] tuneWithFeatures(List<PositionFeatures> features,
                                            double[] initialParams,
                                            double k,
                                            int maxIters,
                                            boolean recalibrateK,
                                            boolean[] groupMask,
                                            List<PositionFeatures> valFeatures) {
        return tuneWithFeatures(features, initialParams, k, maxIters, recalibrateK, groupMask, valFeatures, null);
    }

    /**
     * Same as above and, when {@code metrics} is not null, records the iteration count, the MSE trail, whether the
     * run stopped on the iteration cap, and the final and minimum MSE for the post-run convergence gate (#274).
     */
    public static double[] tuneWithFeatures(List<PositionFeatures> features,
                                            double[] initialParams,
                                            double k,
                                            int maxIters,
                                            boolean recalibrateK,
                                            boolean[] groupMask,
                                            List<PositionFeatures> valFeatures,
                                            TunerRunMetrics metrics) {
        requireIterations(maxIters);
        int n = initialParams.length;
        double[] params = initialParams.clone();

        // Only active params are clamped; frozen and out-of-group ones keep their input value for the whole run.
        for (int i = 0; i < n; i++) {
            if (EvalParams.isActive(i, groupMask)) params[i] = EvalParams.clampOne(i, params[i]);
        }
        final double[] owned = params.clone();

        double[] accum = params.clone();
        double[] m = new double[n];
        double[] v = new double[n];

        double currentMse = TunerEvaluator.computeMseFromFeatures(features, params, k);
        if (metrics != null) metrics.minMse = Math.min(metrics.minMse, currentMse);
        boolean converged = false;

        LOG.info(String.format("[Adam/fast] start  MSE=%.8f  params=%d  positions=%d  threads=%d",
                currentMse, n, features.size(), Runtime.getRuntime().availableProcessors()));

        int belowThresholdCount = 0;
        for (int iter = 1; iter <= maxIters; iter++) {
            Instant iterStart = Instant.now();

            double[] grad = computeActiveGradient(features, accum, k, groupMask);

            for (int i = 0; i < n; i++) {
                if (!EvalParams.isActive(i, groupMask)) continue;

                m[i] = BETA1 * m[i] + (1 - BETA1) * grad[i];
                v[i] = BETA2 * v[i] + (1 - BETA2) * grad[i] * grad[i];

                double mHat = m[i] / (1 - Math.pow(BETA1, iter));
                double vHat = v[i] / (1 - Math.pow(BETA2, iter));

                accum[i] = EvalParams.clampOne(i, accum[i] - LR * mHat / (Math.sqrt(vHat) + EPSILON));
                params[i] = EvalParams.clampOne(i, Math.round(accum[i]));
            }

            EvalParams.enforceMaterialOrdering(params);
            EvalParams.restoreInactive(params, owned, groupMask);
            EvalParams.restoreInactive(accum, owned, groupMask);

            if (recalibrateK) {
                double newK    = KFinder.findKFromFeatures(valFeatures, accum);
                double kDrift  = Math.abs(newK - k);
                if (kDrift < 0.001) {
                    LOG.info(String.format("[Adam/fast] K stable (drift=%.6f < 0.001), skipping recalibration", kDrift));
                } else {
                    LOG.info(String.format("[Adam/fast] K recalibrated: %.6f \u2192 %.6f (drift=%.6f)", k, newK, kDrift));
                    k = newK;
                }
            }

            double newMse = TunerEvaluator.computeMseFromFeatures(features, accum, k);
            long ms = Duration.between(iterStart, Instant.now()).toMillis();

            LOG.info(String.format("[Adam/fast] iter %3d  K=%.6f  MSE=%.8f  time=%dms",
                    iter, k, newMse, ms));

            if (metrics != null) {
                metrics.recordIteration(iter, currentMse, newMse);
                metrics.offerCheckpoint(iter, accum, k);
            }

            if (currentMse > 0 && Math.abs(currentMse - newMse) / currentMse < CONVERGENCE_THRESHOLD) {
                belowThresholdCount++;
                if (belowThresholdCount >= CONVERGENCE_PATIENCE
                        && (metrics == null || iter >= metrics.minIterationsBeforeConvergence)) {
                    LOG.info(String.format("[Adam/fast] converged after %d iterations (MSE delta < %.1e for %d consecutive iters)",
                            iter, CONVERGENCE_THRESHOLD, CONVERGENCE_PATIENCE));
                    currentMse = newMse;
                    converged = true;
                    break;
                }
            } else {
                belowThresholdCount = 0;
            }
            currentMse = newMse;
        }

        EvalParams.restoreInactive(accum, owned, groupMask);
        if (metrics != null) metrics.recordTermination(converged);
        return accum;
    }

    private static void requireIterations(int maxIters) {
        if (maxIters < 1) {
            throw new IllegalArgumentException("maxIters must be at least 1, got " + maxIters);
        }
    }

    /**
     * Convenience overload for feature-based tuning with {@link #DEFAULT_MAX_ITERATIONS}
     * and no group mask (all params updated).
     */
    public static double[] tuneWithFeatures(List<PositionFeatures> features,
                                            double[] initialParams,
                                            double k) {
        return tuneWithFeatures(features, initialParams, k, DEFAULT_MAX_ITERATIONS, true, null, features);
    }

    /**
     * Convenience overload without a group mask (all params updated).
     */
    public static double[] tuneWithFeatures(List<PositionFeatures> features,
                                            double[] initialParams,
                                            double k,
                                            int maxIters,
                                            boolean recalibrateK) {
        return tuneWithFeatures(features, initialParams, k, maxIters, recalibrateK, null, features);
    }

    /**
     * Computes the analytical gradient of the MSE objective using precomputed
     * feature vectors.
     *
     * <p>For each position p with sigmoid prediction s and outcome y:
     * <pre>
     *   dMSE/dParams[i] = (2/N) × Σ (s−y) × s×(1−s) × K×ln10/400 × dEval/dParams[i]
     * </pre>
     * For linear params, {@code dEval/dParams[i] = features.weights[i]}.
     * For the non-linear ATK params, the derivative involves the current-
     * params-dependent king-zone attacker weights and is computed per-position
     * via {@link PositionFeatures#accumulateGradient}.
     *
     * <p>No bitboard operations are performed here — all positional structure is
     * encoded in the precomputed feature vectors.
     */
    static double[] computeGradientFromFeatures(List<PositionFeatures> features,
                                    double[] params,
                                    double k) {
        int n = params.length;
        double kFactor = k * Math.log(10.0) / 400.0;

        double[] grad = features.parallelStream()
                .map(pf -> {
                    double[] localGrad = new double[n];
                    double eval   = pf.eval(params);
                    double sig    = TunerEvaluator.sigmoid(eval, k);
                    double factor = (sig - pf.outcome) * sig * (1.0 - sig) * kFactor;
                    pf.accumulateGradient(localGrad, params, factor);
                    return localGrad;
                })
                .collect(
                    () -> new double[n],
                    (acc, lg) -> { for (int i = 0; i < n; i++) acc[i] += lg[i]; },
                    (a,   b)  -> { for (int i = 0; i < n; i++) a[i]  +=  b[i]; }
                );

        double scale = 2.0 / features.size();
        for (int i = 0; i < n; i++) grad[i] *= scale;
        return grad;
    }

    /**
     * Computes the diagonal of the empirical Fisher information matrix.
     *
     * <p>For each parameter i: {@code fisherDiag[i] = mean_p( (∂L/∂p_i)^2 )}.
     * A low value indicates that the parameter has little gradient signal across the
     * corpus — i.e. the corpus is "starved" of positions that exercise feature i.
     *
     * @param features precomputed position features
     * @param params   current parameter array
     * @param k        sigmoid scaling constant
     * @return array of length {@code params.length}: diagonal Fisher estimates
     */
    public static double[] computeFisherDiagonal(List<PositionFeatures> features,
                                                 double[] params,
                                                 double k) {
        int n = params.length;
        double kFactor = k * Math.log(10.0) / 400.0;

        double[] fisherDiag = features.parallelStream()
                .map(pf -> {
                    double[] localFisher = new double[n];
                    double eval   = pf.eval(params);
                    double sig    = TunerEvaluator.sigmoid(eval, k);
                    double factor = (sig - pf.outcome) * sig * (1.0 - sig) * kFactor;
                    double[] localGrad = new double[n];
                    pf.accumulateGradient(localGrad, params, factor);
                    for (int i = 0; i < n; i++) {
                        localFisher[i] = localGrad[i] * localGrad[i];
                    }
                    return localFisher;
                })
                .collect(
                    () -> new double[n],
                    (acc, lf) -> { for (int i = 0; i < n; i++) acc[i] += lf[i]; },
                    (a,   b)  -> { for (int i = 0; i < n; i++) a[i]  +=  b[i]; }
                );

        double scale = 1.0 / features.size();
        for (int i = 0; i < n; i++) fisherDiag[i] *= scale;
        return fisherDiag;
    }

    // =========================================================================
    // L-BFGS optimizer (Issue #137)
    // =========================================================================

    /**
     * Counts how many positions activate each parameter (i.e. have a non-zero
     * feature contribution for that parameter index).
     *
     * <p>For sparse linear parameters: position activates index {@code i} iff
     * {@code i} appears in {@link PositionFeatures#indices}.
     * For the four ATK parameters: position activates {@code IDX_ATK_X} iff
     * the corresponding white or black attacker count is non-zero.
     *
     * @param features precomputed position feature list
     * @param n        total number of parameters ({@link EvalParams#TOTAL_PARAMS})
     * @return long[] of activation counts, one per parameter
     */
    public static long[] computeActivationCounts(List<PositionFeatures> features, int n) {
        return features.parallelStream()
                .collect(
                    () -> new long[n],
                    (acc, pf) -> {
                        for (int k = 0; k < pf.indices.length; k++) {
                            acc[pf.indices[k]]++;
                        }
                        if (pf.wN > 0 || pf.bN > 0) acc[EvalParams.IDX_ATK_KNIGHT]++;
                        if (pf.wB > 0 || pf.bB > 0) acc[EvalParams.IDX_ATK_BISHOP]++;
                        if (pf.wR > 0 || pf.bR > 0) acc[EvalParams.IDX_ATK_ROOK]++;
                        if (pf.wQ > 0 || pf.bQ > 0) acc[EvalParams.IDX_ATK_QUEEN]++;
                    },
                    (a, b) -> { for (int i = 0; i < n; i++) a[i] += b[i]; }
                );
    }

    // =========================================================================

    /** L-BFGS history length (number of (s, y) curvature pairs to retain). */
    private static final int LBFGS_M = 10;

    /** Gradient norm convergence threshold for L-BFGS: stop when ||∇L||₂ < this. */
    static final double LBFGS_GRAD_NORM_THRESHOLD = 1e-5;

    /**
     * Runs L-BFGS gradient descent using precomputed {@link PositionFeatures}.
     *
     * <p>Uses the standard two-loop recursion to compute the search direction
     * {@code p = H^{-1} · ∇L}. Stores the last {@value #LBFGS_M} parameter-gradient
     * difference pairs {@code (s_k, y_k)} in a circular buffer.
     * The logarithmic barrier gradient (same as the Adam path in Issue #134) is
     * included in all gradient computations so that curvature pairs reflect the
     * full augmented objective.
     *
     * <p>Primary convergence criterion: {@code ||∇L||₂ < 1e-5}. The {@code maxIters}
     * parameter acts as an emergency cap.
     *
     * @param features     precomputed position features
     * @param initialParams starting point (length {@link EvalParams#TOTAL_PARAMS})
     * @param k            sigmoid scaling constant (from {@link KFinder})
     * @param maxIters     emergency iteration cap
     * @param recalibrateK if {@code true}, re-runs {@link KFinder} after each iteration
     * @return tuned parameter array
     */
    public static double[] tuneWithFeaturesLBFGS(List<PositionFeatures> features,
                                                 double[] initialParams,
                                                 double k,
                                                 int maxIters,
                                                 boolean recalibrateK,
                                                 boolean[] groupMask,
                                                 List<PositionFeatures> valFeatures) {
        return tuneWithFeaturesLBFGS(features, initialParams, k, maxIters, recalibrateK, groupMask, valFeatures, null);
    }

    /**
     * Same as above and, when {@code metrics} is not null, records the iteration count, the MSE trail, whether the
     * run stopped on the iteration cap, and the final and minimum MSE for the post-run convergence gate (#274).
     */
    public static double[] tuneWithFeaturesLBFGS(List<PositionFeatures> features,
                                                 double[] initialParams,
                                                 double k,
                                                 int maxIters,
                                                 boolean recalibrateK,
                                                 boolean[] groupMask,
                                                 List<PositionFeatures> valFeatures,
                                                 TunerRunMetrics metrics) {
        requireIterations(maxIters);
        final int n = initialParams.length;
        final int m = LBFGS_M;

        double[] x = initialParams.clone();
        // Only active params are clamped; frozen and out-of-group ones keep their input value for the whole run.
        for (int i = 0; i < n; i++) {
            if (EvalParams.isActive(i, groupMask)) x[i] = EvalParams.clampOne(i, x[i]);
        }
        final double[] owned = x.clone();

        // Circular buffer for L-BFGS curvature pairs in continuous parameter space
        double[][] sList  = new double[m][];
        double[][] yList  = new double[m][];
        double[]   rhoArr = new double[m];
        int histLen  = 0;
        int histHead = 0;

        double currentMse = TunerEvaluator.computeMseFromFeatures(features, x, k);
        if (metrics != null) metrics.minMse = Math.min(metrics.minMse, currentMse);
        boolean converged = false;
        LOG.info(String.format("[L-BFGS] start  MSE=%.8f  n=%d  positions=%d  m=%d",
                currentMse, n, features.size(), m));

        double[] diagH = null;
        double[] grad = computeActiveGradient(features, x, k, groupMask);
        int belowThresholdCount = 0;

        for (int iter = 1; iter <= maxIters; iter++) {
            Instant iterStart = Instant.now();

            double[] pg = projectGradient(x, grad, groupMask);
            double gradNorm = activeGradNorm(pg, groupMask);
            if (gradNorm < LBFGS_GRAD_NORM_THRESHOLD) {
                LOG.info(String.format("[L-BFGS] converged at iteration %d — projected gradient norm: %.2e",
                        iter, gradNorm));
                converged = true;
                if (iter == 1 && metrics != null) metrics.recordImmediateConvergence(currentMse, gradNorm);
                break;
            }

            boolean usedInitialPrecond = false;
            double[] q;
            if (histLen == 0) {
                if (diagH == null) diagH = computeGaussNewtonDiagonal(features, x, k, groupMask);
                q = preconditionedDirection(pg, diagH, groupMask);
                usedInitialPrecond = true;
            } else {
                q = lbfgsDirection(pg, sList, yList, rhoArr, histLen, histHead);
            }
            projectSearchDirection(x, q, groupMask);

            if (dot(q, grad) <= 0.0) {
                LOG.warn(String.format("[L-BFGS] iter %d: non-descent direction detected, resetting history", iter));
                histLen  = 0;
                histHead = 0;
                if (diagH == null) diagH = computeGaussNewtonDiagonal(features, x, k, groupMask);
                q = preconditionedDirection(pg, diagH, groupMask);
                projectSearchDirection(x, q, groupMask);
                usedInitialPrecond = true;
            }

            // --- Projected Armijo backtracking line search (with bounded forward expansion on initial step) ---
            LineSearchResult ls = projectedLineSearch(features, x, k, currentMse, grad, q, groupMask, usedInitialPrecond);
            if (!ls.accepted && !usedInitialPrecond) {
                histLen  = 0;
                histHead = 0;
                diagH = computeGaussNewtonDiagonal(features, x, k, groupMask);
                q = preconditionedDirection(pg, diagH, groupMask);
                projectSearchDirection(x, q, groupMask);
                ls = projectedLineSearch(features, x, k, currentMse, grad, q, groupMask, true);
            }
            if (!ls.accepted) {
                LOG.info(String.format("[L-BFGS] converged at iteration %d — no further projected decrease", iter));
                converged = true;
                if (iter == 1 && metrics != null) metrics.recordImmediateConvergence(currentMse, gradNorm);
                break;
            }

            double[] xNext = ls.xNext;
            double newMse = ls.mseNext;

            // Recalibrate K if requested (on val features, before gradient update for next step)
            if (recalibrateK) {
                double newK   = KFinder.findKFromFeatures(valFeatures, xNext);
                double kDrift = Math.abs(newK - k);
                if (kDrift >= 0.001) {
                    LOG.info(String.format("[L-BFGS] K recalibrated: %.6f \u2192 %.6f (drift=%.6f)", k, newK, kDrift));
                    k = newK;
                    newMse = TunerEvaluator.computeMseFromFeatures(features, xNext, k);
                }
            }

            double[] newGrad = computeActiveGradient(features, xNext, k, groupMask);
            double[] sNew = new double[n];
            double[] yNew = new double[n];
            for (int i = 0; i < n; i++) {
                sNew[i] = xNext[i] - x[i];
                yNew[i] = newGrad[i] - grad[i];
            }
            double ys = dot(yNew, sNew);
            if (ys > 1e-20) {
                sList[histHead]  = sNew;
                yList[histHead]  = yNew;
                rhoArr[histHead] = 1.0 / ys;
                histHead = (histHead + 1) % m;
                if (histLen < m) histLen++;
            }

            x = xNext;
            grad = newGrad;

            long ms = Duration.between(iterStart, Instant.now()).toMillis();
            LOG.info(String.format("[L-BFGS] iter %3d  K=%.6f  MSE=%.8f  ||\u2207L||=%.2e  alpha=%.3g  time=%dms",
                    iter, k, newMse, gradNorm, ls.alpha, ms));

            if (metrics != null) {
                metrics.recordIteration(iter, currentMse, newMse);
                metrics.offerCheckpoint(iter, x, k);
            }

            if (currentMse > 0 && Math.abs(currentMse - newMse) / currentMse < LBFGS_CONVERGENCE_THRESHOLD) {
                belowThresholdCount++;
                if (belowThresholdCount >= CONVERGENCE_PATIENCE) {
                    LOG.info(String.format("[L-BFGS] converged after %d iterations (MSE delta < %.1e for %d consecutive iters)",
                            iter, LBFGS_CONVERGENCE_THRESHOLD, CONVERGENCE_PATIENCE));
                    converged = true;
                    break;
                }
            } else {
                belowThresholdCount = 0;
            }
            currentMse = newMse;
        }

        EvalParams.restoreInactive(x, owned, groupMask);
        if (metrics != null) metrics.recordTermination(converged);
        return x;
    }

    /**
     * Convenience overload for L-BFGS with {@link #DEFAULT_MAX_ITERATIONS}
     * and no group mask (all params updated).
     */
    public static double[] tuneWithFeaturesLBFGS(List<PositionFeatures> features,
                                                 double[] initialParams,
                                                 double k) {
        return tuneWithFeaturesLBFGS(features, initialParams, k, DEFAULT_MAX_ITERATIONS, true, null, features);
    }

    /**
     * Convenience overload without a group mask (all params updated).
     */
    public static double[] tuneWithFeaturesLBFGS(List<PositionFeatures> features,
                                                 double[] initialParams,
                                                 double k,
                                                 int maxIters,
                                                 boolean recalibrateK) {
        return tuneWithFeaturesLBFGS(features, initialParams, k, maxIters, recalibrateK, null, features);
    }

    // -------------------------------------------------------------------------
    // Private helpers
    // -------------------------------------------------------------------------

    private record LineSearchResult(boolean accepted, double[] xNext, double mseNext, double alpha) {}

    private static LineSearchResult projectedLineSearch(List<PositionFeatures> features,
                                                        double[] x, double k, double currentMse,
                                                        double[] grad, double[] dir, boolean[] groupMask,
                                                        boolean allowForwardExpand) {
        int n = x.length;
        double alpha = 1.0;
        double[] bestX = null;
        double bestMse = currentMse;
        double bestAlpha = 0.0;

        for (int bt = 0; bt < MAX_BACKTRACK_STEPS; bt++) {
            double[] xTrial = new double[n];
            double slope = 0.0;
            for (int i = 0; i < n; i++) {
                if (!EvalParams.isActive(i, groupMask)) {
                    xTrial[i] = x[i];
                } else {
                    xTrial[i] = EvalParams.clampOne(i, x[i] - alpha * dir[i]);
                    slope += grad[i] * (xTrial[i] - x[i]);
                }
            }
            if (slope < 0.0) {
                double mseTrial = TunerEvaluator.computeMseFromFeatures(features, xTrial, k);
                if (mseTrial <= currentMse + ARMIJO_C1 * slope) {
                    bestX = xTrial;
                    bestMse = mseTrial;
                    bestAlpha = alpha;
                    if (bt == 0 && allowForwardExpand) {
                        for (int exp = 0; exp < 4; exp++) {
                            double nextAlpha = alpha * 2.0;
                            double[] xExp = new double[n];
                            double expSlope = 0.0;
                            for (int i = 0; i < n; i++) {
                                if (!EvalParams.isActive(i, groupMask)) {
                                    xExp[i] = x[i];
                                } else {
                                    xExp[i] = EvalParams.clampOne(i, x[i] - nextAlpha * dir[i]);
                                    expSlope += grad[i] * (xExp[i] - x[i]);
                                }
                            }
                            if (expSlope >= 0.0) break;
                            double mseExp = TunerEvaluator.computeMseFromFeatures(features, xExp, k);
                            if (mseExp < bestMse) {
                                bestX = xExp;
                                bestMse = mseExp;
                                bestAlpha = nextAlpha;
                                alpha = nextAlpha;
                            } else {
                                break;
                            }
                        }
                    }
                    return new LineSearchResult(true, bestX, bestMse, bestAlpha);
                }
            }
            alpha *= 0.5;
        }
        return new LineSearchResult(false, x, currentMse, 0.0);
    }

    /**
     * Computes pure analytical MSE gradient from features, zeroed on frozen and out-of-group coordinates.
     */
    static double[] computeActiveGradient(List<PositionFeatures> features,
                                          double[] params,
                                          double k,
                                          boolean[] groupMask) {
        double[] grad = computeGradientFromFeatures(features, params, k);
        for (int i = 0; i < grad.length; i++) {
            if (!EvalParams.isActive(i, groupMask)) grad[i] = 0.0;
        }
        return grad;
    }

    /**
     * Projected gradient for box constraints {@code [PARAM_MIN, PARAM_MAX]}: zeroes components
     * pointing outside an active lower/upper bound.
     */
    static double[] projectGradient(double[] x, double[] grad, boolean[] groupMask) {
        double[] pg = new double[grad.length];
        for (int i = 0; i < grad.length; i++) {
            if (!EvalParams.isActive(i, groupMask)) continue;
            double g = grad[i];
            if (x[i] <= EvalParams.PARAM_MIN[i] + 1e-12 && g > 0.0) g = 0.0;
            else if (x[i] >= EvalParams.PARAM_MAX[i] - 1e-12 && g < 0.0) g = 0.0;
            pg[i] = g;
        }
        return pg;
    }

    private static void projectSearchDirection(double[] x, double[] dir, boolean[] groupMask) {
        for (int i = 0; i < dir.length; i++) {
            if (!EvalParams.isActive(i, groupMask)) { dir[i] = 0.0; continue; }
            if (x[i] <= EvalParams.PARAM_MIN[i] + 1e-12 && dir[i] > 0.0) dir[i] = 0.0;
            else if (x[i] >= EvalParams.PARAM_MAX[i] - 1e-12 && dir[i] < 0.0) dir[i] = 0.0;
        }
    }

    static double[] computeGaussNewtonDiagonal(List<PositionFeatures> features,
                                               double[] params,
                                               double k,
                                               boolean[] groupMask) {
        int n = params.length;
        double kFactor = k * Math.log(10.0) / 400.0;
        double[] diagH = features.parallelStream()
                .map(pf -> {
                    double[] localH = new double[n];
                    double sig = TunerEvaluator.sigmoid(pf.eval(params), k);
                    double sDeriv = sig * (1.0 - sig) * kFactor;
                    pf.accumulateGaussNewtonDiag(localH, params, 2.0 * sDeriv * sDeriv);
                    return localH;
                })
                .collect(
                    () -> new double[n],
                    (acc, lh) -> { for (int i = 0; i < n; i++) acc[i] += lh[i]; },
                    (a, b)    -> { for (int i = 0; i < n; i++) a[i]  +=  b[i]; }
                );
        double invN = features.isEmpty() ? 1.0 : 1.0 / features.size();
        for (int i = 0; i < n; i++) {
            diagH[i] = EvalParams.isActive(i, groupMask) ? diagH[i] * invN : 0.0;
        }
        return diagH;
    }

    private static double[] preconditionedDirection(double[] pg, double[] diagH, boolean[] groupMask) {
        double[] q = new double[pg.length];
        double maxAbs = 0.0;
        for (int i = 0; i < pg.length; i++) {
            if (!EvalParams.isActive(i, groupMask)) continue;
            q[i] = pg[i] / Math.max(diagH[i], 1e-8);
            maxAbs = Math.max(maxAbs, Math.abs(q[i]));
        }
        if (maxAbs > MAX_INIT_STEP_CP) {
            double scale = MAX_INIT_STEP_CP / maxAbs;
            for (int i = 0; i < q.length; i++) q[i] *= scale;
        }
        return q;
    }

    /**
     * L-BFGS two-loop recursion over the stored curvature pairs.
     * Returns {@code H · grad} where H is the implicit inverse Hessian approximation.
     */
    static double[] lbfgsDirection(double[] grad, double[][] sList, double[][] yList, double[] rhoArr,
                                   int histLen, int histHead) {
        final int n = grad.length;
        final int m = sList.length;
        double[] q = grad.clone();
        int k2 = Math.min(histLen, m);  // number of valid history entries
        double[] alpha = new double[m];

        // Pair j = 0 is the newest, j = k2 - 1 the oldest. The first loop walks newest to oldest and keeps
        // alpha[j] for the pair it came from, so the second loop can read the same pair back (#274).
        for (int j = 0; j < k2; j++) {
            int idx = ((histHead - 1 - j) % m + m) % m;
            alpha[j] = rhoArr[idx] * dot(sList[idx], q);
            axpy(-alpha[j], yList[idx], q);
        }

        // Scale by H_0 = (y^T s / y^T y) · I (Oren-Luenberger initial scaling)
        if (k2 > 0) {
            int last = ((histHead - 1) % m + m) % m;
            double ys  = 1.0 / rhoArr[last];         // y·s = 1/ρ
            double yy  = dot(yList[last], yList[last]);
            if (yy > 1e-20) {
                double h0 = ys / yy;
                for (int j = 0; j < n; j++) q[j] *= h0;
            }
        }

        // Second loop: oldest to newest.
        for (int j = k2 - 1; j >= 0; j--) {
            int idx = ((histHead - 1 - j) % m + m) % m;
            double beta = rhoArr[idx] * dot(yList[idx], q);
            axpy(alpha[j] - beta, sList[idx], q);
        }
        return q;
    }

    /**
     * L2 norm of the gradient over the parameters this run can move: frozen parameters (min equals max)
     * and, when a group mask is given, parameters outside the active group are left out, because their
     * gradient never turns into a step and would keep the convergence test from ever firing (#274).
     */
    static double activeGradNorm(double[] grad, boolean[] groupMask) {
        double sq = 0.0;
        for (int i = 0; i < grad.length; i++) {
            if (!EvalParams.isActive(i, groupMask)) continue;
            sq += grad[i] * grad[i];
        }
        return Math.sqrt(sq);
    }

    /** Returns the dot product of two equal-length vectors. */
    private static double dot(double[] a, double[] b) {
        double s = 0.0;
        for (int i = 0; i < a.length; i++) s += a[i] * b[i];
        return s;
    }

    /** In-place AXPY: {@code a += alpha * x}. */
    private static void axpy(double alpha, double[] x, double[] a) {
        for (int i = 0; i < a.length; i++) a[i] += alpha * x[i];
    }

    /**
     * Computes the analytical gradient of the MSE objective using finite difference
     * for dEval/dParam[i].
     *
     * <p>Finite difference is computed via {@code evaluateStatic} (not qsearch),
     * which is standard Texel tuning practice — qsearch only used for MSE with
     * final params to handle noisy positions.
     *
     * <p>For each position p with outcome y, predicted sigmoid s:
     * <pre>
     *   dMSE/d(params[i]) = (2/N) * Σ (s - y) * s * (1 - s) * (K * ln(10) / 400) * dEval/d(params[i])
     * </pre>
     *
     * <p>Thread-local params clone: to avoid 815× allocations per parameter per position,
     * each thread uses a single clone modified in-place: save → increment → eval → restore.
     * Thread-safe because gradient computation is read-only on params and the clone
     * is thread-local.
     *
     * <p>Per-position gradients are accumulated via a thread-safe collector instead of
     * a mutable identity in {@code reduce()}, avoiding data races.
     */
    static double[] computeGradient(List<LabelledPosition> positions,
                                    double[] params,
                                    double k) {
        int n = params.length;
        double kFactor = k * Math.log(10.0) / 400.0;

        // ThreadLocal for per-thread params clone (saves ~815 allocations per iteration)
        ThreadLocal<double[]> paramClone = ThreadLocal.withInitial(() -> params.clone());

        // Parallel stream: compute per-position gradient contributions
        double[] grad = positions.parallelStream()
                .map(lp -> {
                    double[] localGrad = new double[n];
                    PositionData pos = lp.pos();

                    // Static eval (no qsearch) for gradient finite difference
                    int eval = TunerEvaluator.evaluateStatic(pos, params);
                    double sig = TunerEvaluator.sigmoid(eval, k);
                    double errTerm = (sig - lp.outcome()) * sig * (1.0 - sig) * kFactor;

                    // Compute dEval/dParam[i] by finite difference
                    double[] pClone = paramClone.get();
                    for (int i = 0; i < n; i++) {
                        // Skip frozen parameters
                        if (EvalParams.PARAM_MIN[i] == EvalParams.PARAM_MAX[i]) continue;

                        // Save, modify +1, eval, restore to avoid 2 allocations
                        double saved = pClone[i];
                        pClone[i] = saved + 1.0;
                        int evalPlus = TunerEvaluator.evaluateStatic(pos, pClone);
                        pClone[i] = saved - 1.0;
                        int evalMinus = TunerEvaluator.evaluateStatic(pos, pClone);
                        pClone[i] = saved;  // restore to original

                        double dEval = (evalPlus - evalMinus) / 2.0;
                        localGrad[i] = errTerm * dEval;
                    }
                    return localGrad;
                })
                .collect(
                    () -> new double[n],
                    (gradAcc, localGrad) -> {
                        for (int i = 0; i < n; i++) gradAcc[i] += localGrad[i];
                    },
                    (grad1, grad2) -> {
                        for (int i = 0; i < n; i++) grad1[i] += grad2[i];
                    }
                );

        // Average over positions
        double scale = 2.0 / positions.size();
        for (int i = 0; i < n; i++) {
            grad[i] *= scale;
        }

        return grad;
    }
}
