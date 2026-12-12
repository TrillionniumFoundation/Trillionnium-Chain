"""FIPS 205 SHA2-256s native verification against original RootV3 EVP.

Fresh private keys exist only inside a temporary directory. The independent
acceptance oracle appends an inert fixture to the byte-identical original Rust
module and invokes its actual private SLH signature method. A separate hashlib
implementation exposes intermediate FIPS roots for localization; it does not
replace that oracle. No private signing bytes are printed or persisted.
"""
from hashlib import sha256, sha512
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule, unlinked_path
from hia.tools import ml_dsa_original, qualify_ml_dsa
from hia.tests.test_root_recovery_checkpoint import ROOT, BASE, PINS as ROOT_PINS
from hia.tests.test_settlement_schema_read import execute

SOURCE = ROOT / "hia/src/crypto/slh_dsa_sha2_256s.hepta"
REFERENCE = ROOT / "hia/tests/rust_slh_dsa_sha2_256s_reference.rs"
ORIGINAL = "crates/trnm-crypto-primitives/src/pq_root_v3.rs"
PINS = {name: digest for name, digest in ROOT_PINS.items()
        if name == "Cargo.lock" or name.startswith("crates/trnm-crypto-primitives/")}
WORK_BYTES = 136192
MESSAGE_LIMIT = 33024
SIGNATURE_BYTES = 29792
SPKI_PREFIX = bytes.fromhex("3050300b0609608648016503040318034100")
OPENSSL_VERSION = "OpenSSL 3.5.9 29 Sep 2026"


PROVIDER_ENVIRONMENT = "TRNM_HIA_SLH_PROVIDER_ENVIRONMENT"
PROVIDER_RECEIPT = "TRNM_HIA_SLH_PROVIDER_RECEIPT"
PROVIDER_KEYS = {"OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL",
                 "TRNM_PQ_OPENSSL_SHA256", "TRNM_PQ_OPENSSL_VERSION",
                 "OPENSSL_CONF", "OPENSSL_MODULES"}
PROVIDER_FILES = ("bin/openssl", "include/openssl/opensslv.h",
                  "include/openssl/configuration.h", "lib/libcrypto.a", "lib/libssl.a")


def pinned_provider(environment):
    """Consume the same exact preparation and receipt used by the ML-DSA gate."""
    guard = ml_dsa_original.check_environment(ROOT, environment)
    for key, value in environment.items():
        if value and "OPENSSL" in key and key not in PROVIDER_KEYS:
            raise ValueError("Unbound OpenSSL override: " + key)
    for key in (PROVIDER_ENVIRONMENT, PROVIDER_RECEIPT):
        value = environment.get(key)
        if not value or not Path(value).is_absolute():
            raise ValueError("Explicit prepared provider path required: " + key)
    environment_path = unlinked_path(environment[PROVIDER_ENVIRONMENT])
    receipt_path = unlinked_path(environment[PROVIDER_RECEIPT])
    environment_raw, receipt_raw = environment_path.read_bytes(), receipt_path.read_bytes()
    selected = qualify_ml_dsa._pairs(line.split("=", 1) for line in environment_raw.decode().splitlines())
    if set(selected) != PROVIDER_KEYS:
        raise ValueError("Changed prepared provider environment roster")
    provider = qualify_ml_dsa.document(receipt_raw)
    prefix = unlinked_path(provider.get("install_prefix", ""), directory=True)
    expected = [str(prefix / name) for name in PROVIDER_FILES]
    if ([row.get("path") for row in provider.get("native_backend_inputs", [])] != expected
            or provider.get("result") != "PREPARED_AND_SMOKE_VERIFIED"
            or provider.get("backend_exported") is not True
            or provider.get("source_url") !=
               "https://github.com/openssl/openssl/releases/download/openssl-3.5.9/openssl-3.5.9.tar.gz"):
        raise ValueError("Provider receipt does not bind the exact static input roster")
    qualify_ml_dsa.validate_provider(provider)
    qualify_ml_dsa.provider_environment(provider, selected)
    # Exact prefix and explicit library/header paths prevent pkg-config or a
    # system library from selecting a different provider. No vendored fallback.
    env = {**environment, **selected, "OPENSSL_NO_VENDOR": "1",
           "OPENSSL_LIB_DIR": str(prefix / "lib"), "OPENSSL_INCLUDE_DIR": str(prefix / "include"),
           "CARGO_INCREMENTAL": "0"}
    binding = {"version": OPENSSL_VERSION, "environment_guard": guard,
               "environment": {"path": str(environment_path), "bytes": len(environment_raw),
                               "sha256": sha256(environment_raw).hexdigest()},
               "receipt": {"path": str(receipt_path), "bytes": len(receipt_raw),
                           "sha256": sha256(receipt_raw).hexdigest()},
               "source_archive_sha256": provider["source_archive_sha256_expected"],
               "preparation_script_sha256": provider["preparation_script_sha256"],
               "native_backend_inputs": provider["native_backend_inputs"]}
    return env, provider, binding


def require_static_crypto(executable, env):
    dynamic = execute(["readelf", "-d", executable], env=env).stdout
    if re.search(rb"Shared library: \[lib(?:crypto|ssl)[^\]]*\]", dynamic):
        raise ValueError("Original oracle or signer dynamically links a system OpenSSL")
    return sha256(dynamic).hexdigest()


def require_original_static_links(events, prefix):
    [row] = [event for event in events if event.get("reason") == "build-script-executed"
             and event["package_id"].rsplit("#", 1)[-1].startswith("openssl-sys@")]
    crypto_links = [item for item in row["linked_libs"] if item.rsplit("=", 1)[-1] in ("ssl", "crypto")]
    if (sorted(crypto_links) != ["static=crypto", "static=ssl"]
            or row["linked_paths"] != ["native=" + str(Path(prefix) / "lib")]):
        raise ValueError("Cargo did not link the exact prepared static OpenSSL archives")
    return {key: row[key] for key in ("package_id", "linked_libs", "linked_paths", "cfgs", "env")}


def build_original(directory, env):
    before = {name: (BASE / name).read_bytes() for name in PINS}
    for name, content in before.items():
        if sha256(content).hexdigest() != PINS[name]:
            raise ValueError("Original RootV3 source differs: " + name)
    requested = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    channel = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = execute([requested, "--version"], env=env).stdout
    sysroot = Path(execute([requested, "--print", "sysroot"], env=env).stdout.decode().strip()).resolve(strict=True)
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if version.decode().split()[1] != channel or execute([rustc, "--version"], env=env).stdout != version:
        raise ValueError("Pinned original Rust toolchain required")
    target = directory / "target"
    env = {**env, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2"}
    raw = execute([cargo, "build", "--locked", "--offline", "--manifest-path", BASE / "Cargo.toml",
                   "--target-dir", target, "-p", "trnm-crypto-primitives", "--features", "pq-native-openssl",
                   "--message-format=json"], env=env, timeout=180).stdout
    values = [json.loads(row) for row in raw.splitlines()]
    linking = require_original_static_links(values, env["OPENSSL_DIR"])
    extern, artifacts = [], []
    for name in ("trnm_crypto_primitives", "sha2", "openssl"):
        [event] = [row for row in values if row.get("reason") == "compiler-artifact"
                   and row["target"]["name"] == name and "lib" in row["target"]["kind"]
                   and (name != "sha2" or row["package_id"].endswith("#sha2@0.10.9"))]
        if name == "trnm_crypto_primitives" and Path(event["manifest_path"]) != BASE / "crates/trnm-crypto-primitives/Cargo.toml":
            raise ValueError("Wrong original root cryptography crate")
        [rlib] = [item for item in event["filenames"] if item.endswith(".rlib")]
        extern.extend(["--extern", f"{name}={rlib}"])
        artifacts.append({"package_id": event["package_id"], "features": event["features"],
                          "path": rlib, "sha256": sha256(Path(rlib).read_bytes()).hexdigest()})
    fixture = directory / "original_pq_root.rs"
    fixture.write_bytes(before[ORIGINAL] + b"\n" + REFERENCE.read_bytes())
    if fixture.read_bytes()[:len(before[ORIGINAL])] != before[ORIGINAL]:
        raise ValueError("Original RootV3 implementation prefix changed")
    driver = directory / "driver.rs"
    driver.write_text('#![allow(dead_code)]\n'
        'pub use trnm_crypto_primitives::pq_candidate;\n'
        '#[path="original_pq_root.rs"] mod original;\n'
        'fn main() { original::slh_dsa_original_observations(); }\n')
    executable = directory / "original-root-slh"
    execute([rustc, "--edition=2021", '--cfg', 'feature="pq-native-openssl"', driver,
             "-L", f"dependency={target / 'debug/deps'}",
             "-L", "native=" + str(Path(env["OPENSSL_DIR"]) / "lib"),
             *extern, "-o", executable], env=env, timeout=40)
    for name, content in before.items():
        if (BASE / name).read_bytes() != content:
            raise ValueError("Original source changed while building: " + name)
    return executable, before, {"openssl_sys": linking, "linked_rlibs": artifacts,
                                "executable_sha256": sha256(executable.read_bytes()).hexdigest(),
                                "dynamic_section_sha256": require_static_crypto(executable, env)}


def original_results(executable, cases, env):
    request = bytearray(struct.pack("<I", len(cases)))
    for _, public, signature, message, _ in cases:
        request += struct.pack("<III", len(public), len(signature), len(message))
        request += public + signature + message
    result = execute([executable], input=bytes(request), env=env, timeout=60).stdout
    if len(result) != len(cases) or any(value not in (0, 1, 2) for value in result):
        raise ValueError("Malformed original SLH observations")
    return result


def frame(public, signature, message, reserved=0):
    return struct.pack("<QQQQ", len(public), len(signature), len(message), reserved) + public + signature + message


def fips_reference(public, signature, message):
    """Algorithms 8, 11, 13, 17, 20, 25 and SHA2 functions from FIPS 205.

    This intentionally uses hashlib and direct byte concatenation instead of
    sharing HIA workspace, helper implementations or control flow.
    """
    seed = public[:32]

    def address(layer, tree, kind, keypair, height, index):
        return bytes([layer]) + tree.to_bytes(8, "big") + bytes([kind]) + struct.pack(">III", keypair, height, index)

    def thash(data, addr, f=False):
        if f:
            return sha256(seed + bytes(32) + addr + data).digest()
        return sha512(seed + bytes(96) + addr + data).digest()[:32]

    def base(data, width, count):
        number, bits = int.from_bytes(data, "big"), len(data) * 8
        return [(number >> (bits - (i+1)*width)) & ((1 << width)-1) for i in range(count)]

    inner = sha512(signature[:32] + public + b"\0\0" + message).digest()
    digest = sha512(signature[:32] + seed + inner + bytes(4)).digest()[:47]
    tree, leaf = int.from_bytes(digest[39:46], "big"), digest[46]
    trace = {"digest": digest}

    def auth(node, path, index, layer, tree, keypair, kind):
        for j in range(len(path)//32):
            sibling = path[j*32:(j+1)*32]
            pair = sibling+node if index & 1 else node+sibling
            index >>= 1
            node = thash(pair, address(layer, tree, kind, keypair, j+1, index))
        return node

    roots = []
    for i, index in enumerate(base(digest[:39], 14, 22)):
        index += i * 16384
        start = 32 + i * 480
        node = thash(signature[start:start+32], address(0, tree, 3, leaf, 0, index), True)
        roots.append(auth(node, signature[start+32:start+480], index, 0, tree, leaf, 3))
    node = thash(b"".join(roots), address(0, tree, 4, leaf, 0, 0))
    trace["fors"] = node
    for layer in range(8):
        digits = base(node, 4, 64)
        checksum = sum(15-digit for digit in digits)
        digits += [(checksum >> 8) & 15, (checksum >> 4) & 15, checksum & 15]
        endpoints = []
        start = 10592 + layer * 2400
        for i, digit in enumerate(digits):
            chain = signature[start+i*32:start+(i+1)*32]
            for j in range(digit, 15):
                chain = thash(chain, address(layer, tree, 0, leaf, i, j), True)
            endpoints.append(chain)
        node = thash(b"".join(endpoints), address(layer, tree, 1, leaf, 0, 0))
        trace["wots"+str(layer)] = node
        node = auth(node, signature[start+2144:start+2400], leaf, layer, tree, 0, 2)
        trace["root"+str(layer)] = node
        leaf, tree = tree & 255, tree >> 8
    return node, trace


def signed_cases(directory, openssl, env, original_executable):
    key_paths, public_keys = [], []
    for i in range(2):
        key = directory / f"private-{i}.der"
        execute([openssl, "genpkey", "-provider", "default", "-algorithm", "SLH-DSA-SHA2-256s",
                 "-outform", "DER", "-out", key], env=env, timeout=60)
        key.chmod(0o600)
        public = execute([openssl, "pkey", "-provider", "default", "-in", key, "-inform", "DER",
                          "-pubout", "-outform", "DER"], env=env).stdout
        if len(public) != 82 or public[:18] != SPKI_PREFIX:
            raise ValueError("Generated key is not canonical SHA2-256s SPKI")
        (directory / f"public-{i}.der").write_bytes(public)
        key_paths.append(key)
        public_keys.append(public[18:])

    def sign(message, key=0, options=()):
        source, output = directory / "message", directory / "signature"
        source.write_bytes(message)
        params = [item for option in options for item in ("-pkeyopt", option)]
        execute([openssl, "pkeyutl", "-provider", "default", "-sign", "-rawin", "-inkey", key_paths[key],
                 "-keyform", "DER", "-in", source, "-out", output, *params], env=env, timeout=60)
        signature = output.read_bytes()
        if len(signature) != SIGNATURE_BYTES:
            raise ValueError("Generated SLH signature length differs")
        return signature

    def external_verify(message, signature, options=()):
        source, supplied = directory / "verify-message", directory / "verify-signature"
        source.write_bytes(message)
        supplied.write_bytes(signature)
        params = [item for option in options for item in ("-pkeyopt", option)]
        execute([openssl, "pkeyutl", "-provider", "default", "-verify", "-rawin", "-pubin", "-inkey",
                 directory / "public-0.der", "-keyform", "DER", "-in", source, "-sigfile", supplied,
                 *params], env=env, timeout=60)

    empty_signature = execute([original_executable, "--sign-empty", key_paths[0]], env=env, timeout=60).stdout
    if len(empty_signature) != SIGNATURE_BYTES:
        raise ValueError("Real empty-message EVP signature length differs")
    cases = [("pure-empty-evp", public_keys[0], empty_signature, b"", True)]
    for length in (1, 13, 14, 29, 30, 31, 32, 127, 128, 129, MESSAGE_LIMIT):
        message = bytes((i*73 + 29) & 255 for i in range(length))
        signature = sign(message, options=("deterministic:1",))
        cases.append((f"pure-deterministic-message-{length}", public_keys[0], signature, message, True))
    message = b"TRNM/RootV3/Approval/v3\0" + bytes(range(175))
    deterministic = sign(message, options=("deterministic:1",))
    if sign(message, options=("deterministic:1",)) != deterministic:
        raise ValueError("Independent deterministic signing changed")
    cases.append(("pure-root-approval-message", public_keys[0], deterministic, message, True))
    randomized = sign(message)
    if randomized == deterministic:
        raise ValueError("Randomized and deterministic oracle signatures unexpectedly equal")
    cases.append(("pure-randomized", public_keys[0], randomized, message, True))
    second = sign(message, key=1, options=("deterministic:1",))
    cases.append(("pure-second-key", public_keys[1], second, message, True))
    context = "root-v3-independent-context"
    contextual = sign(message, options=("deterministic:1", "context-string:"+context))
    external_verify(message, contextual, options=("context-string:"+context,))
    cases.append(("nonempty-context-rejected", public_keys[0], contextual, message, False))
    internal = sign(message, options=("deterministic:1", "message-encoding:0"))
    external_verify(message, internal, options=("message-encoding:0",))
    cases.append(("internal-unencoded-rejected", public_keys[0], internal, message, False))
    # FIPS 205 HashSLH-DSA with SHA-512, empty context: 01 || 00 || OID || PH(M).
    prehash = b"\x01\x00" + bytes.fromhex("0609608648016503040203") + sha512(message).digest()
    hashed_signature = sign(prehash, options=("deterministic:1", "message-encoding:0"))
    external_verify(prehash, hashed_signature, options=("message-encoding:0",))
    cases.append(("prehash-sha512-rejected", public_keys[0], hashed_signature, message, False))
    cases.append(("message-digest-substitution", public_keys[0], deterministic, sha512(message).digest(), False))
    cases.append(("message-changed", public_keys[0], deterministic, message[:-1]+b"\xff", False))
    cases.append(("message-truncated", public_keys[0], deterministic, message[:-1], False))
    cases.append(("message-extended", public_keys[0], deterministic, message+b"\0", False))
    cases.append(("wrong-key", public_keys[1], deterministic, message, False))
    for index in (0, 31, 32, 63):
        changed = bytearray(public_keys[0]); changed[index] ^= 0x80
        cases.append((f"public-key-byte-{index}", bytes(changed), deterministic, message, False))
    cases.append(("zero-public-key", bytes(64), deterministic, message, False))
    cases.append(("zero-signature", public_keys[0], bytes(SIGNATURE_BYTES), message, False))
    changed_positions = {0: "randomizer-first", 31: "randomizer-last"}
    for i in range(22):
        changed_positions[32+i*480] = f"fors-secret-{i}"
        changed_positions[32+i*480+32+((i*5)%14)*32] = f"fors-authentication-{i}"
    # Every FORS authentication level, plus every WOTS checksum chain and
    # every XMSS authentication level across all eight hypertree layers.
    for level in range(14):
        changed_positions[64+level*32+31] = f"fors-authentication-level-{level}"
    for layer in range(8):
        start = 10592+layer*2400
        changed_positions[start+((layer*9)%64)*32] = f"wots-message-chain-layer-{layer}"
        for checksum in range(3):
            changed_positions[start+(64+checksum)*32+31] = f"wots-checksum-{checksum}-layer-{layer}"
        changed_positions[start+2144+layer*32+31] = f"xmss-authentication-level-{layer}"
    for position, name in changed_positions.items():
        changed = bytearray(deterministic); changed[position] ^= 1
        cases.append(("tampered-"+name, public_keys[0], bytes(changed), message, False))
    cases.append(("signature-short", public_keys[0], deterministic[:-1], message, False))
    cases.append(("signature-long", public_keys[0], deterministic+b"\0", message, False))
    return cases


def private_controls(public, signature, message):
    valid = frame(public, signature, message)
    controls = [("empty", b""), ("header-short", bytes(31)), ("key-short", frame(public[:-1], signature, message)),
                ("key-long", frame(public+b"\0", signature, message)), ("signature-short", frame(public, signature[:-1], message)),
                ("signature-long", frame(public, signature+b"\0", message)), ("reserved", frame(public, signature, message, 1)),
                ("truncated-body", valid[:-1]), ("trailing-body", valid+b"\0"),
                ("message-cap", frame(public, signature, bytes(MESSAGE_LIMIT+1)))]
    for offset, name in ((0, "key-length-overflow"), (8, "signature-length-overflow"), (16, "message-length-overflow"), (24, "reserved-overflow")):
        changed = bytearray(valid); struct.pack_into("<Q", changed, offset, (1<<64)-1)
        controls.append((name, bytes(changed)))
    return controls


class SlhDsaSha2256sTests(unittest.TestCase):
    def test_original_evp_complete_signature_and_all_native_stages(self):
        env, provider, provider_before = pinned_provider(dict(os.environ))
        openssl = unlinked_path(env["TRNM_PQ_OPENSSL"])
        version = execute([openssl, "version"], env=env).stdout.decode().strip()
        if (version not in (OPENSSL_VERSION, OPENSSL_VERSION+" (Library: "+OPENSSL_VERSION+")")
                or version != provider["cli_version_output"]):
            raise ValueError("This qualification requires the exact prepared OpenSSL 3.5.9 oracle")
        cli_dynamic = require_static_crypto(openssl, env)
        native_counts = {}
        with tempfile.TemporaryDirectory(prefix="m01-root-slh-") as temporary:
            directory = Path(temporary)
            executable, original_before, original_build = build_original(directory, env)
            cases = signed_cases(directory, openssl, env, executable)
            self.assertEqual(len({row[0] for row in cases}), len(cases))
            statuses = original_results(executable, cases, env)
            for (name, public, signature, message, expected), status in zip(cases, statuses, strict=True):
                self.assertEqual(status == 0, expected, name)
            traces = {}
            for name, public, signature, message, expected in cases:
                if len(signature) == SIGNATURE_BYTES:
                    root, trace = fips_reference(public, signature, message)
                    self.assertEqual(root == public[32:], expected, name)
                    traces[name] = trace
            trace_ranges = {"digest": (135440, 47), "fors": (135600, 32)}
            trace_ranges.update({"wots"+str(i): (135632+i*32, 32) for i in range(8)})
            trace_ranges.update({"root"+str(i): (135888+i*32, 32) for i in range(8)})
            baseline = next(row for row in cases if row[0] == "pure-root-approval-message")
            controls = private_controls(*baseline[1:4])
            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                    output, work = b"O"*48, b"W"*(WORK_BYTES+16)
                    for name, public, signature, message, expected in cases:
                        with self.subTest(backend=backend, case=name):
                            payload = frame(public, signature, message)
                            result = native.call("f0", [payload, output, work], timeout=30).require_returned()
                            code = 0 if expected else (1 if len(signature) == SIGNATURE_BYTES else 100)
                            self.assertEqual(result.value, code)
                            self.assertEqual(result.arguments[0], payload)
                            self.assertEqual(result.arguments[1], public[32:]+output[32:] if expected else output)
                            self.assertEqual(result.arguments[2][WORK_BYTES:], work[WORK_BYTES:])
                            if len(signature) == SIGNATURE_BYTES:
                                for stage, (at, size) in trace_ranges.items():
                                    self.assertEqual(result.arguments[2][at:at+size], traces[name][stage], (name, stage))
                            else:
                                self.assertEqual(result.arguments[2], work)
                    for name, payload in controls:
                        with self.subTest(backend=backend, private_control=name):
                            arguments = [payload, output, work]
                            result = native.call("f0", arguments).require_returned()
                            self.assertEqual((result.value, result.arguments), (100, arguments))
                    payload = frame(*baseline[1:4])
                    for out_length, work_length in ((0, WORK_BYTES), (31, WORK_BYTES), (32, 0), (32, WORK_BYTES-1)):
                        arguments = [payload, b"O"*out_length, b"W"*work_length]
                        result = native.call("f0", arguments).require_returned()
                        self.assertEqual((result.value, result.arguments), (102, arguments))
                    exact = native.call("f0", [payload, bytes(32), bytes(WORK_BYTES)]).require_returned()
                    self.assertEqual((exact.value, exact.arguments[1]), (0, baseline[1][32:]))
                    # A nonzero prefilled scratch and the exact-size zeroed
                    # scratch must lead to the same public result.
                    native_counts[backend] = {"original_rows": len(cases), "positive_signatures": sum(row[4] for row in cases),
                        "private_controls": len(controls)+4, "stage_comparisons": len(traces)*len(trace_ranges),
                        "artifact_sha256": native.artifact_sha256}
            for name, content in original_before.items():
                self.assertEqual((BASE/name).read_bytes(), content)
            self.assertEqual(pinned_provider(dict(os.environ))[2], provider_before)
            self.assertEqual(sha256(executable.read_bytes()).hexdigest(), original_build["executable_sha256"])
        print(json.dumps({"oracle": OPENSSL_VERSION, "provider": provider_before,
                          "cli_dynamic_section_sha256": cli_dynamic, "original_build": original_build,
                          "original_result_codes": {str(code): statuses.count(code) for code in set(statuses)},
                          "native": native_counts}, sort_keys=True), flush=True)


    def test_provider_binding_refuses_missing_changed_and_redirected_inputs(self):
        ambient = dict(os.environ)
        _, provider, before = pinned_provider(ambient)
        environment_raw = Path(ambient[PROVIDER_ENVIRONMENT]).read_bytes()
        receipt_raw = Path(ambient[PROVIDER_RECEIPT]).read_bytes()
        controls = []
        with tempfile.TemporaryDirectory(prefix="m01-slh-provider-controls-") as temporary:
            directory = Path(temporary)
            environment_path, receipt_path = directory / "provider.env", directory / "provider.json"
            selected = {**ambient, PROVIDER_ENVIRONMENT: str(environment_path),
                        PROVIDER_RECEIPT: str(receipt_path)}
            environment_path.write_bytes(environment_raw)
            receipt_path.write_bytes(receipt_raw)
            # First exercise the same reader with the intact actual preparation;
            # controls below only change identities and never mint a provider.
            self.assertEqual(pinned_provider(selected)[1], provider)

            def refused(name, *, environment=environment_raw, receipt=receipt_raw, overrides=None):
                environment_path.write_bytes(environment)
                receipt_path.write_bytes(receipt)
                candidate = {**selected, **(overrides or {})}
                with self.subTest(provider_control=name), self.assertRaises(ValueError):
                    pinned_provider(candidate)
                controls.append(name)

            for key in (PROVIDER_ENVIRONMENT, PROVIDER_RECEIPT):
                refused("missing-" + key, overrides={key: ""})
                refused("relative-" + key, overrides={key: "provider.input"})
            refused("duplicate-environment-key", environment=environment_raw + b"OPENSSL_STATIC=1\n")
            refused("extra-environment-key", environment=environment_raw + b"OPENSSL_NO_VENDOR=1\n")
            refused("missing-environment-key", environment=environment_raw.replace(b"OPENSSL_STATIC=1\n", b""))
            for key, replacement in (("OPENSSL_STATIC", "0"), ("OPENSSL_DIR", "/usr"),
                                     ("TRNM_PQ_OPENSSL_VERSION", "3.5.5"),
                                     ("TRNM_PQ_OPENSSL_SHA256", "0"*64),
                                     ("OPENSSL_CONF", "/etc/ssl/openssl.cnf")):
                rows = environment_raw.decode().splitlines()
                rows = [key+"="+replacement if row.startswith(key+"=") else row for row in rows]
                refused("changed-" + key, environment=("\n".join(rows)+"\n").encode())
            for key, replacement in (("result", "FAILED"), ("backend_exported", False),
                                     ("static_build", False), ("version", "3.5.5"),
                                     ("last_stage", "build"), ("source_digest_verified", False),
                                     ("source_archive_sha256_expected", "0"*64),
                                     ("preparation_script_sha256", "0"*64),
                                     ("source_url", "https://example.invalid/provider.tar.gz")):
                changed = {**provider, key: replacement}
                refused("changed-receipt-" + key, receipt=json.dumps(changed).encode())
            for field, replacement in (("sha256", "0"*64), ("bytes", 0), ("path", "/usr/lib/libcrypto.a")):
                changed = json.loads(receipt_raw)
                changed["native_backend_inputs"][3][field] = replacement
                refused("changed-static-archive-" + field, receipt=json.dumps(changed).encode())
            refused("duplicate-receipt-field", receipt=receipt_raw.rstrip()[:-1] + b',"version":"3.5.9"}')
            refused("loader-override", overrides={"LD_PRELOAD": "/tmp/unbound.so"})
            refused("rust-override", overrides={"RUSTFLAGS": "-C opt-level=0"})
            refused("library-override", overrides={"OPENSSL_LIB_DIR": "/usr/lib"})
            refused("target-library-override", overrides={"X86_64_UNKNOWN_LINUX_GNU_OPENSSL_LIB_DIR": "/usr/lib"})
            environment_path.write_bytes(environment_raw)
            receipt_path.write_bytes(receipt_raw)
            linked = directory / "linked-receipt"
            linked.symlink_to(receipt_path)
            refused("linked-receipt", overrides={PROVIDER_RECEIPT: str(linked)})
        self.assertEqual(pinned_provider(ambient)[2], before)
        self.assertEqual(len(controls), 30)
        print(json.dumps({"provider_controls": controls, "count": len(controls)}, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
