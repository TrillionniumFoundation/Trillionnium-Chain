"""Rebuild only the independent pure typed Value encoder and profile-0 fixture."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tools.toolchain import pinned_toolchain
from hia.platform.build import new_output, run_native, require_success, inspect_executable
from hia.platform.typed_value_encode_bench_buffers_v1.compose import compose, verify_core, sha

EXPECTED_SOURCE = "558320e2e5548af14e14cd81b6d136cdce4822821a448c88df1d1fc670ba8a56"
EXPECTED_COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
EXPECTED_VARIABLE_FIXTURE = "a5189a162b45fd83571222805ad6309bee16505f8a1633d34d699c56b315fad8"
EXPECTED_NATIVE = "23e0e7d750218cd73c5309490459e5fbbf80773343d7cbc1ea82d3fcf5bede3b"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    out = new_output(a.output)
    raw, composition = compose(ROOT)
    if raw != (ROOT / "hia/src/experimental/json_typed_value_encode_bench_buffers_v1.hepta").read_bytes() or sha(raw) != EXPECTED_SOURCE:
        raise ValueError("independent exact source identity")
    core = verify_core(raw)
    _, lock = pinned_toolchain()
    compiler_path = Path(os.environ["HIA_NATIVE_COMPILER"])
    compiler = compiler_path.read_bytes()
    binding = json.loads((ROOT / "hia/qualification/compiler-binding.json").read_bytes())
    if not sha(compiler) == EXPECTED_COMPILER == binding["compiler_sha256"] == os.environ["HIA_NATIVE_COMPILER_SHA256"]:
        raise ValueError("approved pure encoder compiler pin")
    emitter_source = (ROOT / "hia/platform/transport_response/linux_value_fixture_emitter.hepta").read_bytes()
    if sha(emitter_source) != EXPECTED_VARIABLE_FIXTURE:
        raise ValueError("existing variable fixture identity")
    def stage(executable, payload, name):
        result, receipt = run_native(executable, payload, out, name, timeout=30)
        require_success(receipt)
        return result
    image = stage(compiler, raw, "compile-independent-pure-typed-value")
    emitter = stage(compiler, emitter_source, "compile-existing-variable-fixture")
    inspect_executable(emitter)
    executable = stage(emitter, (0).to_bytes(8, "little") + image, "emit-independent-pure-typed-value")
    inspect_executable(executable)
    if not executable.endswith(image) or sha(executable) != EXPECTED_NATIVE:
        raise ValueError("independent exact native artifact identity")
    retained = bytes.fromhex((Path(__file__).parent / "value_encode_selfhost.hex").read_text())
    if retained != executable:
        raise ValueError("retained standalone artifact differs")
    if compose(ROOT)[0] != raw or compiler_path.read_bytes() != compiler:
        raise ValueError("source interval changed")
    pinned_toolchain()
    (out / "value-encode.elf").write_bytes(executable)
    report = {"schema": "trnm.independent-pure-typed-value-build-replay.v1",
              "status": "PASS", "source_sha256": sha(raw), "source_bytes": len(raw),
              "native_elf_sha256": sha(executable), "native_elf_bytes": len(executable),
              "native_image_sha256": sha(image), "native_image_bytes": len(image),
              "compiler_sha256": sha(compiler), "toolchain_revision": lock["revision"],
              "core": core, "fixture_profile": 0, "production_activation": False}
    (out / "sanitized-build-replay.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(report)

if __name__ == "__main__":
    main()
