"""Native trusted context ordering against the retained original public reader."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_committee_header_order import canonical
from hia.tests.test_release_finality_load_order import LIMIT, PROFILE, frame
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_context_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_context_order_reference.rs"
SCRATCH = 17088


def corpus(keys):
    b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
    original_context = json.loads(c)
    original_committee = json.loads(m)
    rows = []

    def context(**fields):
        return canonical({**original_context, **fields})

    def add(label, c_bytes, status=None, bundle=b, committee=m):
        rows.append((label, frame(bundle, committee, c_bytes), status))

    add("unchanged public valid", c, 0)
    add("context success does not accept bundle Shape", c, 0, bundle=b"{}")
    for i, document in enumerate((b"[]", b"{}", b"null", b"false", b'"wrong"')):
        add(f"context shape class {i}", document, 25)
    for field in original_context:
        rest = {k: v for k, v in original_context.items() if k != field}
        add(f"missing {field}", canonical(rest), 25)
        add(f"renamed {field}", canonical({**rest, field+"_": original_context[field]}), 25)
    add("context load precedes committee failure", b"null ", 24, committee=b"{}")
    add("committee shape precedes context shape", b"{}", 25, committee=b"{}")
    add("committee valid members first", b"{}", 17,
        committee=canonical({**original_committee, "members": [None]+keys}))
    add("committee key refusal precedes invalid context digest", context(genesis="bad"), 17,
        committee=canonical({**original_committee, "members": ["00"*32, "bad"]}))
    add("bundle load precedes context profile", context(profile=0), 24, bundle=b"{")
    add("bundle canonical wrong shape is after context", context(profile=0), 18, bundle=b"{}")

    bad_genesis = "ab"*32
    bad_committee = "bc"*32
    for i, value in enumerate((None, [], 0, "", "trnm-release-finality-v3",
                               "trnm-release-finality-v2x", "trnm-release-finality-v",
                               "trnm-release-finality-v20")):
        add(f"profile before later errors {i}", context(profile=value, genesis="?",
            epoch=-1, committee="?", height=-1, parent="?", parent_model="?"), 18)
    for i, value in enumerate((None, [], 0, "", "A"*64, "b"*63, "b"*65)):
        add(f"genesis digest before invalid epoch {i}", context(genesis=value, epoch=-1), 26)
        add(f"committee digest before invalid height {i}", context(committee=value, height=0), 26)
    add("genesis mismatch before epoch type", context(genesis=bad_genesis, epoch=True), 18)
    add("epoch mismatch before invalid committee digest", context(epoch=99, committee="?"), 18)
    add("committee mismatch before invalid height", context(committee=bad_committee, height=0), 18)
    for i, value in enumerate((None, False, -1, 1.0, 2**63, 2**64-1)):
        add(f"epoch integer before committee digest {i}", context(epoch=value, committee="?"), 16)
        add(f"height integer before parent digest {i}", context(height=value, parent="?"), 16)
    add("height minimum is 1", context(height=0, parent="?"), 16)
    add("height admits maximum", context(height=2**63-1), 0)
    add("height admits one without validating bundle context", context(height=1), 0)
    for i, value in enumerate((None, [], 0, "", "D"*64, "d"*63, "d"*65)):
        add(f"parent digest before parent-model {i}", context(parent=value, parent_model=None), 26)
        add(f"parent-model digest {i}", context(parent_model=value), 26)
    add("valid different parent and parent model", context(parent="3d"*32, parent_model="f0"*32), 0)
    add("genesis and epoch normalize neither", c.replace(b'"epoch":0', b'"epoch":-0'), 24)

    for count in (1, 3, 8, 22, 31, 32):
        altered = canonical({**original_committee, "members": keys[:count],
                             "fault_bound": 0, "quorum": count, "epoch": 2**63-1,
                             "genesis": "a3"*32})
        identity = hashlib.sha256(b"TRNM-RELEASE-FINALITY-V2\0" + altered).hexdigest()
        compatible = context(epoch=2**63-1, genesis="a3"*32, committee=identity)
        add(f"actual bound raw committee, {count} members", compatible, 0, committee=altered)
        add(f"old identity cannot bind committee, {count} members",
            context(epoch=2**63-1, genesis="a3"*32, committee=original_context["committee"]),
            18, committee=altered)
    max_document = b'"'+b'x'*(LIMIT-2)+b'"'
    wide = [
        ("large canonical bundle after context", frame(max_document,m,c), 0),
        ("large canonical context wrong shape", frame(b,m,max_document), 25),
        ("large context load before roster", frame(b,b"{}",b"x"*(LIMIT+1)), 23),
    ]
    return rows, wide


class ReleaseFinalityContextOrderTests(unittest.TestCase):
    def test_context_differential_and_original_public_precedence(self):
        inputs = SOURCE, REFERENCE, ORIGINAL, WORKSPACE, LOCK, FIXTURE, COMMITTEE, CONTEXT
        frozen = tuple(map(sha, inputs))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-context-order-") as folder:
            oracle, env, combined, deps = build_original(Path(folder), reference=REFERENCE)
            key_run = run([str(oracle), "--keys"], env=env, timeout=20)
            self.assertFalse(key_run.stderr)
            keys = sorted(key_run.stdout.splitlines())
            self.assertEqual(len(keys), 33)
            self.assertEqual(len(set(keys)), 33)
            small, wide = corpus(keys)
            response = run([str(oracle)], env=env, timeout=60,
                           stdin="".join(raw.hex()+"\n" for _,raw,_ in small+wide))
            self.assertFalse(response.stderr)
        expected = []
        for line in response.stdout.splitlines():
            stage, public, data = line.split()
            expected.append((int(stage),int(public),bytes.fromhex(data) if data != "-" else b""))
        self.assertEqual(len(expected), len(small)+len(wide))
        self.assertEqual({stage for stage,_,_ in expected},{0,16,17,18,23,24,25,26})
        self.assertEqual(expected[0][:2], (0,0))
        self.assertEqual(expected[1][:2], (0,25))
        for (label,_,code),(stage,_,_) in zip(small+wide,expected,strict=True):
            if code is not None:
                self.assertEqual(stage,code,label)

        output,scratch = b"O"*179,b"W"*(SCRATCH+19)
        for backend in ("direct","selfhost"):
            options = {"max_input_extent": PROFILE} if backend=="selfhost" else {}
            with NativeModule(SOURCE,byte_exports=("f0",),backend=backend,**options) as native:
                calls = []
                for start in range(0,len(small),8):
                    calls += native.call_many([("f0",[raw,output,scratch])
                                              for _,raw,_ in small[start:start+8]],timeout=60)
                cases = small
                if backend=="selfhost":
                    calls += [native.call("f0",[raw,output,scratch],timeout=60) for _,raw,_ in wide]
                    cases = small+wide
                self.assertEqual(len(calls),len(cases))
                for (label,raw,_),call,(stage,public,data) in zip(cases,calls,expected):
                    with self.subTest(backend=backend,label=label):
                        got = call.require_returned()
                        self.assertEqual(got.value,stage)
                        if stage:
                            self.assertEqual(got.value,public)
                        else:
                            self.assertEqual(len(data),168)
                        self.assertEqual(got.arguments[:2],[raw,data+output[len(data):]])
                        self.assertEqual(got.arguments[2][SCRATCH:],scratch[SCRATCH:])
                valid=small[0][1]
                for args,code in [
                    ([valid,output[:167],scratch],2),([valid,output,scratch[:SCRATCH-1]],3),
                    ([valid[:-1],output,scratch],1),([valid+b"x",output,scratch],1),
                    ([valid[:24]+struct.pack("<Q",(1<<64)-1)+valid[32:],output,scratch],1),
                ]:
                    got=native.call("f0",args).require_returned()
                    self.assertEqual((got.value,got.arguments),(code,args))
                print(json.dumps({"backend":backend,"artifact_sha256":native.artifact_sha256,
                                  "original_public_comparisons":len(calls),"abi_controls":5,
                                  "context_prefix_does_not_accept_certificate":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":deps},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__ == "__main__":
    unittest.main()
