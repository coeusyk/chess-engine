import dataclasses

import pytest
import torch

from trainer.contracts import PositionLabel, PositionMetadata, PositionRecord
from trainer.model.batching import encode_batch
from trainer.model.feature_cache import FeatureCache
from trainer.model.train import TrainingConfig, train

CONFIG = TrainingConfig(
    hidden_width=4,
    qa=127,
    qb=64,
    output_scale=400,
    k=1.0,
    learning_rate=0.05,
    seed=7,
    steps=6,
    batch_size=4,
)


def _records():
    # Five positions so batch_size 4 crosses an epoch boundary (reshuffle) inside six steps. Both sides to move,
    # a castling and en passant field, and one cp, one mate and one wdl label so every label array is exercised.
    fens_and_labels = [
        ("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", PositionLabel(eval_cp=20)),
        ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R b KQkq - 0 1", PositionLabel(eval_cp=-35, wdl=0.25)),
        ("4k3/8/8/8/8/8/4Q3/4K3 w - - 0 1", PositionLabel(eval_mate=4)),
        ("4k3/8/8/8/8/8/4q3/4K3 b - - 0 1", PositionLabel(eval_cp=-900, wdl=0.0)),
        ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2", PositionLabel(eval_cp=15, wdl=0.5)),
    ]
    return [PositionRecord(fen=fen, label=label, metadata=PositionMetadata()) for fen, label in fens_and_labels]


@pytest.mark.parametrize("rows", [[0], [4, 2, 2, 0], [1, 3, 4, 0, 2], [3, 3, 3]])
def test_gather_equals_encode_batch(rows):
    records = _records()
    cache = FeatureCache.build(records)

    expected = encode_batch([records[i] for i in rows])
    actual = cache.gather(rows)

    for name in ("us_indices", "us_offsets", "them_indices", "them_offsets"):
        assert torch.equal(getattr(actual, name), getattr(expected, name)), name
        assert getattr(actual, name).dtype == torch.long


def test_label_arrays_equal_the_per_batch_construction():
    records = _records()
    cache = FeatureCache.build(records)
    rows = [4, 1, 2, 2]
    batch = [records[i] for i in rows]

    has_wdl, wdl_values, is_mate = cache.label_arrays(rows)

    assert torch.equal(has_wdl, torch.tensor([r.label.wdl is not None for r in batch], dtype=torch.float32))
    assert torch.equal(
        wdl_values,
        torch.tensor([r.label.wdl if r.label.wdl is not None else 0.0 for r in batch], dtype=torch.float32),
    )
    assert torch.equal(is_mate, torch.tensor([r.label.eval_mate is not None for r in batch], dtype=torch.float32))


@pytest.mark.parametrize(
    "config",
    [
        CONFIG,
        dataclasses.replace(CONFIG, mate_weight=3.0, wdl_lambda=0.5),
    ],
    ids=["default-recipe", "mate-weight-and-wdl-blend"],
)
def test_cached_training_is_identical_to_uncached_training(tmp_path, config):
    records = _records()

    plain = train(config, records, tmp_path / "plain.pt")
    cached = train(config, records, tmp_path / "cached.pt", feature_cache=FeatureCache.build(records))

    assert cached["losses"] == plain["losses"]
    plain_state = torch.load(tmp_path / "plain.pt", weights_only=False)["model_state_dict"]
    cached_state = torch.load(tmp_path / "cached.pt", weights_only=False)["model_state_dict"]
    assert plain_state.keys() == cached_state.keys()
    for name in plain_state:
        assert torch.equal(plain_state[name], cached_state[name]), name


def test_verify_records_rejects_a_different_order_or_length():
    records = _records()
    cache = FeatureCache.build(records)

    cache.verify_records(records)
    with pytest.raises(ValueError):
        cache.verify_records(list(reversed(records)))
    with pytest.raises(ValueError):
        cache.verify_records(records[:-1])


def test_train_refuses_a_cache_built_from_other_records(tmp_path):
    records = _records()
    other = FeatureCache.build(list(reversed(records)))

    with pytest.raises(ValueError):
        train(CONFIG, records, tmp_path / "x.pt", feature_cache=other)


def _relabelled(records, index, label):
    changed = list(records)
    changed[index] = PositionRecord(fen=records[index].fen, label=label, metadata=records[index].metadata)
    return changed


@pytest.mark.parametrize(
    "index,label",
    [
        (1, PositionLabel(eval_cp=-35)),                  # WDL dropped
        (1, PositionLabel(eval_cp=-35, wdl=0.75)),        # WDL value changed
        (0, PositionLabel(eval_cp=20, wdl=0.5)),          # WDL added
        (0, PositionLabel(eval_mate=3)),                  # mate label added
        (2, PositionLabel(eval_cp=100)),                  # mate label removed
    ],
    ids=["wdl-dropped", "wdl-changed", "wdl-added", "mate-added", "mate-removed"],
)
def test_a_cache_refuses_the_same_positions_with_different_labels(tmp_path, index, label):
    records = _records()
    cache = FeatureCache.build(records)
    relabelled = _relabelled(records, index, label)

    with pytest.raises(ValueError):
        cache.verify_records(relabelled)
    with pytest.raises(ValueError):
        train(dataclasses.replace(CONFIG, wdl_lambda=0.5), relabelled, tmp_path / "x.pt", feature_cache=cache)


def test_the_centipawn_target_is_read_from_the_records_not_the_cache(tmp_path):
    records = _records()
    cache = FeatureCache.build(records)
    changed = _relabelled(records, 0, PositionLabel(eval_cp=500))  # only the cp differs

    cache.verify_records(changed)
    plain = train(CONFIG, changed, tmp_path / "plain.pt")
    cached = train(CONFIG, changed, tmp_path / "cached.pt", feature_cache=cache)
    assert cached["losses"] == plain["losses"]


def _states_equal(path_a, path_b):
    a = torch.load(path_a, weights_only=False)["model_state_dict"]
    b = torch.load(path_b, weights_only=False)["model_state_dict"]
    assert a.keys() == b.keys()
    return all(torch.equal(a[name], b[name]) for name in a)


@pytest.mark.parametrize(
    "config",
    [
        dataclasses.replace(CONFIG, aux_wdl_weight=0.3),
        dataclasses.replace(CONFIG, wdl_lambda=0.0, mate_weight=2.0),
    ],
    ids=["aux-wdl-head", "wdl-only-lambda-zero"],
)
def test_cached_training_matches_for_the_other_label_consumers(tmp_path, config):
    records = _records()
    plain = train(config, records, tmp_path / "plain.pt")
    cached = train(config, records, tmp_path / "cached.pt", feature_cache=FeatureCache.build(records))

    assert cached["losses"] == plain["losses"]
    assert _states_equal(tmp_path / "plain.pt", tmp_path / "cached.pt")


def test_cached_training_matches_at_a_larger_batch_and_width(tmp_path):
    # 200 rows made of the five fixtures repeated, a 32 wide layer and batches of 64: bags of different lengths, repeated
    # rows inside a batch and several reshuffles, closer to a real run than the 4 wide, batch 4 cases above.
    base = _records()
    records = [base[i % len(base)] for i in range(200)]
    config = dataclasses.replace(CONFIG, hidden_width=32, batch_size=64, steps=20, wdl_lambda=0.5, mate_weight=2.0)

    plain = train(config, records, tmp_path / "plain.pt")
    cached = train(config, records, tmp_path / "cached.pt", feature_cache=FeatureCache.build(records))

    assert cached["losses"] == plain["losses"]
    assert _states_equal(tmp_path / "plain.pt", tmp_path / "cached.pt")


def test_load_refuses_arrays_that_do_not_match_the_recorded_rows(tmp_path):
    import numpy as np

    cache = FeatureCache.build(_records())
    cache.save(tmp_path / "cache")
    np.save(tmp_path / "cache" / "us_offsets.npy", np.array([0, 1], dtype=np.int64), allow_pickle=False)

    with pytest.raises(ValueError):
        FeatureCache.load(tmp_path / "cache")


def test_saved_cache_loads_memory_mapped_and_gathers_the_same(tmp_path):
    records = _records()
    cache = FeatureCache.build(records)
    cache.save(tmp_path / "cache")

    loaded = FeatureCache.load(tmp_path / "cache", mmap=True)
    rows = [2, 0, 4, 4, 1]

    assert len(loaded) == len(records)
    loaded.verify_records(records)
    for name in ("us_indices", "us_offsets", "them_indices", "them_offsets"):
        assert torch.equal(getattr(loaded.gather(rows), name), getattr(cache.gather(rows), name)), name


def test_load_refuses_a_different_encoder_identity(tmp_path):
    cache = FeatureCache.build(_records())
    cache.save(tmp_path / "cache")
    wrong = dict(cache.identity, encoder_version=cache.identity["encoder_version"] + 1)

    with pytest.raises(ValueError):
        FeatureCache.load(tmp_path / "cache", expected_identity=wrong)
