import os
from importlib import import_module
from inspect import signature
from typing import Any

import numpy as np

from careermatch.matching.embeddings.acquisition import verify_installation
from careermatch.matching.embeddings.config import EmbeddingConfig
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode


class LocalE5Backend:
    real_model = True

    def __init__(self, config: EmbeddingConfig) -> None:
        directory, manifest = verify_installation(config)
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        try:
            torch = import_module("torch")
            sentence_transformers = import_module("sentence_transformers")
            if config.device == "cuda" and not torch.cuda.is_available():
                raise EmbeddingError(EmbeddingErrorCode.DEVICE_UNAVAILABLE)
            if config.device == "cpu":
                torch.set_num_threads(config.cpu_threads)
            constructor = sentence_transformers.SentenceTransformer
            options = {
                "device": config.device,
                "local_files_only": True,
                "trust_remote_code": False,
                "model_kwargs": {"use_safetensors": True, "local_files_only": True},
                "config_kwargs": {"local_files_only": True},
            }
            processor_key = (
                "processor_kwargs"
                if "processor_kwargs" in signature(constructor).parameters
                else "tokenizer_kwargs"
            )
            options[processor_key] = {"local_files_only": True, "use_fast": True}
            model = constructor(str(directory), **options)
            dimension_getter = getattr(model, "get_embedding_dimension", None)
            if dimension_getter is None:
                dimension_getter = model.get_sentence_embedding_dimension
            dimension = dimension_getter()
            if (
                dimension != config.embedding_dimension
                or model.max_seq_length != 512
                or not model.tokenizer.is_fast
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
            model.max_seq_length = config.max_sequence_length
            model.eval()
            model.requires_grad_(False)
            self._model, self._torch = model, torch
            self.tokenizer = model.tokenizer
            self.model_revision = manifest["revision"]
            self.embedding_dimension = dimension
            self.max_sequence_length = model.max_seq_length
        except EmbeddingError:
            raise
        except Exception:
            raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE) from None

    def encode(self, texts: list[str], *, batch_size: int) -> np.ndarray:
        try:
            with self._torch.inference_mode():
                result = self._model.encode(
                    texts,
                    batch_size=batch_size,
                    convert_to_numpy=True,
                    normalize_embeddings=False,
                    show_progress_bar=False,
                    prompt="",
                    prompt_name=None,
                )
            return np.asarray(result, dtype=np.float32)
        except Exception:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_VECTOR) from None

    @property
    def runtime_versions(self) -> dict[str, Any]:
        from importlib.metadata import version

        return {
            name: version(name)
            for name in (
                "torch",
                "sentence-transformers",
                "transformers",
                "tokenizers",
                "huggingface-hub",
                "safetensors",
                "numpy",
            )
        }
