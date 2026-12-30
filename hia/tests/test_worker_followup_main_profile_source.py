"""Strict finite main successor controls. Data and owned filesystem fixtures only."""
from __future__ import annotations
import ast,copy,hashlib,json,os,stat,subprocess,tempfile,types,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PREFIX="hia/platform/worker_followup_main_profile_source_v1/"
PATH=ROOT/PREFIX/"source_history.py"
raw=PATH.read_bytes()
h=types.ModuleType("_main_source_controls_actual_reader")
h.__file__=str(PATH)
exec(compile(raw,str(PATH),"exec",dont_inherit=True),h.__dict__)
VALUE=h.validate_manifest((ROOT/h.CONTRACT).read_bytes())
GIT_ROOT=Path(os.environ.get("HIA_MAIN_PREDECESSOR_ROOT",str(ROOT)))


def original(name):
    return h.blob(GIT_ROOT,h.PREDECESSOR["commit"],name,VALUE["source_rules"][name]["predecessor"])


def rejected(test,values,function):
    for label,value in values:
        with test.subTest(case=label),test.assertRaises((ValueError,TypeError,KeyError)):
            function(value)


class MainSourceStructureControls(unittest.TestCase):
    def test_exact_255_plus_19_source_and_116_output_domain(self):
        self.assertEqual(h.validate_structure(copy.deepcopy(VALUE)),VALUE)
        self.assertEqual((len(h.SOURCE_NAMES),len(h.OWN),len(h.OUTPUT_NAMES)),(255,40,125))
        names=set(h.SOURCE_NAMES)|set(h.TASK_DIRECTORY_SOURCE_NAMES)|set(h.OWN)|set(h.ADDITIONAL_SOURCE_NAMES)
        self.assertEqual(len(names),346)
        self.assertEqual(tuple(sorted(names)),h.source_names(ROOT))
        self.assertFalse((set(h.SOURCE_NAMES)|set(h.OWN))&set(h.OUTPUT_NAMES))
        self.assertFalse((set(h.SOURCE_NAMES)|set(h.OWN))&set(h.DOWNSTREAM_NAMES))

    def test_unknown_missing_duplicate_source_or_output_is_refused(self):
        values=[]
        for field in ("source_rules","own_paths","generated_paths","downstream_paths"):
            v=copy.deepcopy(VALUE)
            if isinstance(v[field],dict):v[field].pop(next(iter(v[field])))
            else:v[field].pop()
            values.append((field,v))
        v=copy.deepcopy(VALUE);v["own_paths"].append(v["own_paths"][0]);values.append(("duplicate",v))
        v=copy.deepcopy(VALUE);v["unexpected"]=False;values.append(("extra",v))
        rejected(self,values,h.validate_structure)

    def test_real_predecessor_main_merge_anchors_are_literal(self):
        self.assertEqual(h.PREDECESSOR["commit"],"059d803645cc4d5c5c185d654ce031dcdb662e48")
        self.assertEqual(h.MAIN["commit"],"660e56ddb933c9a30740599d86ea932d07dc6f5e")
        self.assertEqual(h.MERGE_ANCHOR["commit"],"d0b69512db07f36d9c8b1d91f52ac9fff5ddd94d")
        values=[]
        for field in ("predecessor","main","source_merge","historical_roots","branch_anchors"):
            v=copy.deepcopy(VALUE)
            target=v[field] if "commit" in v[field] else next(iter(v[field].values()))
            target["commit"]="a"*40;values.append((field,v))
        rejected(self,values,h.validate_structure)

    def test_freeze_flags_and_scope_are_type_exact(self):
        values=[]
        for value in (False,1,"true"):
            v=copy.deepcopy(VALUE);v["final_anchors_frozen"]=value;values.append((repr(value),v))
        v=copy.deepcopy(VALUE);v["scope"]["native_execution_qualified"]=True;values.append(("false_scope",v))
        rejected(self,values,h.validate_structure)
        with self.assertRaises(ValueError):h.require_frozen({**VALUE,"final_anchors_frozen":False})

    def test_original_source_kind_cannot_be_widened(self):
        for name in (h.CORPUS,h.BUILD,h.CHECKER,h.OLD_HISTORY):
            v=copy.deepcopy(VALUE);v["source_rules"][name]["kind"]="ARBITRARY_REPIN"
            with self.subTest(name=name),self.assertRaises(ValueError):h.validate_structure(v)

    def test_unchanged_source_cannot_be_self_consistently_repinned(self):
        v=copy.deepcopy(VALUE);name=h.OLD_HISTORY
        v["source_rules"][name]["current"]["sha256"]="b"*64
        with self.assertRaises(ValueError):h.validate_structure(v)
        v=copy.deepcopy(VALUE);v["source_rules"][name]["current"]["mode"]=0o600
        with self.assertRaises(ValueError):h.validate_structure(v)

    def test_modes_bytes_and_flags_reject_boolean_integer_aliases(self):
        row=copy.deepcopy(VALUE["source_rules"][h.BUILD]["predecessor"])
        for key,value in (("mode",True),("mode","0644"),("bytes",True),("git_mode",100644)):
            bad=copy.deepcopy(row);bad[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):h.pin_shape(bad)

    def test_contract_body_digest_and_canonical_shape_are_required(self):
        raw=(ROOT/h.CONTRACT).read_bytes()
        for value in (raw+b"\n",raw.replace(b'"final_anchors_frozen": true',b'"final_anchors_frozen": false',1),b"{}"):
            with self.assertRaises(ValueError):h.validate_manifest(value)

    def test_duplicate_and_nonfinite_json_are_refused(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":Infinity}'):
            with self.assertRaises(ValueError):h.exact_json(raw)


class MainFiniteRelationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus=original(h.CORPUS)
        cls.build=original(h.BUILD)
        cls.checker=original(h.CHECKER)

    def test_exact_208_corpus_changes_keep_all_other_fields(self):
        result=h.corpus_body(self.corpus,VALUE["evidence_pin_changes"])
        before=h.exact_json(self.corpus);after=h.exact_json(result)
        self.assertEqual(h.identity(result),h.CORPUS_AFTER)
        self.assertEqual(h.object_id("blob",result),h.CORPUS_AFTER_BLOB)
        self.assertEqual(len(before["pinned_blobs"]),3878)
        changed={n for n in before["pinned_blobs"] if before["pinned_blobs"][n]!=after["pinned_blobs"][n]}
        self.assertEqual(changed,set(VALUE["evidence_pin_changes"]))
        inverse=copy.deepcopy(after)
        for name,row in VALUE["evidence_pin_changes"].items():inverse["pinned_blobs"][name]=row["before"]
        self.assertEqual(h.encoded(inverse),h.encoded(before))

    def test_corpus_missing_extra_or_wrong_before_is_refused(self):
        values=[]
        changes=copy.deepcopy(VALUE["evidence_pin_changes"]);changes.pop(next(iter(changes)));values.append(("missing",changes))
        changes=copy.deepcopy(VALUE["evidence_pin_changes"]);changes["evidence/extra.json"]=copy.deepcopy(next(iter(changes.values())));values.append(("extra",changes))
        changes=copy.deepcopy(VALUE["evidence_pin_changes"]);next(iter(changes.values()))["before"]="1"*40;values.append(("before",changes))
        rejected(self,values,lambda rows:h.corpus_body(self.corpus,rows))

    def test_arbitrary_after_pin_cannot_replace_actual_main_cohort(self):
        changes=copy.deepcopy(VALUE["evidence_pin_changes"]);row=next(iter(changes.values()))
        row["after"]="1"*40;row["main_entry"]["git_blob"]="1"*40
        with self.assertRaises(ValueError):h.corpus_body(self.corpus,changes)

    def test_corpus_whole_preimage_and_evidence_mode_are_bound(self):
        with self.assertRaises(ValueError):h.corpus_body(self.corpus+b"\n",VALUE["evidence_pin_changes"])
        changes=copy.deepcopy(VALUE["evidence_pin_changes"]);next(iter(changes.values()))["main_entry"]["git_mode"]="040000"
        with self.assertRaises(ValueError):h.corpus_body(self.corpus,changes)

    def test_only_one_arm_selector_path_changes_and_inverse_is_exact(self):
        result=h.build_body(self.build)
        self.assertEqual(result,self.build.replace(h.OLD_SELECTOR,h.NEW_SELECTOR,1))
        self.assertEqual(result.replace(h.NEW_SELECTOR,h.OLD_SELECTOR,1),self.build)
        for value in (self.build+h.OLD_SELECTOR,self.build.replace(h.OLD_SELECTOR,h.NEW_SELECTOR),b""):
            with self.assertRaises(ValueError):h.build_body(value)

    def test_registration_uses_new_checked_helper_and_preserves_old_functions(self):
        helper=h.registration_helper_source(h.identity(h.LOADED))
        result=h.registration_checker_source(self.checker,h.identity(helper))
        self.assertEqual((ROOT/h.REGISTRATION_HELPER).read_bytes(),helper)
        self.assertEqual((ROOT/h.CHECKER).read_bytes(),result)
        before={n.name:n for n in ast.parse(self.checker).body if isinstance(n,ast.FunctionDef)}
        after={n.name:n for n in ast.parse(result).body if isinstance(n,ast.FunctionDef)}
        for name,node in before.items():
            if name=="migration_inventory":continue
            self.assertEqual(ast.dump(node,include_attributes=False),ast.dump(after[name],include_attributes=False),name)
        self.assertIn("_worker_followup_main_relation",after)
        with self.assertRaises(ValueError):h.registration_checker_source(self.checker+self.checker,h.identity(helper))

    def test_epoch_consumer_fields_have_complete_exact_inverse(self):
        for name,row in VALUE["epoch_consumer_transitions"].items():
            before=row["preimage_utf8"].encode()
            after=h.epoch_consumer_body(name,row)
            self.assertEqual(after,(ROOT/name).read_bytes())
            self.assertNotEqual(before,after)
            self.assertEqual(h.identity(before),h.EPOCH_CONSUMER_PREIMAGES[name]["identity"])
            self.assertIn(h.CONTRACT_IDENTITY["sha256"].encode(),after)
            self.assertEqual(after.count(h.CONTRACT_IDENTITY["sha256"].encode()),1)
            if name.endswith(".py"):self.assertIn(b"FROZEN = True\n",after)
            elif row["kind"]=="EXACT_RUST_EPOCH_FIELDS":self.assertIn(b"const SOURCE_EPOCH_FROZEN: bool = true;",after)
            elif row["kind"]=="EXACT_JSON_MAIN_EPOCH_FIELD":self.assertEqual(h.exact_json(after)["main_epoch"],h.CONTRACT_IDENTITY)
            else:self.assertIn(b"const MAIN_EPOCH_BYTES: usize = ",after)

    def test_epoch_consumer_self_consistent_other_byte_change_is_refused(self):
        for name,row in VALUE["epoch_consumer_transitions"].items():
            bad=copy.deepcopy(row);bad["preimage_utf8"]+="\n"
            raw=bad["preimage_utf8"].encode()
            bad["preimage_identity"]=h.identity(raw);bad["preimage_git_blob"]=h.object_id("blob",raw)
            with self.subTest(name=name),self.assertRaises(ValueError):h.epoch_consumer_body(name,bad)

    def test_epoch_consumer_kind_omission_and_unknown_field_are_refused(self):
        name=next(iter(VALUE["epoch_consumer_transitions"]));row=VALUE["epoch_consumer_transitions"][name]
        values=[]
        bad=copy.deepcopy(row);bad["kind"]="GENERAL_SOURCE_REWRITE";values.append(("kind",bad))
        bad=copy.deepcopy(row);bad.pop("preimage_git_blob");values.append(("missing",bad))
        bad=copy.deepcopy(row);bad["current_sha256"]="a"*64;values.append(("cycle",bad))
        rejected(self,values,lambda value:h.epoch_consumer_body(name,value))

    def test_unfrozen_epoch_fixture_cannot_admit_current_bytes(self):
        name=next(iter(VALUE["epoch_consumer_transitions"]));row=VALUE["epoch_consumer_transitions"][name]
        for extra in ({"FINAL_ANCHORS_FROZEN":False},{"CONTRACT_IDENTITY":{"bytes":0,"sha256":"0"*64}},
                      {"CONTRACT_IDENTITY":{"bytes":True,"sha256":"a"*64}}):
            function=types.FunctionType(h.epoch_consumer_body.__code__,{**h.__dict__,**extra})
            with self.subTest(extra=extra),self.assertRaises(ValueError):function(name,row)

    def test_epoch_preimages_are_new_sources_and_outputs_remain_downstream(self):
        self.assertEqual(len(VALUE["epoch_consumer_transitions"]),6)
        self.assertTrue(set(VALUE["epoch_consumer_transitions"])<=set(h.OWN))
        self.assertFalse(set(h.OWN)&set(h.OUTPUT_NAMES))
        self.assertIsNone(VALUE["source_rules"][h.CHECKER]["current"])
        for name,row in VALUE["epoch_consumer_transitions"].items():
            self.assertNotIn("current_identity",row);self.assertNotIn("current_git_blob",row)

    def test_retained_source_and_fd_helpers_match_genuine_predecessor_ast(self):
        old=original(h.OLD_HISTORY)
        a={n.name:n for n in ast.parse(old).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
        b={n.name:n for n in ast.parse(h.LOADED).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
        names=("need","identity","object_id","encoded","exact_json","relative","canonical","state","environment","git","commit","historical_commit","pin_shape","blob","Capture","committed_files","check_snapshot")
        for name in names:self.assertEqual(ast.dump(a[name],include_attributes=False),ast.dump(b[name],include_attributes=False),name)
        for oldname,newname in (("execution_binding","legacy_execution_binding"),("contract_binding","legacy_contract_binding")):
            expected=copy.deepcopy(a[oldname]);expected.name=newname
            if oldname=="contract_binding":
                for node in ast.walk(expected):
                    if isinstance(node,ast.Name) and node.id=="execution_binding":node.id="legacy_execution_binding"
            self.assertEqual(ast.dump(expected,include_attributes=False),ast.dump(b[newname],include_attributes=False))


class MainPhysicalIntervalControls(unittest.TestCase):
    def test_capture_reads_owned_file_and_rejects_symlink_or_hardlink(self):
        with tempfile.TemporaryDirectory(prefix="trnm-main-source-controls-") as tmp:
            root=Path(tmp);file=root/"source.py";file.write_bytes(b"original\n")
            with h.Capture(root) as cap:self.assertEqual(cap.take("source.py"),b"original\n")
            (root/"alias.py").symlink_to(file)
            with h.Capture(root) as cap,self.assertRaises(ValueError):cap.take("alias.py")
            os.link(file,root/"hard.py")
            with h.Capture(root) as cap,self.assertRaises(ValueError):cap.take("source.py")

    def test_write_then_restore_bytes_is_detected_by_physical_interval(self):
        with tempfile.TemporaryDirectory(prefix="trnm-main-source-controls-") as tmp:
            root=Path(tmp);path=root/"source.py";path.write_bytes(b"original\n")
            cap=h.Capture(root)
            try:
                cap.take("source.py");path.write_bytes(b"changed!\n");path.write_bytes(b"original\n")
                with self.assertRaises(ValueError):cap.check()
            finally:
                for fd in cap.fds.values():os.close(fd)

    def test_path_replacement_with_equal_bytes_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="trnm-main-source-controls-") as tmp:
            root=Path(tmp);path=root/"source.py";path.write_bytes(b"original\n")
            cap=h.Capture(root)
            try:
                cap.take("source.py");other=root/"other";other.write_bytes(path.read_bytes());os.replace(other,path)
                with self.assertRaises(ValueError):cap.check()
            finally:
                for fd in cap.fds.values():os.close(fd)

    def make_index(self,root):
        h.git(root,"init","-q")
        (root/"source.py").write_bytes(b"original\n")
        h.git(root,"add","--","source.py")
        return Path(h.git(root,"rev-parse","--path-format=absolute","--git-path","index").decode().strip())

    def test_actual_named_index_positive_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory(prefix="trnm-main-index-controls-") as tmp:
            root=Path(tmp);index=self.make_index(root)
            with h.IndexCapture(root) as held:self.assertEqual(held.snapshot()["identity"],h.identity(index.read_bytes()))
            target=index.with_name("retained-index");index.rename(target);index.symlink_to(target)
            with self.assertRaises(ValueError):h.IndexCapture(root)

    def test_index_write_restore_and_logical_flags_are_both_rejected(self):
        with tempfile.TemporaryDirectory(prefix="trnm-main-index-controls-") as tmp:
            root=Path(tmp);index=self.make_index(root)
            held=h.IndexCapture(root)
            try:
                raw=index.read_bytes();index.write_bytes(raw)
                with self.assertRaises(ValueError):held.check()
            finally:os.close(held.fd)
            held=h.IndexCapture(root)
            try:
                h.git(root,"update-index","--assume-unchanged","--","source.py")
                with self.assertRaises(ValueError):held.check()
            finally:os.close(held.fd)



class MainPredecessorObservationControls(unittest.TestCase):
    def observation(self):
        from hia.tests.test_worker_followup_main_publications import history_fixture,observation
        return observation(history_fixture())["actual_source_contract_observation"]

    def test_complete_typed_predecessor_record_binds_successor(self):
        value=self.observation();bound=h.contract_binding(value)
        self.assertTrue(bound["genuine_predecessor_verified"])
        self.assertEqual(len(bound["genuine_predecessor_observations"]),2)
        self.assertNotEqual(value["historical_executions"][0]["argv"][5],bound["historical_executions"][0]["argv"][5])

    def test_only_validated_inner_and_outer_cache_locators_normalize(self):
        a=self.observation();b=copy.deepcopy(a)
        for i in range(2):
            record=b["genuine_predecessor_observations"][i]
            for receipt in record["actual_source_contract_observation"]["historical_executions"]:
                receipt["argv"][5]="pycache_prefix=/tmp/trnm-combined-history-pycache-1234abcd"
            record["view"]["source_contract"]=h.legacy_contract_binding(record["actual_source_contract_observation"])
            b["historical_executions"][i]["argv"][5]="pycache_prefix=/tmp/trnm-main-predecessor-pycache-1234abcd"
            b["historical_executions"][i]["stdout"]=h.identity(h.encoded(record))
        self.assertEqual(h.encoded(h.contract_binding(a)),h.encoded(h.contract_binding(b)))
        self.assertNotEqual(a,b)

    def test_wrong_genuine_predecessor_head_tree_or_type_is_refused(self):
        for key,value in (("expected_head","a"*40),("source_tree","a"*40),("committed_source_verified",1),("file_projection_performed",0),("schema","unknown")):
            bad=self.observation();record=bad["genuine_predecessor_observations"][0]
            record["actual_source_contract_observation"][key]=value
            record["view"]["source_contract"]=h.legacy_contract_binding(record["actual_source_contract_observation"])
            bad["historical_executions"][0]["stdout"]=h.identity(h.encoded(record))
            with self.subTest(key=key),self.assertRaises(ValueError):h.contract_binding(bad)

    def test_complete_source_and_physical_fields_are_not_discarded(self):
        a=self.observation();b=copy.deepcopy(a)
        b["predecessor_source_states"]={"actual_source":{"physical":[1,2,3]}}
        self.assertNotEqual(h.encoded(h.contract_binding(a)),h.encoded(h.contract_binding(b)))
        bad=self.observation();record=bad["genuine_predecessor_observations"][0]
        name=next(iter(record["actual_source_contract_observation"]["current_sources"]))
        record["actual_source_contract_observation"]["current_sources"][name]["mode"]=True
        record["view"]["source_contract"]=h.legacy_contract_binding(record["actual_source_contract_observation"])
        bad["historical_executions"][0]["stdout"]=h.identity(h.encoded(record))
        with self.assertRaises(ValueError):h.contract_binding(bad)

    def test_unowned_cache_or_unmatched_actual_stream_identity_is_refused(self):
        for mutate in (
            lambda v:v["historical_executions"][0]["argv"].__setitem__(5,"pycache_prefix=/tmp/foreign-1234abcd"),
            lambda v:v["historical_executions"][0].update(returncode=True),
            lambda v:v["historical_executions"][0].update(stdout=h.identity(b"not the actual record")),
            lambda v:v["historical_executions"][0]["isolated_bytecode_cache"].update(removed_after=False)):
            value=self.observation();mutate(value)
            with self.assertRaises(ValueError):h.contract_binding(value)


class MainTaskDirectorySuccessorControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k=h.task_directory_bodies(GIT_ROOT,VALUE)
        cls.host=VALUE["task_directory_host_successor"]

    def test_actual_109_sources_five_path_successor_and_two_merges(self):
        self.assertEqual(len(self.k),109)
        self.assertEqual(h.task_directory_host_objects(GIT_ROOT,VALUE,self.k),self.host)
        self.assertEqual(self.host["source_anchor"]["commit"],"9a6b6b2cd2525c99b25f5790d045c342e989b948")
        self.assertEqual(self.host["integration_anchor"]["commit"],"86a2c2aa53c8b1f9da3992307947f56a2bea57a0")

    def test_original_k_source_domain_is_literal_and_type_exact(self):
        for edit in (lambda v:v["sources"].pop(next(iter(v["sources"]))),
                     lambda v:v["changed_sources"].pop(),
                     lambda v:v["anchor"].update(commit="a"*40),
                     lambda v:next(iter(v["sources"].values())).update(mode=True)):
            bad=copy.deepcopy(VALUE["task_directory"]);edit(bad)
            with self.assertRaises(ValueError):h.task_directory_body(bad)

    def test_host_predicate_exact_whole_body_inverse(self):
        name=self.host["source_name"];old=self.k[name]
        current=h.task_directory_host_body(old,self.host)
        before,after=(self.host["edit"][k].encode() for k in ("before","after"))
        self.assertEqual(current.replace(after,before,1),old)
        self.assertEqual(h.identity(current),{k:self.host["changes"][name]["after"][k] for k in ("bytes","sha256")})
        for raw in (old+b"\n",bytearray(old),current):
            with self.assertRaises(ValueError):h.task_directory_host_body(raw,self.host)

    def test_successor_anchor_delta_types_and_extra_fields_refuse(self):
        edits=(lambda v:v["source_anchor"].update(commit="0"*40),
               lambda v:v["changes"].pop(next(iter(v["changes"]))),
               lambda v:v.update(extra=False),
               lambda v:v["changes"][v["source_name"]]["after"].update(bytes=True),
               lambda v:v["changes"][v["source_name"]]["after"].update(mode="0644"),
               lambda v:v["edit"].update(after=v["edit"]["after"]+" "))
        for edit in edits:
            bad=copy.deepcopy(self.host);edit(bad)
            with self.assertRaises(ValueError):h.task_directory_host_successor(bad)

    def test_single_registry_foundation_preserves_all_other_fields(self):
        raw=original(h.REGISTRY);a=h.exact_json(raw);b=h.exact_json(h.registry_body(raw))
        self.assertEqual(len(b["native_foundations"]),len(a["native_foundations"])+1)
        self.assertEqual(b["native_foundations"][-1],h.TASK_DIRECTORY_FOUNDATION)
        b["native_foundations"].pop()
        self.assertEqual(h.encoded(b),h.encoded(a))
        for bad in (raw+b"\n",b" "+raw):
            with self.assertRaises(ValueError):h.registry_body(bad)

    def test_corpus_registry_pin_is_only_change_after_real208(self):
        raw=original(h.CORPUS);registry=original(h.REGISTRY)
        intermediate=h.corpus_body(raw,VALUE["evidence_pin_changes"])
        final=h.registered_corpus_body(intermediate,registry,h.registry_body(registry))
        a=h.exact_json(intermediate);b=h.exact_json(final)
        changed={k for k in a["pinned_blobs"] if a["pinned_blobs"][k]!=b["pinned_blobs"][k]}
        self.assertEqual(changed,{h.REGISTRY})
        b["pinned_blobs"][h.REGISTRY]=a["pinned_blobs"][h.REGISTRY]
        self.assertEqual(h.encoded(b),h.encoded(a))
        self.assertEqual(h.identity(final),h.CORPUS_CURRENT)

    def test_task_lock_whole_owner_inverse_and_scope(self):
        raw=h.task_lock_source(GIT_ROOT,VALUE);row=VALUE["task_lock"]
        actual=h.task_lock_body(raw,row);inverse=actual
        for edit in reversed(row["edits"]):
            inverse=inverse.replace(edit["after"].encode(),edit["before"].encode(),1)
        self.assertEqual(inverse,raw)
        for bad in (raw+b"\n",bytearray(raw)):
            with self.assertRaises(ValueError):h.task_lock_body(bad,row)
        changed=copy.deepcopy(row);changed["edits"]=changed["edits"][:1]
        with self.assertRaises(ValueError):h.task_lock_body(raw,changed)

    def test_all_six_epoch_languages_have_exact_fixed_preimages(self):
        kinds={r["kind"] for r in VALUE["epoch_consumer_transitions"].values()}
        self.assertEqual(kinds,{"EXACT_PYTHON_EPOCH_FIELDS","EXACT_RUST_EPOCH_FIELDS","EXACT_JSON_MAIN_EPOCH_FIELD","EXACT_RUST_MAIN_EPOCH_FIELDS"})
        for name,row in VALUE["epoch_consumer_transitions"].items():
            with self.subTest(path=name):
                bad=copy.deepcopy(row);bad["preimage_identity"]["bytes"]=True
                with self.assertRaises(ValueError):h.epoch_consumer_body(name,bad)


if __name__=="__main__":
    unittest.main()
