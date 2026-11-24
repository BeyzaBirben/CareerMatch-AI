import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from careermatch.matching.embeddings import EmbeddingConfig, EmbeddingError, acquisition
from careermatch.matching.embeddings.config import MODEL_NAME, MODEL_REVISION


@pytest.fixture
def fake_installation(tmp_path, monkeypatch):
    import sys

    monkeypatch.setattr(acquisition, "MODEL_ROOT", tmp_path)
    payloads = {
        "config.json": {
            "model_type": "bert",
            "hidden_size": 384,
            "num_hidden_layers": 12,
            "max_position_embeddings": 512,
        },
        "sentence_bert_config.json": {"max_seq_length": 512, "do_lower_case": False},
        "1_Pooling/config.json": {
            "word_embedding_dimension": 384,
            "pooling_mode_mean_tokens": True,
            "pooling_mode_cls_token": False,
            "pooling_mode_max_tokens": False,
            "pooling_mode_mean_sqrt_len_tokens": False,
        },
        "tokenizer_config.json": {"model_max_length": 512},
        "modules.json": acquisition.MODULES,
    }
    contents = {
        name: (json.dumps(payloads[name]).encode() if name in payloads else b"synthetic")
        for name in acquisition.MODEL_FILES
    }
    downloads = []

    class Hub:
        def __init__(self, **kwargs):
            assert kwargs["endpoint"] == "https://huggingface.co"

        def model_info(self, name, **kwargs):
            assert name == MODEL_NAME and kwargs["revision"] == MODEL_REVISION
            return SimpleNamespace(
                sha=MODEL_REVISION,
                card_data=SimpleNamespace(license="mit"),
                siblings=[
                    SimpleNamespace(rfilename=name, size=len(data), lfs=None)
                    for name, data in contents.items()
                ],
            )

    def download(repo, name, **kwargs):
        assert repo == MODEL_NAME and kwargs["revision"] == MODEL_REVISION
        assert "bin" not in name and not name.endswith(".py")
        path = Path(kwargs["local_dir"]) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents[name])
        downloads.append(name)
        return str(path)

    monkeypatch.setitem(
        sys.modules, "huggingface_hub", SimpleNamespace(HfApi=Hub, hf_hub_download=download)
    )
    return contents, downloads


def test_only_approved_files_acquired_and_verified_install_reused(fake_installation):
    contents, downloads = fake_installation
    manifest = acquisition.acquire_model()
    assert set(downloads) == set(acquisition.MODEL_FILES)
    assert manifest["total_bytes"] == sum(len(value) for value in contents.values())
    acquisition.acquire_model()
    assert len(downloads) == len(acquisition.MODEL_FILES)
    directory, verified = acquisition.verify_installation(EmbeddingConfig())
    assert verified == manifest and directory.name == MODEL_REVISION


@pytest.mark.parametrize(
    "change", ["checksum", "missing", "remote_code", "bad_modules", "extra_pickle"]
)
def test_modified_or_unsafe_local_install_rejected(change, fake_installation):
    acquisition.acquire_model()
    directory = acquisition.MODEL_ROOT / MODEL_REVISION
    if change == "checksum":
        (directory / "model.safetensors").write_bytes(b"corrupted")
    elif change == "missing":
        (directory / "tokenizer.json").unlink()
    elif change == "remote_code":
        path = directory / "config.json"
        payload = json.loads(path.read_text("utf-8"))
        payload["auto_map"] = {"model": "evil.Remote"}
        path.write_text(json.dumps(payload), encoding="utf-8")
    elif change == "bad_modules":
        (directory / "modules.json").write_text("[]", encoding="utf-8")
    else:
        (directory / "uploaded.pkl").write_bytes(b"untrusted")
    with pytest.raises(EmbeddingError):
        acquisition.verify_installation(EmbeddingConfig())


def test_interrupted_download_does_not_publish_incomplete_revision(fake_installation, monkeypatch):
    import sys

    hub = sys.modules["huggingface_hub"]
    original = hub.hf_hub_download

    def interrupted(repo, name, **kwargs):
        if name == "model.safetensors":
            raise OSError("PRIVATE_SENTINEL")
        return original(repo, name, **kwargs)

    monkeypatch.setattr(hub, "hf_hub_download", interrupted)
    with pytest.raises(EmbeddingError) as error:
        acquisition.acquire_model()
    assert "PRIVATE_SENTINEL" not in str(error.value)
    assert not (acquisition.MODEL_ROOT / MODEL_REVISION).exists()
    monkeypatch.setattr(hub, "hf_hub_download", original)
    assert acquisition.acquire_model()["revision"] == MODEL_REVISION
