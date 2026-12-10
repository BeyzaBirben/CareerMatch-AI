import argparse
import hashlib
import os
import sys
from importlib import import_module
from pathlib import Path


def verify(checkout, package, result):
    if not (sys.flags.isolated and sys.dont_write_bytecode):
        raise ValueError("Use the restored interpreter with -I -B")
    for root in (checkout, package, result):
        if root.resolve(strict=True) != root or any(p.is_symlink() for p in (root, *root.parents)):
            raise ValueError("Use direct restoration paths")
    if checkout == Path(__file__).resolve().parents[1]:
        raise ValueError("Use the preserved historical checkout")
    expected = {
        checkout / "configs/quality_freeze.json":
            "019ddf6cf420a5042e01ec177b760a5172700a311812475e3f682790ef4f45e0",
        checkout / "configs/quality_freeze_15b1.json":
            "cb10ef8db5efd5c1c6958b9a84a0c1bd7cf8488bd12d833bfe990c9ec496ce38",
        result / "result.json":
            "f8332ce76f51a97ac1e47a63db9d24382faad14f97ba414e43bcf39ab543882f",
    }
    for path, identity in expected.items():
        raw = path.read_bytes()
        if path.name == "quality_freeze.json":
            raw = raw.replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != identity:
            raise ValueError("Historical artifact identity mismatch")
    os.chdir(checkout)
    sys.path.insert(0, str(checkout))
    for module in (
        "careermatch", "careermatch.evaluation.freeze", "scripts.exploratory.inputs",
        "numpy", "scipy", "sklearn", "torch", "transformers", "sentence_transformers",
        "pydantic", "safetensors", "matplotlib",
    ):
        origin = Path(import_module(module).__file__).resolve()
        root = checkout if module.startswith(("scripts.", "careermatch")) else Path(sys.prefix)
        if not origin.is_relative_to(root.resolve()):
            raise ValueError("Unexpected module origin")
    inputs = sys.modules["scripts.exploratory.inputs"]
    inputs.PACKAGE = package
    inputs.OUTPUT = result
    import_module("scripts.exploratory.result").verify()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify an existing restored exploratory result")
    for name in ("checkout", "package", "result"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        verify(*(path.absolute() for path in (args.checkout, args.package, args.result)))
    except Exception as exc:
        sys.exit(f"Historical verification failed ({type(exc).__name__})")
    print("Historical result verified")
