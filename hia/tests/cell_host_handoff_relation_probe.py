"""Actual old CPV4 host binding with a private exact native relation splice."""
from hashlib import sha256
from pathlib import Path
import os
import sys

from hia.tests import cell_host_handoff_descriptor_probe as descriptor
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, run

SOURCE = ROOT / "hia/src/data_availability/cell_host_handoff_relation.hepta"
WORKER = Path(__file__).with_name("cell_host_handoff_relation_worker.py")
RUST = Path(__file__).with_name("rust_da_cell_host_handoff_relation_probe.rs")
KEY = "TRNM_TEST_CHB1_RELATION_IMAGE"
SITE = (
    (b"""            self.content == content.commitment()
                && self.content == current.content
                && self.version == version.commitment()
                && self.model_closure == version.model().closure().id()
                && self.environment_closure == version.environment().id()
                && self.model_generation == version.model().closure().selected_generation()
                && self.environment_generation == version.environment().selected_generation(),""",
     b"""                hia_host_relation(self, 1, &[
                    &content.commitment(), &current.content, &version.commitment(),
                    &version.model().closure().id(), &version.environment().id(),
                    &version.model().closure().selected_generation().to_be_bytes(),
                    &version.environment().selected_generation().to_be_bytes(),
                ])?"""),
    (b"""            self.worker_context.family == model_context.family
                && self.worker_context.base == model_context.base
                && self.worker_context.parent == model_context.parent
                && self.worker_context.tokenizer == model_context.tokenizer
                && self.worker_context.layout == model_context.layout
                && model_context.runtime == self.environment_closure,""",
     b"""                hia_host_relation(self, 2, &[
                    &[model_context.family.len() as u8], model_context.family.as_bytes(),
                    &model_context.base, &model_context.parent, &model_context.tokenizer,
                    &model_context.layout, &model_context.runtime,
                ])?"""),
    (b"            worker.payload_sha256() == self.worker_context.runtime,",
     b"                hia_host_relation(self, 3, &[&worker.payload_sha256()])?"),
    (b"            snapshot.payload_sha256() == self.runtime_snapshot_sha256,",
     b"                hia_host_relation(self, 4, &[&snapshot.payload_sha256()])?"),
)
ANCHOR = b"    current.authority.sequence += 1;\n"
MORE = b"""    for (changed, reason) in hia_actual_cpv4_changed_relations(&value) {
        assert!(matches!(
            changed.bind_authenticated(
                changed.commitment().unwrap(), &authorization, &current,
                (&model_bundle, &environment_bundle), end,
            ),
            Err(CellErrorV1::Invalid(observed)) if observed == reason
        ));
    }
"""
MORE_HELPER = b"""
fn hia_actual_cpv4_changed_relations(value: &CellHostHandoffDescriptorV1)
    -> Vec<(CellHostHandoffDescriptorV1,&'static str)>
{
    let mut cases = Vec::new();
    for i in 0..10 {
        let mut changed = value.clone();
        match i {
            0 => changed.content[0] ^= 1,
            1 => changed.version[0] ^= 1,
            2 => changed.model_closure[0] ^= 1,
            3 => changed.environment_closure[0] ^= 1,
            4 => changed.model_generation += 1,
            5 => changed.worker_context.family.push('x'),
            6 => changed.worker_context.base[0] ^= 1,
            7 => changed.worker_context.parent[0] ^= 1,
            8 => changed.worker_context.tokenizer[0] ^= 1,
            _ => changed.worker_context.layout[0] ^= 1,
        }
        cases.push((changed, if i < 5 { "host handoff complete version pins" }
                            else { "host handoff distinct context bindings" }));
    }
    cases
}
"""


def instrument(root):
    raw = (root / descriptor.MODULE).read_bytes()
    if sha256(raw).hexdigest() != "6a3e976808c1045d5a3056e9ab264720b9c2cdbe8144cf85ce0f47e477ff7a19":
        raise ValueError("changed frozen actual CHB1 owner")
    updated = raw
    for before, after in SITE:
        if raw.count(before) != 1:
            raise ValueError("changed exact original CHB1 relation")
        original = before[:-1]
        replacement = (b"            {\n"
                       b"                #[cfg(test)]\n"
                       b'                let matched = if std::env::var_os("TRNM_TEST_CHB1_RELATION_IMAGE").is_some() {\n'
                       + after + b"\n                } else {\n" + original +
                       b"\n                };\n"
                       b"                #[cfg(not(test))]\n"
                       b"                let matched = {\n" + original +
                       b"\n                };\n"
                       b"                matched\n"
                       b"            },")
        updated = updated.replace(before,replacement)
        if updated.count(replacement)!=1 or updated.replace(replacement,before).count(before)!=1:
            raise ValueError("unrestorable phase substitution")
    return updated + RUST.read_bytes()


def original_fixture(tests):
    if tests.count(ANCHOR)!=1:
        raise ValueError("changed genuine old CPV4 and held sealed test")
    result = tests.replace(ANCHOR,MORE+ANCHOR)
    if result.replace(MORE+ANCHOR,ANCHOR) != tests:
        raise ValueError("changed unrelated original CHB1 fixture")
    return result + MORE_HELPER


def wire_controls():
    # Synthetic input shape controls are separate from the actual signed owner.
    family = b"F"
    context = b"".join(bytes([n])*32 for n in (1,2,3,4,5))
    model = b"\x19"*32
    environment = b"\x20"*32
    content = b"\x21"*64
    version = b"\x22"*64
    model_generation = (5).to_bytes(8,"big")
    env_generation = (8).to_bytes(8,"big")
    snapshot = b"\x23"*32
    wire = (b"CHB1"+b"\x24"*32+(9).to_bytes(8,"big")+content+version+model+environment+
            model_generation+env_generation+bytes([len(family)])+family+context+
            b"\0\1x\0\1y"+snapshot)
    assert len(wire)==452
    suffix = (content+content+version+model+environment+model_generation+env_generation,
              bytes([len(family)])+family+context[:128]+environment, context[128:], snapshot)
    frame = lambda tag,row: bytes([tag])+len(wire).to_bytes(2,"big")+wire+row
    checks = [(frame(tag,row),0) for tag,row in enumerate(suffix,1)]
    for tag,row in enumerate(suffix,1):
        for index,byte in enumerate(row):
            changed = row[:index]+bytes([byte^1])+row[index+1:]
            checks.append((frame(tag,changed),1 if (tag,index)!=(2,0) else 2))
        checks.extend([(frame(tag,row)[:-1],2),(frame(tag,row)+b"x",2)])
    controls = [b"", frame(0,suffix[0]), frame(5,suffix[3]), b"\x01\xff\xff"+wire+suffix[0]]
    return checks+[(value,2) for value in controls]


def verify(test, root, binary):
    env = {key:value for key,value in os.environ.items() if not key.startswith("TRNM_TEST_CHB1_RELATION_")}
    cmd = [binary,"--exact",descriptor.CASE+descriptor.ORIGINAL[1],"--nocapture","--test-threads=1"]
    old = run(cmd,cwd=root,env=env,timeout=45)
    test.assertIn(b"1 passed; 0 failed",old.stdout)
    test.assertEqual(old.stderr,b"")
    marker = b"HIA_CHB1_RELATION "
    test.assertNotIn(marker,old.stdout)
    pass_1 = [(1,1)]
    pass_2 = pass_1+[(2,1)]
    pass_3 = pass_2+[(3,1)]
    expected = (pass_3+[(4,1)] + pass_2*2 + pass_2+[(3,0)] + pass_3+[(4,0)]
                + [(1,0)]*6 + (pass_1+[(2,0)])*5)
    controls = wire_controls()
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset({"f0"}))
            requests = [("f0",(raw,b"output",b"scratch")) for raw,_ in controls]
            for result,(_,want),(_,arguments) in zip(native.call_many(requests,timeout=20),
                                                        controls,requests,strict=True):
                result.require_returned()
                test.assertEqual((result.value,tuple(result.arguments)),(want,arguments))
            report = run(cmd,cwd=root,env={**env,KEY:str(native.library),
                "TRNM_TEST_CHB1_RELATION_PYTHON":sys.executable,
                "TRNM_TEST_CHB1_RELATION_WORKER":str(WORKER),
                "TRNM_TEST_CHB1_RELATION_SHA":native.artifact_sha256},timeout=45)
            test.assertIn(b"1 passed; 0 failed",report.stdout)
            test.assertEqual(report.stderr,b"")
            trace = [tuple(map(int,line.split(marker,1)[1].split())) for line in report.stdout.splitlines()
                     if marker in line]
            test.assertEqual(trace,expected)
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    return {"original_host_chb1_actual_phased_relations_per_stock":len(expected),
            "native_host_chb1_fixed_frame_controls_per_stock":len(controls)}
