"""Run a fixed five-process, alternating-pair diagnostic on a local M06 libtest.

The binary must be a trusted release build supplied by the operator. This
script records endpoint identity. It does not establish build provenance.
"""
import argparse
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "formal/throughput-v1"))
from run_component_observations import Recorder, sha256, successful_process
import whole_block_cost_metrics as block


def repetition(output, binary):
    output.mkdir()
    recorder = Recorder(output, [binary])
    receipt, binding = recorder.execute("complete-block", [
        binary, block.TEST_NAME, "--ignored", "--exact", "--nocapture", "--test-threads=1"
    ])
    successful_process(receipt, binding)


def replay(output):
    def path(suffix):
        return output / ("complete-block." + suffix)
    bind = json.loads(path("binary-binding.json").read_bytes())
    before = bind["binary_before"]
    if (not bind["binary_endpoints_match"] or before != bind["binary_after"]
            or bind["interrupted"] or bind["launch_or_observation_error"] is not None
            or sha256(path("record.json")) != bind["process_receipt_sha256"]):
        raise ValueError("process identity or outcome changed")
    record = json.loads(path("record.json").read_bytes())
    if record["argv"][0] != before["path"]:
        raise ValueError("binary path differs between process and binding")
    report = block.read(path("stdout"), record["stdout_sha256"],
                        receipt_path=path("record.json"),
                        expected_receipt_sha256=bind["process_receipt_sha256"],
                        stderr_path=path("stderr"))
    return before["sha256"], report


def summarize(runs):
    if len(runs) != 5 or len({digest for digest, _ in runs}) != 1:
        raise ValueError("five processes from the same binary required")
    reports = [report for _, report in runs]
    # Exact measurement content must be separate across processes.
    if len({r["original_stdout_sha256"] for r in reports}) != 5:
        raise ValueError("duplicate stdout")
    output = []
    for index, count in enumerate(block.SENDERS):
        groups = [r["cohorts"][index] for r in reports]
        if len({g["canonical_root"] for g in groups}) != 1:
            raise ValueError("inconsistent state root across processes")
        pairs = [p for g in groups for p in g["pairs"]]
        ratios = [p["candidate_over_reference_wall_ratio"] for p in pairs]
        if len(pairs) != 60 or any(g["senders"] != count for g in groups):
            raise ValueError("cohort changed")
        output.append(dict(
            senders=count, pairs=len(pairs), candidate_faster=sum(r < 1 for r in ratios),
            reference_median_ns=statistics.median(p["reference_wall_ns"] for p in pairs),
            candidate_median_ns=statistics.median(p["candidate_wall_ns"] for p in pairs),
            paired_ratio_median=statistics.median(ratios),
            per_process_paired_ratio_medians=[g["paired_wall_ratio_median"] for g in groups],
        ))
    return dict(
        schema="trnm-local-m06-five-process-v1", binary_sha256=runs[0][0],
        original_stdout_sha256=[r["original_stdout_sha256"] for r in reports],
        observed_records=sum(r["observed_records"] for r in reports),
        recorded_warmups=sum(r["recorded_warmup_records"] for r in reports),
        cohorts=output, qualification="HOLD_NO_GO", production_activation=False,
        qualified_confirmed_tps=None, qualified_wan_tps=None, independent_trials=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run", type=Path, help="trusted M06 release libtest executable")
    mode.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    directory = args.directory.resolve()
    if directory.is_relative_to(ROOT):
        parser.error("choose a receipt directory outside this checkout")
    locations = [directory / f"block-{i}" for i in range(5)]
    if args.run is not None:
        binary = args.run.resolve(strict=True)
        directory.mkdir()
        for location in locations:
            repetition(location, binary)
    print(json.dumps(summarize([replay(p) for p in locations]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
