#!/usr/bin/env python3
"""Finite Git/source-loader and DAG controls; does not run native publishers."""
from __future__ import annotations
import hashlib, importlib, importlib.util, json, os, py_compile, subprocess, sys, time, types, unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).absolute().parent
TOOL=Path(os.environ.get("TRNM_PUBLICATION_READER",str(HERE.parent/"verify_checked_checkout_publications_v3.py")))
CONTROL=Path(os.environ["TRNM_PUBLICATION_CONTROL_ROOT"]).absolute()
spec=importlib.util.spec_from_file_location("checked_publication_reader_v3",TOOL)
M=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=M
spec.loader.exec_module(M)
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
        self.assertEqual(len(M.DOWNSTREAM_SOURCES),6)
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
        self.assertEqual(len(M.DOWNSTREAM_RUNTIME_SOURCES),21)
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

if __name__=="__main__":
    started=time.time_ns()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(CurrentPublicationReaderControls)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    assert TOOL.read_bytes()==TOOL_RAW,"reader source changed during controls"
    report=dict(schema="trnm.current-publication-reader-finite-controls.v3",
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
