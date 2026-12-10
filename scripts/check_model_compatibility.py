import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from check_recommendations import run

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.chunking import chunk_document
from careermatch.matching.embeddings.model_loader import LocalE5Backend
from careermatch.matching.embeddings.preprocessing import job_passage
from careermatch.matching.embeddings.ranking import (
    build_semantic_job_index,
    rank_semantic_job_index,
)
from careermatch.schemas import CanonicalJob

NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz)


def semantic():
    from careermatch.matching.embeddings.config import EmbeddingConfig

    cfg = EmbeddingConfig()
    backend = LocalE5Backend(cfg)
    encoder = SemanticEncoder(cfg, backend=backend)
    query = " ".join(f"Python ile {i} ölçüm serisini izledim." for i in range(85))
    jobs = [
        CanonicalJob(
            source="demo", source_state="demo", external_id=key, fetched_at=NOW,
            title="Measurements", description=text, description_quality="full",
        )
        for key, text in (
            ("b", "Analyze sensor measurements using Python."),
            ("a", "Analyze sensor measurements using Python."),
            ("c", "Organize meeting schedules."),
        )
    ]
    chunks = []
    for kind, text in [("query", query), *(("passage", job_passage(job)) for job in jobs)]:
        plan = chunk_document(text, backend.tokenizer, cfg, kind=kind)
        assert all(part.startswith(kind + ": ") for part in plan.inputs)
        chunks.append([(part, backend.tokenizer(part)["input_ids"]) for part in plan.inputs])
    assert len(chunks[0]) > 1
    index = build_semantic_job_index(encoder, jobs)
    ranks = rank_semantic_job_index(encoder, query, index)
    vectors = np.vstack([encoder.encode_candidate(query).vector, index.matrix])
    assert vectors.shape == (4, 384) and vectors.dtype == np.float32
    assert np.isfinite(vectors).all() and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    return {
        "identity": encoder.model_id, "versions": encoder.runtime_versions,
        "revision": cfg.model_revision, "chunks": chunks, "vectors": vectors.tolist(),
        "cosines": [r.raw_cosine_similarity for r in ranks],
        "order": [r.job.identity for r in ranks],
    }


def recommendations(language):
    with (
        TemporaryDirectory() as tmp,
        patch("check_recommendations.datetime", FixedClock),
        patch("careermatch.storage.repository.datetime", FixedClock),
    ):
        report = run(SimpleNamespace(
            demo=True, real_model=True, verify_equivalence=True, language=language, top_k=10,
        ), tmp)
    if not report["repeat_equivalent"] or not report["uncached_equivalent"]:
        raise ValueError("Synthetic cache equivalence failed")
    return report["first"]["recommendations"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record an offline synthetic CPU comparison")
    parser.add_argument("part", choices=("semantic", "en", "tr"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    value = semantic() if args.part == "semantic" else recommendations(args.part)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=True, allow_nan=False)
