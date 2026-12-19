"""Ordinary live-memory C ABI, canonical transport and owned lifetime controls."""
from pathlib import Path
import argparse
import concurrent.futures
import ctypes as C
import hashlib
import json
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_owner.qualification.api import load, buffer, data
from hia.platform.pq_release_owner.qualification.transport import wire, fixture_message, fixture_pin
from hia.platform.pq_auth.build_owned import identity

def checkpoint(message, now):
    return hashlib.sha256(
        b"TRNM/Release/PQ/Checkpoint/v1\0" + bytes(32)
        + now.to_bytes(8, "big") + len(message).to_bytes(8, "big") + message
    ).digest()

def run(image, image_sha256, keys_file, output):
    image = Path(image).absolute()
    out = Path(output).absolute()
    out.mkdir(mode=0o700)
    library, pq, native = load(image, image_sha256)
    started = time.monotonic()
    rows = []
    handles = set()
    report = {
        "status": "FAIL", "image_sha256": image_sha256,
        "normal_calls_only": True, "fault_injection": False, "rows": rows,
        "fixture_keys": identity(Path(keys_file)),
    }
    def save():
        report["seconds"] = time.monotonic() - started
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    def note(name, **extra):
        rows.append({"name": name, "status": "PASS", **extra})
        save()
    def own(method, *args, kind):
        result = native[method](*args)
        assert result.status == 0 and result.value, (method, result.status)
        assert native["kind"](result.value) == kind, (method, kind, native["kind"](result.value))
        handles.add(result.value)
        return result.value
    def drop(handle):
        assert handle in handles
        assert native["drop"](handle) == 0
        handles.remove(handle)
    def refused(method, *args):
        result = native[method](*args)
        assert result.status == 104 and not result.value, (method, result.status, result.value)
    def root_value(raw):
        return own("root_from_rlr1", buffer(raw), len(raw), kind=1)
    def command(name, argv, limit):
        argv = list(map(str, argv))
        start = time.monotonic()
        with (out / (name + ".stdout.raw")).open("xb") as stdout, \
             (out / (name + ".stderr.raw")).open("xb") as stderr:
            result = subprocess.run(argv, cwd=ROOT, stdout=stdout, stderr=stderr, timeout=limit)
        receipt = {"argv": argv, "exit_code": result.returncode, "seconds": time.monotonic() - start,
                   "timeout_seconds": limit, "stdout": identity(out / (name + ".stdout.raw")),
                   "stderr": identity(out / (name + ".stderr.raw"))}
        (out / (name + ".receipt.json")).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        assert result.returncode == 0, name
        return receipt
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--audit"], 30)
        keys = [(bytes.fromhex(row["key_id"]), bytes.fromhex(row["spki"]))
                for row in json.loads(Path(keys_file).read_text())]
        assert len(keys) == 80 and len({key for key, _ in keys}) == 80
        base = {"network": bytes([17]) * 32, "generation": 1, "expiry": 1000,
                "previous": bytes(32), "offline": (1, [keys[0]]),
                "roles": {role: (1, [keys[role]]) for role in range(1, 5)}}
        raw = wire(base)
        message = fixture_message(base)
        pin = fixture_pin(base)
        source = buffer(raw)
        root = own("root_from_rlr1", source, len(raw), kind=1)
        assert bytes(source) == raw
        C.memset(source, 0xa5, len(raw))
        assert data(native["root_rlr1"](root)) == raw
        note("constructor-copies-live-input", bytes=len(raw))
        view = native["root_rlr1"](root)
        clone = own("root_from_rlr1", view.data, view.size, kind=1)
        assert clone != root and data(native["root_rlr1"](clone)) == raw
        note("constructor-from-live-owned-view")
        for size in range(107):
            short = raw[:size]
            incoming = buffer(short)
            before = bytes(incoming)
            refused("root_from_rlr1", incoming, len(short))
            assert bytes(incoming) == before
        note("all-short-transport-extents", cases=107)
        malformed = []
        for index in range(8):
            value = bytearray(raw); value[index] ^= 1
            malformed.append(("tag-" + str(index), bytes(value)))
        for size in (1, 8, 65):
            malformed.append(("trailing-" + str(size), raw + bytes(size)))
        for offset, size in ((90, 8), (130, 8), (2112, 8)):
            value = bytearray(raw); value[offset:offset + size] = b"\xff" * size
            malformed.append(("overflow-extent-" + str(offset), bytes(value)))
        for cut in (88, 89, 90, 97, 98, 129, 130, 137, 138, 2111, 2112, 2119, 2120,
                    2121, 2122, 2123, 2130, 2131, 2162, 2163, 2170, 2171, len(raw) - 1):
            malformed.append(("boundary-" + str(cut), raw[:cut]))
        for tag in (0, 5, 255):
            value = bytearray(raw); value[2120] = tag
            malformed.append(("out-of-range-role-" + str(tag), bytes(value)))
        for index in (1, 2, 3):
            value = bytearray(raw); value[2120 + 2025 * index] = index
            malformed.append(("duplicate-role-" + str(index), bytes(value)))
        pair = dict(base); pair["offline"] = (1, keys[:2])
        paired = wire(pair)
        a, b = paired[98:2112], paired[2112:4126]
        malformed.append(("unordered-key-map", paired[:98] + b + a + paired[4126:]))
        malformed.append(("duplicate-key-map", paired[:2112] + a + paired[4126:]))
        for label, value in malformed:
            incoming = buffer(value); before = bytes(incoming)
            refused("root_from_rlr1", incoming, len(value))
            assert bytes(incoming) == before, label
        note("canonical-transport-rejections", cases=len(malformed))
        refused("root_from_rlr1", None, 0)
        refused("root_from_rlr1", None, len(raw))
        note("null-constructor-input", cases=2)
        invalid_business = dict(base); invalid_business["offline"] = (0, [])
        admitted = root_value(wire(invalid_business))
        business_error = own("root_signing_message", admitted, kind=255)
        assert native["error_code"](business_error) == 1
        drop(business_error); drop(admitted)
        note("typed-admission-preserves-business-validation")
        pin_input = buffer(pin)
        material = own("initial_prepare_pinned", root, pin_input, 10, kind=2)
        for method in ("root_signing_message", "root_digest", "error_display"):
            refused(method, None)
        refused("root_signing_message", material)
        refused("root_digest", material)
        refused("error_display", root)
        for method in ("initial_prepare_pinned", "bootstrap_pinned"):
            refused(method, None, pin_input, 10)
            refused(method, root, None, 10)
            refused(method, material, pin_input, 10)
        for args in ((None, pin_input, 10, material), (root, None, 10, material),
                     (root, pin_input, 10, None), (root, pin_input, 10, root),
                     (material, pin_input, 10, material)):
            refused("bootstrap_pinned_with_material", *args)
        assert native["initial_matches_root"](None, root, pin_input) == 0
        assert native["initial_matches_root"](material, root, None) == 0
        assert native["initial_matches_root"](material, material, pin_input) == 0
        note("null-and-wrong-live-kind-arguments", calls=20)
        for getter in ("root_rlr1", "message_bytes", "digest_bytes", "text_bytes",
                       "authority_root_digest", "authority_checkpoint"):
            assert data(native[getter](None)) == b""
        assert native["kind"](None) == 0 and native["drop"](None) == 0
        assert native["error_code"](root) == 0
        note("null-and-wrong-live-kind-accessors")
        seed_bytes = buffer(bytes([91]) * 32)
        seed = pq["seed_copy"](seed_bytes, 32)
        assert seed.status == 0 and pq["kind"](seed.value) == 1
        try:
            refused("root_signing_message", seed.value)
            assert native["drop"](seed.value) == 104 and pq["kind"](seed.value) == 1
        finally:
            assert pq["drop"](seed.value) == 0
        note("foreign-live-pq-handle-not-consumed")
        wrong_pin = buffer(bytes(32))
        error = own("initial_prepare_pinned", root, wrong_pin, 10, kind=255)
        assert native["error_code"](error) == 6
        texts = [own("error_display", error, kind=6) for _ in range(2)]
        drop(error); drop(texts[0])
        assert data(native["text_bytes"](texts[1])) == b"PQ release rejected: RootPin"
        drop(texts[1])
        note("error-display-independent-ownership")
        message_owner = own("root_signing_message", root, kind=4)
        digest_owner = own("root_digest", root, kind=5)
        stable = native["message_bytes"](message_owner)
        assert data(stable) == message and data(native["digest_bytes"](digest_owner)) == pin
        def thread_case(index):
            result = native["bootstrap_pinned_with_material"](root, pin_input, index, material)
            assert result.status == 0 and result.value and native["kind"](result.value) == 3
            assert data(native["authority_checkpoint"](result.value)) == checkpoint(message, index)
            return index, result.value
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            retained = list(pool.map(thread_case, range(32)))
        for _, handle in retained:
            assert handle not in handles
            handles.add(handle)
        assert len({handle for _, handle in retained}) == 32 and data(stable) == message
        note("concurrent-shared-material", threads=8, fresh_authorities=32)
        C.memset(pin_input, 0, 32)
        drop(material); drop(root); drop(clone)
        for now, handle in reversed(retained):
            assert data(native["authority_root_digest"](handle)) == pin
            assert data(native["authority_checkpoint"](handle)) == checkpoint(message, now)
            assert native["authority_root_generation"](handle) == 1
            for role in range(1, 5):
                assert native["authority_role_version"](handle, role) == 0
                assert data(native["authority_current_content"](handle, role)) == b""
            drop(handle)
        assert data(stable) == message
        drop(message_owner); drop(digest_owner)
        note("independent-owners-outlive-root-material-and-pin", authorities=32)
        fixtures = [raw, pin, message, checkpoint(message, 10), checkpoint(message, 21)]
        paths = []
        for index, value in enumerate(fixtures):
            path = out / ("fixture-" + str(index) + ".bin")
            path.write_bytes(value); paths.append(path)
        compiler = Path("/usr/bin/cc").resolve(strict=True)
        cpp = Path("/usr/bin/c++").resolve(strict=True)
        sources = {str(path): identity(path) for path in (HERE / "consumer.c", HERE.parent / "pq_release_owner.h")}
        binary = out / "consumer"
        command("compile-c", [compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wpedantic", "-O2",
                             "-I", ROOT, HERE / "consumer.c", "-L", image.parent, "-l:" + image.name,
                             "-Wl,-rpath," + str(image.parent), "-o", binary], 60)
        command("execute-c", [binary, *paths], 60)
        assert (out / "execute-c.stdout.raw").read_bytes() == b"normal_release_c_abi_lifetimes=PASS\n"
        note("ordinary-compiled-c-abi-and-independent-owners", binary=identity(binary))
        header = out / "header.cpp"
        header.write_text('#include "hia/platform/pq_release_owner/pq_release_owner.h"\n'
                          'int main() { return int(TRNM_RELEASE_ROOT) - 1; }\n')
        command("compile-cxx-header", [cpp, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                      "-fsyntax-only", "-I", ROOT, header], 30)
        note("cxx-public-header-admitted")
        assert all(identity(Path(path)) == value for path, value in sources.items())
        assert identity(image)["sha256"] == image_sha256
        assert not handles
        report.update(status="PASS", source_after="PASS", owned_handles_remaining=0,
                      tools={str(path): identity(path) for path in (compiler, cpp)})
        return report
    except BaseException:
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        for handle in list(handles):
            assert native["drop"](handle) == 0
            handles.remove(handle)
        save()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--image-sha256", required=True)
    parser.add_argument("--keys", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.image, args.image_sha256, args.keys, args.output)
    print(json.dumps({key: result[key] for key in ("status", "seconds")} | {"groups": len(result["rows"])}))
