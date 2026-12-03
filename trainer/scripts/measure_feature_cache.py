"""Throughput, memory and equivalence of train() with and without the FeatureCache, one process per mode.

    python measure_feature_cache.py MODE DATASET_DIR OUT_JSON [ROWS] [STEPS] [BATCH]      MODE is uncached or cached

Run it once per mode with the same arguments and compare `losses_sha256` and `state_sha256` between the two outputs: equal
digests mean identical per-step losses and bit-identical final weights. A 20 step warm-up on a throwaway checkpoint runs
first so the timed run does not carry first-use costs. ROWS defaults to 100000, STEPS to 2000 and BATCH to 256.
"""
import hashlib
import json
import resource
import sys
import tempfile
import time
from pathlib import Path

import torch

from trainer.dataset.text_provider import TextDatasetProvider
from trainer.model.feature_cache import FeatureCache
from trainer.model.train import TrainingConfig, train

mode, dataset, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
rows = int(sys.argv[4]) if len(sys.argv) > 4 else 100000
steps = int(sys.argv[5]) if len(sys.argv) > 5 else 2000
batch = int(sys.argv[6]) if len(sys.argv) > 6 else 256

provider = TextDatasetProvider(directory=dataset, identifier="stage1", source_ref=dataset.name)
records = []
for shard in provider.shards():
    records.extend(provider.positions(shard))
records = records[:rows]
rss_after_load = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

config = TrainingConfig(hidden_width=256, qa=127, qb=64, output_scale=400, k=2.773456, learning_rate=0.01,
                        seed=42, steps=steps, batch_size=batch)
result = {"mode": mode, "rows": len(records), "steps": steps, "batch": batch,
          "rss_after_load_mb": round(rss_after_load / 1024, 1)}

cache = None
if mode == "cached":
    t0 = time.perf_counter()
    cache = FeatureCache.build(records)
    result["cache_build_s"] = round(time.perf_counter() - t0, 2)
    result["cache_mb"] = round(cache.nbytes() / 1e6, 2)
    result["rss_after_cache_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)

with tempfile.TemporaryDirectory() as tmp:
    ckpt = Path(tmp) / "m.pt"
    train(TrainingConfig(hidden_width=256, qa=127, qb=64, output_scale=400, k=2.773456, learning_rate=0.01,
                         seed=42, steps=20, batch_size=batch), records, Path(tmp) / "warm.pt", feature_cache=cache)
    t0 = time.perf_counter()
    history = train(config, records, ckpt, feature_cache=cache)
    elapsed = time.perf_counter() - t0
    state = torch.load(ckpt, weights_only=False)["model_state_dict"]

digest = hashlib.sha256()
for name in sorted(state):
    digest.update(name.encode())
    digest.update(state[name].numpy().tobytes())
result.update({
    "train_s": round(elapsed, 2),
    "samples_per_s": round(steps * config.batch_size / elapsed),
    "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
    "final_loss": history["losses"][-1],
    "losses_sha256": hashlib.sha256(json.dumps(history["losses"]).encode()).hexdigest(),
    "state_sha256": digest.hexdigest(),
})
out.write_text(json.dumps(result, indent=1) + "\n")
print(json.dumps(result, indent=1))
