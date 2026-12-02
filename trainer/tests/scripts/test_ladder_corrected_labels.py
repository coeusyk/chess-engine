import math

import pytest

from scripts import ladder_corrected_labels as ladder
from trainer.contracts import PositionLabel, PositionMetadata, PositionRecord


def record(fen: str, cp: int = 10) -> PositionRecord:
    return PositionRecord(fen=fen, label=PositionLabel(eval_cp=cp), metadata=PositionMetadata())


def fen(n: int) -> str:
    """A distinct, syntactically plausible position key per n (the split only compares the first two fields)."""
    return f"8/8/8/8/8/8/8/{n:04d} w - - 0 1"


@pytest.fixture()
def small_holdout(monkeypatch):
    monkeypatch.setattr(ladder, "HOLDOUT_ROWS", 5)
    monkeypatch.setattr(ladder, "SKIP_ROWS", 0)


def test_rows_before_the_skip_are_never_in_the_holdout_or_training(monkeypatch):
    monkeypatch.setattr(ladder, "HOLDOUT_ROWS", 5)
    monkeypatch.setattr(ladder, "SKIP_ROWS", 7)
    rows = [record(fen(i)) for i in range(40)]

    holdout, train_rows, _ = ladder.split(rows, 10)

    assert [r.fen for r in holdout] == [fen(i) for i in range(7, 12)]
    assert [r.fen for r in train_rows] == [fen(i) for i in range(12, 22)]


def test_holdout_drops_historical_positions_and_repeats_but_keeps_them_out_of_training(small_holdout):
    rows = [record(fen(i)) for i in range(20)]
    rows[3] = record(fen(2))  # repeat of an earlier holdout row
    excluded = frozenset({"8/8/8/8/8/8/8/0001 w"})

    holdout, train_rows, counts = ladder.split(rows, 8, excluded)

    assert [r.fen for r in holdout] == [fen(0), fen(2), fen(4)]
    assert counts["holdout_dropped_historical"] == 1 and counts["holdout_dropped_repeats"] == 1
    assert counts["holdout_rows"] == 3 and counts["holdout_block_rows"] == 5
    kept_out = {fen(1), fen(2), fen(3), fen(4), fen(0)}
    assert not kept_out & {r.fen for r in train_rows}


def test_scales_are_the_62_cp_and_400_cp_logistic_scales():
    assert ladder.SCALES["k62"] == pytest.approx(2.773456)
    assert 400.0 / (ladder.SCALES["k400"] * math.log(10.0)) == pytest.approx(400.0)
    assert 400.0 / (ladder.SCALES["k62"] * math.log(10.0)) == pytest.approx(62.64, abs=0.05)


def test_arms_are_nested_prefixes_behind_one_common_holdout(small_holdout):
    rows = [record(fen(i)) for i in range(40)]
    holdout_a, train_a, _ = ladder.split(rows, 10)
    holdout_b, train_b, _ = ladder.split(rows, 20)

    assert [r.fen for r in holdout_a] == [r.fen for r in holdout_b] == [fen(i) for i in range(5)]
    assert [r.fen for r in train_b[:10]] == [r.fen for r in train_a]
    assert ladder.holdout_sha256(holdout_a) == ladder.holdout_sha256(holdout_b)


def test_duplicates_of_the_holdout_and_repeats_are_skipped_and_the_arm_keeps_its_size(small_holdout):
    rows = [record(fen(i)) for i in range(5)]            # holdout
    rows += [record(fen(2)), record(fen(10)), record(fen(10)), record(fen(11)), record(fen(12))]
    _, train_rows, counts = ladder.split(rows, 3)

    assert [r.fen for r in train_rows] == [fen(10), fen(11), fen(12)]
    assert counts == {"holdout_rows": 5, "holdout_block_rows": 5, "holdout_dropped_historical": 0,
                      "holdout_dropped_repeats": 0, "train_rows": 3, "duplicates_skipped": 2}


def test_position_key_ignores_counters_and_castling_so_those_repeats_are_duplicates(small_holdout):
    rows = [record(fen(i)) for i in range(5)]
    rows += [record(fen(0).rsplit(" ", 2)[0] + " 17 40"), record(fen(20))]
    _, train_rows, counts = ladder.split(rows, 1)

    assert [r.fen for r in train_rows] == [fen(20)]
    assert counts["duplicates_skipped"] == 1


def test_a_short_dataset_is_refused_not_silently_shrunk(small_holdout):
    rows = [record(fen(i)) for i in range(8)]
    with pytest.raises(SystemExit, match="unique training rows"):
        ladder.split(rows, 10)


def test_steps_scale_with_the_arm_so_passes_stay_fixed():
    assert ladder.arm_steps(100_000) == math.ceil(ladder.PASSES * 100_000 / ladder.BATCH_SIZE)
    assert ladder.arm_steps(1_000_000) == pytest.approx(10 * ladder.arm_steps(100_000), abs=1)


def test_train_arm_refuses_an_existing_output_directory(tmp_path):
    out = tmp_path / "arm"
    out.mkdir()
    args = ladder.argparse.Namespace(dataset_dir=tmp_path, output_dir=out, size=10, scale="k62")
    with pytest.raises(SystemExit, match="already exists"):
        ladder.cmd_train_arm(args)
