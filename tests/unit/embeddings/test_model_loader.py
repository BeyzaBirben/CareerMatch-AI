from contextlib import nullcontext
from types import SimpleNamespace

import numpy as np
import pytest

from careermatch.matching.embeddings import (
    EmbeddingConfig,
    EmbeddingError,
    EmbeddingErrorCode,
    acquisition,
    model_loader,
)
from careermatch.matching.embeddings.config import MODEL_REVISION


def test_missing_local_model_never_downloads(tmp_path, monkeypatch):
    monkeypatch.setattr(acquisition, "MODEL_ROOT", tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("Heavy imports are forbidden when local files are missing.")

    monkeypatch.setattr(model_loader, "import_module", forbidden)
    with pytest.raises(EmbeddingError) as error:
        model_loader.LocalE5Backend(EmbeddingConfig())
    assert error.value.code == EmbeddingErrorCode.MODEL_UNAVAILABLE


def test_arbitrary_model_directory_and_revision_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(acquisition, "MODEL_ROOT", tmp_path)
    for values in ({"model_directory": tmp_path / "arbitrary"}, {"model_revision": "b" * 40}):
        with pytest.raises(EmbeddingError) as error:
            acquisition.verify_installation(EmbeddingConfig(**values))
        assert error.value.code == EmbeddingErrorCode.INVALID_MODEL


@pytest.mark.parametrize(
    "dimension,device,available,valid",
    [
        (384, "cpu", False, True),
        (12, "cpu", False, False),
        (384, "cuda", False, False),
        (384, "cuda", True, True),
    ],
)
def test_loader_parameters_eval_inference_and_reuse(
    dimension,
    device,
    available,
    valid,
    tmp_path,
    monkeypatch,
    semantic_backend,
):
    calls, encodes = [], []

    class FakeModel:
        max_seq_length = 512
        tokenizer = semantic_backend.tokenizer

        def get_embedding_dimension(self):
            return dimension

        def eval(self):
            calls.append("eval")

        def requires_grad_(self, value):
            assert value is False
            calls.append("no_grad")

        def encode(self, texts, **kwargs):
            encodes.append(kwargs)
            return np.ones((len(texts), 384), dtype=np.float32)

    def constructor(path, *, processor_kwargs=None, **kwargs):
        calls.append({"path": path, "processor_kwargs": processor_kwargs, **kwargs})
        return FakeModel()

    torch = SimpleNamespace(
        cuda=SimpleNamespace(is_available=lambda: available),
        set_num_threads=lambda count: None,
        inference_mode=lambda: nullcontext(),
    )
    modules = {
        "torch": torch,
        "sentence_transformers": SimpleNamespace(SentenceTransformer=constructor),
    }
    monkeypatch.setattr(model_loader, "import_module", lambda name: modules[name])
    monkeypatch.setattr(
        model_loader, "verify_installation", lambda config: (tmp_path, {"revision": MODEL_REVISION})
    )
    if not valid:
        with pytest.raises(EmbeddingError):
            model_loader.LocalE5Backend(EmbeddingConfig(device=device))
        return
    backend = model_loader.LocalE5Backend(EmbeddingConfig(device=device))
    backend.encode(["query: Python"], batch_size=16)
    backend.encode(["passage: Python"], batch_size=16)
    options = next(item for item in calls if isinstance(item, dict))
    assert options["local_files_only"] is True and options["trust_remote_code"] is False
    assert options["model_kwargs"]["use_safetensors"] is True
    assert options["processor_kwargs"]["local_files_only"] is True
    assert calls.count("eval") == calls.count("no_grad") == 1
    assert len([item for item in calls if isinstance(item, dict)]) == 1
    assert all(item["prompt"] == "" and item["prompt_name"] is None for item in encodes)
