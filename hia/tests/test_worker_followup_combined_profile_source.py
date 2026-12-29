"""Finite source-composition, registry and descriptor controls."""
from pathlib import Path
import ast
import copy
import hashlib
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[2]
HELPER = "hia/tools/worker_followup_combined_migration_v1.py"


def reader(root):
    path = Path(root) / HELPER
    before = path.stat()
    raw = path.read_bytes()
    if path.resolve(strict=True) != path or before.st_nlink != 1:
        raise ValueError("actual helper path required")
    m = types.ModuleType("_combined_registration_controls")
    m.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), m.__dict__)
    h, _ = m._reader(root)
    return h, m


class CombinedSourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h, cls.helper = reader(ROOT)
        cls.raw = (ROOT / cls.h.CONTRACT).read_bytes()
        cls.value = cls.h.validate_manifest(cls.raw)
        fixture = os.environ.get("TRNM_COMBINED_SOURCE_FIXTURE")
        if fixture:
            base = Path(fixture).resolve(strict=True)
            cls.bodies = {}
            for role in ("base", *cls.h.ROLE_ORDER):
                cls.bodies[role] = {}
                for name, rule in cls.value["source_rules"].items():
                    pin = rule["base"] if role == "base" else rule["parents"][role]
                    raw = (base / "files" / role / name).read_bytes() if pin else None
                    if pin:
                        cls.h.need(cls.h.identity(raw) == {k:pin[k] for k in ("bytes","sha256")}
                            and cls.h.object_id("blob",raw) == pin["git_blob"],
                            "complete captured fixture identity differs")
                    cls.bodies[role][name] = raw
        else:
            cls.bodies = cls.h.branch_bytes(ROOT, cls.value)

    def invalid(self, edit):
        value = copy.deepcopy(self.value)
        edit(value)
        with self.assertRaises((ValueError, KeyError, TypeError)):
            self.h.validate_structure(value)

    def test_complete_real_source_denominator(self):
        self.assertEqual(set(self.value["source_rules"]), set(self.h.SOURCE_NAMES))
        self.assertGreater(len(self.h.selected_bodies(self.value, self.bodies)), 200)
        for name in ("hia/tests/test_node_merged_rust_binding.py",
                     "hia/tests/test_subreaper_merged_rust_binding.py"):
            self.assertIn(name, self.h.SOURCE_NAMES)

    def test_missing_D_renderer_test_refused(self):
        self.invalid(lambda v: v["source_rules"].pop("hia/tests/test_subreaper_merged_rust_binding.py"))

    def test_missing_N_renderer_test_refused(self):
        self.invalid(lambda v: v["source_rules"].pop("hia/tests/test_node_merged_rust_binding.py"))

    def test_unknown_source_refused(self):
        self.invalid(lambda v: v["source_rules"].update({"unknown.py": {}}))

    def test_bool_byte_count_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[0]]["current"].update(bytes=True))

    def test_bool_mode_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[0]]["current"].update(mode=True))

    def test_executable_class_mismatch_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[0]]["current"].update(git_mode="100755"))

    def test_inherited_0600_is_exact(self):
        name = next(n for n,r in self.value["source_rules"].items()
                    if r["current"] is not None and r["current"]["mode"] == 0o600)
        self.invalid(lambda v: v["source_rules"][name]["current"].update(mode=0o644))

    def test_forged_historical_anchor_refused(self):
        self.invalid(lambda v: v["anchors"]["T"].update(commit="0"*40))

    def test_wrong_common_ancestor_refused(self):
        self.invalid(lambda v: v["common_ancestor"].update(commit="0"*40))

    def test_missing_actual_branch_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[0]]["parents"].pop("S"))

    def test_unknown_semantic_kind_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[1]].update(kind="SELF_CONSISTENT"))

    def test_changed_branch_denominator_refused(self):
        self.invalid(lambda v: v["source_rules"][self.h.CALLERS[1]].update(changed_roles=["T"]))

    def test_arbitrary_self_consistent_caller_pin_refused(self):
        value = copy.deepcopy(self.value)
        name = self.h.CALLERS[1]
        raw = self.h.compose_callers(self.bodies)[name] + b"// arbitrary\n"
        value["source_rules"][name]["current"].update(
            **self.h.identity(raw), git_blob=self.h.object_id("blob",raw))
        self.h.validate_structure(value)
        with self.assertRaises(ValueError):
            self.h.selected_bodies(value, self.bodies)

    def test_arbitrary_noncaller_pin_refused(self):
        name = "hia/tests/test_node_merged_rust_binding.py"
        self.invalid(lambda v: v["source_rules"][name]["current"].update(sha256="0"*64))

    def test_complete_three_caller_inverse(self):
        result = self.h.compose_callers(self.bodies)
        runtime = self.h.CALLERS[2]
        self.assertEqual(self.h.remove_subreaper_runtime(result[runtime]), self.bodies["T"][runtime])
        self.assertEqual(self.h.remove_bounded_runtime(result[runtime]), self.bodies["D"][runtime])
        build = result[self.h.CALLERS[1]]
        self.assertEqual(build.count(b"worker_bounded_read::configure();"),1)
        self.assertEqual(build.count(b"worker_subreaper::configure();"),1)
        self.assertEqual(build.count(b"worker_proc_children_aarch64::configure_if_selected()"),1)

    def test_duplicate_selector_refused(self):
        bodies = copy.deepcopy(self.bodies)
        name = self.h.CALLERS[1]
        bodies["S"][name] += b"\n    worker_proc_children_aarch64::configure_if_selected();\n"
        with self.assertRaises(ValueError):
            self.h.compose_callers(bodies)

    def test_changed_original_runtime_refused(self):
        bodies = copy.deepcopy(self.bodies)
        bodies["T"][self.h.CALLERS[2]] += b"// changed default\n"
        with self.assertRaises(ValueError):
            self.h.compose_callers(bodies)

    def test_original_D_exact_guard_still_refuses_combination(self):
        raw = self.bodies["D"][self.h.OLD_HISTORY]
        tree = ast.parse(raw)
        kept = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ("need","merged_body")]
        self.assertEqual(len(kept),2)
        scope = {}
        exec(compile(ast.Module(body=kept,type_ignores=[]),"<actual-D-functions>","exec"),scope)
        result = self.h.compose_callers(self.bodies)
        for name in self.h.CALLERS:
            base = self.bodies["base"][name]
            original = self.bodies["D"][name]
            self.assertEqual(scope["merged_body"](name,{"kind":"EXACT_INCOMING"},
                base,base,original,original,{}, ""),original)
            with self.assertRaises(ValueError):
                scope["merged_body"](name,{"kind":"EXACT_INCOMING"},
                    base,base,original,result[name],{}, "")

    def test_complete_D_checker_AST_inverse(self):
        old = self.bodies["D"][self.h.CHECKER]
        helper = self.h.registration_helper_source(self.h.identity(self.h.LOADED))
        new = self.h.registration_checker_source(old,self.h.identity(helper))
        a, b = ast.parse(old), ast.parse(new)
        b.body = [n for n in b.body if not (
            isinstance(n,ast.FunctionDef) and n.name=="_worker_followup_relation"
            or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and
               t.id=="_WORKER_FOLLOWUP_HELPER_ID" for t in n.targets))]
        for node in ast.walk(b):
            if isinstance(node,ast.Name) and node.id=="_worker_followup_relation":
                node.id="_worker_subreaper_relation"
        self.assertEqual(ast.dump(a),ast.dump(b))

    def test_exact_registry_append_and_inverse(self):
        old = self.bodies["D"][self.h.REGISTRY]
        new = self.h.registry_body(old)
        v = self.h.exact_json(new)
        self.assertEqual(v["native_foundations"].pop(), self.h.BOUNDED_FOUNDATION)
        offset,addition=self.h.registry_edit(old)
        self.assertEqual(new[:offset]+new[offset+len(addition):],old)
        self.assertIs(self.h.BOUNDED_FOUNDATION["node_integration_complete"],False)
        self.assertIs(self.h.BOUNDED_FOUNDATION["retirement_accepted"],False)

    def test_duplicate_bounded_registration_refused(self):
        new = self.h.registry_body(self.bodies["D"][self.h.REGISTRY])
        with self.assertRaises(ValueError):
            self.h.registry_body(new)

    def test_complete_HIA_source_registration_required(self):
        old = self.h.exact_json(self.bodies["D"][self.h.REGISTRY])
        new = self.h.exact_json(self.h.registry_body(self.bodies["D"][self.h.REGISTRY]))
        old_names = {n for r in old["native_foundations"] for n in r["sources"]}
        new_names = {n for r in new["native_foundations"] for n in r["sources"]}
        self.assertEqual(new_names-old_names,set(self.h.BOUNDED_FOUNDATION["sources"]))
        self.assertFalse(old_names-new_names)
        original = ast.parse(self.bodies["D"][self.h.CHECKER])
        func = next(n for n in original.body if isinstance(n,ast.FunctionDef) and n.name=="source_inventory")
        scope = {"Path":Path,"ROOT":ROOT,"external_test_witnesses":lambda _:set()}
        exec(compile(ast.Module(body=[func],type_ignores=[]),"<original-source-inventory>","exec"),scope)
        with tempfile.TemporaryDirectory(prefix="combined-HIA-inventory-") as d:
            root=Path(d); (root/"hia").mkdir()
            (root/"hia/step.hepta").write_text("source")
            (root/"hia/test.py").write_text("caller")
            record={"id":"fixture","sources":["hia/step.hepta"],"tests":["hia/test.py"],
                    "node_integration_complete":False,"retirement_accepted":False}
            self.assertEqual(scope["source_inventory"]({"components":[],"native_foundations":[record]},root),(0,1,1))
            with self.assertRaisesRegex(ValueError,"complete HIA tree"):
                scope["source_inventory"]({"components":[],"native_foundations":[]},root)

    def test_single_corpus_registry_pin_inverse(self):
        oldreg=self.bodies["D"][self.h.REGISTRY]; old=self.bodies["D"][self.h.CORPUS]
        new=self.h.corpus_body(old,oldreg,self.h.registry_body(oldreg))
        before,after=self.h.exact_json(old),self.h.exact_json(new)
        changed=[k for k in before["pinned_blobs"] if before["pinned_blobs"][k]!=after["pinned_blobs"][k]]
        self.assertEqual(changed,[self.h.REGISTRY])
        after["pinned_blobs"][self.h.REGISTRY]=before["pinned_blobs"][self.h.REGISTRY]
        self.assertEqual(after,before)

    def test_wrong_corpus_historical_pin_refused(self):
        oldreg=self.bodies["D"][self.h.REGISTRY]
        value=self.h.exact_json(self.bodies["D"][self.h.CORPUS])
        value["pinned_blobs"][self.h.REGISTRY]="0"*40
        with self.assertRaises(ValueError):
            self.h.corpus_body(self.h.encoded(value),oldreg,self.h.registry_body(oldreg))

    def test_arbitrary_registry_pin_not_accepted(self):
        value=copy.deepcopy(self.value)
        raw=self.h.registry_body(self.bodies["D"][self.h.REGISTRY])+b" "
        value["source_rules"][self.h.REGISTRY]["current"].update(
            **self.h.identity(raw),git_blob=self.h.object_id("blob",raw))
        self.h.validate_structure(value)
        with self.assertRaises(ValueError):
            self.h.selected_bodies(value,self.bodies)

    def test_bool_scope_does_not_equal_integer(self):
        self.invalid(lambda v:v["scope"].update(native_execution_qualified=0))

    def test_manifest_raw_identity_is_mandatory(self):
        with self.assertRaises(ValueError):
            self.h.validate_manifest(json.dumps(self.value).encode())

    def test_unfrozen_fixture_refuses_in_both_constant_states(self):
        saved=self.h.FINAL_ANCHORS_FROZEN
        try:
            for global_state in (False,True):
                self.h.FINAL_ANCHORS_FROZEN=global_state
                value=copy.deepcopy(self.value);value["final_anchors_frozen"]=False
                with self.assertRaisesRegex(ValueError,"UNFROZEN"):
                    self.h.require_frozen(value)
        finally:
            self.h.FINAL_ANCHORS_FROZEN=saved

    def test_downstream_or_generated_source_cycle_refused(self):
        old=self.h.SOURCE_NAMES
        try:
            self.h.SOURCE_NAMES=(*old,self.h.OUTPUT_NAMES[0])
            with self.assertRaisesRegex(ValueError,"downstream graph"):
                self.h.validate_structure(self.value)
        finally:
            self.h.SOURCE_NAMES=old

    def test_real_descriptor_detects_change_then_restore(self):
        with tempfile.TemporaryDirectory(prefix="combined-fd-control-") as d:
            root=Path(d);p=root/"source.py";p.write_bytes(b"original")
            c=self.h.Capture(root);c.take("source.py");prior=p.stat()
            try:
                p.write_bytes(b"changed!");p.write_bytes(b"original")
                os.utime(p,ns=(prior.st_atime_ns,prior.st_mtime_ns))
                with self.assertRaisesRegex(ValueError,"interval"):
                    c.check()
            finally:
                c.__exit__(ValueError,None,None)

    def test_real_symlink_and_hardlink_refused(self):
        with tempfile.TemporaryDirectory(prefix="combined-links-control-") as d:
            root=Path(d);p=root/"original";p.write_bytes(b"source")
            (root/"alias").symlink_to("original")
            with self.h.Capture(root) as c:
                with self.assertRaises(ValueError):c.take("alias")
            os.link(p,root/"second")
            with self.h.Capture(root) as c:
                with self.assertRaises(ValueError):c.take("original")

    def test_source_bytes_loader_ignores_valid_old_pyc_and_module_object(self):
        import importlib._bootstrap_external as boot
        with tempfile.TemporaryDirectory(prefix="combined-pyc-control-") as d:
            root=Path(d);p=root/self.h.MODULE;p.parent.mkdir(parents=True)
            p.write_bytes(self.h.LOADED);p.chmod(0o644)
            cache=Path(importlib.util.cache_from_source(str(p)));cache.parent.mkdir()
            st=p.stat()
            cache.write_bytes(boot._code_to_timestamp_pyc(
                compile("POLLUTED=True",str(p),"exec"),int(st.st_mtime),st.st_size))
            key="_trnm_verified_worker_followup_history_v1"
            previous=sys.modules.get(key);sys.modules[key]=types.SimpleNamespace(POLLUTED=True)
            try:
                loaded,_=self.helper._reader(root)
                self.assertFalse(hasattr(loaded,"POLLUTED"))
                self.assertEqual(loaded.LOADED,self.h.LOADED)
                self.assertEqual(loaded.ROOT,root)
            finally:
                if previous is None:sys.modules.pop(key,None)
                else:sys.modules[key]=previous


    def execution_fixture(self, suffix="aaaaaaaa"):
        return {"argv":["/usr/bin/python3","-I","-B","-S","-X",
            "pycache_prefix=/tmp/trnm-combined-history-pycache-"+suffix,
            "-c","original complete source contract","/genuine/D",
            self.h.ANCHORS["D"]["commit"],"/genuine/C1","/genuine/F",
            "/genuine/E","/genuine/P","/genuine/V"],
            "cwd":"/genuine/D","returncode":0,
            "stdout":self.h.identity(b"complete original contract"),
            "stderr":self.h.identity(b""),"native_execution_repeated":False,
            "isolated_bytecode_cache":{"created_fresh":True,"empty_before":True,
                                      "empty_after":True,"removed_after":True}}

    def test_only_owned_cache_locator_has_stable_projection(self):
        first=self.execution_fixture();second=self.execution_fixture("bbbbbbbb")
        self.assertNotEqual(first,second)
        self.assertEqual(self.h.execution_binding(first),self.h.execution_binding(second))
        bound=self.h.execution_binding(first)
        bound["argv"][5]=first["argv"][5]
        self.assertEqual(bound,first)

    def test_changed_historical_root_or_stream_is_not_normalized(self):
        first=self.execution_fixture()
        for field in ("root","stream"):
            changed=copy.deepcopy(first)
            if field=="root":changed["argv"][8]="/different/D"
            else:changed["stdout"]["sha256"]="0"*64
            self.assertNotEqual(self.h.execution_binding(first),
                                self.h.execution_binding(changed))

    def test_non_owned_cache_or_changed_interpreter_refused(self):
        for field in ("path","flag"):
            changed=self.execution_fixture()
            if field=="path":changed["argv"][5]="pycache_prefix=/tmp/existing-shared-cache"
            else:changed["argv"][2]="-O"
            with self.assertRaises(ValueError):self.h.execution_binding(changed)

    def test_cache_attestation_is_type_exact(self):
        for value in (1,False):
            changed=self.execution_fixture()
            changed["isolated_bytecode_cache"]["created_fresh"]=value
            with self.assertRaises(ValueError):self.h.execution_binding(changed)

    def test_complete_source_and_physical_receipts_survive_projection(self):
        actual={"historical_executions":[self.execution_fixture(),
             self.execution_fixture("bbbbbbbb")],
             "current_sources":{"actual.py":{"bytes":7,"mode":0o644,"physical":[1,2,3]}},
             "source_tree":"a"*40,"committed_source_verified":True}
        bound=self.h.contract_binding(actual)
        self.assertEqual(bound["current_sources"],actual["current_sources"])
        self.assertEqual(bound["source_tree"],actual["source_tree"])
        changed=copy.deepcopy(actual);changed["current_sources"]["actual.py"]["physical"][1]+=1
        self.assertNotEqual(self.h.contract_binding(changed),bound)

    def test_three_retained_blank_line_transitions_are_exact(self):
        self.assertEqual(len(self.h.WHITESPACE_EDITS),3)
        for name,edit in self.h.WHITESPACE_EDITS.items():
            original=self.bodies["D"][name]
            changed=self.h.retained_whitespace_body(name,original)
            self.assertEqual(ast.dump(ast.parse(changed)),ast.dump(ast.parse(original)))
            self.assertEqual(changed[:edit["start"]]+bytes.fromhex(edit["before_hex"])+changed[edit["start"]:],original)
            self.assertEqual({**self.h.identity(changed),"git_blob":self.h.object_id("blob",changed)},edit["after"])
            self.assertEqual(self.value["source_rules"][name]["kind"],"EXACT_RETAINED_PYTHON_BLANK_LINE")

    def test_equivalent_extra_whitespace_cannot_change_a_retained_preimage(self):
        for name in self.h.WHITESPACE_EDITS:
            original=self.bodies["D"][name]
            self.assertEqual(ast.dump(ast.parse(original+b"\n")),ast.dump(ast.parse(original)))
            with self.assertRaisesRegex(ValueError,"preimage"):
                self.h.retained_whitespace_body(name,original+b"\n")

    def test_blank_line_unknown_path_or_wrong_exact_position_refused(self):
        name=next(iter(self.h.WHITESPACE_EDITS));original=self.bodies["D"][name]
        with self.assertRaisesRegex(ValueError,"declared"):
            self.h.retained_whitespace_body("hia/unknown.py",original)
        saved=self.h.WHITESPACE_EDITS
        try:
            self.h.WHITESPACE_EDITS=copy.deepcopy(saved)
            self.h.WHITESPACE_EDITS[name]["start"]+=1
            with self.assertRaisesRegex(ValueError,"position"):
                self.h.retained_whitespace_body(name,original)
        finally:
            self.h.WHITESPACE_EDITS=saved

    def test_retained_blank_line_cannot_accept_an_arbitrary_current_pin(self):
        name=next(iter(self.h.WHITESPACE_EDITS))
        self.invalid(lambda v:v["source_rules"][name]["current"].update(sha256="f"*64))
        self.invalid(lambda v:v["retained_whitespace_transitions"][name].update(start=True))

    def test_S_successor_only_replaces_one_literal_and_retains_original_S(self):
        build=self.h.CALLERS[1];old=b'#[path = "build_worker_proc_children_aarch64.rs"]'
        new=b'#[path = "build_worker_proc_children_aarch64_combined.rs"]'
        self.assertEqual(self.bodies["S"][build].count(old),1)
        self.assertNotIn(new,self.bodies["S"][build])
        result=self.h.compose_callers(self.bodies)[build]
        self.assertEqual(result.count(new),1);self.assertNotIn(old,result)
        saved=self.h.FIXED_EDITS
        try:
            self.h.FIXED_EDITS=dict(saved)
            self.h.FIXED_EDITS[build]=tuple((a,b,c.replace(new,old)) for a,b,c in saved[build])
            with self.assertRaisesRegex(ValueError,"successor"):
                self.h.compose_callers(self.bodies)
        finally:
            self.h.FIXED_EDITS=saved

    def test_final_N_anchor_and_all_owned_sources_and_downstream_boundaries(self):
        self.assertEqual(self.h.ANCHORS["N"],{"commit":"825a83e79108ec509cdd21e20d318c9f91711945","tree":"ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03"})
        self.assertIs(self.h.FINAL_ANCHORS_FROZEN,True)
        self.h.require_frozen(self.value)
        self.assertEqual(len(self.h.OWN),19)
        self.assertEqual(len(set(self.h.OWN)|set(self.h.SOURCE_NAMES)),255)
        for name in ("publish.py","arm.py","node.py","subreaper.py","qualify_subreaper.py"):
            self.assertIn(self.h.PREFIX+name,self.h.OWN)
        for name in ("coexist.py","qualify_ordinary.py"):
            self.assertIn(self.h.PREFIX+name,self.h.DOWNSTREAM_NAMES)
            self.assertNotIn(self.h.PREFIX+name,self.h.OWN)
        for suffix in ("manifest","hex"):
            name=self.h.WORKER+"native/worker_proc_children_aarch64_combined_direct."+suffix
            self.assertIn(name,self.h.OUTPUT_NAMES)
            self.assertNotIn(name,set(self.h.OWN)|set(self.h.SOURCE_NAMES))


if __name__=="__main__":
    unittest.main()
