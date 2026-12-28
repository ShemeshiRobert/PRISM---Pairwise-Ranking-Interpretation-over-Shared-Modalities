"""Assign CFReDS exhibits to cross-validation folds (docs/benchmark_plan.md, section 1.1).

Repeated stratified group k-fold, 5 folds x 5 repeats. Exhibits that share a group_id
(every copy of one seed document, duplicate records of one search, one email thread) land
in the same fold, so the model is never tested on a copy of something it trained on.
Stratifying on grade keeps the rare grade 1 and grade 2 groups spread across folds.

Input:  data/labels/cfreds_labels.csv
Output: data/processed/cfreds/folds.csv (exhibit_id, repeat, fold)
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

logger = logging.getLogger(__name__)

N_FOLDS, N_REPEATS, BASE_SEED = 5, 5, 42


def split_once(labels: pd.DataFrame, repeat: int) -> pd.DataFrame:
    """Fold assignment for one repeat, seeded so that reruns give the same folds."""
    cv = StratifiedGroupKFold(
        n_splits=N_FOLDS, shuffle=True, random_state=BASE_SEED + repeat
    )
    splits = cv.split(labels, labels["grade"], groups=labels["group_id"])
    return pd.concat(
        pd.DataFrame(
            {
                "exhibit_id": labels["exhibit_id"].iloc[test_idx],
                "repeat": repeat,
                "fold": fold,
            }
        )
        for fold, (_, test_idx) in enumerate(splits)
    )


def assign_folds(labels: pd.DataFrame) -> pd.DataFrame:
    """Return one row per exhibit and repeat with its test fold."""
    return pd.concat(
        [split_once(labels, repeat) for repeat in range(N_REPEATS)], ignore_index=True
    )


def check_folds(folds: pd.DataFrame, labels: pd.DataFrame) -> None:
    """Raise ValueError if an exhibit is missing or repeated, or a group is split."""
    expected = sorted(labels["exhibit_id"])
    for repeat, rows in folds.groupby("repeat"):
        if sorted(rows["exhibit_id"]) != expected:
            raise ValueError(
                f"repeat {repeat} does not hold every exhibit exactly once"
            )
    merged = folds.merge(labels[["exhibit_id", "group_id"]], on="exhibit_id")
    folds_per_group = merged.groupby(["repeat", "group_id"])["fold"].nunique()
    if folds_per_group.gt(1).any():
        raise ValueError("a group is split across folds")


def log_balance(folds: pd.DataFrame, labels: pd.DataFrame) -> None:
    merged = folds.merge(labels[["exhibit_id", "grade"]], on="exhibit_id")
    sizes = merged.groupby(["repeat", "fold", "grade"]).size().unstack(fill_value=0)
    for (repeat, fold), row in sizes.iterrows():
        logger.info("folds repeat=%d fold=%d grades=%s", repeat, fold, row.to_dict())


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Assign CFReDS exhibits to folds.")
    ap.add_argument(
        "--labels", type=Path, default=Path("data/labels/cfreds_labels.csv")
    )
    ap.add_argument("--out", type=Path, default=Path("data/processed/cfreds/folds.csv"))
    return ap.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args()
    labels = pd.read_csv(args.labels, dtype={"exhibit_id": str, "group_id": str})
    folds = assign_folds(labels)
    check_folds(folds, labels)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    folds.to_csv(args.out, index=False)
    log_balance(folds, labels)


if __name__ == "__main__":
    main()
