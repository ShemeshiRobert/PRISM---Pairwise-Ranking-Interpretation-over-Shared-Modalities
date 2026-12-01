"""Stage-0 gate reference prototype (synthetic data only).

Shows that the corrected Stage-0 spec in PRISM_CONTEXT.md section 7 runs end to end.
It is a single script for checking, not repo-style code: port it into the notebook
and prism/ package following CLAUDE.md. Tested with xai-sharp 0.1.1, lightgbm 4.7.0,
shap 0.54.1, scikit-learn 1.9.1. Runtime about two minutes on CPU.
"""
import json
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from scipy.stats import kendalltau
from sharp import ShaRP
from sklearn.ensemble import IsolationForest
from sklearn.metrics import ndcg_score
from sklearn.model_selection import train_test_split

SEED = 42
N = 1000
STRUCTURAL = -999.0
GENUINE = -998.0
SHARED = ["size_log", "is_deleted", "dev_usb", "ext_mismatch", "noise"]
DOC_ONLY = ["sensitivity_rate", "text_entropy"]
IMG_ONLY = ["exif_stripped", "cnn_doc_likeness"]
FEATURES = SHARED + DOC_ONLY + IMG_ONLY

rng = np.random.default_rng(SEED)


def generate() -> pd.DataFrame:
    is_doc = rng.random(N) < 0.6
    df = pd.DataFrame({
        "modality": np.where(is_doc, "document", "image"),
        "size_log": rng.normal(5.0, 1.0, N),
        "is_deleted": (rng.random(N) < 0.15).astype(float),
        "dev_usb": (rng.random(N) < 0.2).astype(float),
        "ext_mismatch": (rng.random(N) < 0.05).astype(float),
        "noise": rng.normal(0, 1, N),
        "sensitivity_rate": np.where(is_doc, rng.gamma(1.0, 1.0, N), np.nan),
        "text_entropy": np.where(is_doc, rng.normal(4.5, 0.4, N), np.nan),
        "exif_stripped": np.where(~is_doc, (rng.random(N) < 0.3).astype(float), np.nan),
        "cnn_doc_likeness": np.where(~is_doc, rng.beta(2, 5, N), np.nan),
    })
    # some JPEG-less images: exif_stripped not applicable within the image modality
    no_exif_format = (~is_doc) & (rng.random(N) < 0.3)
    df.loc[no_exif_format, "exif_stripped"] = np.nan
    # genuine missingness: carved files lose size/timestamps-like signal
    carved = rng.random(N) < 0.08
    df.loc[carved, "size_log"] = np.nan
    df["carved"] = carved
    df["z_true"] = oracle_score(df)
    z = df["z_true"] + rng.normal(0, 0.4, N)
    grade = np.zeros(N, dtype=int)
    grade[z >= np.quantile(z, 0.90)] = 1
    grade[z >= np.quantile(z, 0.96)] = 2
    df["grade"] = grade
    return df


def oracle_score(df: pd.DataFrame) -> np.ndarray:
    """Known ground-truth suspiciousness. Inapplicable or missing values contribute nothing."""
    g = lambda c: np.nan_to_num(np.where(df[c].to_numpy(float) < -900, np.nan, df[c].to_numpy(float)))
    return (1.5 * g("dev_usb") * g("is_deleted") + 1.0 * g("ext_mismatch")
            + 0.6 * g("sensitivity_rate") + 0.9 * g("exif_stripped") + 1.2 * g("cnn_doc_likeness"))


def encode(df: pd.DataFrame, strategy: str) -> pd.DataFrame:
    X = df[FEATURES].copy()
    if strategy == "native_nan":
        return X
    if strategy == "two_sentinels":
        structural = pd.DataFrame(False, index=X.index, columns=FEATURES)
        structural.loc[df.modality == "image", DOC_ONLY] = True
        structural.loc[df.modality == "document", IMG_ONLY] = True
        X = X.mask(structural, STRUCTURAL)
        return X.fillna(GENUINE)
    if strategy == "one_sentinel":
        return X.fillna(STRUCTURAL)
    if strategy == "zero_fill":
        return X.fillna(0.0)
    if strategy == "mean_fill":
        return X.fillna(X.mean())
    raise ValueError(strategy)


def oracle_fn(X: np.ndarray) -> np.ndarray:
    return oracle_score(pd.DataFrame(np.atleast_2d(X), columns=FEATURES))


def fit_lgbm(X, y):
    return lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, random_state=SEED, verbose=-1).fit(np.asarray(X, float), np.asarray(y))


def ndcg10(grades, scores):
    return float(ndcg_score(np.asarray(grades)[None, :], np.asarray(scores)[None, :], k=10))


def main():
    t0 = time.time()
    df = generate()
    y = (df.grade >= 1).astype(int)
    tr, te = train_test_split(df.index, test_size=0.3, stratify=df.grade, random_state=SEED)
    out = {}

    # Test 1: plumbing check, scored on the held-out split only
    Xn = encode(df, "native_nan")
    model = fit_lgbm(Xn.loc[tr], y.loc[tr])
    Xs = encode(df, "two_sentinels")
    iso = IsolationForest(random_state=SEED).fit(Xs.loc[tr])
    s_lgbm = model.predict_proba(Xn.loc[te].to_numpy())[:, 1]
    s_iso = -iso.score_samples(Xs.loc[te])
    s_rand = rng.random(len(te))
    g = df.grade.loc[te]
    out["test1"] = {"ndcg_lgbm": ndcg10(g, s_lgbm), "ndcg_iso": ndcg10(g, s_iso), "ndcg_random": ndcg10(g, s_rand)}
    out["test1"]["passed"] = out["test1"]["ndcg_lgbm"] - out["test1"]["ndcg_iso"] > 0.20 and out["test1"]["ndcg_lgbm"] > out["test1"]["ndcg_random"]

    # naive ShaRP on NaN data: coverage evidence
    try:
        ShaRP(qoi="rank", target_function=lambda X: model.predict_proba(X)[:, 1], random_state=SEED).fit(Xn.loc[tr].to_numpy())
        out["naive_sharp_nan"] = "accepted"
    except ValueError as e:
        out["naive_sharp_nan"] = f"ValueError: {e}"

    # pairs: top-scored test items vs others, mixed modalities
    top = pd.Series(s_lgbm, index=te).sort_values(ascending=False)
    flagged = list(top.index[:20])
    pairs = [(flagged[i], flagged[j]) for i in range(0, 20, 2) for j in (i + 1,)]
    cross = [(a, b) for a in flagged[:10] for b in flagged[10:] if df.modality[a] != df.modality[b]][:10]
    pairs = pairs + cross

    # Test 2: ShaRP (rank QoI) vs SHAP difference, same encoded data the explainer needs
    Xs_np = Xs.to_numpy()
    m2 = fit_lgbm(Xs.loc[tr], y.loc[tr])
    f2 = lambda X: m2.predict_proba(X)[:, 1]
    xai = ShaRP(qoi="rank", target_function=f2, measure="shapley", random_state=SEED)
    xai.fit(Xs.loc[te].to_numpy())
    bg = Xs.loc[tr].sample(100, random_state=SEED).to_numpy()
    expl = shap.TreeExplainer(m2, data=bg, feature_perturbation="interventional", model_output="probability")
    taus, top_same, eff_err = [], [], []
    cohort_scores = f2(Xs.loc[te].to_numpy())
    for a, b in pairs:
        pa = np.asarray(xai.pairwise(Xs.loc[a].to_numpy(), Xs.loc[b].to_numpy()))
        sv = expl.shap_values(Xs.loc[[a, b]].to_numpy())
        sd = sv[0] - sv[1]
        taus.append(kendalltau(np.abs(pa), np.abs(sd)).statistic)
        top_same.append(int(np.argmax(np.abs(pa)) == np.argmax(np.abs(sd))))
        ra = (cohort_scores > f2(Xs.loc[[a]].to_numpy())[0]).sum()
        rb = (cohort_scores > f2(Xs.loc[[b]].to_numpy())[0]).sum()
        eff_err.append(float(abs(pa.sum() - (rb - ra))))  # ShaRP rank QoI: positive when a outranks b
    out["test2"] = {"n_pairs": len(pairs), "median_tau_b": float(np.nanmedian(taus)),
                    "share_same_top_feature": float(np.mean(top_same)), "max_efficiency_error": max(eff_err)}

    # Test 3: strategies vs oracle attributions on cross-modal pairs
    xo = ShaRP(qoi="rank", target_function=oracle_fn, random_state=SEED)
    res = {}
    for strat in ["two_sentinels", "one_sentinel", "zero_fill", "mean_fill"]:
        Xe = encode(df, strat)
        m = fit_lgbm(Xe.loc[tr], y.loc[tr])
        fx = lambda X, m=m: m.predict_proba(X)[:, 1]
        xs = ShaRP(qoi="rank", target_function=fx, random_state=SEED)
        xs.fit(Xe.loc[te].to_numpy())
        xo.fit(Xe.loc[te].to_numpy() if strat in ("two_sentinels", "one_sentinel") else Xs.loc[te].to_numpy())
        tau = []
        for a, b in cross:
            pm = np.asarray(xs.pairwise(Xe.loc[a].to_numpy(), Xe.loc[b].to_numpy()))
            po = np.asarray(xo.pairwise(Xs.loc[a].to_numpy(), Xs.loc[b].to_numpy()))
            tau.append(kendalltau(np.abs(pm), np.abs(po)).statistic)
        res[strat] = float(np.nanmedian(tau))
    out["test3_median_tau_vs_oracle"] = res
    out["runtime_s"] = round(time.time() - t0, 1)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()