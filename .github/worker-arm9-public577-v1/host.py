"""Current ARM9 on a newly owned hosted disk scope; no product-tree installation."""
from __future__ import annotations
import argparse, hashlib, json, os, platform, re, shutil, stat, subprocess, sys, time, traceback
from pathlib import Path
if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode = True
from legacy_host import Commands, canonical, encoded, ident, need, physical, put, read, unique
from bundle import (MOUNT, REPOSITORY, TRANSPORT_BRANCH_PREFIX, environment, file_observation,
                    identity_fields, check_config, check_preparation, concatenate_parts, verify_archive, git)
HERE = Path(__file__).resolve().parent
clean_environment = environment
TOOL_FILES = {"host.py", "guest.py", "bundle.py", "driver.py", "prepare_source.py", "legacy_host.py",
              "original-flat-helper.py", "original-git-helper.py", "fixtures-v1.json.gz",
              "route-config.json", "Dockerfile", ".dockerignore"}
SUCCESS = "PASS_CURRENT_ORIGINAL_NINE_AND_COMPLETE_SEAL_ON_NEW_DISK_HOSTED_ENVIRONMENT"


def check_transport():
    need(platform.system() == "Linux" and platform.machine() == "aarch64"
         and os.sysconf("SC_PAGE_SIZE") == 4096 and os.environ.get("RUNNER_OS") == "Linux"
         and os.environ.get("RUNNER_ARCH") == "ARM64", "actual hosted Linux/aarch64/page profile")
    need(os.environ.get("GITHUB_REPOSITORY") == "TrillionniumFoundation/Trillionnium-Chain", "canonical controlled repository")
    branch = os.environ.get("GITHUB_REF", "")
    need(branch.startswith("refs/heads/" + TRANSPORT_BRANCH_PREFIX)
         and re.fullmatch(r"[a-z0-9][a-z0-9._-]*", branch.removeprefix("refs/heads/" + TRANSPORT_BRANCH_PREFIX)), "task temporary qualification branch")
    head = os.environ.get("GITHUB_SHA", "")
    need(re.fullmatch(r"[0-9a-f]{40}", head), "actual workflow transport commit")
    root = HERE.parents[1]
    need(git(root, "rev-parse", "HEAD").decode().strip() == head, "workflow checkout exactly matches transport commit")
    need(git(root, "remote", "get-url", "origin").decode().strip() in (REPOSITORY, REPOSITORY.removesuffix(".git")), "canonical transport origin")
    raw, mode = read(HERE / "tool-manifest.json")
    manifest = json.loads(raw, object_pairs_hook=unique)
    need(manifest["schema"] == "trnm.worker-arm9-public577-hosted-tools.v1" and mode == 0o644
         and set(manifest["files"]) == TOOL_FILES, "complete reviewed hosted tool roster")
    watched = {}
    for name in (*sorted(TOOL_FILES), "tool-manifest.json", "source-bundle.json", "preparation-result.json"):
        path = HERE / name; observed = file_observation(path)
        need(observed["mode"] == 0o644, "hosted tool/source configuration permission")
        if name in TOOL_FILES: need(identity_fields(observed) == manifest["files"][name], "complete reviewed tool bytes")
        relative = path.relative_to(root).as_posix()
        entry = git(root, "ls-tree", "-z", head, "--", relative)
        need(entry == ("100644 blob " + observed["git_blob"] + "\t" + relative + "\0").encode(), "actual committed hosted input")
        watched[name] = observed
    config, config_pin = check_config(HERE / "source-bundle.json")
    check_preparation(HERE / "preparation-result.json", config)
    for row in config["parts"]:
        path = HERE / row["path"]; observed = file_observation(path)
        need(identity_fields(observed) == identity_fields(row) and observed["mode"] == 0o644, "committed complete transport part")
        relative = path.relative_to(root).as_posix()
        need(git(root, "ls-tree", "-z", head, "--", relative)
             == ("100644 blob " + observed["git_blob"] + "\t" + relative + "\0").encode(), "actual transport Git blob")
        watched[row["path"]] = observed
    metadata = {name: file_observation(root / ".git" / name) for name in ("HEAD", "index", "config", "shallow", "packed-refs")
                if (root / ".git" / name).exists()}
    return root, head, branch, config, config_pin, watched, metadata


def create_owned_scope(commands, image, name, token, workspace, archive, configuration):
    argv = ["docker", "run", "--detach", "--pull=never", "--name", name,
            "--label", "org.trillionnium.worker-arm9-public577.task=" + token, "--cpus", "2",
            "--memory", "6442450944", "--memory-swap", "12884901888", "--pids-limit", "2048",
            "--shm-size", "67108864", "--network", "bridge",
            "--mount", "type=bind,src=" + str(workspace) + ",dst=" + MOUNT,
            "--mount", "type=bind,src=" + str(archive) + ",dst=/opt/trnm-current-input/source.tar.gz,readonly",
            "--mount", "type=bind,src=" + str(configuration) + ",dst=/opt/trnm-current-input/source-bundle.json,readonly",
            image, "/bin/sleep", "infinity"]
    actual = commands.run("create-owned-disk-native-scope", argv, timeout=120).decode().strip()
    need(re.fullmatch(r"[0-9a-f]{64}", actual), "actual newly created container")
    inspected = json.loads(commands.run("native-scope-inspect", ["docker", "inspect", actual], timeout=60), object_pairs_hook=unique)
    need(type(inspected) is list and len(inspected) == 1, "one created scope")
    value = inspected[0]
    need(value["Id"] == actual and value["Image"] == image and value["Name"] == "/" + name
         and value["Config"]["Labels"].get("org.trillionnium.worker-arm9-public577.task") == token
         and value["State"]["Running"] is True, "owned scope identity")
    mounts = {row["Destination"]: row for row in value["Mounts"]}
    expected = {MOUNT: (str(workspace), True), "/opt/trnm-current-input/source.tar.gz": (str(archive), False),
                "/opt/trnm-current-input/source-bundle.json": (str(configuration), False)}
    need(set(mounts) == set(expected), "only task-owned explicit mounts")
    for target, (source, writable) in expected.items():
        need(mounts[target]["Type"] == "bind" and mounts[target]["Source"] == source
             and mounts[target]["RW"] is writable, "actual bind source and permission")
    return actual


def failure_diagnostics(workspace):
    """Expose bounded original failure evidence without changing qualification."""
    need(workspace.resolve(strict=True) == workspace, "canonical owned diagnostic workspace")
    result = {"diagnostic_only": True, "native_qualification_claimed": False, "results": {}}
    for kind, relative in (("driver", "evidence/arm9-launch-r1/result.json"),
                           ("publisher", "arm9-output-r1/result.json")):
        entry = result["results"][kind] = {"relative_path": relative, "available": False}
        try:
            path = workspace / relative
            if not os.path.lexists(path):
                continue
            need(path.resolve(strict=True) == path, "canonical diagnostic result")
            raw, mode = read(path, maximum_bytes=4 << 20)
            value = json.loads(raw, object_pairs_hook=unique)
            need(type(value) is dict, "diagnostic result object")
            entry.update(available=True, source={**ident(raw), "mode": mode}, details={})
            for field in ("schema", "status", "native_started", "returncode", "wall_seconds",
                          "complete_source_interval_unchanged", "complete_git_interval_unchanged",
                          "complete_compiler_interval_unchanged", "error", "interval_error"):
                if field in value:
                    encoded_field = json.dumps(value[field], ensure_ascii=True).encode("ascii")
                    entry["details"][field] = (value[field] if len(encoded_field) <= 65536 else
                        {"omitted": True, "reason": "diagnostic field exceeds 65536 encoded bytes"})
            if kind != "publisher":
                continue
            commands = value.get("commands", [])
            need(type(commands) is list and len(commands) <= 22, "bounded original command roster")
            failures = entry["failed_commands"] = []
            for row in commands:
                need(type(row) is dict, "original diagnostic command object")
                if (row.get("returncode") == 0 and row.get("timed_out") is False
                        and row.get("launch_error") is None and row.get("cleanup_error") is None):
                    continue
                label = row.get("name")
                need(type(label) is str and len(label) <= 96 and re.fullmatch(r"[A-Za-z0-9_.-]+", label)
                     and label not in (".", ".."), "owned original diagnostic command label")
                failed = {field: row.get(field) for field in
                          ("name", "returncode", "timed_out", "launch_error", "cleanup_error")}
                failures.append(failed)
                for stream in ("stdout", "stderr"):
                    reference = row.get(stream)
                    stream_relative = "arm9-output-r1/commands/" + label + "/" + stream + ".raw"
                    note = failed[stream] = {"relative_path": stream_relative, "available": False}
                    try:
                        need(type(reference) is dict and reference.get("path") == MOUNT + "/" + stream_relative,
                             "exact original command stream locator")
                        stream_path = workspace / stream_relative
                        need(stream_path.resolve(strict=True) == stream_path, "canonical diagnostic stream")
                        if stream_path.lstat().st_size > 65536:
                            note.update(omitted=True, reason="complete stream exceeds 65536 bytes; retained in artifact")
                            continue
                        body, stream_mode = read(stream_path, maximum_bytes=65536)
                        need(ident(body) == {field: reference.get(field) for field in ("bytes", "sha256")}
                             and stream_mode == reference.get("mode"), "complete original diagnostic stream pin")
                        note.update(available=True, source={**ident(body), "mode": stream_mode},
                                    text=body.decode("utf-8"))
                    except Exception as error:
                        note["diagnostic_error"] = repr(error)
        except Exception as error:
            entry["diagnostic_error"] = repr(error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(); output = args.output
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not os.path.lexists(output), "fresh canonical hosted output")
    output.mkdir(mode=0o700); evidence = output / "evidence"; evidence.mkdir()
    work = output / "work"; work.mkdir(); workspace = output / "native-disk"; workspace.mkdir(mode=0o700)
    commands = Commands(evidence); commands.environment = environment()
    container = swap_path = swap_state = config = root = watched = metadata = None
    sealed = False
    result = {"schema": "trnm.worker-arm9-public577-disk-hosted-qualification.v1", "status": "FAIL_PRESERVED",
              "root_or_remote_installation": False, "original_image_identity_claimed": False,
              "old_three_gib_tmpfs_qualification_claimed": False, "hosted_job_outer_limit_seconds": 21600,
              "native_driver_outer_timeout_seconds": None, "original_native_inner_timeouts_changed": False,
              "whole_worker_qualified": False, "production_activation": False}
    try:
        root, transport_head, transport_branch, config, config_pin, watched, metadata = check_transport()
        result.update(transport_commit=transport_head, transport_branch=transport_branch,
                      source_head=config["source_head"], source_tree=config["source_tree"],
                      source_configuration=config_pin, predecessor=config["predecessor"],
                      source_file_count=config["source_file_count"], runtime_root=MOUNT)
        tool_config = json.loads(read(HERE / "route-config.json")[0], object_pairs_hook=unique)
        need(read(HERE / "Dockerfile")[0].splitlines()[0].decode() == "FROM " + tool_config["ubuntu_base"], "exact original base image input")
        swap_total = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                              if line.startswith("SwapTotal:"))) * 1024
        # Allocate only the actual deficit; retain the original cgroup cap.
        # One extra page accounts for the swap-file header.
        swap_required = max(0, (6 << 30) - swap_total)
        if swap_required: swap_required = ((swap_required + 4095) // 4096 + 1) * 4096
        required = config["resource_profile"]["required_workspace_free_before"] + swap_required + config["archive"]["bytes"] + (4 << 30)
        result["host_disk"] = {"available": shutil.disk_usage(work).free, "required": required,
                               "workspace": config["resource_profile"], "new_owned_swap_bytes": swap_required,
                               "additional_image_and_complete_seal_reserve": 4 << 30}
        need(shutil.disk_usage(work).free > required, "actual whole disk, swap, tool and evidence capacity")
        archive = work / "complete-source-and-git.tar.gz"
        concatenate_parts(config, HERE, archive)
        manifest = verify_archive(archive, config["source_manifest"], expected_archive=config["archive"])
        need(manifest["predecessor"] == config["predecessor"] and manifest["source"]["head"] == config["source_head"]
             and manifest["source"]["tree"] == config["source_tree"]
             and manifest["resource_profile"] == config["resource_profile"], "complete current capsule relation before native scope")
        put(evidence / "actual-source-configuration.json", encoded(config))
        put(evidence / "actual-source-manifest.json", encoded(manifest))
        info_raw = commands.run("docker-info", ["docker", "info", "--format", "{{json .}}"], timeout=60)
        info = json.loads(info_raw, object_pairs_hook=unique)
        need(info["Architecture"] in ("aarch64", "arm64") and info["OSType"] == "linux", "native ARM Linux Docker daemon")
        put(evidence / "docker-native-info.json", info_raw)
        if swap_required:
            swap_path = work / "owned-arm9.swap"
            fd = os.open(swap_path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try: os.posix_fallocate(fd, 0, swap_required); os.fsync(fd)
            finally: os.close(fd)
            commands.run("owned-swap-format", ["sudo", "mkswap", swap_path], timeout=120)
            commands.run("owned-swap-enable", ["sudo", "swapon", swap_path], timeout=120)
            swap_state = physical(swap_path.lstat())
        actual_swap = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                               if line.startswith("SwapTotal:"))) * 1024
        need(actual_swap >= 6 << 30, "actual original six GiB swap capacity")
        result["host_swap_bytes_after_preparation"] = actual_swap
        commands.run("build-new-native-image", ["docker", "build", "--platform", "linux/arm64", "--iidfile", work / "new-image.id",
                                               "-f", HERE / "Dockerfile", HERE], timeout=3600)
        image = (work / "new-image.id").read_text().strip()
        need(re.fullmatch(r"sha256:[0-9a-f]{64}", image), "actual newly built image identity")
        result.update(new_image=image, new_image_base=tool_config["ubuntu_base"])
        commands.run("new-image-inspect", ["docker", "image", "inspect", image], timeout=60)
        name = "trnm-arm9-public577-" + str(os.getpid()) + "-" + os.environ.get("GITHUB_RUN_ATTEMPT", "1")
        token = os.urandom(16).hex(); result["scope_request"] = {"name": name, "task_label": token}
        container = create_owned_scope(commands, image, name, token, workspace, archive, HERE / "source-bundle.json")
        result["owned_container_id"] = container
        prefix = ["docker", "exec", container, "/usr/bin/python3", "-B"]
        commands.run("complete-current-source-extraction", [*prefix, "/opt/trnm-hosted-tools/bundle.py",
                     "--archive", "/opt/trnm-current-input/source.tar.gz",
                     "--configuration", "/opt/trnm-current-input/source-bundle.json"], timeout=1800)
        commands.run("prepare-original-offline-cache", [*prefix, "/opt/trnm-hosted-tools/guest.py", "cache"], timeout=900)
        commands.run("original-current-arm-nine", [*prefix, "/opt/trnm-hosted-tools/driver.py"], timeout=None)
        result["status"] = "PASS_CURRENT_NINE_PENDING_COMPLETE_SEAL"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        if container is not None:
            try:
                complete = evidence / "complete-arm-native-evidence.tar.gz"
                commands.run("seal-complete-native-evidence", ["docker", "exec", container,
                             "/usr/bin/python3", "-B", "/opt/trnm-hosted-tools/guest.py", "seal"],
                             timeout=1200, output=complete)
                from guest import verify_seal
                from driver import SUCCESS as NATIVE_SUCCESS
                result["complete_seal"] = verify_seal(complete, expected_configuration=config)
                put(evidence / "complete-seal-verification.json", encoded(result["complete_seal"]))
                sealed = True
                if result["status"] == "PASS_CURRENT_NINE_PENDING_COMPLETE_SEAL":
                    need(result["complete_seal"]["native_status"] == NATIVE_SUCCESS,
                         "complete original native success is required")
                    result["status"] = SUCCESS
            except BaseException:
                result.update(status="FAIL_COMPLETE_EVIDENCE_OR_NATIVE", seal_error=traceback.format_exc())
            if sealed:
                try:
                    raw = commands.run("owned-scope-before-stop", ["docker", "inspect", container], timeout=60)
                    current = json.loads(raw, object_pairs_hook=unique)
                    need(len(current) == 1 and current[0]["Id"] == container
                         and current[0]["Name"] == "/" + result["scope_request"]["name"]
                         and current[0]["Config"]["Labels"].get("org.trillionnium.worker-arm9-public577.task")
                         == result["scope_request"]["task_label"], "stop only this sealed owned scope")
                    commands.run("stop-only-sealed-owned-container", ["docker", "stop", "--time", "30", container], timeout=60)
                    if swap_path is not None:
                        need(swap_path == work / "owned-arm9.swap" and swap_path.resolve(strict=True) == swap_path
                             and stat.S_ISREG(swap_path.lstat().st_mode) and swap_path.lstat().st_nlink == 1
                             and physical(swap_path.lstat()) == swap_state,
                             "only the new task swap path may be disabled")
                        commands.run("disable-only-owned-swap", ["sudo", "swapoff", swap_path], timeout=120)
                except BaseException:
                    result.update(status="FAIL_OWNED_SCOPE_CLEANUP", cleanup_error=traceback.format_exc())
        try:
            if watched is not None:
                need({name: file_observation(HERE / name) for name in watched} == watched,
                     "whole committed tool/configuration/part interval")
                actual = {name: file_observation(root / ".git" / name) for name in metadata}
                need(actual == metadata and git(root, "rev-parse", "HEAD").decode().strip() == transport_head,
                     "transport source/index/metadata interval")
                result["transport_inputs_interval_unchanged"] = True
        except BaseException:
            result.update(status="FAIL_TRANSPORT_INPUT_INTERVAL", input_interval_error=traceback.format_exc())
        result["commands"] = commands.rows
        result["complete_evidence_sealed"] = sealed
        result["task_swap_preserved"] = str(swap_path) if swap_path is not None else None
        if result["status"] != SUCCESS:
            try:
                result["failure_diagnostics"] = failure_diagnostics(workspace)
            except Exception as error:
                result["failure_diagnostics"] = {"diagnostic_only": True, "native_qualification_claimed": False,
                                                 "diagnostic_error": repr(error)}
        put(evidence / "result.json", encoded(result))
        print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == SUCCESS else 1


if __name__ == "__main__":
    raise SystemExit(main())
