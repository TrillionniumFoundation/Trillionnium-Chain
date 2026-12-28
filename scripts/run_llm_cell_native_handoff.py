#!/usr/bin/env python3
"""Controlled TCP dependency download with an explicit original Cell-v2 host.

This creates evidence, not independent evaluation, product qualification or a
release decision. All source and destination directories must be explicit. The
default original-v1 producer exits at the unavailable consumer boundary. The
explicit cell-host-v2 mode requires an independently pinned owner configuration
and execs the existing ordinary daemon; transport completion never establishes I10.
All six writer CLI entries use fresh TCL4/schema4 caches and the same immutable
caps. The main-image cap also derives supported WAL/SHM file-length allowances;
a pinned cache reader can refuse before mutation. Old TCL3 caches are not migrated.
No allocated-block, output, whole-model use or global-disk authority is supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import sys
import time
from typing import NamedTuple


class OperatorStartupPath(argparse.Action):
    """Reject repeated operator selectors instead of silently replacing them."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error("duplicate " + option_string)
        if not values:
            parser.error(option_string + " requires a nonempty absolute path")
        setattr(namespace, self.dest, Path(values))


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def remaining_fetch_budget(deadline: float) -> tuple[float, int, int]:
    remaining = deadline - time.monotonic()
    # Floor the original remaining window. No child receives rounded-up time.
    overall_ms = int(remaining * 1000)
    if overall_ms < 10:
        raise TimeoutError("original aggregate transfer window is below the 10ms minimum request deadline")
    return remaining, overall_ms, min(2000, overall_ms)


def read_provider_event(stream, deadline: float, schema: str, address: str | None = None):
    """Read one bounded startup line without buffered-read or partial-line waits.

    The caller owns the absolute deadline. Reading one byte per readiness poll
    deliberately leaves a following line in the pipe, even if both events were
    written together. No probe connection or fresh request budget is consumed.
    """
    raw = bytearray()
    with selectors.DefaultSelector() as poll:
        poll.register(stream, selectors.EVENT_READ)
        while not raw.endswith(b"\n"):
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not poll.select(remaining):
                raise TimeoutError("provider startup event exceeded its original deadline")
            byte = os.read(stream.fileno(), 1)
            if not byte:
                raise RuntimeError("provider ended before its complete startup event")
            raw.extend(byte)
            if len(raw) > 4096:
                raise ValueError("provider startup event exceeds 4096 bytes")
    if time.monotonic() >= deadline:
        raise TimeoutError("provider startup event completed after its original deadline")
    line = raw.decode("utf-8")
    value = json.loads(line)
    if (type(value) is not dict or set(value) != {"schema", "address"}
            or value["schema"] != schema or type(value["address"]) is not str
            or not 1 <= len(value["address"]) <= 128
            or (address is not None and value["address"] != address)):
        raise ValueError("provider startup event differs from expected schema or listener")
    return value, line


class ClosureAcquisition(NamedTuple):
    """Already pinned transport inputs; this object confers no model authority."""

    source_file: Path
    destination: Path
    sha256: str
    closure_id: str
    generation: int
    loader_profile: str
    context: tuple[tuple[str, str], ...]
    authentication_arguments: tuple[str, ...]


def acquire_complete_release(*, cell_bin: Path, output: Path, cache_limits,
        producer: Path, consumer: Path, members, release_file: Path,
        release, evidence, closure: ClosureAcquisition | None = None) -> Path:
    """Cold acquire and read back the complete set under the original 35s clock.

    Packing/preparation and finite provider drain retain their original phases.
    A return value denotes byte completion only; callers retain qualification,
    CURRENT, resource, installation and FinalUse authority.
    """
    total_bytes = sum(member["pack"]["bytes"] for member in members)
    total_chunks = sum(member["pack"]["chunks"] for member in members)
    server = None
    try:
        # A bounded retry allowance covers response headers and all manifests.
        # These limits are shared across the release, not reset for each cell.
        connection_budget = 2 * (total_chunks + len(members))
        response_budget = 2 * total_bytes + len(members) * 1_048_576 + 9 * connection_budget
        evidence["release"] = {"prepare": release, "source_file": str(release_file),
            "source_sha256": sha(release_file), "max_response_bytes": response_budget,
            "max_connections": connection_budget, "selection_authority": False}
        if closure is not None:
            evidence["release"].update(closure_file=str(closure.source_file),
                closure_sha256=closure.sha256,
                closure_id=closure.closure_id,
                selected_generation=closure.generation, loader_profile=closure.loader_profile)
        if consumer.exists():
            raise ValueError("controlled consumer store must initially be absent")
        evidence["release"]["consumer_initially_absent"] = True
        # One finite producer, one initially empty consumer. These are controlled
        # loopback processes and never count as independent custody or a WAN test.
        with (output / "server-stderr.log").open("w") as server_error:
            server = subprocess.Popen([str(cell_bin), "serve", "--store", str(producer),
                "--bind", "127.0.0.1:0", "--seconds", "45", "--bounded-workers", "2",
                "--announce-ready", "true",
                "--max-connections", str(connection_budget),
                "--max-served-bytes", str(response_budget)], stdout=subprocess.PIPE,
                stderr=server_error, text=True)
            listen_event, listen_line = read_provider_event(
                server.stdout, time.monotonic() + 5, "trnm.cell.listen.v1")
            address = listen_event["address"]
            transfer_started = time.monotonic()
            transfer_deadline = transfer_started + 35
            (output / "server-stdout.log").write_text(listen_line)
            transfer = {"schema": "cell-native-aggregate-transfer-v2", "clock": "monotonic",
                "limit_seconds": 35, "all_members_verified": False, "provider_ready_observed": False,
                "scope": "listener announced through aggregate TCR1 fetch, cache-only materialization and final consumer readback; excludes packing, release preparation, provider drain and Hepta load"}
            if closure is not None:
                transfer.update(schema="cell-native-aggregate-transfer-v3",
                    scope="listener announced through aggregate TCD1 fetch, cache-only materialization and final consumer readback; excludes packing, release preparation, provider drain and original Hepta startup")
            evidence["transfer"] = transfer
            try:
                _, ready_line = read_provider_event(server.stdout, transfer_deadline,
                    "trnm.cell.ready.v1", address)
                transfer["provider_ready_observed"] = True
                transfer["provider_ready_seconds"] = time.monotonic() - transfer_started
                with (output / "server-stdout.log").open("a") as log:
                    log.write(ready_line)
                remaining, overall_ms, request_ms = remaining_fetch_budget(transfer_deadline)
                complete_release = output / "consumer-release.tcr1"
                command = [str(cell_bin), "fetch-release", *cache_limits, "--store", str(consumer),
                    "--release-file", str(release_file), "--release", release["release"],
                    "--peers", address, "--output", str(complete_release),
                    "--max-bytes", str(total_bytes), "--max-chunks", str(total_chunks),
                    "--overall-ms", str(overall_ms), "--request-ms", str(request_ms),
                    "--max-response-bytes", str(response_budget),
                    "--max-connections", str(connection_budget), "--parallelism", "2"]
                if closure is not None:
                    complete_release = Path(closure.destination)
                    command = [str(cell_bin), "fetch-closure", *cache_limits,
                        *closure.authentication_arguments, "--store", str(consumer), "--closure-file", str(closure.source_file),
                        "--closure", closure.closure_id,
                        "--loader-generation", str(closure.generation),
                        "--loader-profile", closure.loader_profile,
                        "--required-roles", "base,tokenizer,adapter,configuration",
                        "--peers", address, "--output", str(complete_release),
                        "--max-bytes", str(total_bytes), "--max-chunks", str(total_chunks),
                        "--overall-ms", str(overall_ms), "--request-ms", str(request_ms),
                        "--max-response-bytes", str(response_budget),
                        "--max-connections", str(connection_budget), "--parallelism", "2"]
                    for key in ("family", "base", "parent", "tokenizer", "layout", "runtime"):
                        command.extend(("--" + key, dict(closure.context)[key]))
                fetched = subprocess.run(command, capture_output=True, text=True,
                    timeout=remaining + 2)
                fetch_log = "fetch-closure.log" if closure is not None else "fetch-release.log"
                (output / fetch_log).write_text(fetched.stdout + fetched.stderr)
                fetched.check_returncode()
                result = json.loads(fetched.stdout)
                expected_schema = "trnm.cell.closure.fetch.v1" if closure is not None else "trnm.cell.release.fetch.v1"
                expected_marker_sha = closure.sha256 if closure is not None else evidence["release"]["source_sha256"]
                if (result["schema"] != expected_schema
                        or result["release"] != release["release"]
                        or result["cells"] != len(members)
                        or result["payload_bytes"] != total_bytes
                        or result["chunks"] != total_chunks
                        or result["cached_chunks"] + result["downloaded_chunks"] != total_chunks
                        or result["received_response_bytes"] > response_budget
                        or result["connection_attempts"] > connection_budget
                        or sha(complete_release) != expected_marker_sha):
                    raise ValueError("aggregate release completion differs from pinned set or budget")
                if closure is not None and (result["closure"] != closure.closure_id
                        or result["generation"] != closure.generation
                        or result["selection_authority"] is not False or result["use_authority"] is not False):
                    raise ValueError("native closure observation differs from independent loader pins")
                evidence["release"]["fetch"] = result
                evidence["release"]["completion_file"] = str(complete_release)
                # Any cache hits in the aggregate acquisition arise within this
                # fresh release transfer. Materialization must now use only the
                # verified local store and spend no further network budget.
                for index, member in enumerate(members):
                    member_started = time.monotonic()
                    timing = {"started_seconds": member_started - transfer_started,
                        "completed": False}
                    member["transfer_timing"] = timing
                    try:
                        remaining, overall_ms, request_ms = remaining_fetch_budget(transfer_deadline)
                        timing["overall_timeout_ms"] = overall_ms
                        timing["request_timeout_ms"] = request_ms
                        command = [str(cell_bin), "fetch", *cache_limits, "--store", str(consumer),
                            "--manifest", member["pack"]["manifest"], "--peers", "",
                            "--output", member["destination"], "--max-bytes", str(member["pack"]["bytes"]),
                            "--overall-ms", str(overall_ms), "--request-ms", str(request_ms),
                            "--parallelism", "1", "--max-connections", "1",
                            "--max-response-bytes", "0"]
                        fetch_started = time.monotonic()
                        try:
                            fetched = subprocess.run(command, capture_output=True, text=True,
                                timeout=remaining + 2)
                        finally:
                            timing["fetch_elapsed_seconds"] = time.monotonic() - fetch_started
                        (output / f"fetch-{index}.log").write_text(fetched.stdout + fetched.stderr)
                        fetched.check_returncode()
                        result = json.loads(fetched.stdout)
                        if (result["downloaded_chunks"] != 0
                                or result["cached_chunks"] != member["pack"]["chunks"]
                                or result["received_response_bytes"] != 0
                                or result["connection_attempts"] != 0):
                            raise ValueError("member materialization escaped the verified release store")
                        readback_started = time.monotonic()
                        try:
                            if sha(Path(member["destination"])) != member["pack"]["payload_sha256"]:
                                raise ValueError("consumer readback differs from pinned bytes")
                            member["fetch"] = result
                            member["consumer_sha256"] = sha(Path(member["destination"]))
                        finally:
                            timing["readback_elapsed_seconds"] = time.monotonic() - readback_started
                        timing["completed"] = True
                    finally:
                        member_ended = time.monotonic()
                        timing["ended_seconds"] = member_ended - transfer_started
                        timing["elapsed_seconds"] = member_ended - member_started
                transfer["all_members_verified"] = True
            finally:
                transfer_ended = time.monotonic()
                transfer["elapsed_seconds"] = transfer_ended - transfer_started
                transfer["within_original_deadline"] = transfer_ended < transfer_deadline
            # The subprocess timeout includes cleanup slack. It is not authority
            # to accept a late final file or readback as an in-window transfer.
            if not transfer["within_original_deadline"]:
                raise TimeoutError("original aggregate transfer deadline exhausted after consumer readback")
            tail, _ = server.communicate(timeout=50)
            with (output / "server-stdout.log").open("a") as log:
                log.write(tail)
            if server.returncode != 0:
                raise RuntimeError("finite producer did not stop successfully")
            evidence["producer_exit_code_before_consumer_load"] = server.returncode
        return complete_release
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
            evidence["producer_cleanup_after_failure"] = True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    # Retain original invocation compatibility. Only the explicit v2 owner
    # configuration selects its already deployed, independently pinned daemon.
    for name in ("chain", "hepta", "source-parent", "source-materials", "output",
                 "python", "cell-bin", "just", "hepta-target"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("cache-max-bytes", "cache-max-chunks", "cache-max-manifests", "cache-max-db-bytes"):
        parser.add_argument(f"--{name}", type=int, required=True)
    parser.add_argument("--consumer-mode", choices=("original-v1", "cell-host-v2"), default="original-v1")
    parser.add_argument("--handoff-config", type=Path)
    parser.add_argument("--handoff-config-sha256")
    parser.add_argument("--evidence-recovery-frontier-file", action=OperatorStartupPath)
    parser.add_argument("--evidence-recovery-frontier-trust-file", action=OperatorStartupPath)
    parser.add_argument("--runtime-snapshot", type=Path, required=True)
    parser.add_argument("--runtime-snapshot-sha256", required=True)
    args = parser.parse_args()
    if min(args.cache_max_bytes, args.cache_max_chunks, args.cache_max_manifests, args.cache_max_db_bytes) <= 0:
        parser.error("cache limits must be positive and finite")
    if not 262_144 <= args.cache_max_db_bytes <= 2_199_023_255_552 or args.cache_max_db_bytes % 4096:
        parser.error("cache database image cap must be 4096-aligned and between 262144 and 2199023255552")
    cache_limits = ["--cache-max-bytes", str(args.cache_max_bytes),
                    "--cache-max-chunks", str(args.cache_max_chunks),
                    "--cache-max-manifests", str(args.cache_max_manifests),
                    "--cache-max-db-bytes", str(args.cache_max_db_bytes)]
    for value in (value for value in vars(args).values() if isinstance(value, Path)):
        if not value.is_absolute():
            parser.error("all paths must be absolute")
    plan = None
    if args.consumer_mode == "cell-host-v2":
        import llm_cell_host_handoff as cell_host
        try:
            operator_startup = cell_host.OperatorStartup.from_paths(
                args.evidence_recovery_frontier_file, args.evidence_recovery_frontier_trust_file)
            plan = cell_host.load(args.handoff_config, args.handoff_config_sha256, args.output,
                                  os.environ, operator_startup=operator_startup)
        except (ValueError, OSError, KeyError, TypeError, AttributeError) as error:
            status = "NOT_CONFIGURED" if isinstance(error, cell_host.NotConfigured) else "REJECTED"
            print(json.dumps({"schema": cell_host.SCHEMA, "status": status, "error": str(error)}), file=sys.stderr)
            raise SystemExit(2) from error
    elif args.handoff_config is not None or args.handoff_config_sha256 is not None:
        parser.error("handoff owner inputs require explicit cell-host-v2 mode")
    elif (args.evidence_recovery_frontier_file is not None
          or args.evidence_recovery_frontier_trust_file is not None):
        parser.error("operator recovery inputs require explicit cell-host-v2 mode")
    try:
        args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    except BaseException:
        if plan is not None:
            plan.close()
        raise
    started = time.monotonic()
    evidence = {
        "schema": "pon-smollm-cell-native-handoff-v1", "status": "running",
        "scope": "one-host-controlled-tcp-full-model-dependencies-native-consumer-unavailable",
        "independent_operators": False, "independent_evaluation": False,
        "product_qualification": False, "production_activation": False,
        "native_consumer_status": "UNAVAILABLE", "native_receipt_status": "UNVERIFIED",
        "cell_binary_sha256": sha(args.cell_bin), "members": [],
    }
    if plan is not None:
        evidence.update(schema=plan.value["schema"], native_consumer_status="CONFIGURED_NOT_STARTED",
            scope="one-host-controlled-tcp-complete-TCD1-to-original-cell-v2-host",
            owner_configuration_sha256=args.handoff_config_sha256,
            host_configuration_sha256=plan.value["host"]["sha256"],
            host_executable_sha256=plan.value["executable"]["sha256"],
            authentication_profile=plan.value["authentication"]["profile"],
            execution_profile=plan.execution_profile,
            installation_observed=False, final_use_observed=False)
    exec_requested = False
    try:
        family_path = args.chain / "config/pon/model-family-smollm2-135m-v1.json"
        family = json.loads(family_path.read_text())
        parent = json.loads(args.source_parent.read_text())
        source_parent = Path(parent["directory"])
        if not source_parent.is_absolute() or parent["generation"] < 1:
            raise ValueError("explicit real parent descriptor required")
        contract = json.loads((source_parent / "target-contract.json").read_text())
        stage = args.output / "consumer-parent"
        material_stage = args.output / "consumer-materials"
        stage.mkdir(mode=0o700)
        material_stage.mkdir(mode=0o700)
        members = []
        for name, pin in sorted(family["material_pins"]["files"].items()):
            if Path(name).name != name:
                raise ValueError("material pin is not a single filename")
            source = args.source_materials / name
            if source.stat().st_size != pin["size"] or sha(source) != pin["sha256"]:
                raise ValueError(f"source material differs from frozen pin: {name}")
            members.append(("base/" + name, source, material_stage / name))
        # This retained manifest is also a runtime dependency. The consumer's
        # original verify_materials checks its entries against code-pinned public
        # hashes; downloading just the seven upstream files is insufficient.
        manifest_path = args.source_materials / "material-manifest.json"
        material_manifest = json.loads(manifest_path.read_text())
        if (material_manifest["model"] != family["reference"]["model"]
                or material_manifest["revision"] != family["reference"]["revision"]
                or material_manifest["files"] != family["material_pins"]["files"]):
            raise ValueError("retained material manifest differs from frozen family pins")
        members.append(("base/material-manifest.json", manifest_path,
                        material_stage / "material-manifest.json"))
        for name in ("target-contract.json", "wrapped-adapter.json", "artifact.safetensors"):
            members.append(("adapter/" + name, source_parent / name, stage / name))
        if sha(source_parent / "artifact.safetensors") != parent["file_sha256"]:
            raise ValueError("actual parent weight mismatch")
        context = ["--family", family["id"], "--base", contract["backbone"]["index_root"],
                   "--parent", parent["file_sha256"], "--tokenizer", contract["tokenizer"]["files_root"],
                   "--layout", parent["contract"], "--runtime", sha(args.chain / "scripts/llm_neural_read_worker.py")]
        producer = args.output / "producer.sqlite"
        consumer = args.output / "consumer.sqlite"
        for index, (name, source, destination) in enumerate(members):
            command = [str(args.cell_bin), "pack", *cache_limits, "--store", str(producer),
                       "--input", str(source), *context]
            packed = subprocess.run(command, capture_output=True, text=True, timeout=120)
            (args.output / f"pack-{index}.log").write_text(packed.stdout + packed.stderr)
            packed.check_returncode()
            observation = json.loads(packed.stdout)
            if observation["payload_sha256"] != sha(source):
                raise ValueError("pack payload observation mismatch")
            evidence["members"].append({"name": name, "source": str(source),
                "destination": str(destination), "pack": observation})
        # Declare the complete compatibility set before acquisition. The native
        # CLI verifies every local member and publishes canonical TCR1 bytes;
        # this root carries transport completeness, never model-use authority.
        total_bytes = sum(member["pack"]["bytes"] for member in evidence["members"])
        total_chunks = sum(member["pack"]["chunks"] for member in evidence["members"])
        release_file = args.output / "source-release.tcr1"
        preparation_deadline = time.monotonic() + 120 if plan is not None else None
        command = [str(args.cell_bin), "prepare-release", *cache_limits, "--store", str(producer),
            "--manifests", ",".join(member["pack"]["manifest"] for member in evidence["members"]),
            "--output", str(release_file), "--max-bytes", str(total_bytes),
            "--max-chunks", str(total_chunks), "--overall-ms", "120000"]
        prepared = subprocess.run(command, capture_output=True, text=True, timeout=122)
        (args.output / "prepare-release.log").write_text(prepared.stdout + prepared.stderr)
        prepared.check_returncode()
        release = json.loads(prepared.stdout)
        if (release["schema"] != "trnm.cell.release.prepare.v1"
                or release["cells"] != len(members)
                or release["payload_bytes"] != total_bytes
                or release["chunks"] != total_chunks):
            raise ValueError("prepared release differs from the declared complete set")
        closure_file = None
        if plan is not None:
            closure_file = cell_host.prepare(plan, args, family, parent, evidence["members"],
                release_file, release, producer, preparation_deadline)
        closure = None
        if plan is not None:
            closure = ClosureAcquisition(
                source_file=closure_file,
                destination=Path(plan.host["dependency_closure"]["path"]),
                sha256=plan.host["dependency_closure"]["sha256"],
                closure_id=plan.host["dependency_closure_id"],
                generation=plan.value["generation"],
                loader_profile=plan.value["loader_profile"],
                context=tuple((key, plan.value["context"][key])
                    for key in ("family", "base", "parent", "tokenizer", "layout", "runtime")),
                authentication_arguments=tuple(plan.auth))
        acquire_complete_release(cell_bin=args.cell_bin, output=args.output,
            cache_limits=cache_limits, producer=producer, consumer=consumer,
            members=evidence["members"], release_file=release_file, release=release,
            evidence=evidence, closure=closure)
        parent["directory"] = str(stage)
        consumer_parent = stage / "parent-material.json"
        write_json(consumer_parent, parent)
        evidence["source_parent_sha256"] = sha(args.source_parent)
        evidence["consumer_parent_sha256"] = sha(consumer_parent)
        if plan is not None:
            cell_host.publish(Path(plan.host["sidecar"]["path"]), plan.sidecar)
            evidence.update(status="transport-complete-handoff-pending",
                native_consumer_status="EXEC_REQUESTED", native_receipt_status="UNVERIFIED")
            exec_requested = True
        else:
            # The original mode retains its original unavailable boundary.
            # It cannot select v2 from an arbitrary report or infer admission.
            raise RuntimeError("native Hepta consumer UNAVAILABLE; owner receipt UNVERIFIED: "
                               "no supported consumer or receipt contract is shipped")
    except BaseException as error:
        evidence["status"] = "failed"
        evidence["error"] = str(error)
        raise
    finally:
        evidence["elapsed_seconds"] = time.monotonic() - started
        write_json(args.output / "handoff.json", evidence)
        print(json.dumps({"status": evidence["status"], "report": str(args.output / "handoff.json")}))
        sys.stdout.flush()
        if plan is not None and not exec_requested:
            plan.close()
    if exec_requested:
        try:
            plan.exec_owner()
        except BaseException as error:
            write_json(args.output / "host-exec-failure.json", {"schema": plan.value["schema"],
                "status": "failed", "error": str(error), "installation_observed": False,
                "final_use_observed": False})
            raise
        finally:
            plan.close()


if __name__ == "__main__":
    main()
