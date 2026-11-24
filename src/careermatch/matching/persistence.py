import hashlib
import hmac
import json
import math
from importlib.metadata import version
from pathlib import Path

import numpy as np

from careermatch.matching.exceptions import MatchingError, MatchingErrorCode
from careermatch.matching.models import ModelMetadata
from careermatch.matching.tfidf_baseline import (
    DEPENDENCIES,
    TfidfBaseline,
    canonical_json,
    state_digest,
)

DEFAULT_ARTIFACT_ROOT = Path(__file__).resolve().parents[3] / "artifacts/tfidf"
MAX_ARTIFACT_BYTES = 20 * 1024 * 1024


def _trusted_path(path: Path, root: Path) -> Path:
    result = path.resolve()
    if not result.is_relative_to(root.resolve()) or result.suffix != ".json":
        raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
    return result


def save_baseline(baseline: TfidfBaseline, *, root: Path = DEFAULT_ARTIFACT_ROOT) -> Path:
    try:
        state = baseline.export_state()
        path = _trusted_path(root / (baseline.metadata.model_id + ".json"), root)
        if state_digest(state) != baseline.metadata.model_id:
            raise MatchingError(MatchingErrorCode.INVALID_STATE)
        envelope = {"state": state, "sha256": hashlib.sha256(canonical_json(state)).hexdigest()}
        serialized = json.dumps(envelope, ensure_ascii=True, sort_keys=True) + "\n"
        if len(serialized.encode("utf-8")) > MAX_ARTIFACT_BYTES:
            raise MatchingError(MatchingErrorCode.RESOURCE_LIMIT)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(serialized)
        return path
    except MatchingError:
        raise
    except FileExistsError:
        raise MatchingError(MatchingErrorCode.ARTIFACT_EXISTS) from None
    except (OSError, ValueError, TypeError):
        raise MatchingError(MatchingErrorCode.ARTIFACT_UNAVAILABLE) from None


def load_baseline(path: Path, *, trusted_root: Path = DEFAULT_ARTIFACT_ROOT) -> TfidfBaseline:
    try:
        path = _trusted_path(path, trusted_root)
        if path.stat().st_size > MAX_ARTIFACT_BYTES:
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        envelope = json.loads(path.read_text("utf-8"))
        if set(envelope) != {"state", "sha256"}:
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        state = envelope["state"]
        if not hmac.compare_digest(
            hashlib.sha256(canonical_json(state)).hexdigest(), envelope["sha256"]
        ):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        if set(state) != {"config", "limits", "metadata", "vocabulary", "idf"}:
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        if (
            state["metadata"].get("format_version") != "1.0"
            or state["metadata"].get("preprocessing_version") != "technical_tokens_v1"
        ):
            raise MatchingError(MatchingErrorCode.INCOMPATIBLE_VERSION)
        metadata = ModelMetadata.model_validate(state["metadata"])
        if metadata.dependencies != {name: version(name) for name in DEPENDENCIES}:
            raise MatchingError(MatchingErrorCode.INCOMPATIBLE_VERSION)
        if not hmac.compare_digest(metadata.model_id, state_digest(state)):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        baseline = TfidfBaseline(state["config"], limits=state["limits"])
        vocabulary = state["vocabulary"]
        if (
            not isinstance(vocabulary, list)
            or len(vocabulary) != metadata.vocabulary_size
            or len(vocabulary) > baseline.config.max_features
            or any(not isinstance(term, str) or not term or len(term) > 256 for term in vocabulary)
            or len(set(vocabulary)) != len(vocabulary)
        ):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        if (
            metadata.corpus.nonempty_document_count > metadata.corpus.document_count
            or metadata.corpus.document_count > baseline.limits.max_training_documents
        ):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        idf = state["idf"]
        if (
            not isinstance(idf, list)
            or len(idf) != len(vocabulary)
            or any(type(number) not in (int, float) for number in idf)
        ):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        values = np.asarray(idf, dtype=np.float64)
        if (
            not np.isfinite(values).all()
            or np.any(values < 1)
            or np.any(values > math.log(metadata.corpus.document_count + 1) + 1)
        ):
            raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT)
        vectorizer = baseline._new_vectorizer(
            {term: index for index, term in enumerate(vocabulary)}
        )
        vectorizer.idf_ = values
        baseline._vectorizer = vectorizer
        baseline._metadata = metadata
        baseline._check_state()
        baseline.transform(("state validation",))
        return baseline
    except MatchingError:
        raise
    except OSError:
        raise MatchingError(MatchingErrorCode.ARTIFACT_UNAVAILABLE) from None
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise MatchingError(MatchingErrorCode.INVALID_ARTIFACT) from None
