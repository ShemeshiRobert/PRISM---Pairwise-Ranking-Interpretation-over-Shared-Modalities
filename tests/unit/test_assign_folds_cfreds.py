"""Unit tests for the fold invariants, on a small synthetic label table."""

import pandas as pd
import pytest
from assign_folds_cfreds import N_FOLDS, N_REPEATS, assign_folds, check_folds


@pytest.fixture
def labels() -> pd.DataFrame:
    """Ten seeds with three copies each, ten searches of two records, 60 singles."""
    groups = [(2, f"seed{i}") for i in range(10) for _ in range(3)]
    groups += [(1, f"search{i}") for i in range(10) for _ in range(2)]
    groups += [(0, f"single{i}") for i in range(60)]
    table = pd.DataFrame(groups, columns=["grade", "group_id"])
    return table.assign(exhibit_id=[f"x{i}" for i in range(len(table))])


def test_every_exhibit_is_tested_once_per_repeat(labels: pd.DataFrame) -> None:
    folds = assign_folds(labels)
    assert len(folds) == len(labels) * N_REPEATS
    assert not folds.duplicated(["repeat", "exhibit_id"]).any()
    assert set(folds["fold"]) == set(range(N_FOLDS))


def test_groups_stay_in_one_fold(labels: pd.DataFrame) -> None:
    merged = assign_folds(labels).merge(labels, on="exhibit_id")
    assert merged.groupby(["repeat", "group_id"])["fold"].nunique().eq(1).all()


def test_every_fold_holds_every_grade(labels: pd.DataFrame) -> None:
    merged = assign_folds(labels).merge(labels, on="exhibit_id")
    assert merged.groupby(["repeat", "fold"])["grade"].nunique().eq(3).all()


def test_folds_are_reproducible_and_differ_between_repeats(
    labels: pd.DataFrame,
) -> None:
    folds = assign_folds(labels)
    pd.testing.assert_frame_equal(folds, assign_folds(labels))
    by_repeat = folds.pivot(index="exhibit_id", columns="repeat", values="fold")
    assert by_repeat.T.drop_duplicates().shape[0] == N_REPEATS


def test_check_rejects_a_split_group(labels: pd.DataFrame) -> None:
    folds = assign_folds(labels)
    folds.loc[folds["exhibit_id"].eq("x0"), "fold"] += 1
    with pytest.raises(ValueError, match="split across folds"):
        check_folds(folds, labels)


def test_check_rejects_a_missing_exhibit(labels: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="exactly once"):
        check_folds(assign_folds(labels).iloc[1:], labels)
