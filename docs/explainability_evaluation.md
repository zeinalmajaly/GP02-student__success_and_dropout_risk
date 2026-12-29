# v0.3.0 Explainability Evaluation

## Scope and execution

Tests use synthetic student identifiers and synthetic, fitted scikit-learn pipeline/model fixtures. A deterministic TreeExplainer stand-in validates the module's contracts and arithmetic. Separate predictor and API integration tests open the published v0.2.0 artifact and matching checksum-bound background, so the current SHAP 0.54.1 runtime behavior and real-model additivity are also exercised.

Commands executed on 2026-12-25:

- `\.venv\Scripts\python.exe -m pytest tests/test_explainability.py tests/test_predictor.py::test_registered_project_artifact_returns_real_model_probabilities tests/test_api.py::test_prediction_api_runs_published_model_and_persists_real_result -q` — **10 passed**.
- `\.venv\Scripts\python.exe -m pytest -q` — **76 passed, 4 warnings**.

The real-model integration tests now pass with the exact tree-path-dependent SHAP configuration.

## Test cases and results

| Case | Test and expected result | Actual result | Status |
|---|---|---|---|
| Valid individual explanation | A synthetic student input generates a structured explanation with predicted class, probability, model version, method and feature values/contributions. | Returned the expected structured response from the fixture. | PASS |
| Correct predicted class | Explanation class matches the selected class returned by the same fitted pipeline/model. | Class and class probability matched the model prediction. | PASS |
| Model version | Result reports the loaded model context's version. | Fixture version was preserved. | PASS |
| Feature names and pipeline alignment | Factors use original allowlisted names and values after mapping from transformed columns. | Names matched the allowlist; preprocessing pipeline compatibility was exercised. | PASS |
| Contribution ranking and direction | Factors are ordered by absolute contribution; sign determines increase/decrease for selected class. | Ordering and directions matched expected values. | PASS |
| Additivity on correct output scale | Base value plus grouped feature contributions reconstructs the selected class output on the configured probability scale within `RECONSTRUCTION_ATOL` (`1e-5`). | Synthetic fixture and real published-model inference reconstructed within tolerance. | PASS |
| Invalid or missing input | Invalid student identifier and incomplete feature inputs raise the documented input error. | Both invalid-input paths were rejected. | PASS |
| Unavailable model/background | Missing model context and unavailable or incompatible explanation background fail clearly without returning fabricated factors. | Expected errors were raised. | PASS |
| Multiclass explanation | Class-specific explanation and probability handling support Dropout, Enrolled and Graduate. | Class-specific result was checked; the global fixture covered all three classes. | PASS |
| Prediction/explanation consistency | Prediction and explanation use the same model context and selected class. | The predictor fixture returned matching version, class and probability. | PASS |
| Global importance | Mean absolute contributions are aggregated per class and equally across classes, ranked, reproducible, and exported in JSON/CSV/SVG formats. | Ranking, class values, equal-class aggregation, deterministic repeat and export outputs matched expectations. | PASS |
| Existing model artifact integration | Real registered v0.2.0 model can be loaded for existing API/predictor integration tests. | Published-model predictor and API tests passed with real SHAP inference and persisted factors. | PASS |

The focused tests are in `tests/test_explainability.py` and `tests/test_background.py`. The global importance API validation is in `tests/test_api.py::test_global_feature_importance_endpoint_returns_versioned_summary` and passed in the full run.

## Full-suite results

The repository test run completed with **76 passed**. The four warnings were framework deprecations concerning FastAPI startup events and an HTTP status constant.

## Release reproduction

With `UCI_REPRO_DIR` pointing to the temporary model directory and `SHAP_REPRO_DIR` to its regenerated global export, `python -m pytest tests -q --disable-warnings --tb=short` passed all 216 tests with 8 warnings in 122.48 seconds.

On 2026-12-29, the [companion procedure](explainability_design.md#33-generate-the-companion-for-a-new-forest) ran against the temporary `reproduction-fe0c567-repeat` forest using Python 3.13.0, pandas 3.1.2, NumPy 2.6.0, scikit-learn 1.10.0, joblib 1.6.0 and SHAP 0.54.1. Publication used a separate temporary SQLite database. The existing release remained unchanged.

- **Background.** The 100 selected positions and all 2,600 feature values matched production. The regenerated file's SHA-256 was `0480a61fbd2ea62b9b7d0cc7f7cb630defe3d75fc5df639a5947465c4eb8d950`. The companion refers to the new version and model digest `8e1206e822c759e2fa62d9e6fbba9c038aa964d7a3a61d01e5459d1d7a2f462b`. The publisher verified the pair with real inference and explanation before inserting it.
- **Individual explanations.** The first held-out prediction of each class was checked against the matching column of `predict_proba`. All 209 transformed columns mapped to the 26 approved source features. Summing signed contributions by source and adding the predicted-class baseline produced absolute errors of 2.23e-14 for Dropout (row 1), 1.13e-12 for Enrolled (row 47) and 3.23e-13 for Graduate (row 0). Positions are zero-based.
- **Tolerance.** A separate batch check applied the same raw tree-path explainer to all 664 held-out rows, summed the transformed attributions, added the class baselines and selected each row's predicted class. The largest absolute error was 5.84e-11. No row exceeded 1e-5. The service now enforces the design tolerance of 1e-5 instead of the earlier 5e-5. A regression test rejects a 2e-5 mismatch. The SHAP computation is unchanged.
- **Global comparison.** Recomputing on the 664 held-out records reproduced all 26 ranks, 26 aggregate scores and 78 per-class scores exactly. The JSON differs in model and background IDs, export timestamp and retrieval metadata (the original described a live fetch, the reproduction used the fingerprinted local CSV). The CSV text matches after newline normalization. The SVG title identifies the experiment version. These differences do not affect importance values.

## Limitations

- The focused synthetic tests use a deterministic TreeExplainer stand-in; real SHAP behavior is separately verified by the predictor/API integration tests.
- Tree-path-dependent raw SHAP values are used because the interventional probability mode produced a 0.004919 probability additivity mismatch with SHAP 0.54.1 for this fitted forest.
- The companion background remains checksum-bound and validated for provenance, but tree-path-dependent SHAP does not consume it as a feature-dependence sample.
- Equal-class mean absolute SHAP importance is a descriptive global summary. It does not show an individual student's reason, establish causation, or assess fairness. Correlated features can share or shift attribution, and sensitive-attribute exclusion alone does not eliminate proxy effects or bias.
- Reproducibility was checked on synthetic fixtures and the release cohort in the recorded environment. Serialization and numerical results may vary with library versions.
