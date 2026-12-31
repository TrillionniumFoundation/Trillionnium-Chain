#!/usr/bin/env python3
"""Bound archive, source bytes, native ELF, hosted tuple and workflow controls."""
import json, os, pathlib, tempfile, unittest
from unittest import mock
import hia_request_status_scalar_native_arm_replay as g

class RequestStatusScalarNativeArmControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs=g.regular(g.ROOT,g.EVIDENCE+"/observation.json")
        cls.arc=g.regular(g.ROOT,g.EVIDENCE+"/artifacts.tar.xz")
        cls.metadata,cls.members=g.verify_archive(cls.obs,cls.arc)

    def test_exact_archive_roster_scalar_and_mixed_hold(self):
        self.assertEqual(len(self.members),28)
        self.assertEqual(len(g.SOURCE_PINS),17)
        self.assertEqual(len(g.ORIGINAL_PINS),91)
        self.assertEqual(g.ident(self.members["aarch64.o"])["sha256"],g.OBJECT_SHA)
        self.assertFalse(self.metadata["physical_arm64_qualified"])
        self.assertFalse(self.metadata["full_request_status_byte_abi_qualified"])
        self.assertFalse(self.metadata["production_activation"])

    def test_exact_public_and_boundary_value_streams_and_mutations(self):
        original=self.members["aarch64/original-output.txt"]
        valid=self.members["aarch64/valid-pairs.output.bin"]
        boundary=self.members["aarch64/scalar-boundary-pairs.output.bin"]
        actual=g.verify_values(original,valid,boundary,self.members)
        self.assertEqual((actual["original_public_pairs"],actual["scalar_boundary_pairs"]),(49,69696))
        for o,v,b in ((original+b"\n",valid,boundary),(original,valid[:-1],boundary),(original,valid,boundary[:-1])):
            with self.assertRaises(ValueError):g.verify_values(o,v,b,self.members)

    def test_archive_and_observation_mutations_refuse(self):
        for o,a in ((self.obs+b"\n",self.arc),(self.obs,self.arc[:-1]),(self.obs,self.arc[:-1]+bytes([self.arc[-1]^1]))):
            with self.assertRaises(ValueError):g.verify_archive(o,a)

    def test_native_elf_kind_machine_refusal(self):
        b=self.members["aarch64.o"];g.elf_machine(b,1,183)
        for raw in (self.members["x86_64.o"],b[:16]+b"\x02\x00"+b[18:],b[:4]+b"\x01"+b[5:]):
            with self.assertRaises(ValueError):g.elf_machine(raw,1,183)

    def test_noncanonical_symlink_and_hardlink_refuse(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);f=root/"valid";f.write_bytes(b"a")
            self.assertEqual(g.regular(root,"valid"),b"a")
            (root/"link").symlink_to(f)
            for path in ("link","../valid","/valid","./valid"):
                with self.assertRaises(ValueError):g.regular(root,path)
            (root/"hard").hardlink_to(f)
            with self.assertRaises(ValueError):g.regular(root,"valid")

    def test_exact_push_and_physical_runner_tuple_refusal(self):
        head="a"*40
        with tempfile.TemporaryDirectory() as t:
            e=pathlib.Path(t)/"event";event={"ref":g.BRANCH,"after":head,"repository":{"full_name":g.REPO},"forced":False};e.write_text(json.dumps(event))
            env={"GITHUB_EVENT_NAME":"push","GITHUB_REPOSITORY":g.REPO,"GITHUB_REF":g.BRANCH,"GITHUB_SHA":head,"RUNNER_OS":"Linux","RUNNER_ARCH":"ARM64","GITHUB_EVENT_PATH":str(e)}
            with mock.patch.object(g.platform,"system",return_value="Linux"),mock.patch.object(g.platform,"machine",return_value="aarch64"),mock.patch.object(g,"git",side_effect=[head,""]):
                g.hosted_binding(g.ROOT,head,env)
            for k,v in (("RUNNER_ARCH","X64"),("GITHUB_EVENT_NAME","pull_request"),("GITHUB_REF","refs/heads/main"),("GITHUB_SHA","b"*40)):
                with self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env|{k:v})
            with mock.patch.object(g.platform,"machine",return_value="x86_64"),self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env)
            e.write_text(json.dumps(event|{"forced":True}))
            with mock.patch.object(g.platform,"system",return_value="Linux"),mock.patch.object(g.platform,"machine",return_value="aarch64"),self.assertRaises(ValueError):g.hosted_binding(g.ROOT,head,env)

    def test_exact_current_and_historical_source_binding_mutations_refuse(self):
        head=g.git(g.ROOT,"rev-parse","HEAD")
        g.verify_source(g.ROOT,head)
        original=g.regular
        for rel in ("trillionnium/Cargo.lock","hia/components.json",
                    "hia/src/types/request_status.hepta",
                    g.EVIDENCE+"/artifacts.tar.xz"):
            def mutate(root,path,limit=4<<20):
                raw=original(root,path,limit)
                return raw+b"\n" if path==rel else raw
            with self.subTest(rel=rel),mock.patch.object(g,"regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_source(g.ROOT,head)
        with self.assertRaises(ValueError):g.verify_source(g.ROOT,"0"*40)
        git=g.git
        def historical(root,*args,**kwargs):
            if args==("rev-parse",g.SOURCE_PARENT+":trillionnium/Cargo.lock"):
                return "0"*40
            return git(root,*args,**kwargs)
        with mock.patch.object(g,"git",side_effect=historical),self.assertRaises(ValueError):
            g.verify_source(g.ROOT,head)

    def test_actual_historical_91_source_pins_and_mutations(self):
        old=pathlib.Path(os.environ["HIA_REQUEST_STATUS_HISTORICAL_ROOT"]).resolve(strict=True)
        g.verify_original_source(old)
        real=g.regular
        for rel in ("trillionnium/Cargo.lock","trillionnium/crates/trnm-types/Cargo.toml"):
            def mutate(root,path,limit=4<<20):
                b=real(root,path,limit)
                return b+b"\n" if root==old and path==rel else b
            with self.subTest(rel=rel),mock.patch.object(g,"regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_original_source(old)

    def test_exact_original_link_graph_uses_serde_not_serde_json(self):
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t);target=root/"target";target.mkdir();lib=target/"libtrnm_types.rlib";lib.write_bytes(b"fixture")
            old=root/"old"
            types={"reason":"compiler-artifact","target":{"name":"trnm_types","kind":["lib"]},"fresh":False,"manifest_path":str(old/"trillionnium/crates/trnm-types/Cargo.toml"),"features":["default"],"filenames":[str(lib)]}
            serde={"reason":"compiler-artifact","target":{"name":"serde","kind":["lib"]},"fresh":False,"package_id":"registry+https://github.com/rust-lang/crates.io-index#serde@1.0.229","features":["default","derive","serde_derive","std"]}
            end={"reason":"build-finished","success":True}
            self.assertEqual(g.verify_locked_original_build_graph([types,serde,end],old,target),lib)
            extra={"reason":"compiler-artifact","target":{"name":"serde_json","kind":["lib"]},"fresh":False,"package_id":"registry+https://github.com/rust-lang/crates.io-index#serde_json@1.0.157"}
            with self.assertRaises(ValueError):g.verify_locked_original_build_graph([types,serde,extra,end],old,target)
            with self.assertRaises(ValueError):g.verify_locked_original_build_graph([types,serde|{"features":["default"]},end],old,target)

    def test_workflow_is_branch_scoped_read_only_native_arm_and_sanitized_output(self):
        raw=(g.ROOT/".github/workflows/hia-request-status-scalar-native-arm-replay.yml").read_text()
        self.assertIn("push:\n    branches: [feature/chain-hia-native]",raw)
        self.assertNotIn("pull_request:",raw)
        self.assertIn("contents: read",raw)
        self.assertIn("runs-on: ubuntu-24.04-arm",raw)
        self.assertIn('test "$(uname -sm)" = "Linux aarch64"',raw)
        self.assertIn("actions/checkout@11d5960a326750d5838078e36cf38b85af677262",raw)
        self.assertIn("actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",raw)
        self.assertIn("persist-credentials: false",raw)
        self.assertIn("rustup toolchain install 1.95.0 --profile minimal",raw)
        self.assertIn("--mode hosted-arm64",raw)
        self.assertNotIn("qemu",raw.lower())
        self.assertNotIn("sudo",raw)
        self.assertEqual(raw.count("path: ${{ runner.temp }}/hia-request-status-scalar-arm64/report.json"),1)
        self.assertIn("cancel-in-progress: false",raw)

    def test_registry_history_preserves_exact_767_entries(self):
        raw = g.regular(g.ROOT, "hia/components.json")
        historical = g.checked_registry_history(raw)
        self.assertEqual(g.ident(historical) | {"git_blob": g.blob(historical)},
                         g.SOURCE_PINS["hia/components.json"])
        self.assertEqual(len(g.strict_json(historical)["includes"]), 767)
        self.assertEqual(g.checked_registry_history(historical), historical)

    def test_registry_drift_order_duplicates_and_original_anchor_refuse(self):
        raw = g.regular(g.ROOT, "hia/components.json")
        historical = g.checked_registry_history(raw)
        known = {name for _, additions in g.COMPONENTS_CURRENT_VERSIONS for name in additions}
        variants = [raw + b"\n", raw[:-1],
                    (json.dumps(g.strict_json(raw), sort_keys=True, indent=2) + "\n").encode(),
                    raw.replace(b'"includes": {', b'"includes": {}, "includes": {', 1)]
        changed = g.strict_json(raw)
        changed["includes"]["platform/unreviewed_component/entry.hepta"] = []
        variants.append((json.dumps(changed, indent=2) + "\n").encode())
        changed = g.strict_json(raw)
        retained = next(name for name in changed["includes"] if name not in known)
        changed["includes"][retained] = [{"source": "src/unreviewed.hepta", "functions": ["unknown"]}]
        variants.append((json.dumps(changed, indent=2) + "\n").encode())
        for name in known & set(g.strict_json(raw)["includes"]):
            changed = g.strict_json(raw)
            del changed["includes"][name]
            variants.append((json.dumps(changed, indent=2) + "\n").encode())
            changed = g.strict_json(raw)
            changed["includes"][name] = [{"source": "src/unreviewed.hepta", "functions": ["unknown"]}]
            variants.append((json.dumps(changed, indent=2) + "\n").encode())
        for value in variants:
            self.assertNotEqual(value, raw)
            if value == historical:
                self.assertEqual(g.checked_registry_history(value), historical)
                continue
            with self.subTest(identity=g.ident(value)), self.assertRaises(ValueError):
                g.checked_registry_history(value)
        with mock.patch.dict(g.SOURCE_PINS, {"hia/components.json":
                g.COMPONENTS_HISTORY_PIN | {"sha256": "0" * 64}}):
            with self.assertRaisesRegex(ValueError, "historical components pin changed"):
                g.checked_registry_history(raw)

if __name__=="__main__":unittest.main()
