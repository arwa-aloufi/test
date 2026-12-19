import argparse
import subprocess
from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["initial", "final"])
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    path = root / "audit" / f"slither-{args.stage}.txt"
    with path.open("w", encoding="utf-8") as report:
        result = subprocess.run(["slither", "."], cwd=root, stdout=report, stderr=subprocess.STDOUT)
    print(
        f"Slither exit {result.returncode}; inspect {path} (nonzero may indicate findings or execution failure)."
    )
    raise SystemExit(result.returncode)
