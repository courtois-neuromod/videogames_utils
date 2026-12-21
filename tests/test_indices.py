"""IndexGlobal and IndexLevel count the repetitions of runs removed from the dataset,
listed in ``code/removed_repetitions.tsv``."""
import os

import pandas as pd
import pytest

pytest.importorskip("stable_retro")
from videogames_utils.events.emit import RAW_REPETITION  # noqa: E402
from videogames_utils.replays import collect_repetitions  # noqa: E402


def run_file(root, ses, run, levels):
    """A plain events file of sub-01 with one repetition per level, each with its ``.bk2``."""
    folder = root / "sub-01" / f"ses-{ses}" / "func"
    folder.mkdir(parents=True, exist_ok=True)
    seen = {}
    rows = []
    for level in levels:
        n = seen.get(level, 0)
        seen[level] = n + 1
        rows.append({"trial_type": RAW_REPETITION, "level": level, "stim_file":
                     f"sub-01/ses-{ses}/gamelogs/sub-01_ses-{ses}_task-x_level-{level}_rep-{n:03d}.bk2"})
    pd.DataFrame(rows).to_csv(folder / f"sub-01_ses-{ses}_task-x_run-{run}_events.tsv", sep="\t", index=False)


def indices(root):
    reps = collect_repetitions(str(root))
    return [(r.session, r.run, r.idx_in_run, r.global_idx, r.level_idx) for r in reps.itertuples()]


def dataset(tmp_path):
    run_file(tmp_path, "001", "01", ["a", "b"])
    run_file(tmp_path, "001", "03", ["a", "a"])
    return tmp_path


def test_without_a_table_only_the_events_files_count(tmp_path):
    assert indices(dataset(tmp_path)) == [
        ("ses-001", "run-01", 0, 0, 0), ("ses-001", "run-01", 1, 1, 0),
        ("ses-001", "run-03", 0, 2, 1), ("ses-001", "run-03", 1, 3, 2)]


def test_a_removed_run_counts_in_both_indices(tmp_path):
    root = dataset(tmp_path)
    os.makedirs(root / "code")
    (root / "code" / "removed_repetitions.tsv").write_text(
        "subject\tsession\trun\tidx_in_run\tlevel\n"
        "sub-01\tses-001\trun-02\t0\ta\n"
        "sub-01\tses-001\trun-02\t1\tc\n")
    assert indices(root) == [
        ("ses-001", "run-01", 0, 0, 0), ("ses-001", "run-01", 1, 1, 0),
        ("ses-001", "run-03", 0, 4, 2), ("ses-001", "run-03", 1, 5, 3)]


def test_a_removed_run_of_another_subject_changes_nothing(tmp_path):
    root = dataset(tmp_path)
    os.makedirs(root / "code")
    (root / "code" / "removed_repetitions.tsv").write_text(
        "subject\tsession\trun\tidx_in_run\tlevel\nsub-02\tses-001\trun-02\t0\ta\n")
    assert [i[3:] for i in indices(root)] == [(0, 0), (1, 0), (2, 1), (3, 2)]


def test_a_removed_repetition_of_a_kept_run_comes_before_the_one_at_its_position(tmp_path):
    root = dataset(tmp_path)
    os.makedirs(root / "code")
    (root / "code" / "removed_repetitions.tsv").write_text(
        "subject\tsession\trun\tidx_in_run\tlevel\nsub-01\tses-001\trun-03\t1\ta\n")
    assert indices(root) == [
        ("ses-001", "run-01", 0, 0, 0), ("ses-001", "run-01", 1, 1, 0),
        ("ses-001", "run-03", 0, 2, 1), ("ses-001", "run-03", 1, 4, 3)]
