import argparse
import json
from pathlib import Path

from careermatch.evaluation.freeze import FROZEN, REVISION, freeze_revision, verify_revision
from careermatch.evaluation.holdout import preflight, score_private, sha
from careermatch.evaluation.reference import OUTPUT


def main():
    parser = argparse.ArgumentParser(
        description="Offline model evaluation and reviewed-input validation"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "report",
        "prepare",
        "validate",
        "compare",
        "operational-revision",
        "freeze-revision",
        "verify-original",
    ):
        commands.add_parser(name)
    for name in ("verify", "validate-holdout", "holdout"):
        sub = commands.add_parser(name)
        sub.add_argument("--manifest", type=Path, required=name != "verify", default=REVISION)
        if name != "verify":
            sub.add_argument("--directory", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "verify-original" or (
        args.command == "verify" and args.manifest.resolve() == FROZEN.resolve()
    ):
        from careermatch.evaluation.study import verify_archive

        print(verify_archive())
    elif args.command == "verify":
        raw = args.manifest.read_bytes()
        print(verify_revision(args.manifest, raw)["profile"], sha(raw))
    elif args.command == "report":
        from careermatch.evaluation.reference import load
        from careermatch.evaluation.reporting import report

        report(load(OUTPUT / "development.json"), OUTPUT / "figures")
    elif args.command == "prepare":
        from careermatch.evaluation.reference import prepare_baseline

        print(prepare_baseline())
    elif args.command == "validate":
        from careermatch.evaluation.study import inputs

        data, labels = inputs()
        print(len(data["candidates"]), len(data["jobs"]), len(labels["requirements"]))
    elif args.command == "compare":
        from careermatch.evaluation.study import compare

        print(compare())
    elif args.command == "operational-revision":
        from careermatch.evaluation.study import operational

        print(operational())
    elif args.command == "freeze-revision":
        print(freeze_revision()["profile"], sha(REVISION.read_bytes()))
    elif args.command == "validate-holdout":
        f, d, a, review, hashes = preflight(args.directory, args.manifest)
        print(
            json.dumps(
                dict(
                    automated_checks="passed",
                    manual_semantic_review="reviewer declaration only",
                    profile=f["profile"],
                    manifest_sha256=review.manifest_sha256,
                    input_sha256=hashes,
                    candidates=len(d["candidates"]),
                    jobs=len(d["jobs"]),
                    judgments=len(d["candidates"]) * len(d["jobs"]),
                    annotations={k: len(a[k]) for k in ("requirements", "roles", "experience")},
                ),
                indent=2,
            )
        )
    else:
        result = score_private(args.directory, args.manifest, OUTPUT / "holdout.json")
        print(result.profile, result.pairs, result.manifest_sha256)


if __name__ == "__main__":
    main()
