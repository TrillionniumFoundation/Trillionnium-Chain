"""Real ordinary ownership, typed-ABI, concurrency and C/C++ caller controls."""
from pathlib import Path
import argparse
import concurrent.futures
import ctypes as C
import hashlib
import json
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_transition.qualification.api import Api, Signature, buffer, data, metadata_wire


def run(image, corpus, output):
    out = Path(output)
    out.mkdir()
    source = [json.loads(line) for line in Path(corpus).read_bytes().splitlines()]
    root = next(row for row in source if row["id"] == "initial-normal")
    accepted = next(row for row in source if row["id"] == "first-two-key-release")
    api = Api(image)
    rows = []
    def record(name, **detail):
        rows.append({"name": name, "status": "PASS", **detail})
    raw = metadata_wire(accepted["metadata"])
    assert len(raw) == 184 and C.sizeof(Signature) == 48
    for length in range(len(raw)):
        value = buffer(raw)
        before = bytes(value)
        result = api.t["metadata_from_rlm1"](value, length)
        assert result.status == 104 and not result.value and bytes(value) == before
    record("all-short-metadata-extents", cases=len(raw))
    variants = [raw + b"\0", b"X" + raw[1:]]
    for offset in (40, 104, 176):
        for value in (2 if offset != 40 else 0, 5, (1 << 64) - 1):
            changed = bytearray(raw)
            struct.pack_into("<Q", changed, offset, value)
            variants.append(bytes(changed))
    for index in range(32):
        changed = bytearray(raw)
        changed[112 + index] = 1
        variants.append(bytes(changed))
    for variant in variants:
        item = buffer(variant)
        before = bytes(item)
        result = api.t["metadata_from_rlm1"](item, len(variant))
        assert result.status == 104 and not result.value and bytes(item) == before
    record("noncanonical-typed-metadata", cases=len(variants))
    original = buffer(raw)
    meta = api.own(api.t["metadata_from_rlm1"](original, len(raw)), 2)
    C.memset(original, 0xA5, len(raw))
    message = api.own(api.t["metadata_signing_message"](meta), 4)
    assert data(api.t["bytes"](message)).hex() == accepted["message"]
    api.drop(meta)
    assert data(api.t["bytes"](message)).hex() == accepted["message"]
    api.drop(message)
    record("copied-metadata-and-independent-message")
    owner = api.bootstrap(bytes.fromhex(root["root"]), bytes.fromhex(root["pin"]), root["at"])
    meta = api.metadata(accepted["metadata"])
    unchanged = C.string_at(owner, 164352)
    for result in (
        api.t["accept"](meta, meta, None, 0, 20),
        api.t["accept"](owner, owner, None, 0, 20),
        api.t["accept"](owner, meta, None, 2, 20),
        api.t["check_current"](meta, 1, buffer(bytes(32)), buffer(bytes(32)), 20),
        api.t["check_current"](owner, 0, buffer(bytes(32)), buffer(bytes(32)), 20),
        api.t["check_current"](owner, 5, buffer(bytes(32)), buffer(bytes(32)), 20),
        api.t["check_current"](owner, 1, None, buffer(bytes(32)), 20),
        api.t["check_current"](owner, 1, buffer(bytes(32)), None, 20),
    ):
        assert result.status == 104 and not result.value
    assert C.string_at(owner, 164352) == unchanged
    api.drop(meta)
    record("argument-errors-preserve-entire-owner-allocation", cases=8)
    for name in ("clock-before-every-later-error", "complete-preflight-unknown-before-bad-equation",
                 "signature-bit-0", "extra-signature-beyond-threshold-rejected"):
        case = next(row for row in source if row["id"] == name)
        before = C.string_at(owner, 164352)
        observed = api.operation(owner, case)
        assert observed["result"]["error"] == case["expected_error"]
        assert C.string_at(owner, 164352) == before
    record("failed-business-and-real-signatures-preserve-entire-owner", cases=4)
    sig_buffers = [buffer(bytes.fromhex(row["signature"])) for row in accepted["signatures"]]
    signatures = (Signature * len(sig_buffers))()
    for index, row in enumerate(accepted["signatures"]):
        signatures[index].key_id[:] = bytes.fromhex(row["key_id"])
        signatures[index].signature = C.cast(sig_buffers[index], C.c_void_p)
        signatures[index].size = len(bytes.fromhex(row["signature"]))
    meta = api.metadata(accepted["metadata"])
    verified = api.own(api.t["accept"](owner, meta, signatures, len(signatures), accepted["at"]), 3)
    expected = {"role": api.t["verified_role"](verified), "version": api.t["verified_version"](verified),
                "content": data(api.t["verified_content"](verified)),
                "checkpoint": data(api.t["verified_checkpoint"](verified))}
    api.drop(owner)
    api.drop(meta)
    for item in sig_buffers:
        C.memset(item, 0, len(item))
    assert api.t["verified_role"](verified) == expected["role"] == 1
    assert api.t["verified_version"](verified) == expected["version"] == 1
    assert data(api.t["verified_content"](verified)) == expected["content"]
    assert data(api.t["verified_checkpoint"](verified)) == expected["checkpoint"]
    api.drop(verified)
    record("verified-result-outlives-authority-metadata-signatures")
    # Error display bytes also own their storage after error/authority destruction.
    owner = api.bootstrap(bytes.fromhex(root["root"]), bytes.fromhex(root["pin"]), root["at"])
    error = api.own(api.t["check_current"](owner, 1, buffer(bytes(32)),
                    buffer(bytes.fromhex(api.snapshot(owner)["checkpoint"])), 20), 255)
    text = api.own(api.t["error_display"](error), 6)
    api.drop(error)
    api.drop(owner)
    assert data(api.t["bytes"](text)) == b"PQ release rejected: NotCurrent"
    api.drop(text)
    record("error-display-outlives-error-and-authority")
    # No shared mutable owner. Eight native calls overlap under ordinary threads.
    def independent(index):
        local = Api(image, api.sha256)
        owner = local.bootstrap(bytes.fromhex(root["root"]), bytes.fromhex(root["pin"]), root["at"])
        try:
            result = local.operation(owner, accepted)
            assert "error" not in result["result"]
            return {"index": index, "result": result}
        finally:
            local.drop(owner)
            assert not local.live
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        concurrent_results = list(pool.map(independent, range(32)))
    assert len(concurrent_results) == 32 and all(row["result"] == concurrent_results[0]["result"] for row in concurrent_results)
    (out / "concurrent.json").write_text(json.dumps(concurrent_results, sort_keys=True) + "\n")
    record("independent-owner-concurrency", threads=8, authorities=32)
    # This is a real linked C caller; it provides typed fixture bytes and observes
    # public operations. No qualification code computes a release decision.
    blob = bytes.fromhex(root["root"])
    fixture = (struct.pack("<Q", len(blob)) + blob + bytes.fromhex(root["pin"]) + raw
               + b"".join(bytes.fromhex(row["key_id"]) + bytes.fromhex(row["signature"])
                          for row in accepted["signatures"])
               + expected["content"] + expected["checkpoint"])
    (out / "c-fixture.bin").write_bytes(fixture)
    c_source = r'''#include "pq_release_transition.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(trnm_pq_transition_signature)==48,"signature ABI");
int main(int argc,char **argv) {
  assert(argc==2);FILE *f=fopen(argv[1],"rb");assert(f);
  uint64_t length;assert(fread(&length,8,1,f)==1);assert(length<200000);
  unsigned char *root=malloc((size_t)length);assert(root);
  assert(fread(root,1,(size_t)length,f)==length);
  unsigned char pin[32],metadata[184],sigs[2][3309],content[32],checkpoint[32];
  trnm_pq_transition_signature rows[2];
  assert(fread(pin,1,32,f)==32);assert(fread(metadata,1,184,f)==184);
  for(unsigned i=0;i<2;i++){assert(fread(rows[i].key_id,1,32,f)==32);assert(fread(sigs[i],1,3309,f)==3309);rows[i].signature=sigs[i];rows[i].signature_size=3309;}
  assert(fread(content,1,32,f)==32);assert(fread(checkpoint,1,32,f)==32);assert(fgetc(f)==EOF);assert(fclose(f)==0);
  trnm_pq_release_result r=trnm_pq_release_root_from_rlr1(root,length);assert(!r.status&&r.value);
  trnm_pq_transition_result a=trnm_pq_transition_bootstrap_pinned(r.value,pin,10);assert(!a.status&&trnm_pq_transition_kind(a.value)==1);
  assert(!trnm_pq_release_drop(r.value));free(root);memset(pin,0,32);
  trnm_pq_transition_result m=trnm_pq_transition_metadata_from_rlm1(metadata,184);assert(!m.status&&trnm_pq_transition_kind(m.value)==2);memset(metadata,0,184);
  trnm_pq_transition_result v=trnm_pq_transition_accept(a.value,m.value,rows,2,20);assert(!v.status&&trnm_pq_transition_kind(v.value)==3);
  assert(trnm_pq_transition_authority_role_version(a.value,1)==1);
  trnm_pq_transition_result current=trnm_pq_transition_check_current(a.value,1,content,checkpoint,20);assert(!current.status&&trnm_pq_transition_kind(current.value)==5);assert(!trnm_pq_transition_drop(current.value));
  assert(!trnm_pq_transition_drop(a.value));assert(!trnm_pq_transition_drop(m.value));memset(sigs,0,sizeof(sigs));
  assert(trnm_pq_transition_verified_role(v.value)==1&&trnm_pq_transition_verified_version(v.value)==1);
  trnm_pq_transition_view cv=trnm_pq_transition_verified_content(v.value),cp=trnm_pq_transition_verified_checkpoint(v.value);
  assert(cv.size==32&&cp.size==32&&!memcmp(cv.data,content,32)&&!memcmp(cp.data,checkpoint,32));
  assert(!trnm_pq_transition_drop(v.value));puts("C ownership PASS");return 0;
}
'''
    (out / "caller.c").write_text(c_source)
    (out / "caller.cpp").write_text('#include "pq_release_transition.h"\nstatic_assert(sizeof(trnm_pq_transition_signature)==48);\n')
    stages = []
    include = ROOT / "hia/platform/pq_release_transition"
    for label, command in (
        ("c-compile", ["/usr/bin/gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                       "-I", include, out / "caller.c", Path(image).absolute(), "-o", out / "caller"]),
        ("c-execute", [out / "caller", out / "c-fixture.bin"]),
        ("cxx-header", ["/usr/bin/g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-I", include, "-fsyntax-only", out / "caller.cpp"]),
    ):
        command = list(map(str, command))
        result = subprocess.run(command, capture_output=True, timeout=30)
        (out / (label + ".stdout.raw")).write_bytes(result.stdout)
        (out / (label + ".stderr.raw")).write_bytes(result.stderr)
        stages.append({"label": label, "argv": command, "returncode": result.returncode})
        assert result.returncode == 0, (label, result.stderr)
    record("ordinary-c11-caller-with-independent-result")
    record("ordinary-cxx17-header")
    loader_command = [sys.executable, "-B", "-c", r'''
from pathlib import Path
from hia.platform.pq_release_transition.qualification.api import Api, load_image
import sys
emitter = load_image(Path(sys.argv[1]).read_bytes(), "transition-emitter-first")
assert hasattr(emitter, "f0")
owner = Api(sys.argv[2])
assert emitter._handle != owner.library._handle
assert owner.t["kind"](None) == 0
assert Api(sys.argv[2]).library._handle == owner.library._handle
print("distinct sealed image loader PASS")
''', str(Path(image).parent / "transition-emitter.so"), str(image)]
    loader = subprocess.run(loader_command, cwd=ROOT, capture_output=True, timeout=30)
    (out / "distinct-loader.stdout.raw").write_bytes(loader.stdout)
    (out / "distinct-loader.stderr.raw").write_bytes(loader.stderr)
    assert loader.returncode == 0, loader.stderr
    stages.append({"label": "distinct-loader", "argv": loader_command, "returncode": loader.returncode})
    record("distinct-sealed-images-never-alias-reused-descriptor-names")
    assert not api.live
    assert hashlib.sha256(Path(image).read_bytes()).hexdigest() == api.sha256
    report = {"status": "PASS", "rows": rows, "stages": stages, "controls": len(rows),
              "image_sha256": api.sha256, "owned_handles_remaining": 0, "runtime_fault_injection": False}
    (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("image", "corpus", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.image, args.corpus, args.output), sort_keys=True))
