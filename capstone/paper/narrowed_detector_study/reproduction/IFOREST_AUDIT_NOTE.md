# Post-hoc audit note: standalone Isolation Forest comparator

The frozen `iforest_baseline_extension_results.json` was produced by the local
protocol's alert expression:

```text
predict == -1 OR clip(0.5 - decision_function, 0, 1) > score_threshold
```

Every tested score threshold is greater than 0.5. For a fitted scikit-learn
Isolation Forest, `predict == -1` is the outlier side of the zero decision
boundary. If the normalized score exceeds a threshold greater than 0.5, then
`0.5 - decision_function > threshold`, so `decision_function < 0` and
`predict == -1`. Therefore, the score-threshold condition is a subset of the
predict condition; the OR adds no alerts and is exactly equivalent to
`predict == -1` for the frozen grid `[0.55, 0.65, 0.75, 0.85]`. The reverse
implication does not hold: some outlier predictions have normalized scores
below a particular tested threshold.

The stored metrics therefore remain interpretable as the standard Isolation
Forest prediction rule with validation-selected contamination 0.01. The
score-threshold sweep did not tune an additional operating parameter. This
correction does not change the frozen predictions, metrics, seed cohort,
protocol timestamps, or original script hash. It narrows the interpretation
of the result and is explicitly post hoc; it is not presented as part of the
original local protocol.

Run `python reproduction/verify_iforest_predict_equivalence.py` from the bundle
root to regenerate seeds 142--161, compare their data hashes and per-seed
metrics with the frozen artifact, and verify threshold equivalence. This is a
reproduction/audit of already-scored traces, not a new independent evaluation.
