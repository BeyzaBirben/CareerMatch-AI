import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main(argv=None):
    from scripts.exploratory.inputs import validate
    from scripts.exploratory.report import report
    from scripts.exploratory.result import run, verify

    parser = argparse.ArgumentParser(description="Offline frozen exploratory evaluation")
    parser.add_argument("command", choices=("validate", "self-test", "run", "verify", "report"))
    command = parser.parse_args(argv).command
    try:
        if command == "self-test":
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "pytest",
                    "-q",
                    "tests/unit/test_exploratory_runner.py",
                    "tests/integration/test_exploratory_runner_cli.py",
                ],
                cwd=ROOT,
                check=False,
            ).returncode
        if command == "validate":
            bundle = validate()
            for v, stats in bundle["ceilings"].items():
                row = stats["by_direction"]["all"]
                print(
                    f"{v}: {row['relevant']} relevant; "
                    f"theoretical P@5 {row['ideal_ceiling']['P@5']:.6f}"
                )
        else:
            {"run": run, "verify": verify, "report": report}[command]()
        print(command + " completed")
        return 0
    except Exception as exc:
        print(
            f"{command} failed ({type(exc).__name__}). Check frozen inputs and output state.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
