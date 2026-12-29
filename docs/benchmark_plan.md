# PRISM benchmark plan

Version 1.1, 2026-12-29. Status: agreed scope for the PoC and dissertation evaluation.

This document fixes what each research question is compared against, how it is measured and how results are reported. It is written before any real-data results exist. Changes after that point go in the change log at the bottom with a reason.

## 1. Evaluation setup

### 1.1 Data and splits

| Dataset | Role | Split |
|---|---|---|
| Synthetic (Stage-0 generator) | Pipeline correctness and RQ3 ground truth | Fresh draw per run, fixed seeds |
| CFReDS Data Leakage Case | Development, tuning and main results | Repeated GroupKFold, 5 folds x 5 repeats, grouped by seed document |
| M57-Patents (Charlie, Terry) | Out-of-case check | Leave-one-storyline-out: train on CFReDS + Terry, test on Charlie, then train on CFReDS + Charlie, test on Terry |

Grouping rule: every copy of the same seed document stays in the same fold, so the model never sees a copy of a test document during training. Items not linked to any seed document each form their own group.

Freeze rule: schema, extractors, model settings and the Stage 1 threshold are frozen before each M57 storyline is scored. No tuning happens on a held-out storyline.

### 1.2 Pipeline being evaluated

Stage 1 classifies items as flagged or not flagged. Stage 2 ranks items by LightGBM suspiciousness score. Pairwise explanations are produced for pairs of flagged items.

### 1.3 Relevance grades

Grades come from `docs/label_protocol.md`: 2 stolen document, 1 relevant to the theft, 0 innocent. For NDCG the gain of an item is 2^grade minus 1, which gives 0, 1 and 3.

## 2. RQ1: one schema, one ranker over heterogeneous evidence

Question: can a single named-feature schema represent documents, emails and web activity well enough that one ranker produces a good joint ordering?

### 2.1 Systems compared

| System | Description |
|---|---|
| PRISM | LightGBM classifier on the full schema, items sorted by predicted probability |
| Random | Items in random order, averaged over 100 shuffles |
| Recency | Items sorted by most recent activity time |
| Rule-based | Hand-weighted score over a few behavioural features. Weights fixed and documented before any results are seen. Stands for the hand-designed approach |
| Logistic regression | Same features as PRISM, linear model |
| Ko and Kim style text baseline | TF-IDF + LinearSVC on item text. Evaluated on text-bearing items only and reported as a separate text-only comparison |

### 2.2 Metrics

| Metric | Why |
|---|---|
| NDCG@10 (primary) | Rewards putting the most relevant items at the top, using graded relevance |
| Recall@10 | Share of relevant items an examiner finds in the first 10 |
| PR-AUC | Overall ranking quality when relevant items are rare |
| Stage 1 recall, false negative rate, MCC | Checks the flagging step. Recall comes first because a missed item costs more than a false alarm |

Accuracy is not reported on its own because relevant items are rare and a model that flags nothing would still score highly.

### 2.3 Ablations (minimum set)

1. Feature groups: remove one group at a time (A metadata, B activity, C document) and measure the change in NDCG@10.
2. Shortcut check: any single feature with AUC of 0.95 or above is flagged by `diagnose_features.py`, and the model is rerun without it.
3. A11 off_hours_activity: kept in the schema and tested by removal. The result is reported either way and compared with CERT findings that IP theft mostly happens in business hours.

## 3. RQ2: pairwise explanations and how they differ from score explanations

Question: can an adapted ShaRP explainer produce pairwise attributions between items that fill different feature subsets, in one shared vocabulary, and where do these differ from score-based attributions?

### 3.1 Pairs explained

1. All pairs among the top 10 flagged items in each test fold.
2. All cross-type pairs in that set, for example an email against a document. These are the pairs where items fill different feature subsets, so they are reported separately.

### 3.2 Methods compared

| Method | Description |
|---|---|
| ShaRP pairwise | `qoi="rank"`, attributions sum to rank(b) minus rank(a) |
| SHAP difference | TreeExplainer, interventional, probability output. Attribution of b minus attribution of a |
| Random attribution | Random values with the same total, as a floor |

### 3.3 Metrics

| Metric | What it shows |
|---|---|
| Efficiency error | ShaRP attributions must add up to the rank gap. Expected below 1e-9 |
| Kendall tau-b between feature orderings | How far ShaRP and SHAP agree on which features matter most |
| Top-1 agreement and top-3 overlap | How often both methods name the same leading features |
| Sign disagreement rate | How often the methods disagree on whether a feature pushed an item up or down |
| Deletion fidelity | Replace the top 3 features of the higher-ranked item with the other item's values and check whether the order flips. Compared against removing 3 random features |

Values are compared by ordering, not by raw size, because ShaRP works in rank units and SHAP works in probability units.

## 4. RQ3: handling features that do not apply

Question: how should missing and inapplicable features be handled in coalition sampling and pairwise baselines, and does the choice change the explanations?

### 4.1 Strategies compared

| Strategy | Description |
|---|---|
| Two codes (PRISM) | -999 structural, -998 genuine or unavailable |
| One code | -999 for every missing value |
| Zero-fill | 0 for every missing value |
| Mean-fill | Column mean for every missing value |
| Plain NaN | No encoding. ShaRP cannot run, so this is recorded as a coverage failure |

### 4.2 Metrics

| Metric | What it shows |
|---|---|
| Kendall tau-b against oracle attributions | How close each strategy gets to the known true explanation on synthetic data |
| Top-1 agreement with oracle | Whether the leading feature is correct |
| Top-feature change between strategies | Whether the choice alters what an investigator would be told on real data |
| Coverage | Share of pairs that can be explained at all |

### 4.3 Required fix before RQ3 runs

The current synthetic oracle favours zero-fill because its scoring function treats missing values in a way that matches that strategy. The oracle must be redefined so it does not depend on any of the encodings being compared. This is a blocking task for RQ3.

## 5. Statistics and reporting

1. CFReDS results are reported as mean and standard deviation over 25 fold scores, with a 95% bootstrap confidence interval.
2. The main paired comparison between PRISM and each baseline is the corrected resampled t-test (Nadeau and Bengio, 2003, Machine Learning journal). Repeated cross-validation rounds share most of their training data, so the 25 fold scores are not independent and a plain Wilcoxon test can overstate significance. The corrected test raises the variance estimate to allow for this overlap.
3. A Wilcoxon signed-rank test on the same paired fold scores is kept as a secondary check. Five folds alone cannot reach p below 0.05 with this test, which is why the folds are repeated. Its result is reported with the dependence between folds stated as a limitation.
4. M57 results are single runs per storyline, reported as point values with a bootstrap confidence interval over items. No significance test is run on M57.
5. All results are written to `results/evaluation/` as JSON, one file per RQ, with the git commit hash and random seeds recorded.

The Nadeau and Bengio citation must be verified against the original paper before it is used in the dissertation. It is older than 2020 and falls under the exception for foundational papers. The test is planned here and not yet implemented.

## 6. Deferred to future work

These are useful but not needed to answer the three RQs within the timeline.

1. IsolationForest as an unsupervised baseline.
2. Separate LightGBM models per exhibit type.
3. A full transfer ablation across operating systems.
4. Kendall's W across more than two explanation methods.

## Change log

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-25 | First version. Scope agreed after supervisor confirmed ranking as the core with classification as Stage 1 |
| 1.1 | 2026-12-29 | Section 5: the corrected resampled t-test becomes the main paired comparison and Wilcoxon a secondary check, because repeated folds are not independent. Bootstrap confidence intervals are unchanged. Made before any real-data results exist |