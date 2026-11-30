import os
import shutil
import stat
import subprocess
import sys
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from careermatch.evaluation.freeze import original
from careermatch.evaluation.reference import ROOT, parse_json
from careermatch.matching.embeddings.acquisition import MODEL_FILES, verify_installation
from careermatch.matching.embeddings.config import MODEL_REVISION, MODEL_ROOT, EmbeddingConfig
from careermatch.matching.embeddings.validation import offline_inference

from .inputs import ARCHIVE, ARCHIVE_SHA, checked_path, encoded, require, sha
from .measures import HYBRIDS

TFIDF_SHA = "5925f3e3a25bf689c7915565212fb34a472ea2b52986030b31b0222191566079"
E5_MANIFEST = "d660a8efa3b494abce17458df5507797c0d7a2e57f0b177503ac4568e33e53ed"
WORKER = Path(__file__).with_name("worker.py")


def safe_members(archive):
    seen = set()
    for entry in archive.infolist():
        name = entry.orig_filename
        require(
            not PureWindowsPath(name).drive
            and not name.startswith("/")
            and "\\" not in name
            and all(
                p not in ("", ".", "..")
                and ":" not in p
                and not PureWindowsPath(p).is_reserved()
                and p == p.rstrip(". ")
                for p in name.split("/")
            )
            and not stat.S_ISLNK(entry.external_attr >> 16)
            and name.casefold() not in seen,
            "Unsafe archive member",
        )
        seen.add(name.casefold())
        yield name


def restore(destination):
    raw_archive = checked_path(ARCHIVE).read_bytes()
    require(sha(raw_archive) == ARCHIVE_SHA, "Historical ZIP mismatch")
    files = original()["state"]["files"]
    with ZipFile(BytesIO(raw_archive)) as archive:
        require(set(files) <= set(safe_members(archive)), "Missing historical source")
        for name, expected in files.items():
            raw = archive.read(name)
            require(sha(raw.replace(b"\r\n", b"\n")) == expected, "Historical file mismatch")
            path = destination / PurePosixPath(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)


def resources():
    lexical = ROOT / "artifacts/tfidf" / (original()["tfidf"] + ".json")
    require(sha(checked_path(lexical).read_bytes()) == TFIDF_SHA, "Unapproved TF-IDF artifact")
    path = checked_path(MODEL_ROOT / MODEL_REVISION / "manifest.json")
    require(sha(path.read_bytes()) == E5_MANIFEST, "Unapproved E5 artifact manifest")
    with offline_inference():
        verify_installation(EmbeddingConfig())


def worker(root, source, binding):
    proc = subprocess.run(
        [sys.executable, "-I", "-B", str(WORKER), str(root)],
        cwd=root,
        input=encoded(dict(source=source, binding=binding)),
        capture_output=True,
        timeout=3600,
        check=False,
        env=os.environ
        | {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"},
    )
    require(proc.returncode == 0, "Offline scoring worker failed for " + binding["profile"])
    result = parse_json(proc.stdout)
    require(result["profile"] == binding["profile"], "Worker returned incorrect profile")
    return result


def generate(source, models):
    resources()
    with TemporaryDirectory(prefix="careermatch-profile-") as tmp:
        root = Path(tmp)
        restore(root)
        paths = [Path("artifacts/tfidf") / (models["1.1.0"]["tfidf"] + ".json")]
        paths.extend(
            Path("artifacts/embeddings/models") / MODEL_REVISION / n
            for n in (*MODEL_FILES, "manifest.json")
        )
        for relative in paths:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            original_path = checked_path(ROOT / relative)
            try:
                os.link(original_path, target)
            except OSError:
                shutil.copyfile(original_path, target)
        old = worker(root, source, models["1.1.0"])
    new = worker(ROOT, source, models["1.2.0"])
    require(
        set(old["extraction"]) == set(HYBRIDS[:2])
        and set(old["rankings"]) == {"TF-IDF", "E5", "RRF", *HYBRIDS[:2]}
        and set(new["extraction"]) == set(new["rankings"]) == {HYBRIDS[-1]},
        "Profile output binding mismatch",
    )
    return {k: old[k] | new[k] for k in ("rankings", "extraction")}
