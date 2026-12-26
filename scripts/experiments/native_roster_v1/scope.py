"""Reduce a complete local successor receipt to public observations."""
import json
from pathlib import Path
import re
import sys

from reduce import digest, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = "e41783be6085e74f405ef79772fd8ca3f5a5931c"
NATIVE = "a60131473c1c9e2780703eec8b4c58e192b174ce"
STEPS = ("rustc cargo preflight format test_ci_source_integrity "
         "test_qualify_native_cell_task_computation_dev_v1 test_native_cell_successor canonical "
         "inventory trillionnium tests-fuzz native-features vectors build bridge-list bridge "
         "funding-list funding cell-list cell task-list task rustdoc clippy").split()
FLAGS = "historical_ci_qualified hosted_ci payment_authority physical_costs_verified " \
        "production_activation worker_execution_verified"
FIELDS = ("schema commit result graphs all_feature_graph compile_fail trees pins passed " + FLAGS).split()
RECORD = ("step log_sha256 elapsed_ns exit_code process_exit_code executed source_verified "
          "source_before_verified source_after_verified timed_out").split()


def reduce_report(report):
    out = {k: report[k] for k in FIELDS}
    out["binaries"] = {k: v["sha256"] for k, v in report["binaries"].items()}
    out["commands"] = [{k: c[k] for k in RECORD} for c in report["commands"]]
    require(all(c["expected_source"] == out["commit"] for c in report["commands"]), "revision")
    validate(out)
    return out


def validate(data):
    require(set(data) == set(FIELDS) | {"binaries", "commands"}, "report fields")
    require(data["commit"] == REVISION and data["trees"]["trillionnium"] == NATIVE, "revision")
    require(data["schema"] == "cell-successor-native-replay-v1", "schema")
    require(data["result"] == "LOCAL_SCOPED_REPLAY_PASSED" and data["compile_fail"] is True, "scope")
    require(all(data[k] is False for k in FLAGS.split()), "expanded scope")
    require(data["graphs"] == {"tests/fuzz": [1, 153], "trillionnium": [26, 182]}
            and data["all_feature_graph"] == [26, 187], "graph")
    require(set(data["binaries"]) == {"cell_native_v1", "native_task_operation_v2", "trnm_pon_node"}
            and len(set(data["binaries"].values())) == 3, "binaries")
    require(all(re.fullmatch("[0-9a-f]{64}", k) for k in data["binaries"].values()), "digest")
    require([c["step"] for c in data["commands"]] == STEPS, "commands")
    for c in data["commands"]:
        require(set(c) == set(RECORD) and c["timed_out"] is False, "step")
        require(c["exit_code"] == c["process_exit_code"] == 0 and c["elapsed_ns"] > 0, "completed")
        require(all(c[k] is True for k in ("executed", "source_before_verified",
                                          "source_after_verified", "source_verified")), "source")
        require(re.fullmatch("[0-9a-f]{64}", c["log_sha256"]), "log")
    sys.path.insert(0, str(ROOT / "scripts/ci"))
    import check_native_cell_successor as successor
    require(data["trees"] == successor.TREES and data["pins"] == successor.PINS, "pinned inputs")
    require(data["passed"] == {k: sorted(names) for k, _, _, names in successor.LANES}, "test roster")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        data = reduce_report(json.loads(Path(sys.argv[1]).read_bytes()))
        print(json.dumps(data, sort_keys=True, indent=2))
    else:
        require(len(sys.argv) == 1, "usage")
        validate(json.loads((HERE / "scoped.json").read_bytes()))
        print("24 commands, 38 named controls, 1 compile-fail. Local scope only.")
