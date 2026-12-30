#!/usr/bin/env python3
"""Finite Git/source-loader and DAG controls; does not run native publishers."""
from __future__ import annotations
import hashlib, importlib, importlib.util, json, os, py_compile, subprocess, sys, time, types, unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).absolute().parent
TOOL=Path(os.environ.get("TRNM_PUBLICATION_READER",str(HERE.parent/"verify_checked_checkout_publications_v5.py")))
CONTROL=Path(os.environ["TRNM_PUBLICATION_CONTROL_ROOT"]).absolute()
spec=importlib.util.spec_from_file_location("checked_publication_reader_v5",TOOL)
M=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=M
exec(compile(TOOL.read_bytes(),str(TOOL),"exec",dont_inherit=True),M.__dict__)
TOOL_RAW=TOOL.read_bytes()
CALLS=[]
def git(root,*args):
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",GIT_NO_REPLACE_OBJECTS="1",
        GIT_AUTHOR_NAME="Source loader control",GIT_AUTHOR_EMAIL="loader@example.invalid",
        GIT_COMMITTER_NAME="Source loader control",GIT_COMMITTER_EMAIL="loader@example.invalid")
    return subprocess.run(["/usr/bin/git","--no-replace-objects","-C",str(root),*args],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,check=True).stdout
class CurrentPublicationReaderControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CONTROL.mkdir(parents=False,exist_ok=False)
    def setUp(self):
        self.case=CONTROL/self._testMethodName
        self.case.mkdir()
        self.root=self.case/"current"
        self.root.mkdir()
        git(self.root,"init","--quiet")
        self.name="permission_v2_fixture_dependency"
        self.path=self.root/(self.name+".py")
        self.path.write_text("VALUE = 'new'\n")
        self.path.chmod(0o644)
        git(self.root,"add","--",self.path.name)
        git(self.root,"commit","--quiet","-m","Actual source-loader fixture")
        self.head=git(self.root,"rev-parse","HEAD").decode().strip()
        self.before_path=list(sys.path)
        sys.path.insert(0,str(self.root))
        self.module_names={self.name}
    def tearDown(self):
        for name in self.module_names:sys.modules.pop(name,None)
        sys.path[:]=self.before_path
    def test_fresh_source_ignores_same_size_same_timestamp_stale_pyc(self):
        current=self.path.read_bytes()
        stamp=self.path.stat().st_mtime_ns
        self.path.write_bytes(current.replace(b"new",b"old"))
        os.utime(self.path,ns=(stamp,stamp))
        py_compile.compile(str(self.path),doraise=True)
        self.path.write_bytes(current)
        os.utime(self.path,ns=(stamp,stamp))
        ordinary=importlib.import_module(self.name)
        self.assertEqual(ordinary.VALUE,"old")
        sys.modules.pop(self.name)
        with M.VerifiedProjectImports({self.root:self.head}) as guard:
            actual=importlib.import_module(self.name)
            self.assertEqual(actual.VALUE,"new")
            result=guard.snapshot()
        row=result[str(self.root)]["sources"][self.path.name]
        self.assertEqual(row["sha256"],hashlib.sha256(current).hexdigest())
        self.assertEqual(row["git_blob"],git(self.root,"rev-parse","HEAD:"+self.path.name).decode().strip())
        CALLS.append(dict(case=self._testMethodName,ordinary_cache="old",verified_source="new",closure=result))
    def test_unregistered_plain_python_import_refuses(self):
        name="permission_v2_unregistered_dependency"
        self.module_names.add(name)
        (self.root/(name+".py")).write_text("VALUE = 'unregistered'\n")
        with M.VerifiedProjectImports({self.root:self.head}),self.assertRaisesRegex(ValueError,"unregistered executed"):
            importlib.import_module(name)
    def test_changed_working_source_refuses_before_execution(self):
        self.path.write_text("raise RuntimeError('changed source must not execute')\n")
        with M.VerifiedProjectImports({self.root:self.head}),self.assertRaisesRegex(ValueError,"differs from true Git blob"):
            importlib.import_module(self.name)
    def test_git_execution_class_is_preserved(self):
        self.path.chmod(0o755)
        with M.VerifiedProjectImports({self.root:self.head}),self.assertRaisesRegex(ValueError,"execution class differs"):
            importlib.import_module(self.name)
    def test_preloaded_same_checkout_and_foreign_objects_refuse(self):
        for foreign in (False,True):
            with self.subTest(foreign=foreign):
                cached=types.ModuleType(self.name)
                cached.__file__=str(self.case/"other-checkout"/self.path.name) if foreign else str(self.path)
                sys.modules[self.name]=cached
                try:
                    with self.assertRaisesRegex(ValueError,"preloaded"):
                        with M.VerifiedProjectImports({self.root:self.head}):
                            self.fail("preloaded module was admitted")
                finally:sys.modules.pop(self.name)
    def test_first_sys_path_plain_name_shadow_refuses(self):
        foreign=self.case/"foreign"
        foreign.mkdir()
        (foreign/self.path.name).write_text("raise RuntimeError('foreign code must not execute')\n")
        sys.path.insert(0,str(foreign))
        with M.VerifiedProjectImports({self.root:self.head}),self.assertRaisesRegex(ValueError,"outside verified project"):
            importlib.import_module(self.name)
    def test_downstream_and_later_capture_edges_refuse(self):
        good={"sources":{self.path.name:{"bytes":self.path.stat().st_size}}}
        self.assertEqual(M.producer_dag("worker18",good),{self.path.name})
        for name in M.DOWNSTREAM_SOURCES+M.GRAPH_CAPTURE_DEPENDENCIES:
            with self.subTest(forbidden=name),self.assertRaisesRegex(ValueError,"upstream publication binds"):
                M.producer_dag("worker18",{"sources":{self.path.name:{},name:{}}})
        self.assertEqual(len(M.DOWNSTREAM_SOURCES),8)
        self.assertEqual(len(M.GRAPH_CAPTURE_DEPENDENCIES),23)
        for relative in M.DOWNSTREAM_SOURCES+M.GRAPH_CAPTURE_DEPENDENCIES:
            if not relative.endswith(".py"):continue
            path=self.root/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("raise RuntimeError('forbidden consumer must never execute')\n")
            path.chmod(0o644)
            git(self.root,"add","--",relative)
            git(self.root,"commit","--quiet","-m","Explicit reverse-edge refusal fixture")
            head=git(self.root,"rev-parse","HEAD").decode().strip()
            name=path.stem
            self.module_names.add(name)
            sys.path.insert(0,str(path.parent))
            with self.subTest(imported_reverse_edge=relative),M.VerifiedProjectImports({self.root:head}):
                with self.assertRaisesRegex(ValueError,"upstream publication imports") as denied:
                    importlib.import_module(name)
            CALLS.append(dict(case=self._testMethodName,path=relative,head=head,
                              outcome="REFUSED_BEFORE_COMPILATION",reason=str(denied.exception)))
    def test_baseline_parameter_and_environment_agree(self):
        key="TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(ValueError,"explicit genuine C1"):M.baseline_argument(None)
            self.assertEqual(M.baseline_argument(str(self.root)),self.root)
        with patch.dict(os.environ,{key:str(self.root)},clear=True):
            self.assertEqual(M.baseline_argument(None),self.root)
            with self.assertRaisesRegex(ValueError,"argument and environment differ"):M.baseline_argument(str(self.case))
        alias=self.case/"baseline-link"
        alias.symlink_to(self.root,target_is_directory=True)
        with patch.dict(os.environ,{},clear=True),self.assertRaisesRegex(ValueError,"canonical"):
            M.baseline_argument(str(alias))
    def test_import_receipt_full_git_identity_is_checked(self):
        with M.VerifiedProjectImports({self.root:self.head}) as guard:
            importlib.import_module(self.name)
            observed=guard.snapshot()
        baseline=str(self.case/"baseline")
        observed[baseline]={"head":self.head,"sources":{}}
        pin=observed[str(self.root)]["sources"][self.path.name]
        current={"root":str(self.root),"graph":{"head":self.head,"files":{
            self.path.name:{**pin,"materialized":True}}}}
        old={"root":baseline,"graph":{"head":self.head,"files":{}}}
        self.assertEqual(M.checked_import_results(observed,current,old)[str(self.root)],1)
        bad=json.loads(json.dumps(observed))
        bad[str(self.root)]["sources"][self.path.name]["bytes"]=True
        with self.assertRaisesRegex(ValueError,"differs from before observation"):
            M.checked_import_results(bad,current,old)
        bad=json.loads(json.dumps(observed))
        bad[str(self.root)]["sources"]["missing.py"]=dict(pin)
        with self.assertRaisesRegex(ValueError,"absent from observed Git tree"):
            M.checked_import_results(bad,current,old)

    def test_explicit_merged_historical_roots_and_aliases_are_checked(self):
        baseline=self.case/"baseline";parent=self.case/"parent";incoming=self.case/"incoming"
        for path in (baseline,parent,incoming):path.mkdir()
        roots=M.independent_roots(self.root,baseline,parent,incoming)
        self.assertEqual(set(roots),{"current","baseline","source_parent","incoming"})
        with self.assertRaisesRegex(ValueError,"independent"):
            M.independent_roots(self.root,baseline,parent,parent)
        for role,key in (("source_parent","TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT"),
                         ("incoming","TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT")):
            with patch.dict(os.environ,{},clear=True):
                with self.assertRaisesRegex(ValueError,"explicit genuine"):M.historical_argument(None,role)
                self.assertEqual(M.historical_argument(str(parent),role),parent)
            with patch.dict(os.environ,{key:str(parent)},clear=True):
                self.assertEqual(M.historical_argument(None,role),parent)
                with self.assertRaisesRegex(ValueError,"argument and environment"):M.historical_argument(str(incoming),role)
        alias=self.case/"parent-link";alias.symlink_to(parent,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"canonical"):M.independent_roots(self.root,baseline,alias,incoming)

    def test_complete_four_root_import_receipt_cannot_omit_a_domain(self):
        with M.VerifiedProjectImports({self.root:self.head})as guard:
            importlib.import_module(self.name)
            observed=guard.snapshot()
        pin=observed[str(self.root)]["sources"][self.path.name]
        current={"root":str(self.root),"graph":{"head":self.head,"files":{self.path.name:{**pin,"materialized":True}}}}
        historical=[]
        for role in ("baseline","source_parent","incoming"):
            name=str(self.case/role)
            observed[name]={"head":self.head,"sources":{}}
            historical.append({"root":name,"graph":{"head":self.head,"files":{}}})
        self.assertEqual(set(M.checked_import_results(observed,current,*historical)),set(observed))
        bad=json.loads(json.dumps(observed));bad.pop(historical[-1]["root"])
        with self.assertRaisesRegex(ValueError,"roots differ"):M.checked_import_results(bad,current,*historical)
        bad=json.loads(json.dumps(observed));bad[str(self.root)]["sources"][self.path.name]["bytes"]=True
        with self.assertRaisesRegex(ValueError,"differs from before observation"):M.checked_import_results(bad,current,*historical)

    def test_all_thirteen_downstream_runtime_edges_are_refused(self):
        self.assertEqual(len(M.DOWNSTREAM_RUNTIME_SOURCES),32)
        for name in M.DOWNSTREAM_RUNTIME_SOURCES:
            with self.subTest(path=name),self.assertRaisesRegex(ValueError,"upstream publication binds downstream ordinary"):
                M.producer_dag("node6",{"sources":{name:{}}})
        name="hia/platform/worker_proc_children_merged_profile_v1/coexist.py"
        path=self.root/name;path.parent.mkdir(parents=True)
        path.write_text("raise RuntimeError('downstream code must not execute')"+chr(10))
        path.chmod(0o644);git(self.root,"add","--",name);git(self.root,"commit","--quiet","-m","Explicit ordinary reverse edge")
        head=git(self.root,"rev-parse","HEAD").decode().strip()
        sys.path.insert(0,str(path.parent));self.module_names.add(path.stem)
        with M.VerifiedProjectImports({self.root:head}),self.assertRaisesRegex(ValueError,"imports downstream ordinary"):
            importlib.import_module(path.stem)


    def test_v5_keeps_twelve_groups_and_adds_both_task_directory_architectures(self):
        self.assertEqual(set(M.GROUPS), {"worker18","arm9","node6","executor","m05","proc","profile","transport",
                                        "bounded","arm_child","children","subreaper","task_directory_arm","task_directory"})
        self.assertEqual(M.MODULES["bounded"], "hia.platform.worker_bounded_read_consumer_v1.publish")
        self.assertEqual(M.MODULES["children"], "hia.platform.worker_task_directory_main_v1.coexist")
        for role, leaf in (("worker18","publish"),("arm9","arm"),("node6","node"),("subreaper","subreaper")):
            self.assertEqual(M.MODULES[role], "hia.platform.worker_followup_main_profile_source_v1."+leaf)
        self.assertEqual(M.MODULES["arm_child"], "hia.platform.worker_proc_children_aarch64_main_v1.publish")
        self.assertEqual(set(M.ELEVEN_ROOT_GROUPS), {"worker18","arm9","node6","arm_child","subreaper","task_directory_arm","task_directory","children"})
        self.assertEqual(M.MODULES["task_directory_arm"], "hia.platform.worker_task_directory_aarch64_main_v1.publish")
        self.assertEqual(M.MODULES["task_directory"], "hia.platform.worker_task_directory_main_v1.publish")

    def test_v5_exact_eleven_root_native_call_preserves_positional_and_keyword_roles(self):
        roots = {"current": self.root, **{role: self.case / role for role in M.MAIN_ROOT_ARGUMENTS}}
        seen = []
        module = types.SimpleNamespace(verify_existing=lambda *a, **k: seen.append((a,k)) or {"complete":True})
        self.assertEqual(M.main_native_call(module,self.root,self.head,roots), {"complete":True})
        self.assertEqual(seen, [((self.root,self.head,roots["baseline"],roots["source_parent"],roots["incoming"],
                                 roots["publication_parent"],roots["subreaper"]),
                                {"bounded_root":roots["bounded"],"arm_child_root":roots["arm_child"],
                                 "subreaper_parent_root":roots["subreaper_parent"],"node_parent_root":roots["node_parent"],
                                 "predecessor_root":roots["predecessor"]})])

    def test_v5_all_ten_historical_arguments_required_and_roots_independent(self):
        historical = {role: self.case / role for role in M.MAIN_ROOT_ARGUMENTS}
        for path in historical.values(): path.mkdir()
        roots = M.main_roots(self.root,historical)
        self.assertEqual(len(roots),11)
        for role in historical:
            incomplete = dict(historical); incomplete.pop(role)
            with self.subTest(role=role), self.assertRaisesRegex(ValueError,"all ten"):
                M.main_roots(self.root,incomplete)
        bad = dict(historical); bad["node_parent"] = historical["bounded"]
        with self.assertRaisesRegex(ValueError,"independent"): M.main_roots(self.root,bad)
        alias = self.case/"node-alias"; alias.symlink_to(historical["node_parent"],target_is_directory=True)
        bad = dict(historical); bad["node_parent"] = alias
        with self.assertRaisesRegex(ValueError,"canonical"): M.main_roots(self.root,bad)

    def test_v5_each_argument_matches_its_exact_environment_role(self):
        for role in M.MAIN_ROOT_ARGUMENTS:
            key = "TRNM_HIA_CURRENT_GRAPH_" + role.upper() + "_ROOT"
            with self.subTest(role=role), patch.dict(os.environ,{},clear=True):
                with self.assertRaisesRegex(ValueError,"explicit genuine"): M.main_root_argument(None,role)
                self.assertEqual(M.main_root_argument(str(self.root),role),self.root)
            with patch.dict(os.environ,{key:str(self.root)},clear=True):
                self.assertEqual(M.main_root_argument(None,role),self.root)
                with self.assertRaisesRegex(ValueError,"argument and environment"): M.main_root_argument(str(self.case),role)
        with self.assertRaisesRegex(ValueError,"unknown combined"): M.main_root_argument(str(self.root),"phase2")

    def test_v5_new_graph_and_ordinary_reverse_source_edges_are_rejected(self):
        self.assertEqual(len(M.GRAPH65_CAPTURE_DEPENDENCIES),12)
        self.assertEqual(len(M.PREVIOUS_CHECKOUT_CONSUMERS),6)
        self.assertEqual(len(M.COMBINED_DOWNSTREAM_RUNTIME_SOURCES),3)
        self.assertEqual(len(M.MAIN_DOWNSTREAM_RUNTIME_SOURCES),3)
        for path in M.GRAPH65_CAPTURE_DEPENDENCIES+M.PREVIOUS_CHECKOUT_CONSUMERS+M.COMBINED_DOWNSTREAM_RUNTIME_SOURCES+M.MAIN_DOWNSTREAM_RUNTIME_SOURCES:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError,"upstream publication binds"):
                M.producer_dag_v5("worker18",{"sources":{path:{}}})

    def test_v5_new_reverse_import_edges_fail_before_compilation(self):
        for relative in ("scripts/ci/hia_exact_ci_graph_v65.py",
                         "scripts/ci/checkout_source_permissions_v3.py",
                         "hia/platform/worker_followup_combined_profile_source_v1/coexist.py",
                         "hia/platform/worker_followup_main_profile_source_v1/qualify_ordinary.py"):
            path = self.root/relative; path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("raise RuntimeError('forbidden new reverse edge executed')\n"); path.chmod(0o644)
            git(self.root,"add","--",relative); git(self.root,"commit","--quiet","-m","Explicit V4 reverse edge fixture")
            head=git(self.root,"rev-parse","HEAD").decode().strip()
            self.module_names.add(path.stem); sys.path.insert(0,str(path.parent))
            with self.subTest(path=relative), M.MainVerifiedProjectImports({self.root:head}),self.assertRaisesRegex(ValueError,"upstream publication imports"):
                importlib.import_module(path.stem)

    def test_v5_complete_eleven_root_import_receipt_cannot_omit_or_relabel(self):
        with M.MainVerifiedProjectImports({self.root:self.head})as guard:
            importlib.import_module(self.name); observed=guard.snapshot()
        pin=observed[str(self.root)]["sources"][self.path.name]
        all_roots=[{"root":str(self.root),"graph":{"head":self.head,"files":{self.path.name:{**pin,"materialized":True}}}}]
        for role in M.MAIN_ROOT_ARGUMENTS:
            path=str(self.case/role);observed[path]={"head":self.head,"sources":{}}
            all_roots.append({"root":path,"graph":{"head":self.head,"files":{}}})
        self.assertEqual(len(M.checked_import_results(observed,*all_roots)),11)
        for row in all_roots:
            bad=json.loads(json.dumps(observed));bad.pop(row["root"])
            with self.subTest(root=row["root"]),self.assertRaisesRegex(ValueError,"roots differ"):
                M.checked_import_results(bad,*all_roots)
        bad=json.loads(json.dumps(observed));bad[str(self.root)]["sources"][self.path.name]["bytes"]=True
        with self.assertRaisesRegex(ValueError,"differs from before observation"):
            M.checked_import_results(bad,*all_roots)


    def test_v5_all_new_generation_witness_release_source_edges_are_rejected(self):
        self.assertEqual(len(M.GENERATION65_DOWNSTREAM_SOURCES),19)
        self.assertEqual(len(set(M.GENERATION65_DOWNSTREAM_SOURCES)),19)
        for path in M.GENERATION65_DOWNSTREAM_SOURCES:
            with self.subTest(path=path),self.assertRaisesRegex(ValueError,"generation, Witness or Release"):
                M.producer_dag_v5("worker18",{"sources":{path:{}}})

    def test_v5_new_generation_witness_release_imports_fail_before_compilation(self):
        for relative in ("scripts/ci/hia_current_graph_compat_v65.py",
                         "scripts/ci/run_generation_witness_owned_transport_current_v6.py",
                         "hia/platform/release_unsigned_current_graph_v9/current.py"):
            path=self.root/relative;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("raise RuntimeError('downstream body must never execute')\n");path.chmod(0o644)
            git(self.root,"add","--",relative);git(self.root,"commit","--quiet","-m","Explicit new runtime reverse edge")
            head=git(self.root,"rev-parse","HEAD").decode().strip()
            self.module_names.add(path.stem);sys.path.insert(0,str(path.parent))
            with self.subTest(path=relative),M.MainVerifiedProjectImports({self.root:head}),self.assertRaisesRegex(ValueError,"generation, Witness or Release"):
                importlib.import_module(path.stem)


    def test_v5_fixed_predecessor_identity_and_all_retained_roots(self):
        self.assertEqual(len(M.MAIN_ROOT_IDENTITIES),10)
        self.assertEqual(set(M.MAIN_ROOT_IDENTITIES),set(M.MAIN_ROOT_ARGUMENTS))
        self.assertEqual(M.MAIN_ROOT_IDENTITIES["predecessor"],{
            "commit":"059d803645cc4d5c5c185d654ce031dcdb662e48",
            "tree":"487a13061c8cecfd96cdad5b86c4937c5debf906"})
        self.assertEqual(M.RETAINED_CHECKOUT_V4_SOURCES[2],
            "scripts/ci/verify_checked_checkout_publications_v4.py")
        self.assertEqual(len(M.RETAINED_CHECKOUT_V4_SOURCES),6)
        self.assertEqual(M.PREVIOUS_CHECKOUT_CONSUMERS,
            tuple(name.replace("v4","v3") for name in M.RETAINED_CHECKOUT_V4_SOURCES))

    def test_v5_real_unrelated_git_checkout_cannot_claim_the_main_anchor(self):
        self.assertEqual(M.MAIN_SOURCE_ANCHOR,{
            "commit":"d0b69512db07f36d9c8b1d91f52ac9fff5ddd94d",
            "tree":"5abaf576dd4251f561c05f242cd4320f226bda7e",
            "parents":("059d803645cc4d5c5c185d654ce031dcdb662e48",
                       "660e56ddb933c9a30740599d86ea932d07dc6f5e")})
        with self.assertRaisesRegex(ValueError,"Git failed"):
            M.admit_main_source_anchor(self.root,self.head)

    def test_v5_missing_predecessor_never_dispatches_native_reader(self):
        roots={"current":self.root,**{role:self.case/role for role in M.MAIN_ROOT_ARGUMENTS}}
        roots.pop("predecessor")
        seen=[]
        module=types.SimpleNamespace(verify_existing=lambda *a,**k:seen.append((a,k)))
        with self.assertRaises(KeyError):
            M.main_native_call(module,self.root,self.head,roots)
        self.assertEqual(seen,[])

    def test_v5_registered_direct_exec_module_is_bound_in_snapshot(self):
        label = "_main_direct_exec_fixture"
        self.module_names.add(label)
        raw = self.path.read_bytes()
        with M.MainVerifiedProjectImports({self.root:self.head}) as guard:
            module = types.ModuleType(label)
            module.__file__ = str(self.path)
            sys.modules[label] = module
            exec(compile(raw,str(self.path),"exec",dont_inherit=True),module.__dict__)
            self.assertEqual(module.VALUE,"new")
            result = guard.snapshot()
        pin = result[str(self.root)]["sources"][self.path.name]
        self.assertEqual(pin["sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(pin["git_blob"],git(self.root,"rev-parse","HEAD:"+self.path.name).decode().strip())
        CALLS.append(dict(case=self._testMethodName,closure=result))

    def test_v5_all_direct_source_and_snapshot_reverse_edges_refuse(self):
        names = sorted(set(M.DOWNSTREAM_SOURCES) | set(M.GRAPH_CAPTURE_DEPENDENCIES) |
                       set(M.DOWNSTREAM_RUNTIME_SOURCES) | set(M.GRAPH65_CAPTURE_DEPENDENCIES) |
                       set(M.PREVIOUS_CHECKOUT_CONSUMERS) | set(M.COMBINED_DOWNSTREAM_RUNTIME_SOURCES) |
                       set(M.MAIN_DOWNSTREAM_RUNTIME_SOURCES) | set(M.GENERATION65_DOWNSTREAM_SOURCES))
        for name in names:
            path = self.root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("raise RuntimeError('source-read refusal fixture')\n")
            path.chmod(0o644)
        git(self.root,"add","--",*names)
        git(self.root,"commit","--quiet","-m","Finite direct-source reverse-edge fixtures")
        head = git(self.root,"rev-parse","HEAD").decode().strip()
        label = "_main_forbidden_registered_fixture"
        self.module_names.add(label)
        refused = []
        with M.MainVerifiedProjectImports({self.root:head}) as guard:
            for name in names:
                with self.subTest(path=name):
                    with self.assertRaisesRegex(ValueError,"upstream publication imports forbidden downstream"):
                        guard.source(self.root/name)
                    module = types.ModuleType(label)
                    module.__file__ = str(self.root/name)
                    sys.modules[label] = module
                    try:
                        with self.assertRaisesRegex(ValueError,"upstream publication imports forbidden downstream"):
                            guard.snapshot()
                    finally:
                        sys.modules.pop(label)
                    refused.append(name)
        self.assertEqual(refused,names)
        CALLS.append(dict(case=self._testMethodName,refused=refused))

    def test_v5_unregistered_direct_exec_refuses_before_body(self):
        path = self.root/"direct_unregistered.py"
        path.write_text("SENTINEL = True\n")
        namespace = {}
        with M.MainVerifiedProjectImports({self.root:self.head}), self.assertRaisesRegex(ValueError,"unregistered executed"):
            exec(compile(path.read_bytes(),str(path),"exec",dont_inherit=True),namespace)
        self.assertNotIn("SENTINEL",namespace)

    def test_v5_unregistered_module_lifetime_still_records_actual_exec(self):
        raw = self.path.read_bytes()
        with M.MainVerifiedProjectImports({self.root:self.head}) as guard:
            namespace = {}
            exec(compile(raw,str(self.path),"exec",dont_inherit=True),namespace)
            self.assertEqual(namespace["VALUE"],"new")
            captured = guard.snapshot()
        self.assertIn(self.path.name,captured[str(self.root)]["sources"])
        after = self.root/"after_context.py"
        after.write_text("VALUE = 'context ended'\n")
        namespace = {}
        exec(compile(after.read_bytes(),str(after),"exec",dont_inherit=True),namespace)
        self.assertEqual(namespace["VALUE"],"context ended")
        CALLS.append(dict(case=self._testMethodName,closure=captured))

    def test_v5_all_forbidden_direct_exec_edges_refuse_before_body(self):
        names = sorted(set(M.DOWNSTREAM_SOURCES) | set(M.GRAPH_CAPTURE_DEPENDENCIES) |
                       set(M.DOWNSTREAM_RUNTIME_SOURCES) | set(M.GRAPH65_CAPTURE_DEPENDENCIES) |
                       set(M.PREVIOUS_CHECKOUT_CONSUMERS) | set(M.COMBINED_DOWNSTREAM_RUNTIME_SOURCES) |
                       set(M.MAIN_DOWNSTREAM_RUNTIME_SOURCES) | set(M.GENERATION65_DOWNSTREAM_SOURCES))
        for name in names:
            path = self.root/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text("SENTINEL = True\n");path.chmod(0o644)
        git(self.root,"add","--",*names)
        git(self.root,"commit","--quiet","-m","Finite direct-exec reverse-edge fixtures")
        head = git(self.root,"rev-parse","HEAD").decode().strip()
        with M.MainVerifiedProjectImports({self.root:head}):
            for name in names:
                namespace = {}
                with self.subTest(path=name), self.assertRaisesRegex(ValueError,"upstream publication imports forbidden downstream"):
                    exec(compile((self.root/name).read_bytes(),str(self.root/name),"exec",dont_inherit=True),namespace)
                self.assertNotIn("SENTINEL",namespace)
        CALLS.append(dict(case=self._testMethodName,refused=names))

    def test_v5_real_git_entrypoint_records_itself_without_allowing_reimports(self):
        marker = b'\nif __name__ == "__main__":\n    raise SystemExit(main())\n'
        self.assertEqual(TOOL_RAW.count(marker),1)
        prefix = TOOL_RAW[:TOOL_RAW.index(marker)]
        tail = json.loads("\"\\nif __name__ == \\\"__main__\\\":\\n    fixture_root = Path(__file__).resolve(strict=True).parents[2]\\n    fixture_head = git(fixture_root, [\\\"rev-parse\\\", \\\"--verify\\\", \\\"HEAD\\\"]).decode().strip()\\n    with MainVerifiedProjectImports({fixture_root: fixture_head}) as source_guard:\\n        captured = source_guard.snapshot()\\n        own = captured[str(fixture_root)][\\\"sources\\\"][RELATIVE]\\n        raw = Path(__file__).read_bytes()\\n        require(own[\\\"sha256\\\"] == hashlib.sha256(raw).hexdigest(), \\\"real reader entry binding\\\")\\n        require(own[\\\"git_blob\\\"] == git(fixture_root, [\\\"rev-parse\\\", \\\"HEAD:\\\" + RELATIVE]).decode().strip(), \\\"real reader Git blob\\\")\\n        refused = False\\n        try:\\n            exec(compile(raw, str(Path(__file__).resolve()), \\\"exec\\\", dont_inherit=True), {})\\n        except ValueError as error:\\n            refused = \\\"forbidden downstream\\\" in str(error)\\n        require(refused, \\\"entrypoint must not become a producer import exemption\\\")\\n        import types\\n        alias = types.ModuleType(\\\"_forged_reader_alias\\\")\\n        alias.__file__ = str(Path(__file__).resolve())\\n        sys.modules[alias.__name__] = alias\\n        refused_alias = False\\n        try:\\n            source_guard.snapshot()\\n        except ValueError as error:\\n            refused_alias = \\\"forbidden downstream\\\" in str(error)\\n        finally:\\n            sys.modules.pop(alias.__name__)\\n        require(refused_alias, \\\"non-entry alias must not receive entry binding exemption\\\")\\n    print(json.dumps({\\\"status\\\": \\\"PASS_REAL_GIT_ENTRYPOINT_SOURCE_CONTROL\\\",\\n        \\\"root\\\": str(fixture_root), \\\"head\\\": fixture_head, \\\"source\\\": own,\\n        \\\"direct_reexecution_refused\\\": refused, \\\"alias_refused\\\": refused_alias}, sort_keys=True))\\n\"")
        path = self.root/M.RELATIVE
        path.parent.mkdir(parents=True,exist_ok=True)
        raw = prefix+tail.encode()
        path.write_bytes(raw);path.chmod(0o644)
        git(self.root,"add","--",M.RELATIVE)
        git(self.root,"commit","--quiet","-m","Actual reader entrypoint source fixture")
        head=git(self.root,"rev-parse","HEAD").decode().strip()
        result=subprocess.run([sys.executable,"-I","-B","-S",str(path)],
            cwd=self.root,capture_output=True,timeout=120)
        self.assertEqual(result.returncode,0,result.stderr.decode())
        record=json.loads(result.stdout)
        self.assertEqual(record["status"],"PASS_REAL_GIT_ENTRYPOINT_SOURCE_CONTROL")
        self.assertEqual(record["root"],str(self.root))
        self.assertEqual(record["head"],head)
        self.assertEqual(record["source"]["sha256"],hashlib.sha256(raw).hexdigest())
        self.assertTrue(record["direct_reexecution_refused"] and record["alias_refused"])
        self.assertEqual(path.read_bytes(),raw)
        CALLS.append(dict(case=self._testMethodName,fixture=record))

if __name__=="__main__":
    started=time.time_ns()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(CurrentPublicationReaderControls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    assert TOOL.read_bytes()==TOOL_RAW,"reader source changed during controls"
    report=dict(schema="trnm.current-publication-reader-finite-controls.v5",
        status="PASS" if result.wasSuccessful() else "FAIL",tests_run=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),calls=CALLS,
        tool={"path":str(TOOL),"bytes":len(TOOL_RAW),"sha256":hashlib.sha256(TOOL_RAW).hexdigest()},
        native_execution_qualified=False,current_publications_qualified=False,production_root_mutated=False,
        fixture_kind="isolated actual Git source-loading fixtures",started_ns=started,finished_ns=time.time_ns())
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    target=CONTROL/"report.json"
    with target.open("xb") as stream:stream.write(raw)
    print(json.dumps({"status":report["status"],"report":{"path":str(target),"bytes":len(raw),
        "sha256":hashlib.sha256(raw).hexdigest()},"tests_run":result.testsRun},sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
