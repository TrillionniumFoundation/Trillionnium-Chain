"""Local entry point with a fresh output directory and explicit private inputs."""
import argparse
import os
from pathlib import Path
import runpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("select", "evaluate"))
    parser.add_argument("--private-inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    inputs = args.private_inputs.resolve(strict=True)
    if not inputs.is_dir():
        raise ValueError("private inputs must be an existing directory")
    output = args.output.resolve()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    os.environ["HEPTA_PRIVATE_INPUT_ROOT"] = str(inputs)
    os.chdir(output)
    script = "head_edit_v1.py" if args.mode == "select" else "evaluate_frozen_v1.py"
    runpy.run_path(str(source / script), run_name="__main__")


if __name__ == "__main__":
    main()
