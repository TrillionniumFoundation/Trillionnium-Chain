"""Author HIA carrier emitters from the independently reviewable ISA source.

The assembler is an authoring/readback reference. Only the actual HIA emitter's
object is linked into the delivered image.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent.parent
MAGIC = b"GC14ELF!"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reference(observed):
    with tempfile.TemporaryDirectory(prefix="generation-native-current-v14-author-") as name:
        output = Path(name) / "carrier.o"
        assert observed is False, "one callback-observable carrier"
        flags = []
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
        if "TMPDIR" in os.environ:
            env["TMPDIR"] = os.environ["TMPDIR"]
        result = subprocess.run(
            ["/usr/bin/as", "--64", *flags, str(HERE / "carrier_linux_x64.S"), "-o", str(output)],
            capture_output=True, timeout=30, check=False,
            env=env)
        if result.returncode or result.stdout or result.stderr:
            raise ValueError("Carrier reference assembler failed: " + repr(result.stderr))
        return output.read_bytes()


def generate(observed):
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, os.environ["HIA_TOOLCHAIN_ROOT"])
    from hia.platform.model_state_owner.authoring.structured_ssa import compile_source
    from hepta.hia_agent_assembly import assemble_program

    raw = reference(observed)
    if len(raw) % 8:
        raise ValueError("ELF64 carrier object extent is not aligned")
    words = [(8 + at, int.from_bytes(raw[at:at + 8], "little"))
             for at in range(0, len(raw), 8) if any(raw[at:at + 8])]
    groups = [words[at:at + 96] for at in range(0, len(words), 96)]
    lines = [
        "def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:",
        "    if length(r) != 8:", "        return 100",
        "    if ce_read(r) != " + str(int.from_bytes(MAGIC, "little")) + ":",
        "        return 100",
        "    if length(o) < " + str(len(raw) + 8) + ":", "        return 102",
        "    fill(o, 0, " + str(len(raw) + 8) + ", 0)",
        "    ce_put(o, 0, " + str(len(raw)) + ")",
    ]
    lines.extend("    ce_chunk_" + str(i) + "(o)" for i in range(len(groups)))
    lines.extend(["    return 0", ""])
    for i, rows in enumerate(groups):
        lines.append("def ce_chunk_" + str(i) + "(o: mutbuf) -> u64:")
        lines.extend("    ce_put(o, " + str(at) + ", " + str(value) + ")" for at, value in rows)
        lines.extend(["    return 0", ""])
    lines.extend([
        "def ce_read(r: readbuf) -> u64:",
        "    index = 0", "    value = 0", "    while index < 8:",
        "        value = value | (byte(r, index) << (index * 8))",
        "        index = index + 1", "    return value", "",
        "def ce_put(o: mutbuf, at: u64, value: u64) -> u64:",
        "    index = 0", "    while index < 8:",
        "        store_byte(o, at + index, value >> (index * 8))",
        "        index = index + 1", "    return 0", "",
    ])
    mode = "observed" if observed else "plain"
    source = compile_source("\n".join(lines), {},
                            program="trnm_generation_native_current_carrier_v14_" + mode).encode()
    checked = assemble_program(source)
    return source, {
        "observed": observed, "object_bytes": len(raw), "object_sha256": sha(raw),
        "assembly_sha256": sha((HERE / "carrier_linux_x64.S").read_bytes()),
        "source_bytes": len(source), "source_sha256": sha(source),
        "functions": len(checked.as_dict()["functions"]),
        "native_emitter_required": True, "runtime_c_carrier": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    receipt = {"schema": "trnm.hia.generation-native-current-carrier-authoring.v14", "profiles": {}}
    for observed in (False,):
        source, row = generate(observed)
        name = "carrier_observed_emitter.hepta" if observed else "carrier_emitter.hepta"
        target = HERE / name
        if args.check:
            if target.read_bytes() != source:
                raise ValueError("Authored HIA carrier emitter changed: " + name)
        else:
            target.write_bytes(source)
        receipt["profiles"]["observed" if observed else "plain"] = row
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
