import hashlib
import json
import os
from pathlib import Path

from careermatch.matching.embeddings.config import (
    MODEL_NAME,
    MODEL_REVISION,
    MODEL_ROOT,
    EmbeddingConfig,
)
from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode

MODEL_FILES = (
    "README.md",
    "config.json",
    "modules.json",
    "sentence_bert_config.json",
    "1_Pooling/config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "sentencepiece.bpe.model",
    "model.safetensors",
)
MODULES = [
    {"idx": 0, "name": "0", "path": "", "type": "sentence_transformers.models.Transformer"},
    {"idx": 1, "name": "1", "path": "1_Pooling", "type": "sentence_transformers.models.Pooling"},
    {
        "idx": 2,
        "name": "2",
        "path": "2_Normalize",
        "type": "sentence_transformers.models.Normalize",
    },
]


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _validate_architecture(directory: Path) -> None:
    config = json.loads((directory / "config.json").read_text("utf-8"))
    sentence = json.loads((directory / "sentence_bert_config.json").read_text("utf-8"))
    pooling = json.loads((directory / "1_Pooling/config.json").read_text("utf-8"))
    tokenizer = json.loads((directory / "tokenizer_config.json").read_text("utf-8"))
    modules = json.loads((directory / "modules.json").read_text("utf-8"))
    if (
        config.get("model_type") != "bert"
        or config.get("hidden_size") != 384
        or config.get("num_hidden_layers") != 12
        or config.get("max_position_embeddings") != 512
        or sentence.get("max_seq_length") != 512
        or sentence.get("do_lower_case") is not False
        or tokenizer.get("model_max_length") != 512
        or modules != MODULES
        or any("auto_map" in value for value in (config, tokenizer, sentence))
        or pooling.get("word_embedding_dimension") != 384
        or pooling.get("pooling_mode_mean_tokens") is not True
        or any(
            pooling.get(key) is not False
            for key in (
                "pooling_mode_cls_token",
                "pooling_mode_max_tokens",
                "pooling_mode_mean_sqrt_len_tokens",
            )
        )
    ):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)


def verify_installation(config: EmbeddingConfig) -> tuple[Path, dict]:
    try:
        if config.model_revision != MODEL_REVISION:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        expected = (MODEL_ROOT / config.model_revision).resolve()
        directory = config.model_directory.resolve() if config.model_directory else expected
        if directory != expected or not directory.is_relative_to(MODEL_ROOT.resolve()):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        manifest_path = directory / "manifest.json"
        if manifest_path.stat().st_size > 64 * 1024:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        manifest = json.loads(manifest_path.read_text("utf-8"))
        if (
            manifest.get("model_name") != MODEL_NAME
            or manifest.get("revision") != MODEL_REVISION
            or manifest.get("license") != "mit"
            or set(manifest["files"]) != set(MODEL_FILES)
        ):
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        for name, record in manifest["files"].items():
            path = directory / name
            if (
                path.resolve() != path.absolute()
                or not path.is_file()
                or path.stat().st_size != record["size"]
                or file_digest(path) != record["sha256"]
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        for path in directory.rglob("*"):
            relative = path.relative_to(directory)
            if path.is_file() and ".cache" not in relative.parts:
                if relative.as_posix() not in (*MODEL_FILES, "manifest.json"):
                    raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        _validate_architecture(directory)
        return directory, manifest
    except EmbeddingError:
        raise
    except OSError:
        raise EmbeddingError(EmbeddingErrorCode.MODEL_UNAVAILABLE) from None
    except (ValueError, TypeError, KeyError, AttributeError):
        raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL) from None


def acquire_model() -> dict:
    try:
        target = MODEL_ROOT / MODEL_REVISION
        if target.exists():
            return verify_installation(EmbeddingConfig())[1]
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        os.environ["HF_HUB_DISABLE_XET"] = "1"
        os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "60"
        from huggingface_hub import HfApi, hf_hub_download

        info = HfApi(endpoint="https://huggingface.co").model_info(
            MODEL_NAME,
            revision=MODEL_REVISION,
            files_metadata=True,
            token=False,
        )
        if info.sha != MODEL_REVISION or info.card_data.license != "mit":
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        siblings = {item.rfilename: item for item in info.siblings}
        if not set(MODEL_FILES) <= siblings.keys():
            raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        if any(not 0 < siblings[name].size <= 800_000_000 for name in MODEL_FILES):
            raise EmbeddingError(EmbeddingErrorCode.RESOURCE_LIMIT)
        staging = MODEL_ROOT / (MODEL_REVISION + ".partial")
        staging.mkdir(parents=True, exist_ok=True)
        files = {}
        for name in MODEL_FILES:
            downloaded = Path(
                hf_hub_download(
                    MODEL_NAME,
                    name,
                    revision=MODEL_REVISION,
                    local_dir=staging,
                    token=False,
                    endpoint="https://huggingface.co",
                )
            )
            digest = file_digest(downloaded)
            lfs = siblings[name].lfs
            if downloaded.stat().st_size != siblings[name].size or (
                lfs is not None and digest != lfs.sha256
            ):
                raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
            files[name] = {"size": downloaded.stat().st_size, "sha256": digest}
        _validate_architecture(staging)
        manifest = {
            "model_name": MODEL_NAME,
            "revision": MODEL_REVISION,
            "license": "mit",
            "review_date": "2026-11-24",
            "files": files,
            "total_bytes": sum(item["size"] for item in files.values()),
            "weight_format": "safetensors",
            "embedding_dimension": 384,
            "sequence_limit": 512,
        }
        manifest_path = staging / "manifest.json"
        if manifest_path.exists():
            if json.loads(manifest_path.read_text("utf-8")) != manifest:
                raise EmbeddingError(EmbeddingErrorCode.INVALID_MODEL)
        else:
            with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        if target.exists():
            raise EmbeddingError(EmbeddingErrorCode.OUTPUT_EXISTS)
        staging.rename(target)
        return verify_installation(EmbeddingConfig())[1]
    except EmbeddingError:
        raise
    except Exception:
        raise EmbeddingError(EmbeddingErrorCode.ACQUISITION_FAILED) from None
