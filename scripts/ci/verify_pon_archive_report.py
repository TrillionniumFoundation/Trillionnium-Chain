#!/usr/bin/env python3
"""Check the pinned observation and optionally repeat the byte comparison."""
import argparse
import json
import sys
from pathlib import Path


def require(value, name):
    if not value:
        raise ValueError(name)


def verify(report):
    require(report["schema"] == "pon-v1-archive-comparison-v1", "Report version")
    require(report["head"] == "660e56ddb933c9a30740599d86ea932d07dc6f5e", "Release tree")
    require(report["archive"] == "5d59b9540268914794a62e8fa237caf999499314", "Archive tree")
    require(report["manifest"] == "1b2dba58b6a5f5ebdeb06dd55304443612d91d2f", "Manifest")
    require(report["metadata_source"] == "821b87f24c26478a6a29614a90dbbebe47647d22", "Projection source")
    require(report["summary_blob"] == "39a96ca509420cb2c7dd1ed040d38b2d566ba441", "Projection summary")
    require(report["indexed_batches"] == 34 and report["total_index_paths"] == 5000, "Scope")
    rows = report["files"]
    require(len(rows) == len({r["path"] for r in rows}) == report["archive_exact_count"] == 43, "Archive")
    require(all(r["historical_sha256"] == r["expected"] for r in rows), "Historical bytes")
    require(all(r["exact_current"] == (r["expected"] == r["head_sha256"]) for r in rows), "Present bytes")
    changed = [r for r in rows if not r["exact_current"]]
    paths = ["campaign-logs/native-probes.log", "campaign.json"]
    paths += [f"native-logs/8b87fee77dde-{i}.log" for i in (5, 6, 7, 8)]
    require([r["path"] for r in changed] == paths, "Ordered changes")
    require([r["changed_lines"] for r in changed] == [1, 1, 249, 11, 3, 24], "Changed lines")
    for row in changed:
        require(row["batch"] == 26 and row["batch_blob"] == "1d24406656505e3f20d487f8b15e4521d8aeff15", "Batch")
        require(row["recorded_source"] == row["expected"] and
                row["recorded_projection"] == row["head_sha256"], "Paired digests")
    require(report["current_exact_count"] == len(rows) - len(changed) == 37, "Exact direct matches")
    require(report["historical_source_matches"] == 704 and report["current_same_source_blobs"] == 581 and
            report["current_other_source_blobs"] == 123 and report["current_absent_source_paths"] == 0,
            "Sources")
    for field in ("original_head_file_check_satisfied", "independent_acceptance",
                  "production_authority", "qualification_granted"):
        require(report[field] is False, "Scope retained")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--repo", type=Path, help="Repeat against the local pinned Git objects")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    verify(report)
    if args.repo is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from inspect_pon_archive import inspect
        require(inspect(args.repo) == report, "Local recomputation")
    print("Comparison verified. The 37/43 direct-byte result still fails the original gate.")


if __name__ == "__main__":
    main()
