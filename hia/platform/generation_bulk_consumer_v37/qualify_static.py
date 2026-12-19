"""Qualify the actual two-member V37 archive against the original V32 pair."""
from __future__ import annotations

import argparse
import importlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_bulk_consumer_v37 import build_static as build, readback
from hia.platform.generation_streaming_prepare_v32 import fold_fixtures as fixture, qualify_prepare, qualify_state
from hia.platform.generation_streaming_prepare_v32.qualify_fold import Fold

CAPACITIES = (0, 1, 180, 181, 512, 4096)
PREPARE_CAPACITIES = (0, 181, 4095)
REFERENCE_BUILDER_SHA256 = "2e30a521e2696da87b18e2c3cdaf1f4021ad020092619ab79acc58d461a08a16"


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def capture_inputs():
    need_root = ROOT / "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py"
    readback.exact(Path(readback.original_reader.__file__).resolve(strict=True), need_root, "Foreign V34 reader")
    readback.exact(build.sha(build.ordinary(need_root)), readback.V34_READER_SHA256, "Original V34 qualification helper differs")
    sources = readback.original_reader.capture_inputs()
    admitted, _ = build.admit(ROOT)
    for path, raw in admitted.items():
        build.need(path not in sources or sources[path] == raw, "V37 source changed during admission")
        sources[path] = raw
    names = (
        build.PROFILE + "/build_static.py", build.PROFILE + "/readback.py", build.PROFILE + "/qualify_static.py",
        readback.REFERENCE_PROFILE + "/build_static.py",
    )
    for name in names:
        path = ROOT / name
        sources[path] = build.ordinary(path)
    readback.exact(build.sha(sources[ROOT / readback.REFERENCE_PROFILE / "build_static.py"]),
                   REFERENCE_BUILDER_SHA256, "Original V32 pair producer differs")
    for name in (
        "hia.platform.generation_bulk_consumer_v37.build_static",
        "hia.platform.generation_bulk_consumer_v37.readback",
        "hia.platform.generation_streaming_prepare_v32.qualify_prepare",
        "hia.platform.generation_streaming_prepare_v32.qualify_state",
        "hia.platform.generation_streaming_prepare_v32.fold_fixtures",
    ):
        module = importlib.import_module(name)
        readback.exact(Path(module.__file__).resolve(strict=True), ROOT / (name.replace(".", "/") + ".py"),
                       "Qualification imported a module from a different source tree")
    return sources


def state_equal(left, right):
    readback.exact(bytes(left.state), bytes(right.state), "Complete fold state differs")
    bank_hashes = []
    for first, second in zip(left.banks, right.banks, strict=True):
        readback.exact(bytes(first), bytes(second), "A complete native record bank differs")
        bank_hashes.append(build.sha(bytes(first)))
    return {"compared_bytes": 47 * 1048576, "complete_state_sha256": build.sha(bytes(left.state)),
            "complete_bank_sha256": bank_hashes}


def sqlite_image(connection):
    return {
        "physical": connection.serialize(),
        "configuration": connection.execute("SELECT singleton,configuration,journal,sequence,root FROM native_generation_meta_v2 ORDER BY singleton").fetchall(),
        "journal": connection.execute("SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall(),
        "in_transaction": connection.in_transaction,
    }


def sqlite_pair(directory, count, images):
    directory.mkdir(parents=True)
    connections, observers = {}, {}
    try:
        for name in ("original", "checked"):
            connection = sqlite3.connect(str(directory / (name + ".sqlite")), isolation_level=None)
            connections[name] = connection
            connection.execute(qualify_prepare.META)
            connection.execute(qualify_prepare.EVENTS)
            connection.execute("PRAGMA application_id=1347307314")
            connection.execute("PRAGMA user_version=2")
            sequence, root = fixture.final_head(count)
            connection.execute("INSERT INTO native_generation_meta_v2 VALUES(1,?,?,?,?)",
                               (fixture.configuration(), fixture.JOURNAL, sequence, root))
            connection.execute("BEGIN IMMEDIATE")
            for row in fixture.journal_rows(count):
                connection.execute("INSERT INTO native_generation_events_v2 VALUES(?,?,?)",
                                   (qualify_prepare.word(row), row[48:], row[8:40]))
            connection.execute("COMMIT")
            observers[name] = qualify_prepare.MechanicalObserver(connection, images[name]["prepare"], images[name]["fold"])
        readback.exact(sqlite_image(connections["original"]), sqlite_image(connections["checked"]),
                       "Prepare differential databases do not start from identical physical state")
        raw_statement, phases, first_result = fixture.statement(count), {}, None
        for phase in ("fresh", "replay"):
            observed, states, databases = {}, {}, {}
            for name, observer in observers.items():
                if phase == "replay":
                    observer.closed = observer.expired = True
                result = observer.run(raw_statement)
                code, payload = result
                head = connections[name].execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
                expected_owners = [16, 17, 18] if phase == "fresh" else [18]
                build.need(code == 0 and payload[:32] == fixture.identity(raw_statement)
                           and payload[32:] == fixture.u64(head[0]) + head[1]
                           and observer.owner_calls == expected_owners,
                           "Actual fresh/replay prepare output or owner callback order differs")
                if phase == "fresh":
                    readback.exact(observer.commands, ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                                   "Actual fresh prepare transaction order differs")
                else:
                    readback.exact(result, first_result, "Replay changed the committed success bytes")
                observed[name] = {"code": code, "output_hex": payload.hex(), "owner_calls": observer.owner_calls[:],
                    "commands": observer.commands[:], "actions": observer.actions.copy(), "codec_errors": observer.codec_errors[:],
                    "committed_hex": None if observer.committed is None else observer.committed.hex(),
                    "native_calls": observer.native_calls, "live_statements": len(observer.slots),
                    "head_sequence": head[0], "head_root_hex": head[1].hex()}
                states[name] = bytes(observer.coordinate)
                databases[name] = sqlite_image(connections[name])
                if phase == "fresh" and name == "original":
                    first_result = result
            readback.exact(observed["original"], observed["checked"], "Actual prepare observations differ")
            readback.exact(states["original"], states["checked"], "Complete prepare coordinate differs")
            readback.exact(databases["original"], databases["checked"], "Actual prepare physical/configuration/journal state differs")
            memory = state_equal(observers["original"], observers["checked"])
            physical = databases["original"]["physical"]
            phases[phase] = {"observation": observed["original"], **memory,
                "complete_coordinate_sha256": build.sha(states["original"]), "coordinate_bytes": len(states["original"]),
                "physical_database": {"bytes": len(physical), "sha256": build.sha(physical)},
                "physical_configuration_and_full_journal_equal": True}
        return {"history_records": count, "phases": phases,
                "native_calls": sum(observer.native_calls for observer in observers.values()),
                "fresh_and_closed_expired_replay_executed": True}
    finally:
        for connection in connections.values():
            connection.close()


def qualify(output, backend, compiler=None, compiler_sha256=None, candidate_directory=None):
    output = output.resolve()
    build.need(not output.exists() and not output.is_relative_to(ROOT / "hia"), "A fresh independent qualification directory is required")
    output.mkdir(parents=True)
    report = {"schema": "trnm.hia.generation-bulk-prepare-static-qualification.v37", "status": "RUNNING",
        "backend": backend, "fold_cases": [], "prepare_cases": [], "native_calls": 0,
        "actual_cargo_archive_supplied": candidate_directory is not None, "original_rust_compared": False,
        "public_node_qualified": False, "rust_consumer_qualified": False, "service_performance_qualified": False,
        "whole_chain_qualified": False, "production_activation": False}
    sources, artifacts, selected_tools, selected_environment, compiler_identity = {}, {}, {}, build.environment(), None
    try:
        _, compiler_identity = build.select_compiler(backend, compiler, compiler_sha256)
        selected_tools = build.tools()
        sources = capture_inputs()
        original = output / "original"
        original.mkdir()
        checked = output / "checked" if candidate_directory is None else candidate_directory.resolve(strict=True)
        if candidate_directory is None:
            checked.mkdir()
            report["candidate_build"] = build.build(ROOT, checked, backend, compiler, compiler_sha256)
        else:
            report["candidate_build"] = json.loads(build.ordinary(checked / "v37-native-build.json"), object_pairs_hook=readback.unique)
        reference_env = os.environ.copy()
        if compiler_identity is not None:
            reference_env["TRNM_HIA_PREPARE_COMPILER"] = compiler_identity["path"]
            reference_env["TRNM_HIA_PREPARE_COMPILER_SHA256"] = compiler_identity["sha256"]
        build.run([sys.executable, "-B", ROOT / readback.REFERENCE_PROFILE / "build_static.py",
                   "--output", original, "--backend", backend], output, "fresh-original-pair", env=reference_env)
        report["archive_readback"] = {
            "original": readback.archive(ROOT, original, output / "original-readback", backend, compiler, compiler_sha256, reference=True),
            "checked": readback.archive(ROOT, checked, output / "checked-readback", backend, compiler, compiler_sha256),
        }
        report["linked_pairs"], images = {}, {}
        for name, directory, archive_name, programs in (
            ("original", original, readback.REFERENCE_ARCHIVE, readback.REFERENCE_PROGRAMS),
            ("checked", checked, build.ARCHIVE, build.PROGRAMS),
        ):
            images[name], report["linked_pairs"][name] = {}, {}
            for role in ("fold", "prepare"):
                linked = readback.link_pair(ROOT, output / (name + "-" + role + "-linked"),
                    directory / archive_name, programs, directory, role)
                report["linked_pairs"][name][role] = linked
                images[name][role] = Path(linked["image"])
                if name == "checked":
                    linked["consumer_object_readback"] = readback.linked_image(ROOT, build.ordinary(images[name][role]), checked)
        # Build a genuine three-member container, reproducing the forbidden
        # "append g34 to the old pair" construction. It is inspected, never linked.
        appended = output / "forbidden-appended-old-pair.a"
        shutil.copyfile(original / readback.REFERENCE_ARCHIVE, appended)
        build.run([selected_tools["ar"]["path"], "rsD", appended, checked / "g34-fold.o"], output, "forbidden-three-member-control")
        objects = {row["object_file"]: build.ordinary(checked / row["object_file"]) for row in build.PROGRAMS.values()}
        report["forbidden_appended_archive"] = {
            "identity": build.identity(appended),
            "control": readback.reject(lambda: readback.checked_members(build.ordinary(appended), build.PROGRAMS, objects),
                                       "g34_appended_to_original_two_member_archive"),
            "linked_or_executed": False,
        }
        for directory in (original, checked, *(output / (name + "-" + role + "-linked")
                           for name in ("original", "checked") for role in ("fold", "prepare"))):
            for path in directory.iterdir():
                if path.is_file():
                    artifacts[path] = build.identity(path)
        for count in CAPACITIES:
            left, right = Fold(images["original"]["fold"]), Fold(images["checked"]["fold"])
            expected, actual = left.run(count, True), right.run(count, True)
            readback.exact({key: value for key, value in expected.items() if key != "image_sha256"},
                           {key: value for key, value in actual.items() if key != "image_sha256"}, "Native fold observations differ")
            row = {"records": count, "original": expected, "checked": actual, **state_equal(left, right)}
            report["native_calls"] += left.calls + right.calls
            report["fold_cases"].append(row)
            save(output / ("records-" + str(count) + ".json"), row)
            print(json.dumps({"stage": "fold", "records": count, "native_calls": left.calls + right.calls}), flush=True)
            del left, right
        controls = {name: qualify_state.qualify(images[name]["prepare"], images[name]["fold"])
                    for name in ("original", "checked")}
        excluded = {"elapsed_ns", "prepare_sha256", "fold_sha256"}
        readback.exact({key: value for key, value in controls["original"].items() if key not in excluded},
                       {key: value for key, value in controls["checked"].items() if key not in excluded},
                       "Original complete-state controls differ for the actual checked pair")
        readback.exact(controls["checked"]["unchanged_count_root_controls"], 31, "An original complete-state control is missing")
        report["state_controls"] = controls
        report["native_calls"] += sum(row["native_calls"] for row in controls.values())
        print(json.dumps({"stage": "complete-state", "controls_per_pair": 31}), flush=True)
        for count in PREPARE_CAPACITIES:
            row = sqlite_pair(output / "sqlite" / str(count), count, images)
            report["prepare_cases"].append(row)
            report["native_calls"] += row["native_calls"]
            save(output / ("prepare-" + str(count) + ".json"), row)
            print(json.dumps({"stage": "prepare-fresh-replay", "records": count, "native_calls": row["native_calls"]}), flush=True)
        report.update(status="PASS_NATIVE_STATIC_PAIR_DIFFERENTIAL", complete_original_capacities_retained=True,
            source_sha256={path.relative_to(ROOT).as_posix(): build.sha(raw) for path, raw in sources.items()},
            original_pair_freshly_built=True, checked_pair_source_and_machine_code_admitted=True,
            actual_two_member_archive_linked=True, sqlite_physical_state_compared=True,
            tools=selected_tools, environment=selected_environment, compiler=compiler_identity)
        return report
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        raise
    finally:
        failures = []
        for path, raw in sources.items():
            try:
                readback.exact(build.ordinary(path), raw, "Qualification source bytes changed")
            except (OSError, ValueError) as error:
                failures.append({"path": str(path), "failure": repr(error)})
        for path, expected in artifacts.items():
            try:
                readback.exact(build.identity(path), expected, "Actual native qualification artifact changed")
            except (OSError, ValueError) as error:
                failures.append({"path": str(path), "failure": repr(error)})
        try:
            if selected_tools:
                readback.exact(build.tools(), selected_tools, "Native tool changed during qualification")
            readback.exact(build.environment(), selected_environment, "Native environment changed during qualification")
            if compiler_identity is not None:
                readback.exact(build.identity(Path(compiler_identity["path"])),
                               {key: compiler_identity[key] for key in ("bytes", "sha256")}, "Selfhost compiler changed")
        except (OSError, ValueError) as error:
            failures.append({"failure": repr(error)})
        report["source_interval_unchanged"] = bool(sources) and not failures
        report["native_artifacts_unchanged"] = bool(artifacts) and not failures
        if failures:
            report.update(status="FAIL", interval_failures=failures)
        save(output / "result.json", report)
        build.need(not failures, "Static pair qualification inputs changed during execution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    parser.add_argument("--candidate-directory", type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.backend, args.compiler, args.compiler_sha256, args.candidate_directory)
    print(json.dumps({key: result[key] for key in ("schema", "status", "backend", "native_calls",
        "source_interval_unchanged", "native_artifacts_unchanged", "public_node_qualified")}, sort_keys=True))


if __name__ == "__main__":
    main()
