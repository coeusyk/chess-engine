"""Encode-once sparse feature cache for the training loop (#358).

`train()` otherwise re-encodes every position from its FEN on every pass: `encode_batch` parses each FEN twice and
sorts the result, and that per-position Python cost is what caps throughput. This module runs the existing
`active_feature_indices` exactly once per position and keeps the result as flat int16 indices with int64 offsets, one
pair per perspective ("us" is the side to move, "them" the opponent, the convention `encode_fens` already uses), plus
the three label arrays that do not depend on the training config. There is no second encoder to validate: every stored
index comes from the same function the uncached path calls, and `gather()` returns the same `EncodedBatch` the uncached
path builds for the same positions, down to the ascending order inside each bag.

A cache is tied to the exact list of records it was built from. Its identity records the encoder version, the feature
specification, the row count and a SHA-256 over each record's FEN, WDL value (or its absence) and whether it carries a
mate label, in order. `verify_records()` refuses a different list, a different order, or the same positions with
different WDL or mate labels, because those label arrays are copied into the cache at build time. The centipawn
target is not stored and is read from the records on every run. It can be saved to a directory of `.npy` files and loaded memory-mapped, so several passes
and several arms over the same dataset share one encoding.
"""

from __future__ import annotations

import hashlib
import json
from array import array
from pathlib import Path
from typing import Any, Dict, Sequence

import numpy as np
import torch

from trainer.contracts import PositionRecord
from trainer.encoding.feature_encoder import _SPEC, active_feature_indices
from trainer.model.batching import EncodedBatch, _opposite, _side_to_move

# Bump when `active_feature_indices`, `_side_to_move`, the stored layout or what the identity digest covers changes meaning.
ENCODER_VERSION = 2

_ARRAY_FILES = ("us_flat", "us_offsets", "them_flat", "them_offsets", "has_wdl", "wdl_values", "is_mate")


def _identity(rows: int, records_sha256: str) -> Dict[str, Any]:
    return {
        "encoder_version": ENCODER_VERSION,
        "feature_spec_version": _SPEC.spec_version,
        "feature_set_id": _SPEC.feature_set_id,
        "rows": rows,
        "records_sha256": records_sha256,
    }


def _records_digest(records) -> str:
    """SHA-256 over FEN, WDL (value or absent) and mate-label presence per record, the fields the cache stores or encodes."""
    digest = hashlib.sha256()
    for record in records:
        label = record.label
        wdl = "-" if label.wdl is None else repr(float(label.wdl))
        digest.update(f"{record.fen}|{wdl}|{int(label.eval_mate is not None)}\n".encode("utf-8"))
    return digest.hexdigest()


def _gather_side(flat: np.ndarray, offsets: np.ndarray, rows: np.ndarray):
    """Concatenates the stored index lists of `rows`, in that order, with EmbeddingBag bag-start offsets."""
    starts = offsets[rows]
    lengths = offsets[rows + 1] - starts
    bag_starts = np.cumsum(lengths) - lengths
    total = int(lengths.sum())
    positions = np.repeat(starts - bag_starts, lengths) + np.arange(total, dtype=np.int64)
    # np.asarray drops the np.memmap subclass a memory-mapped cache would otherwise hand to torch.
    return np.asarray(flat[positions], dtype=np.int64), np.asarray(bag_starts, dtype=np.int64)


class FeatureCache:
    def __init__(self, identity: Dict[str, Any], arrays: Dict[str, np.ndarray]) -> None:
        missing = [name for name in _ARRAY_FILES if name not in arrays]
        if missing:
            raise ValueError(f"FeatureCache is missing arrays: {missing}")
        self.identity = identity
        self._arrays = arrays
        self._rows = int(identity["rows"])

    def __len__(self) -> int:
        return self._rows

    @classmethod
    def build(cls, records: Sequence[PositionRecord]) -> "FeatureCache":
        if _SPEC.features_per_perspective > np.iinfo(np.int16).max:
            raise ValueError("feature indices no longer fit in int16; widen the cache dtype")
        rows = len(records)
        us_flat, them_flat = array("h"), array("h")
        us_offsets, them_offsets = array("q", [0]), array("q", [0])
        has_wdl = np.zeros(rows, dtype=np.float32)
        wdl_values = np.zeros(rows, dtype=np.float32)
        is_mate = np.zeros(rows, dtype=np.float32)
        for i, record in enumerate(records):
            mover = _side_to_move(record.fen)
            us_flat.extend(active_feature_indices(record.fen, mover))
            them_flat.extend(active_feature_indices(record.fen, _opposite(mover)))
            us_offsets.append(len(us_flat))
            them_offsets.append(len(them_flat))
            label = record.label
            if label.wdl is not None:
                has_wdl[i] = 1.0
                wdl_values[i] = label.wdl
            if label.eval_mate is not None:
                is_mate[i] = 1.0
        arrays = {
            "us_flat": np.frombuffer(us_flat, dtype=np.int16),
            "us_offsets": np.frombuffer(us_offsets, dtype=np.int64),
            "them_flat": np.frombuffer(them_flat, dtype=np.int16),
            "them_offsets": np.frombuffer(them_offsets, dtype=np.int64),
            "has_wdl": has_wdl,
            "wdl_values": wdl_values,
            "is_mate": is_mate,
        }
        return cls(_identity(rows, _records_digest(records)), arrays)

    def verify_records(self, records: Sequence[PositionRecord]) -> None:
        """Raises unless `records` is the same positions, in the same order, with the same WDL and mate labels."""
        if len(records) != self._rows:
            raise ValueError(f"cache holds {self._rows} rows, got {len(records)} records")
        if _records_digest(records) != self.identity["records_sha256"]:
            raise ValueError("records differ from those this cache was built from (positions, order, WDL or mate labels)")

    def gather(self, rows: Sequence[int]) -> EncodedBatch:
        """The `EncodedBatch` `encode_batch` would return for `[records[i] for i in rows]`."""
        index = np.asarray(rows, dtype=np.int64)
        us_indices, us_offsets = _gather_side(self._arrays["us_flat"], self._arrays["us_offsets"], index)
        them_indices, them_offsets = _gather_side(self._arrays["them_flat"], self._arrays["them_offsets"], index)
        return EncodedBatch(
            torch.from_numpy(us_indices), torch.from_numpy(us_offsets),
            torch.from_numpy(them_indices), torch.from_numpy(them_offsets),
        )

    def label_arrays(self, rows: Sequence[int]):
        """(has_wdl, wdl_values, is_mate) float32 tensors for `rows`, equal to what `train()` builds per batch."""
        index = np.asarray(rows, dtype=np.int64)
        return (
            torch.from_numpy(np.asarray(self._arrays["has_wdl"][index])),
            torch.from_numpy(np.asarray(self._arrays["wdl_values"][index])),
            torch.from_numpy(np.asarray(self._arrays["is_mate"][index])),
        )

    def nbytes(self) -> int:
        return sum(int(a.nbytes) for a in self._arrays.values())

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=False)
        for name in _ARRAY_FILES:
            np.save(directory / f"{name}.npy", self._arrays[name], allow_pickle=False)
        (directory / "identity.json").write_text(json.dumps(self.identity, indent=1) + "\n", encoding="ascii")

    @classmethod
    def load(cls, directory: Path, expected_identity: Dict[str, Any] | None = None, mmap: bool = True) -> "FeatureCache":
        directory = Path(directory)
        identity = json.loads((directory / "identity.json").read_text(encoding="ascii"))
        expected = expected_identity if expected_identity is not None else _identity(identity["rows"], identity["records_sha256"])
        if identity != expected:
            raise ValueError(f"cache identity {identity} does not match expected {expected}")
        mode = "r" if mmap else None
        arrays = {name: np.load(directory / f"{name}.npy", mmap_mode=mode, allow_pickle=False) for name in _ARRAY_FILES}
        rows = int(identity["rows"])
        for side in ("us", "them"):
            offsets, flat = arrays[f"{side}_offsets"], arrays[f"{side}_flat"]
            if len(offsets) != rows + 1 or int(offsets[-1]) != len(flat):
                raise ValueError(f"{side} arrays do not match {rows} rows: {len(offsets)} offsets, {len(flat)} indices")
        for name in ("has_wdl", "wdl_values", "is_mate"):
            if len(arrays[name]) != rows:
                raise ValueError(f"{name} has {len(arrays[name])} entries for {rows} rows")
        return cls(identity, arrays)
