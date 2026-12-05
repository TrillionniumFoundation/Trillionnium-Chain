"""The factored domain prefix preserves every domain and pre-trap byte write.

The exact pre-change function is reconstructed from its unchanged suffixes
and pinned by SHA-256, then independently compiled beside the production
function. This keeps a real original native comparator without introducing
another production implementation or changing the compiler's 8192-op limit.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.pq_auth.qualification import supervision
from hia.tests.native_support import NativeModule
from hia.tests.test_sha256_words import WORKER, progress

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/service_settlement/values.hepta"
ORIGINAL_SHA256 = "87cd0e2b15c6e39e3f13c31be63300bca069815347e90f20687d64863de2ff53"
DOMAINS = tuple(("trnm.portable.v2." + suffix).encode() for suffix in (
    "consumption-receipt.v1", "consumption-rollup.v1", "settlement-policy.v1",
    "consumption-settlement-operation.candidate.v1", "consumption-settlement-state-root.candidate.v1",
    "consumption-cumulative-usage-root.v1", "rollup-receipts-root.candidate.v1",
    "settlement-input-root.v1", "planned-deltas-root.v1", "conservation-root.v1", "settlement.v1",
    "account-value.candidate.v1", "post-account-versions-root.v1", "consumption-usage-accumulator.v1",
    "consumption-receipt-provider-signature.v1", "consumption-receipt-consumer-signature.v1",
    "consumption-rollup-provider-signature.v1", "consumption-rollup-consumer-signature.v1"))
ENTRY = '''hia-asm.v1 hepta.hia.program.v8 settlement_domain_prefix_test
fn f0(s:readbuf,o:mutbuf,w:mutbuf) -> (u32) effects(read,write,trap) entry(b0)
block b0(s:readbuf,o:mutbuf,w:mutbuf)
  zero:u64 = const() {"value":0}
  eight:u64 = const() {"value":8}
  sixteen:u64 = const() {"value":16}
  mode:u64 = call(s,zero) {"function":"cs_read"}
  at:u64 = call(s,eight) {"function":"cs_read"}
  kind:u64 = call(s,sixteen) {"function":"cs_read"}
  old:bool = compare.eq(mode,zero)
  branch old baseline(o,w,at,kind) changed(o,w,at,kind)
block baseline(bo:mutbuf,bw:mutbuf,ba:u64,bk:u64)
  baseline_length:u64 = call(bw,ba,bk) {"function":"sd_domain_original"}
  jump result(bo,baseline_length)
block changed(co:mutbuf,cw:mutbuf,ca:u64,ck:u64)
  changed_length:u64 = call(cw,ca,ck) {"function":"sd_domain"}
  jump result(co,changed_length)
block result(ro:mutbuf,rlen:u64)
  start:u64 = const() {"value":0}
  put_result:u64 = call(ro,start,rlen) {"function":"cs_put"}
  code:u32 = const() {"value":0}
  ret(code)
end
'''


def original_function(current):
    body = re.search(r"(?ms)^fn sd_domain\([^\n]*\n.*?^end\n", current.decode()).group()
    lines = body[body.index("block b0("):].splitlines(keepends=True)
    result = ["fn sd_domain(v0:mutbuf,v1:u64,v2:u64) -> (u64) effects(read,write,trap) entry(b0)\n"]
    restored = 0
    pending = False
    for line in lines:
        block = re.match(r"block b(\d+)\((v\d+):mutbuf,(v\d+):u64\)", line)
        if block and int(block[1]) in range(1, 36, 2):
            arena, offset = block[2], block[3]
            pending = True
        elif line.startswith("block "):
            pending = False
        width = re.fullmatch(r'  v(\d+):u64 = const\(\) \{"value":8\}\n', line)
        if pending and width:
            n = int(width[1])
            result.extend((f'  v{n-2}:u64 = const() {{"value":0}}\n',
                           f'  v{n-1}:u64 = int.add.wrap({offset},v{n-2})\n', line,
                           f'  v{n+1}:u64 = const() {{"value":8245932787445428852}}\n',
                           f'  v{n+2}:u64 = call({arena},v{n-1},v{n},v{n+1}) {{"function":"cs_put_integer"}}\n',
                           f'  v{n+3}:u64 = int.add.wrap({offset},v{n})\n',
                           f'  v{n+4}:u64 = const() {{"value":3636144762293215604}}\n',
                           f'  v{n+5}:u64 = call({arena},v{n+3},v{n},v{n+4}) {{"function":"cs_put_integer"}}\n'))
            restored += 1
            pending = False
        else:
            result.append(line)
    original = "".join(result).encode()
    assert restored == 18 and hashlib.sha256(original).hexdigest() == ORIGINAL_SHA256
    return original


def cases():
    rows = []
    for kind, raw in enumerate(DOMAINS):
        # Every byte of the common prefix and all suffixes is a tested late
        # bounds boundary. Also test an unaligned beginning and spare capacity.
        for extent in range(len(raw) + 2):
            rows.append({"value": kind, "offset": 0, "extent": extent})
        for offset, extent in ((1, len(raw) + 1), (7, len(raw) + 7), (17, len(raw) + 24),
                               (1, len(raw)), ((1 << 64) - 1, 64)):
            rows.append({"value": kind, "offset": offset, "extent": extent})
    for kind in (18, 19, 255, (1 << 64) - 1):
        for offset, extent in ((0, 0), (0, 80), (7, 80), ((1 << 64) - 1, 0)):
            rows.append({"value": kind, "offset": offset, "extent": extent})
    return rows


class SettlementDomainPrefixTests(unittest.TestCase):
    def test_original_native_bytes_and_every_truncation(self):
        from hia.tools import toolchain
        from hia.tools.qualify import build_provenance

        current = SOURCE.read_bytes()
        original = original_function(current)
        samples = cases()
        rows = [dict(row, mode=mode) for mode in (0, 1) for row in samples]
        artifacts = os.environ.get("TRNM_HIA_SETTLEMENT_DOMAIN_ARTIFACT_DIR")
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory(prefix="trnm-settlement-domain-") as tmp:
                root = Path(tmp)
                original_manifest = json.loads((ROOT / "hia/components.json").read_bytes())
                entries, sources = {}, {}

                def capture(name):
                    if name in sources:
                        return
                    raw = (ROOT / "hia" / name).read_bytes()
                    sources[name] = raw
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
                    dependencies = original_manifest["includes"].get(name, [])
                    if dependencies:
                        entries[name] = dependencies
                    for dependency in dependencies:
                        capture(dependency["source"])

                capture("src/service_settlement/values.hepta")
                entry = root / "src/domain.hepta"
                entry.write_bytes(ENTRY.encode() + original.replace(b"fn sd_domain(", b"fn sd_domain_original(", 1))
                entries["src/domain.hepta"] = [
                    {"source": "src/service_settlement/codec.hepta", "functions": ["cs_read", "cs_put", "cs_put_integer"]},
                    {"source": "src/service_settlement/values.hepta", "functions": ["sd_domain"]}]
                (root / "components.json").write_text(json.dumps({"schema": original_manifest["schema"], "includes": entries}))
                source_inputs = {"hia/" + name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()}
                source_inputs["hia/tests/test_settlement_domain_prefix.py"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
                source_inputs["hia/tests/test_sha256_words.py"] = hashlib.sha256((ROOT / "hia/tests/test_sha256_words.py").read_bytes()).hexdigest()
                with patch.object(toolchain, "HIA_ROOT", root):
                    native = NativeModule(entry, byte_exports=("f0",), backend=backend, fixture_owner=Path(__file__))
                with native:
                    provenance = build_provenance(native, source_inputs)
                    request = {"library": str(native.library), "sha256": native.artifact_sha256, "cases": rows}
                    completed = supervision.run([sys.executable, "-I", "-S", "-B", "-c", WORKER],
                        cwd=root, data=json.dumps(request).encode(), execution_seconds=60)
                    observed = progress(completed["stdout"], rows)
                    receipt = completed["receipt"]
                    if artifacts:
                        destination = Path(artifacts).absolute() / backend
                        if ROOT == destination or ROOT in destination.parents:
                            raise ValueError("Domain-prefix evidence must be outside the checkout")
                        destination.mkdir(parents=True)
                        files = {"fixture.hepta": entry.read_bytes(), "test.py": Path(__file__).read_bytes(),
                            "original.hepta": original, "production.hepta": current,
                            "components.json": (root / "components.json").read_bytes(),
                            "provenance.json": json.dumps(provenance, indent=2).encode(),
                            "module.so": native.library.read_bytes(), "worker.py": WORKER.encode(),
                            "stdout.raw": completed["stdout"], "stderr.raw": completed["stderr"],
                            "request.json": json.dumps(request, indent=2).encode(),
                            "build.json": json.dumps(native.receipt, indent=2).encode(),
                            "supervision.json": json.dumps(receipt, indent=2).encode()}
                        for name, raw in files.items():
                            (destination / name).write_bytes(raw)
                        (destination / "manifest.json").write_text(json.dumps({name: {
                            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                            for name, raw in files.items()}, indent=2) + "\n")
                    self.assertEqual(receipt["outcome"], "success", completed["stderr"].decode(errors="replace"))
                    self.assertEqual(receipt["exit_code"], 0)
                    self.assertEqual(completed["stderr"], b"")
                    self.assertTrue(receipt["cleanup_complete"])
                    self.assertEqual(receipt["killpg_attempts"], [])
                    self.assertEqual(observed["parse_errors"], [])
                    self.assertEqual(observed["ready"]["artifact_sha256"], native.artifact_sha256)
                    self.assertEqual(observed["finished"]["artifact_sha256"], native.artifact_sha256)
                    self.assertEqual(observed["finished"]["completed"], len(rows))
                    self.assertEqual(observed["finished"]["host_compiler_modules_loaded"], [])
                    self.assertEqual(len(observed["cases"]), len(rows))
                halves = (observed["cases"][:len(samples)], observed["cases"][len(samples):])
                for row, old, new in zip(samples, *halves, strict=True):
                    with self.subTest(backend=backend, case=row):
                        self.assertEqual({key: value for key, value in old.items() if key != "mode"},
                                         {key: value for key, value in new.items() if key != "mode"})
                        self.assertTrue(new["input_unchanged"])
                        self.assertTrue(new["guards_unchanged"])
                        before = bytes.fromhex(new["work_before_hex"])
                        expected = bytearray(before)
                        raw = DOMAINS[row["value"]] if row["value"] < len(DOMAINS) else b""
                        available = max(0, min(len(raw), row["extent"] - row["offset"]))
                        if available:
                            expected[row["offset"]:row["offset"] + available] = raw[:available]
                        self.assertEqual(bytes.fromhex(new["work_after_hex"]), bytes(expected))
                        if available == len(raw):
                            self.assertEqual(new["status"], "returned")
                            self.assertEqual(new["exit_code"], 0)
                            self.assertEqual(bytes.fromhex(new["output_hex"]), len(raw).to_bytes(8, "little"))
                        else:
                            self.assertEqual(new["status"], "trapped")
                            self.assertEqual(new["signal"], 4 if backend == "selfhost" else 6)
                            self.assertEqual(new["output_hex"], "a5" * 8)
        self.assertEqual(SOURCE.read_bytes(), current)
        print(json.dumps({"schema": "trnm.hia.settlement-domain-prefix.v1",
            "cases_per_version_per_backend": len(samples), "native_calls": 4 * len(samples),
            "domains": len(DOMAINS), "baseline_function_sha256": ORIGINAL_SHA256,
            "production_sha256": hashlib.sha256(current).hexdigest()}, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
