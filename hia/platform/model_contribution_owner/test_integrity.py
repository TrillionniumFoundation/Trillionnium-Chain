"""Source, boundary and immutable-data adversarial controls for contribution."""
from __future__ import annotations
import ast,copy,json,re,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from hia.tools.toolchain import pinned_toolchain
pinned_toolchain()
from hia.platform.execution_state.build import declarations,identity
from hia.platform.model_evidence_admission_owner.authoring.static_policy import unpack
from . import build
from .authoring.generate import kernel,controller,function
from .authoring.emitter import generate as emitter
from .authoring.literal_values import templates,compose,HEADER_BASE,HEADER_END
from .authoring.layouts import layout,value,canonical_schedule,DEVELOPMENT_ROSTER
from .rust_oracle import complete_fragment,FRAGMENT_START,FRAGMENT_END

class ContributionIntegrityTests(unittest.TestCase):
    def test_exact_complete_original_boundary_and_order(self):
        source=(build.REPOSITORY/"trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs").read_bytes()
        fragment=complete_fragment(source)
        start=source.index(FRAGMENT_START)+len(FRAGMENT_START)
        end=source.index(FRAGMENT_END,start)
        self.assertEqual(fragment,source[start:end])
        anchors=(b's.scan("contribution:")',b"crate::model_evolution_v5::admit(",
                 b"crate::model_evidence_v3::admit(",b"evaluation_exclusions(&mut s, cfg)",
                 b"public_evaluation::freeze(",b"pin_evaluators(&mut s, &mut contribution, cfg)",
                 b"s.put(key, contribution);")
        self.assertEqual([fragment.index(x) for x in anchors],sorted(fragment.index(x) for x in anchors))
        a,b=anchors[4:6]
        swapped=source.replace(a,b"UNIQUE_TEMP_BOUNDARY").replace(b,a).replace(b"UNIQUE_TEMP_BOUNDARY",b)
        variants=[source+FRAGMENT_START,swapped,source.replace(a,b"invalid_freeze("),
                  source.replace(anchors[-1],b"s.put(other, contribution);"),
                  source.replace(b"            p.pos = p.bytes.len();\n",b"            p.pos = 0;\n")]
        for changed in variants:
            with self.assertRaises((ValueError,RuntimeError)):complete_fragment(changed)
        self.assertTrue(fragment.endswith(b"            p.pos = p.bytes.len();\n"))

    def test_all_runtime_graphs_regenerate_and_changed_valid_core_refuses(self):
        from hepta.hia_agent_assembly import assemble_program
        old=build.REPOSITORY/"hia/platform/model_evidence_admission_owner"
        compute,compute_proof=kernel((old/"root.hepta").read_bytes(),(old/"kernel.hepta").read_bytes(),build.REPOSITORY)
        control,control_proof=controller((old/"controller.hepta").read_bytes(),build.REPOSITORY)
        from hia.platform.model_evidence_admission_owner.authoring.layouts import layout as prior_layout
        selected=control_proof["source"].decode()
        begin=function(selected,"mc_begin")
        guard="    obj = eo_find(heap, ev_r(wire, 16, 8))\n    if obj == 0:\n        return eo_reply(wire, out, heap, 65, 0, 0)\n"
        self.assertIn(guard,begin)
        self.assertLess(begin.index(guard),begin.index("return mc_allocate("))
        initial=function((build.REPOSITORY/"hia/platform/model_candidate_owner/authoring/controller_source.py").read_text(),"mc_candidate")
        self.assertIn("if ev_g(heap, 0) == 0:\n        fill(heap, 0, 4096, 0)",initial)
        self.assertLess(initial.index("fill(heap, 0, 4096, 0)"),initial.index("return mc_begin("))
        self.assertEqual(control_proof["retained_functions"]["mc_candidate"],
                         identity(declarations((old/"controller.hepta").read_bytes())["mc_candidate"]))
        source,literal,adapter=emitter(
            (build.REPOSITORY/"hia/platform/execution_state/linux_emitter.hepta").read_bytes(),
            len(prior_layout(build.REPOSITORY)["compressed"]),len(compute_proof["compressed_table"]),
            len(control_proof["literal_table"]))
        generated={"owner":(old/"owner.hepta").read_bytes(),"compute":compute,"controller":control,"emitter":source}
        self.assertEqual(set(generated),set(build.RUNTIME_SOURCES))
        for name,raw in generated.items():
            self.assertEqual(build.runtime_source(name,raw),raw)
            program=assemble_program(raw).as_dict()
            self.assertLessEqual(len(program["functions"]),128)
            self.assertLessEqual(sum(len(b["ops"]) for f in program["functions"] for b in f["blocks"]),8192)
            match=re.search(rb'("value"\s*:\s*)([0-9]+)',raw);self.assertIsNotNone(match)
            at=match.end(2)-1
            changed=raw[:at]+(b"0" if raw[at:at+1]==b"1" else b"1")+raw[at+1:]
            assemble_program(changed)
            with self.assertRaises(ValueError):build.runtime_source(name,changed)
        self.assertEqual(len(literal),4096)
        self.assertEqual(adapter["value_template_header_range"],[1024,3672])
        self.assertLess(1600+adapter["main_stub_bytes"],2000)
        self.assertLess(2000+adapter["kernel_stub_bytes"],4096)
        self.assertTrue(adapter["original_syscall_body_except_root_call_unchanged"])
        self.assertEqual(adapter["root_output_span_bytes"],32)
        self.assertEqual(adapter["root_minimum_output_bytes"],32)
        self.assertEqual(literal[2037:2041],bytes.fromhex("48 83 f9 20"))
        self.assertEqual(literal[2041:2043],bytes.fromhex("0f 82"))
        self.assertEqual(literal[2047:2052],bytes.fromhex("b9 20 00 00 00"))
        for sizes in ((0,1,2648),(20001,1,2648),(1,20001,2648),(1,1,2647)):
            with self.assertRaises(ValueError):
                emitter((build.REPOSITORY/"hia/platform/execution_state/linux_emitter.hepta").read_bytes(),*sizes)

    def test_private_literals_bind_exact_original_fill_and_dynamic_order(self):
        old=(build.REPOSITORY/"hia/platform/model_evidence_admission_owner/controller.hepta").read_bytes()
        table,source,rows=templates();result,proof=compose(old)
        self.assertEqual((HEADER_BASE,HEADER_END,len(table)),(1024,3672,2648))
        self.assertEqual(proof["table"],table)
        self.assertEqual(proof["table_identity"],identity(table))
        self.assertTrue(proof["flat_value_proof"]["original_templates_regenerated_byte_identical"])
        parsed={n.name:n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
        position=1024
        for row in rows:
            text=ast.get_source_segment(source,parsed[row["function"]])
            self.assertEqual(row["immutable_header_offset"],position)
            self.assertIn("if target < 4096:\n        return 103",text)
            fill=text.index(row["original_fill"])
            copy_at=text.index("ev_move(heap, target, ")
            dynamic=[text.index(line,copy_at) for line in row["exact_dynamic_operations"]]
            self.assertLess(fill,copy_at);self.assertEqual(dynamic,sorted(dynamic))
            position+=row["extent"]
        self.assertEqual(position,HEADER_END)
        self.assertNotIn("mco_flat_descriptors",declarations(result))
        bodies=declarations(old)
        for row in rows:
            body=bodies[row["function"]]
            match=re.search(rb'("value"\s*:\s*)([0-9]+)',body);self.assertIsNotNone(match)
            at=match.end(2)-1
            changed=body[:at]+(b"0" if body[at:at+1]==b"1" else b"1")+body[at+1:]
            with self.assertRaises(ValueError):compose(old.replace(body,changed))

    def test_source_policy_tables_and_decoder_domains(self):
        p=layout(build.REPOSITORY)
        self.assertEqual(unpack(p["compressed"],len(p["raw"])),p["raw"])
        self.assertLessEqual(4096+len(p["compressed"]),24576)
        self.assertLessEqual(24576+len(p["raw"]),81920)
        self.assertEqual(p["development_roster"],list(DEVELOPMENT_ROSTER))
        self.assertEqual([r["name"] for r in p["rows"]],["plan","contribution","plan","contribution"])
        self.assertTrue(all(row["bytes"]<=8192 and row["maximum_json"]<=8192 for row in p["rows"]))
        self.assertFalse(p["caller_roster_or_policy"])
        for raw,size in ((b"\xff\0\0",1),(b"\x7f",128),(b"\0x",0),(b"",1)):
            with self.assertRaises(ValueError):unpack(raw,size)
        for record in ({"x":-1},{"x":0.5},{"x":"bad\nstring"},{"x":"quote\""}):
            with self.assertRaises((ValueError,TypeError)):value(record)
        with tempfile.TemporaryDirectory(prefix="trnm-contribution-policy-negative-") as temporary:
            root=Path(temporary)
            for name in p["source_inputs"]:
                dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes((build.REPOSITORY/name).read_bytes())
            params=root/"config/pon/devnet-v1.json";raw=params.read_bytes();data=json.loads(raw)
            for key in ("candidate_round_blocks","max_evidence_score"):
                bad=copy.deepcopy(data);bad[key]+=1;params.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):layout(root)
                params.write_bytes(raw)
            src=root/"config/pon/model-evidence-v3.json";bad=json.loads(src.read_bytes())
            bad["sources"][0]["author"]="00"*32;src.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):layout(root)

    def test_complete_inventory_rejects_omitted_extra_and_symbolic_inputs(self):
        captured=build.source_capture()
        self.assertEqual(len(captured),25)
        self.assertEqual(len(build.extra_capture()),4)
        with tempfile.TemporaryDirectory(prefix="trnm-contribution-source-negative-") as temporary:
            root=Path(temporary)
            for name in build.REQUIRED:
                dest=root/build.OWNED/name;dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes((build.REPOSITORY/build.OWNED/name).read_bytes())
            with patch.object(build,"REPOSITORY",root):
                self.assertEqual(build.source_capture(),captured)
                unknown=root/build.OWNED/"unbound-helper.py";unknown.write_text("unbound=True\n")
                with self.assertRaises(ValueError):build.source_capture()
                unknown.unlink()
                path=root/build.OWNED/"native_io.py";saved=path.read_bytes();path.unlink()
                with self.assertRaises(ValueError):build.source_capture()
                path.write_bytes(saved)
                link=root/build.OWNED/"linked-helper";link.symlink_to(path)
                with self.assertRaises(ValueError):build.source_capture()
