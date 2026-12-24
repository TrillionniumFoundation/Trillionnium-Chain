#!/usr/bin/env python3
"""Native hosted replay of frozen FIONBIO, TCP_NODELAY and peer-address evidence only."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile

# Reuse the independently reviewed exact native-host/ELF/runtime/file guards.
# This is a strictly pinned source dependency, not a substitute execution.
HELPER_NAME = "hia_nds1_m04_native_replay.py"
HELPER_SHA = "3ac7a47c43d3206e759f3dc4810b4280f61961b6f49b52ce9bfb88e96992803a"
_helper = Path(__file__).absolute().with_name(HELPER_NAME)
if _helper.is_symlink() or hashlib.sha256(_helper.read_bytes()).hexdigest() != HELPER_SHA:
    raise ValueError("reviewed native replay helper identity differs")
import hia_nds1_m04_native_replay as native

need = native.need
digest = native.digest
ident = native.ident
ordinary = native.ordinary
decode = native.decode
git = native.git
bind_at = native.bind_at
NAMES = ("nonblocking", "nodelay", "peer-addr")
PREFIX = "hia/qualification/chain-socket-"
SUFFIX = "-cross-target-20261224"
EVIDENCE = {
    "nonblocking": ("d307fee0faf6d5cbd969bbf3db7d06c1e2aa9ac9284f9e979d7c4f8487ad3298",
                    "7255a451ee05531186561a058b548a5fde37dbdaa8df245a92968936d2253669", 4340176, 45,
                    "dbde16e09e0f32d564031920ad2f0501039fe59af72deec64cc853c06e1490ce", 1788080, 8278),
    "nodelay": ("ac423d34b2099885cfcd1c0789672d1c26b9014ef5d5f975825cafdaa5ffcbc3",
                "e63d85528b8d96b7dc81c47774c5547450afca896f2a8756bc82bc4615a9118d", 4330396, 50,
                "2ee2d76aadf5d9d688d9c91f56286f51f9b55e0e1f1f30f4ac02bdaefdc590c6", 2058928, 8302),
    "peer-addr": ("852657e011bae1310e82a3a421687f9fa0b378da0df801f20800c96fe6c247ea",
                  "906056b67d2a6097814f0d3df5f877f924d8dc33d117f31b179e644e8f3a189b", 5710480, 56,
                  "fed8f9ce550930fbf72be95fc397748cdf68f94162f6aac0938687acb98dbce9", 5369656, 14281),

}
SOURCE_PREFIX = {
 "nonblocking": "hia/platform/socket_nonblocking_v1/",
 "nodelay": "hia/platform/socket_nodelay_v1/",
 "peer-addr": "hia/platform/socket_peer_addr_v1/",
}
INGRESS = "trillionnium/crates/trnm-pon-node/src/ingress.rs"
HISTORICAL = {
 "nonblocking": ("30b7b5c5ef52f0721d93d7d4fc81be537d00e1c9",
                 "e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964"),
 "nodelay": ("231b894dd400b9af36d91995f0051f07fb228567",
             "661e69aeb334ee31089b9191c2f68cc3ea50cdabfc03f6f6f65de856ef15bdf4"),
 "peer-addr": ("231b894dd400b9af36d91995f0051f07fb228567",
               "661e69aeb334ee31089b9191c2f68cc3ea50cdabfc03f6f6f65de856ef15bdf4"),
}
LOCK_PINS = {
 "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
 "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
 "rust-toolchain.toml": "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a",
}
RUNNER_PATHS = (
 "scripts/ci/"+HELPER_NAME,
 "scripts/ci/hia_socket_native_replay.py",
 "scripts/ci/test_hia_socket_native_replay.py",
 ".github/workflows/hia-socket-native-replay.yml",
)
TESTS = {
 "nonblocking": {
  "actual_ipv4_and_ipv6_listener_nonblocking_and_accept_same_semantics",
  "actual_stream_nonblocking_then_blocking_preserves_timeout_addresses_options_and_clone",
  "exact_hia_request_errno_no_retry_and_malformed_guards",
  "exact_one_ioctl_for_each_original_and_hia_boolean_request",
  "raw_invalid_descriptor_error_matches_original_libc_diagnostic"},
 "nodelay": {
  "borrowed_fd_close_lifetime_clone_survives_and_ebadf",
  "exact_one_setsockopt_for_each_original_and_hia_boolean_request",
  "exact_request_errno_no_retry_and_atomic_malformed",
  "ipv4_ipv6_nodelay_clone_guarded_options_and_data",
  "real_faults_bad_fd_regular_file_udp_unix_socket"},
 "peer-addr": {
  "all_errno_no_retry_and_atomic_malformed_frames",
  "cloned_fd_lifetime_half_close_then_real_ebadf",
  "exact_one_getpeername_per_original_and_selected_query",
  "ipv4_ipv6_typed_peer_addr_matches_original_and_preserves_data",
  "original_sockaddr_byte_order_scope_flowinfo_and_family_controls",
  "raw_real_faults_listener_udp_file_unix_socket_and_bad_fd"},
}
TARGETED = {
 "nonblocking": "exact_one_ioctl_for_each_original_and_hia_boolean_request",
 "nodelay": "exact_one_setsockopt_for_each_original_and_hia_boolean_request",
 "peer-addr": "exact_one_getpeername_per_original_and_selected_query",
}
PEER_STOCK_PATH = "hia/qualification/chain-socket-peer-addr-native-20261224/"
PEER_STOCK_OBS = {"bytes": 14493, "sha256": "a6c1afab15db923f968dd843a45ef9b92670c8aa940869f06440198d04dcb63f"}
PEER_STOCK_ARCHIVE = {"bytes": 48680, "sha256": "dfdbc4c7cc8bbccbeb76ad099b15f6ebe1726ab57c9a7b08186b12e32e317b41"}
PEER_RO = (r"_ZN15external_guards2RO17h[0-9a-f]+E",)
PRIVATE = (b"/home/qian-qi", b"/tmp/dot-", b"desktop-ts", b"rog-ts")
STD_UNIX = "library/std/src/sys/net/connection/socket/unix.rs"
STD_UNIX_SHA = "0a196515a392a124277b9d5f13e7585e8d3a79beb223f10192d901440c118fd0"


def admitted_archive(name, obs, archive):
    oh, ah, size, count, *_ = EVIDENCE[name]
    need(digest(obs) == oh, "frozen observation identity differs")
    need(ident(archive) == {"bytes": size, "sha256": ah}, "frozen archive identity differs")
    doc = decode(obs)
    need(doc["archive"] == ident(archive) and len(doc["members"]) == count,
         "archive inventory differs")
    need(doc["upstream_revision"] == "f33d8da316de8fdf27b504371f1a5310997ff548"
         and doc["upstream_tree"] == "378bc0dc613befc7006f1514bd2229357ae0d07c"
         and not doc["physical_arm_observed"] and not doc["production_changed"],
         "frozen evidence scope differs")
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:xz") as tar:
        for item in tar:
            key = item.name
            need(PurePosixPath(key).name == key and key in doc["members"] and key not in files
                 and item.isfile() and item.type in (tarfile.REGTYPE, tarfile.AREGTYPE),
                 "unexpected archive member")
            row = doc["members"][key]
            need(item.size == row["bytes"] and 0 <= item.size <= 12 << 20,
                 "archive member size differs")
            total += item.size
            need(total <= 64 << 20, "archive expanded budget exceeded")
            f = tar.extractfile(item)
            need(f is not None, "archive member unreadable")
            raw = f.read(item.size + 1)
            need(ident(raw) == row and not any(x in raw for x in PRIVATE),
                 "archive member identity/private marker differs: " + key)
            files[key] = raw
    need(set(files) == set(doc["members"]), "archive member inventory incomplete")
    return doc, files


def load(root, head):
    result = {}
    for name in NAMES:
        directory = root / (PREFIX + name + SUFFIX)
        obs = ordinary(directory / "observation.json", 1 << 20)
        archive = ordinary(directory / "artifacts.tar.xz", 8 << 20)
        for path, raw in ((directory / "observation.json", obs), (directory / "artifacts.tar.xz", archive)):
            bind_at(root, head, path.relative_to(root).as_posix(), raw)
        result[name] = admitted_archive(name, obs, archive)
    return result


def source_map(name, doc):
    if name == "nonblocking":
        pins = dict(doc["original_source_identities"])
        need(len(pins) == 8, "original nonblocking source denominator differs")
        for extra in ("linux_aarch64.S", "abi_check_aarch64.c"):
            pins[extra] = doc["members"][extra]
    else:
        pins = doc["source_identities"]
        need(len(pins) == (20 if name == "peer-addr" else 13), "original socket source denominator differs")
    return pins


def bind_source(raw, archived, expected):
    need(ident(raw) == expected and raw == archived,
         "selected frozen source bytes differ")


def peer_stock_admission(root, head, doc, files):
    directory = root / PEER_STOCK_PATH
    obs = ordinary(directory / "observation.json", 1 << 20)
    arc = ordinary(directory / "artifacts.tar.xz", 8 << 20)
    need(ident(obs) == doc["prior_stock_observation"] == PEER_STOCK_OBS
         and ident(arc) == doc["prior_stock_archive"] == PEER_STOCK_ARCHIVE,
         "prior exact stock peer observation/archive differs")
    for path, raw in ((directory/"observation.json", obs), (directory/"artifacts.tar.xz", arc)):
        bind_at(root, head, path.relative_to(root).as_posix(), raw)
    d = decode(obs)
    need(d["archive"] == PEER_STOCK_ARCHIVE and len(d["members"]) == 35,
         "prior stock peer inventory differs")
    actual = {}
    with tarfile.open(fileobj=io.BytesIO(arc), mode="r:xz") as tar:
        for m in tar:
            need(m.name in d["members"] and m.name not in actual and
                 PurePosixPath(m.name).name == m.name and m.isfile() and
                 m.size == d["members"][m.name]["bytes"] and m.size <= 8 << 20,
                 "prior stock peer member differs")
            raw = tar.extractfile(m).read(m.size+1)
            need(ident(raw) == d["members"][m.name], "prior stock peer member digest differs")
            actual[m.name] = raw
    need(set(actual) == set(d["members"]) and actual["direct-replay.bin"] == files["common-guards.bin"],
         "prior stock peer raw stream differs")
    return {"observation": PEER_STOCK_OBS, "archive": PEER_STOCK_ARCHIVE,
            "prior_direct_raw": ident(actual["direct-replay.bin"])}


def source_admission(root, head, hosted, pair):
    need(re.fullmatch("[0-9a-f]{40}", head) and git(root, "rev-parse", "HEAD") == head,
         "wrong Chain head")
    if hosted:
        need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"), "tracked source drift")
    sources = {}
    for name, (doc, files) in pair.items():
        for path, pin in source_map(name, doc).items():
            relative = SOURCE_PREFIX[name] + path
            raw = ordinary(root / relative, 1 << 20)
            bind_source(raw, files[path], pin)
            bind_at(root, head, relative, raw)
            sources[relative] = ident(raw) | {"blob": native.blob_id(raw)}
    for path, pin in LOCK_PINS.items():
        raw = ordinary(root / path, 1 << 20)
        need(digest(raw) == pin, "locked toolchain source differs")
        bind_at(root, head, path, raw)
        sources[path] = ident(raw) | {"blob": native.blob_id(raw)}
    gate_path = "config/hia-migration-v1.json"
    gate = ordinary(root / gate_path, 2 << 20)
    bind_at(root, head, gate_path, gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"] == "cross-target")["state"] == "OPEN",
         "finite replay cannot change stock cross-target gate")
    runner = {}
    for path in RUNNER_PATHS:
        raw = ordinary(root / path, 1 << 20)
        bind_at(root, head, path, raw)
        runner[path] = ident(raw) | {"blob": native.blob_id(raw)}
    need(runner[RUNNER_PATHS[0]]["sha256"] == HELPER_SHA, "reviewed helper changed")
    historical = {}
    for name, (commit, expected) in HISTORICAL.items():
        raw = git(root, "show", commit + ":" + INGRESS, raw=True)
        need(digest(raw) == expected, "historical original ingress differs")
        bind_at(root, commit, INGRESS, raw)
        historical[name] = {"commit": commit, **ident(raw), "blob": native.blob_id(raw)}
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
            "sources": sources, "runner": runner, "historical": historical,
            "migration_gate": ident(gate),
            "peer_stock": peer_stock_admission(root, head, *pair["peer-addr"])}


def nonblocking_original(raw, std_raw, files):
    need(digest(raw) == HISTORICAL["nonblocking"][1] and digest(std_raw) == STD_UNIX_SHA,
         "exact original FIONBIO source differs")
    rows = raw.decode().splitlines(keepends=True)
    excerpts = ""
    for needle in ("    listener.set_nonblocking(true)?;", "                        socket.set_nonblocking(false)?;"):
        hits = [i for i, line in enumerate(rows) if line.rstrip("\n") == needle]
        need(len(hits) == 1, "original FIONBIO call context differs")
        i = hits[0]
        excerpts += f"original lines {i-3+1}-{i+4}\n" + "".join(rows[i-3:i+4]) + "\n"
    need(excerpts.encode() == files["ingress-callers-original.txt"], "retained FIONBIO caller differs")
    text = std_raw.decode()
    i = text.index("pub fn set_nonblocking(")
    j = text.index("\n    }", i) + 6
    need((text[i:j] + "\n").encode() == files["rust-std-set-nonblocking-exact.rs"],
         "retained original Rust FIONBIO differs")
    return {"original_caller": ident(raw), "stdlib_socket_impl": ident(std_raw)}


def original_bindings(root, pair, rust_src, work):
    rust_src = rust_src.resolve(strict=True)
    std_raw = ordinary(rust_src / STD_UNIX, 1 << 20)
    old = git(root, "show", HISTORICAL["nonblocking"][0] + ":" + INGRESS, raw=True)
    result = {"nonblocking": nonblocking_original(old, std_raw, pair["nonblocking"][1])}
    nd_doc, nd_files = pair["nodelay"]
    historical = work / "nodelay-original-ingress.rs"
    historical.write_bytes(git(root, "show", HISTORICAL["nodelay"][0] + ":" + INGRESS, raw=True))
    script = root / SOURCE_PREFIX["nodelay"] / "verify_original.py"
    code = ordinary(script, 1 << 20)
    bind_source(code, nd_files["verify_original.py"], nd_doc["source_identities"]["verify_original.py"])
    # Exact original source verifier is independently digest-admitted before
    # executing; the helper's full-file pins are hard-coded and re-extract
    # all historical original fragments from the installed Rust source.
    namespace = {"__name__": "frozen_socket_nodelay_source_verifier", "__file__": str(script)}
    exec(compile(code, "verify_original.py", "exec"), namespace)
    verified = namespace["verify"](historical, rust_src)
    need(verified == nd_doc["original_binding"], "original nodelay source binding differs")
    result["nodelay"] = verified
    peer_doc, peer_files = pair["peer-addr"]
    script = root / SOURCE_PREFIX["peer-addr"] / "verify_original.py"
    code = ordinary(script, 1 << 20)
    bind_source(code, peer_files["verify_original.py"], peer_doc["source_identities"]["verify_original.py"])
    namespace = {"__name__": "frozen_socket_peer_source_verifier", "__file__": str(script)}
    exec(compile(code, "verify_original.py", "exec"), namespace)
    verified = namespace["verify"](historical, rust_src)
    need(verified == peer_doc["original_binding"], "original peer source binding differs")
    result["peer-addr"] = verified
    return result


def parse_tests(name, stdout, stderr, targeted=False):
    need(not stderr, "unexpected original socket test stderr")
    names = re.findall(rb"(?m)^test ([A-Za-z0-9_]+) \.\.\. ok$", stdout)
    expected = {TARGETED[name].encode()} if targeted else {x.encode() for x in TESTS[name]}
    count, filtered = len(expected), len(TESTS[name])-1 if targeted else 0
    need(len(names) == count and set(names) == expected, "original socket test roster differs")
    need(re.search(rb"(?m)^test result: ok\. " + str(count).encode() +
                   rb" passed; 0 failed; 0 ignored; 0 measured; " + str(filtered).encode() +
                   rb" filtered out;", stdout), "original socket test result differs")
    return sorted(n.decode() for n in names)


def trace_summary(name, trace):
    text = trace.decode(errors="strict")
    if name == "peer-addr":
        calls = [line for line in text.splitlines() if "getpeername(" in line]
        need(len(calls) == 4, "native peer trace must contain exactly four selected calls")
        pairs = []
        for line in calls:
            m = re.search(r'getpeername\((\d+),\s*\{sa_family=AF_INET,\s*sin_port=htons\((\d+)\),\s*sin_addr=inet_addr\("127\.0\.0\.1"\)\},\s*\[128\s*=>\s*16\]\)\s*=\s*0\s*$', line)
            need(m is not None and 0 < int(m[2]) <= 65535, "native peer trace address, extent or result differs")
            pairs.append((int(m[1]), int(m[2])))
        need(pairs[0] == pairs[1] and pairs[2] == pairs[3] and
             pairs[0][0] != pairs[2][0] and pairs[0][1] != pairs[2][1], "native peer trace descriptor pair differs")
        return {"calls": 4, "descriptor_pairs": 2, "socklen": [128, 16],
                "raw_trace_sha256": digest(trace), "native_successful_results": [0] * 4}
    token = "FIONBIO" if name == "nonblocking" else "TCP_NODELAY"
    calls = [line for line in text.splitlines() if token in line]
    need(len(calls) == 4, "native trace must contain exactly four selected calls")
    values = []
    for line in calls:
        if name == "nonblocking":
            m = re.search(r'ioctl\(\d+,\s*FIONBIO,\s*\[([01])\]\)\s*=\s*0\s*$', line)
        else:
            m = re.search(r'setsockopt\(\d+,\s*(?:SOL_TCP|IPPROTO_TCP),\s*TCP_NODELAY,\s*\[([01])\],\s*4\)\s*=\s*0\s*$', line)
        need(m is not None, "native trace option, extent or result differs")
        values.append(int(m[1]))
    need(values == [1, 0, 1, 0], "native trace option order differs")
    return {"calls": 4, "values": values, "raw_trace_sha256": digest(trace),
            "native_successful_results": [0] * 4}


def replay(root, head, mode, rust_src, out):
    arch = native.native_host(mode, head)
    pair = load(root, head)
    binding = source_admission(root, head, mode == "hosted", pair)
    need(not out.exists() and not out.is_symlink() and out.is_absolute() and root not in out.parents,
         "fresh external output required")
    need(not any(x.is_symlink() for x in out.parents), "linked output parent")
    out.mkdir(mode=0o700)
    work = out / "work"
    work.mkdir(mode=0o700)
    original = original_bindings(root, pair, rust_src, work)
    strace = Path("/usr/bin/strace").resolve(strict=True)
    version, err = native.run([strace, "--version"], work, out, "strace-version")
    need(not err, "strace version command failed")
    report = {"schema": "trnm.hia.experimental.socket-native-replay.v1", "mode": mode,
              "architecture": arch, "native_direct_execution": True,
              "github_hosted_native": mode == "hosted", "physical_bare_metal_asserted": False,
              "qemu_used": False, "fresh_hia_recompile": False,
              "stock_cross_target_gate_qualified": False, "ordinary_production_qualified": False,
              "binding": binding, "original_bindings": original,
              "strace": ident(ordinary(strace, 8 << 20)) | {"version": version.decode().splitlines()[0]},
              "runs": {}}
    for name, (doc, files) in pair.items():
        _, _, _, _, expected_sha, expected_bytes, case_count = EVIDENCE[name]
        for a in native.ARCH:
            raw = files["common-guards.bin" if name == "peer-addr" else a+"-guards.bin"]
            need(ident(raw) == {"bytes": expected_bytes, "sha256": expected_sha},
                 "frozen guard stream digest differs")
            if name == "peer-addr":
                need(doc["experimental_targets"][a]["raw_stream"] == ident(raw),
                     "peer target raw stream identity differs")
        sub = work / name
        sub.mkdir(mode=0o700)
        exe = sub / "socket-tests"
        test_raw = files[arch+"-tests"]
        test_elf = native.elf(test_raw, arch, 3)
        native.write_exe(exe, test_raw)
        actual, se = native.run([exe, "--test-threads=1", "--nocapture"], sub, out, name+"-native-tests")
        tests = parse_tests(name, actual, se)
        trace = sub / "private.trace"
        call = {"nonblocking": "ioctl", "nodelay": "setsockopt", "peer-addr": "getpeername"}[name]
        actual, se = native.run([strace, "-f", "-s", "0", "-e", "trace="+call, "-o", trace,
                                 exe, TARGETED[name], "--exact", "--test-threads=1"],
                                sub, out, name+"-native-trace-test")
        targeted = parse_tests(name, actual, se, targeted=True)
        trace_info = trace_summary(name, ordinary(trace, 1 << 20))
        guard_exe = sub / "guards"
        guard_raw = files[arch+"-guards"]
        guard_elf = native.elf(guard_raw, arch, 3,
                               () if name == "peer-addr" else (r"_ZN6guards4main2RO17h[0-9a-f]+E",))
        native.write_exe(guard_exe, guard_raw)
        target_metadata = doc["targets" if name == "nonblocking" else "experimental_targets"][arch]
        prior_runtime = target_metadata["elf_needed_runtime_files"]
        runtime = native.native_runtime(exe, prior_runtime)
        need(native.native_runtime(guard_exe, prior_runtime) == runtime, "fixture/guard native runtime differs")
        raw, se = native.run([guard_exe], sub, out, name+"-native-guards")
        need(raw == files["common-guards.bin" if name == "peer-addr" else arch+"-guards.bin"] and se == files[arch+"-guards.stderr"],
             "native exact guard stream differs")
        need(ordinary(exe, 12 << 20) == test_raw and ordinary(guard_exe, 12 << 20) == guard_raw,
             "native executed ELF changed")
        need(not any(sub.glob("*fault-file")), "original fault fixture not cleaned")
        external = None
        if name == "peer-addr":
            ext_raw = files[arch+"-external-guards"]
            ext_exe = sub/"external-guards"
            external = native.elf(ext_raw, arch, 3, PEER_RO)
            native.write_exe(ext_exe, ext_raw)
            need(native.native_runtime(ext_exe, prior_runtime) == runtime, "peer external native runtime differs")
            so, se = native.run([ext_exe], sub, out, name+"-native-external-guards")
            need(so == files[arch+"-external.stdout"] and se == files[arch+"-external.stderr"]
                 and ordinary(ext_exe, 12 << 20) == ext_raw, "native peer external guard differs")
        report["runs"][name] = {"test_elf": test_elf, "guards_elf": guard_elf,
           "tests": tests, "targeted": targeted, "native_trace": trace_info,
           "native_runtime": runtime, "guard_cases": case_count, "external_abi_guards": 4,
           "guard_raw": ident(raw), "actual_kernel_eintr_qualified": False}
        if external is not None:
            report["runs"][name]["external_guard_elf"] = external
    # Re-read exact source, executable/archive Git identities, and original
    # historical sources before making a successful receipt.
    need(source_admission(root, head, mode == "hosted", pair) == binding, "native source interval changed")
    for name in NAMES:
        oh, ah, size, *_ = EVIDENCE[name]
        directory = root / (PREFIX + name + SUFFIX)
        need(digest(ordinary(directory/"observation.json", 1 << 20)) == oh
             and ident(ordinary(directory/"artifacts.tar.xz", 8 << 20)) == {"bytes": size, "sha256": ah},
             "frozen archive interval changed")
    need(original_bindings(root, pair, rust_src, work) == original or False,
         "original source interval changed")
    shutil.rmtree(work)
    report["status"] = "finite_socket_native_replay_pass"
    (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", required=True, choices=("local", "hosted"))
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument("--head", required=True)
    p.add_argument("--rust-src", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    r = replay(a.root.resolve(strict=True), a.head, a.mode, a.rust_src, a.output)
    print("PASS", r["architecture"], "FIONBIO 5/8278", "TCP_NODELAY 5/8302", "peer-address 6/14281")
if __name__ == "__main__":
    main()
