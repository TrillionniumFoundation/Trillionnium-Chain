"""Execute the unchanged native compiler and HIA emitter for the TUF message owner."""
from pathlib import Path
import argparse
import json
import os
import struct
import traceback

from hia.platform.build import Build, inspect_executable, new_output
from hia.tests.native_support import NativeModule
from hia.platform.pq_tuf import contract
from hia.platform.pq_tuf.authoring.generate import generate as generate_core
from hia.platform.pq_tuf.authoring.generate_owner import generate as generate_emitter, reference

def build(output):
    contract.require_source_pins()
    before = contract.sources()
    out = new_output(Path(output))
    report = {"schema": "trnm.pq-tuf-message-build.v1", "status": "FAIL",
              "whole_tuf_native_complete": False, "whole_ci": False}
    def save():
        (out / "build.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    try:
        generated, authoring = generate_core()
        if generated != (contract.HERE / "presign.hepta").read_bytes():
            raise ValueError("TUF core differs from its exact helper-preserving authoring")
        emitted_source, adapter = generate_emitter()
        if emitted_source != (contract.HERE / "emitter.hepta").read_bytes():
            raise ValueError("TUF owner emitter differs from reviewed syscall bytes")
        if contract.identity(adapter) != {"bytes": 565, "sha256": contract.ADAPTER_SHA256}:
            raise ValueError("TUF reference adapter differs")
        prefix, independently_assembled = reference()
        if independently_assembled != adapter or len(prefix) != contract.PREFIX:
            raise ValueError("TUF reference layout changed between independent reads")
        (out / "reference-prefix.raw").write_bytes(prefix)
        (out / "reference-adapter.raw").write_bytes(adapter)
        builder = Build(out / "native-compiler")
        if contract.identity(builder.compiler)["sha256"] != contract.COMPILER_SHA256:
            raise ValueError("The qualified native compiler is required")
        flat = builder.stage(builder.compiler, generated, "compile-presigning")
        if contract.identity(flat) != {"bytes": 183902, "sha256": contract.FLAT_SHA256}:
            raise ValueError("Actual TUF private native code differs")
        (out / "presign.flat").write_bytes(flat)
        size = len(prefix) + len(flat)
        envelope = struct.pack("<QQ", 0, len(flat)) + flat
        negatives = (
            (b"", size), (bytes(15), size), (bytes(16), size),
            (envelope[:-1], size), (envelope + b"x", size), (envelope, size - 1),
            (struct.pack("<QQ", 1, len(flat)) + flat, size),
            (struct.pack("<QQ", 0, 524289), size),
            (struct.pack("<QQ", 0, 2**64 - 1), size),
        )
        refusals = []
        with NativeModule(contract.HERE / "emitter.hepta", byte_exports=("f0",),
                          backend="selfhost") as emitter:
            artifact = emitter.library.read_bytes()
            (out / "actual-emitter.so").write_bytes(artifact)
            result = emitter.call("f0", [envelope, b"\xa5" * (size + 17),
                                        b"preserved"]).require_returned()
            expected = bytearray(prefix)
            struct.pack_into("<QQ", expected, 96, size, size)
            expected = bytes(expected) + flat
            if ((result.abi_status, result.value) != (0, size)
                    or result.arguments != [envelope, expected + b"\xa5" * 17, b"preserved"]):
                raise ValueError("Actual HIA emitter differs from independent assembled reference")
            image = result.arguments[1][:size]
            for payload, capacity in negatives:
                args = [payload, b"\xa5" * capacity, b"refusal-canary"]
                result = emitter.call("f0", args).require_returned()
                if (result.abi_status, result.value, result.arguments) != (0, 0xfffffffe, args):
                    raise ValueError("Actual emitter refusal changed caller bytes")
                refusals.append({"input": contract.identity(payload),
                                 "capacity": capacity, "atomic_refusal": True})
            receipt = emitter.receipt
            if receipt["claims"]["fallback_used"] or receipt["claims"]["python_emitter_used"]:
                raise ValueError("Unqualified TUF emitter backend")
            for row in receipt["chain_migration"]["inputs"]:
                name = "hia/" + row["path"]
                observed = contract.file_identity(contract.ROOT / name)
                if observed["sha256"] != row["sha256"]:
                    raise ValueError("Emitter source changed: " + name)
                if name in before and before[name] != observed:
                    raise ValueError("Emitter input differs from initial source fence")
                before[name] = observed
        if contract.identity(image) != {"bytes": contract.IMAGE_BYTES,
                                        "sha256": contract.IMAGE_SHA256}:
            raise ValueError("Reviewed actual TUF message image differs")
        elf = inspect_executable(image)
        target = out / "tuf-message-owner.elf"
        target.write_bytes(image)
        target.chmod(0o500)
        builder.check_pin()
        after = {name: contract.file_identity(contract.ROOT / name) for name in before}
        if after != before:
            raise ValueError("TUF build source closure changed")
        report.update(status="PASS", source_inputs=before, source_after=after,
                      compiler_sha256=contract.COMPILER_SHA256, core_authoring=authoring,
                      stages=builder.stages, emitter_receipt=receipt,
                      emitter_atomic_refusals=refusals, elf=elf,
                      artifacts={"presign.flat": contract.identity(flat),
                                 "actual-emitter.so": contract.identity(artifact),
                                 target.name: contract.identity(image)},
                      runtime_host_language=False, runtime_dynamic_loader=False,
                      runtime_accepts_claimed_digest=False)
        save()
        return target, report
    except BaseException as error:
        report.update(error=repr(error), traceback=traceback.format_exc())
        save()
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "path": str(path),
                      "image": proof["artifacts"][path.name]}, sort_keys=True))
