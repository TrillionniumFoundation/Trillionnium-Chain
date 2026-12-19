"""Actual retained-file deletions and resealed false receipts must be refused.

Each mutation uses a separate hardlink clone. A changed file is unlinked before
replacement; no original inode is written. The retained delta and rejection
diagnostic reproduce each case against the unchanged complete evidence.
"""
from pathlib import Path
import json
import os
import shutil
import tempfile

from hia.platform.pq_release_owner.contract import file_identity, require
from hia.platform.pq_release_rotation.qualification import readback, native_readback

NAMES = (
    "missing-observer-executable",
    "empty-original-stage-graph-library-rosters",
    "failed-full-original-with-zero-tests",
    "empty-emitter-roster",
    "omitted-required-rlib",
    "omitted-original-test-executable",
    "forged-original-filtered-tests",
    "forged-original-library-profile",
    "omitted-original-observer-output",
    "changed-emitter-output-bytes",
    "changed-native-image-binding",
    "changed-fixture-image-binding",
    "changed-normal-image-binding",
    "empty-normal-control-roster",
    "incomplete-concurrent-owner-roster",
    "missing-original-raw-stage-receipt",
    "omitted-retained-inventory-entry",
    "empty-native-stage-roster",
    "duplicate-native-compiler-invocations",
    "missing-native-symbol-stream",
    "resealed-native-symbol-mismatch",
    "changed-native-link-flags",
    "missing-native-compiler-stdout",
    "missing-initial-compiler-stream",
    "short-history-fixture-flag",
    "forged-retired-key-count",
    "forged-replayed-event-count",
    "missing-complete-refusal-state",
    "changed-complete-refusal-state",
    "missing-normal-caller-receipt",
    "truncated-natural-recovery-inputs",
    "missing-fixture-command-receipt",
    "missing-native-replay-command-output",
    "resealed-native-replay-timeout",
    "empty-source-comparison-control-roster",
    "resealed-development-preflight-mode",
)


def run(evidence, output, sources, image, owned_object):
    evidence, out = Path(evidence), Path(output)
    out.mkdir()
    baseline = {"original": readback.original_execution(evidence, sources),
                "native": readback.native_controls(evidence, image),
                "build": native_readback.validate(evidence, sources, image, owned_object),
                "corpus": readback.corpus_execution(evidence, image),
                "outer_execution": readback.outer_execution(evidence),
                "source_controls": readback.source_controls(evidence)}
    report = {"status": "FAIL", "controls": 0, "baseline": baseline, "rows": [],
              "original_evidence_unchanged": False, "runtime_fault_injection": False}
    def save():
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    save()
    before = {p.relative_to(evidence).as_posix(): file_identity(p) for p in evidence.rglob("*")
              if p.is_file() and not p.is_relative_to(out) and "target" not in p.relative_to(evidence).parts}
    with tempfile.TemporaryDirectory(prefix="release-readback-controls-", dir=evidence.parent) as temporary:
        for name in NAMES:
            clone = Path(temporary) / name
            shutil.copytree(evidence, clone, copy_function=os.link,
                            ignore=shutil.ignore_patterns("target", out.name))
            retained = out / name
            retained.mkdir()
            changes, deleted = {}, []
            def replace(relative, raw):
                target = clone / relative
                target.unlink()
                target.write_bytes(raw)
                copied = retained / "changed" / relative
                copied.parent.mkdir(parents=True, exist_ok=True)
                copied.write_bytes(raw)
                changes[relative] = file_identity(copied)
            def edit(relative, update):
                value = readback.document(clone, relative)
                update(value)
                replace(relative, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())
            def remove(relative):
                (clone / relative).unlink()
                deleted.append(relative)
            checker = lambda: readback.original_execution(clone, sources)
            expected = None
            if name == "missing-observer-executable":
                remove("original-public/original-public")
                expected = "original-public/original-public"
            elif name == "empty-original-stage-graph-library-rosters":
                def empty(value):
                    value.update(stages=[], selected_artifacts={}, selected_artifact_bindings={},
                                 actual_library_inputs={}, retained_library_inputs={})
                edit("original-public/report.json", empty)
                expected = "stage roster differs"
            elif name == "failed-full-original-with-zero-tests":
                edit("full-original/report.json", lambda value: value.update(status="FAIL", passed=0))
                full_identity = file_identity(clone / "full-original/report.json")
                edit("original-public/report.json", lambda value: value.update(full_original_report=full_identity))
                expected = "Incomplete original Rust gate"
            elif name == "empty-emitter-roster":
                edit("emitter-controls/report.json", lambda value: value.update(rows=[]))
                checker = lambda: readback.native_controls(clone, image)
                expected = "emitter control roster differs"
            elif name == "omitted-required-rlib":
                original = readback.document(clone, "original-public/report.json")
                path = next(path for path in original["selected_artifacts"]["trnm_release_bundle"]["filenames"]
                            if path.endswith(".rlib"))
                relative = "dependencies/" + Path(path).name
                remove("original-public/" + relative)
                def omit(value):
                    del value["actual_library_inputs"][path]
                    del value["retained_library_inputs"][relative]
                edit("original-public/report.json", omit)
                expected = "actual dependency roster differs"
            elif name == "omitted-original-test-executable":
                remove("original-public/retained/00-trnm_release_bundle")
                expected = "retained/00-trnm_release_bundle"
            elif name == "forged-original-filtered-tests":
                path = "original-public/test-00/stdout.raw"
                raw = readback.read(clone, path)
                changed = raw.replace(b"67 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",
                                      b"67 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out;")
                require(changed != raw, "Filtered-result negative did not mutate raw output")
                replace(path, changed)
                observed = file_identity(clone / path)
                edit("original-public/test-00/receipt.json", lambda value: value.update(stdout=observed))
                def reseal(value):
                    next(stage for stage in value["stages"] if stage["name"] == "test-00")["stdout"] = observed
                edit("original-public/report.json", reseal)
                expected = "filtered or not fully executed"
            elif name == "forged-original-library-profile":
                def profile(value):
                    value["selected_artifacts"]["trnm_release_bundle"]["profile"]["opt_level"] = "1"
                    value["selected_artifact_bindings"]["trnm_release_bundle"]["profile"]["opt_level"] = "1"
                edit("original-public/report.json", profile)
                expected = "selected library graph differs"
            elif name == "omitted-original-observer-output":
                remove("original-public/observations.jsonl")
                expected = "original-public/observations.jsonl"
            elif name == "changed-emitter-output-bytes":
                path = "emitter-controls/exact.output-after.raw"
                raw = readback.read(clone, path)
                replace(path, raw[:24] + bytes([raw[24] ^ 1]) + raw[25:])
                checker = lambda: readback.native_controls(clone, image)
                expected = "Emitter refusal/output bytes differ"
            elif name in ("changed-native-image-binding", "changed-fixture-image-binding", "changed-normal-image-binding"):
                path, field = {
                    "changed-native-image-binding": ("native-public/report.json", "image_sha256"),
                    "changed-fixture-image-binding": ("fixtures/report.json", "native_image_sha256"),
                    "changed-normal-image-binding": ("normal-controls/report.json", "image_sha256"),
                }[name]
                edit(path, lambda value: value.update({field: "00" * 32}))
                checker = lambda: readback.native_controls(clone, image)
                expected = "image binding differs"
            elif name == "empty-normal-control-roster":
                edit("normal-controls/report.json", lambda value: value.update(rows=[]))
                checker = lambda: readback.native_controls(clone, image)
                expected = "Normal native control roster differs"
            elif name == "incomplete-concurrent-owner-roster":
                edit("normal-controls/concurrent.json", lambda value: value.pop())
                checker = lambda: readback.native_controls(clone, image)
                expected = "concurrency roster differs"
            elif name == "missing-original-raw-stage-receipt":
                remove("original-public/observer-execute/receipt.json")
                expected = "observer-execute/receipt.json"
            elif name == "omitted-retained-inventory-entry":
                manifest = {p.relative_to(clone).as_posix(): file_identity(p) for p in clone.rglob("*")
                            if p.is_file() and p != clone / "report.json"}
                del manifest["original-public/original-public"]
                (retained / "changed-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
                checker = lambda: readback.retained_inventory(clone, manifest)
                expected = "Complete retained file inventory differs"
            elif name == "empty-native-stage-roster":
                edit("native/build.json", lambda value: value.update(stages=[]))
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "Native stage roster differs"
            elif name == "duplicate-native-compiler-invocations":
                def duplicate(value):
                    value["native_invocations"][1] = value["native_invocations"][0]
                edit("native/build.json", duplicate)
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "Native compiler invocation roster differs"
            elif name == "missing-native-symbol-stream":
                remove("native/public-symbols.stdout.raw")
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "public-symbols.stdout.raw"
            elif name == "resealed-native-symbol-mismatch":
                path = "native/public-symbols.stdout.raw"
                raw = readback.read(clone, path)
                replace(path, b"\n".join(raw.splitlines()[1:]) + b"\n")
                stream = {"path": "public-symbols.stdout.raw", **file_identity(clone / path)}
                edit("native/public-symbols.receipt.json", lambda value: value.update(stdout=stream))
                def reseal_symbols(value):
                    next(row for row in value["stages"] if row["name"] == "public-symbols")["stdout"] = stream
                edit("native/build.json", reseal_symbols)
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "Native raw symbol inventory differs"
            elif name == "changed-native-link-flags":
                def flags(value):
                    value["argv"][value["argv"].index("defs")] = "undefs"
                edit("native/link-owned.receipt.json", flags)
                link = readback.document(clone, "native/link-owned.receipt.json")
                def reseal_link(value):
                    value["stages"] = [link if row["name"] == "link-owned" else row for row in value["stages"]]
                edit("native/build.json", reseal_link)
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "Native build command/flags differ"
            elif name == "missing-native-compiler-stdout":
                remove("native/native-rotation-emitter-02.stdout.raw")
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "native-rotation-emitter-02.stdout.raw"
            elif name == "missing-initial-compiler-stream":
                remove("transition-prerequisite/initial-native/native-sha256-02.stdout.raw")
                checker = lambda: native_readback.validate(clone, sources, image, owned_object)
                expected = "native-sha256-02.stdout.raw"
            elif name == "short-history-fixture-flag":
                edit("fixtures/report.json", lambda value: value.update(full_history=False))
                checker = lambda: readback.corpus_execution(clone, image)
                expected = "Complete actual rotation fixture differs"
            elif name in ("forged-retired-key-count", "forged-replayed-event-count"):
                key, count = ("natural_retired_keys", 4095) if name == "forged-retired-key-count" else ("natural_limit_events", 8191)
                def wrong_count(value):
                    value["counts"][key] = count
                edit("fixtures/report.json", wrong_count)
                checker = lambda: readback.corpus_execution(clone, image)
                expected = "Complete actual rotation fixture differs"
            elif name == "missing-complete-refusal-state":
                remove("normal-controls/refusal-state/00.before.raw")
                checker = lambda: readback.native_controls(clone, image)
                expected = "Complete refusal-state byte inventory differs"
            elif name == "changed-complete-refusal-state":
                path = "normal-controls/refusal-state/00.after.raw"
                raw = readback.read(clone, path)
                replace(path, raw[:1000] + bytes([raw[1000] ^ 1]) + raw[1001:])
                changed = file_identity(clone / path)
                def reseal_state(value):
                    value[0]["after"] = changed
                edit("normal-controls/refusals.json", reseal_state)
                checker = lambda: readback.native_controls(clone, image)
                expected = "Complete refused native owner bytes changed"
            elif name == "missing-normal-caller-receipt":
                remove("normal-controls/c-execute.receipt.json")
                checker = lambda: readback.native_controls(clone, image)
                expected = "c-execute.receipt.json"
            elif name == "truncated-natural-recovery-inputs":
                cases = readback.rows(clone, "fixtures/corpus.jsonl")
                case = next(row for row in cases if row["id"] == "full-8192-event-recovery")
                require(len(case["events"]) == 8192, "Natural recovery negative has no complete baseline")
                case["events"].pop()
                raw = b"".join((json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode() for row in cases)
                replace("fixtures/corpus.jsonl", raw)
                checker = lambda: readback.corpus_execution(clone, image)
                expected = "Maximum recovery must replay every accepted signed event in order"
            elif name == "missing-fixture-command-receipt":
                remove("fixture-command/receipt.json")
                checker = lambda: readback.outer_execution(clone)
                expected = "fixture-command/receipt.json"
            elif name == "missing-native-replay-command-output":
                remove("native-public-command/stdout.raw")
                checker = lambda: readback.outer_execution(clone)
                expected = "native-public-command/stdout.raw"
            elif name == "resealed-native-replay-timeout":
                edit("native-public-command/receipt.json", lambda value: value.update(timeout_seconds=239))
                checker = lambda: readback.outer_execution(clone)
                expected = "Outer command or budget differs: native-public-command"
            elif name == "empty-source-comparison-control-roster":
                edit("source-integrity-controls/report.json", lambda value: value.update(names=[]))
                checker = lambda: readback.source_controls(clone)
                expected = "Complete source/comparison control roster differs"
            elif name == "resealed-development-preflight-mode":
                edit("preflight/stdout.raw", lambda value: value.update(mode="--dev"))
                changed = file_identity(clone / "preflight/stdout.raw")
                edit("preflight/receipt.json", lambda value: value.update(stdout=changed))
                stage = readback.document(clone, "preflight/receipt.json")
                def reseal_preflight(value):
                    value["stages"] = [stage if row["label"] == "preflight" else row for row in value["stages"]]
                edit("report.json", reseal_preflight)
                checker = lambda: readback.outer_execution(clone)
                expected = "Outer project preflight differs"
            else:
                raise ValueError("Unimplemented readback mutation: " + name)
            try:
                checker()
            except ValueError as error:
                require(expected is not None and expected in str(error),
                        "Mutation failed for an unrelated reason: " + name + ": " + str(error))
                row = {"name": name, "status": "PASS", "refused": True, "reason": str(error),
                       "changes": changes, "deleted": deleted, "expected_reason": expected}
                (retained / "mutation.json").write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
                report["rows"].append(row)
                report["controls"] = len(report["rows"])
                save()
            else:
                raise ValueError("Invalid retained evidence accepted: " + name)
            shutil.rmtree(clone)
    after = {p.relative_to(evidence).as_posix(): file_identity(p) for p in evidence.rglob("*")
             if p.is_file() and not p.is_relative_to(out) and "target" not in p.relative_to(evidence).parts}
    require(before == after, "Readback controls changed original evidence")
    report.update(status="PASS", controls=len(report["rows"]), original_evidence_unchanged=True)
    save()
    return {"status": "PASS", "controls": len(NAMES), "names": list(NAMES)}


def validate(root):
    root = Path(root)
    proof = readback.document(root, "report.json")
    require(proof["status"] == "PASS" and proof["controls"] == len(NAMES)
            and [row["name"] for row in proof["rows"]] == list(NAMES)
            and proof["original_evidence_unchanged"] is True and proof["runtime_fault_injection"] is False,
            "Incomplete retained readback negative controls")
    for row in proof["rows"]:
        require(row["status"] == "PASS" and row["refused"] is True
                and row["expected_reason"] in row["reason"], "Readback mutation was not independently refused")
        require(readback.document(root, row["name"] + "/mutation.json") == row, "Readback mutation receipt differs")
        for name, expected in row["changes"].items():
            require(file_identity(root / row["name"] / "changed" / name) == expected, "Retained mutation bytes differ")
    return {"status": "PASS", "controls": len(NAMES), "names": list(NAMES)}
