#!/usr/bin/env python3
"""V6 merged receipt controls; data fixtures qualify no native execution."""
import ast, copy, hashlib, json, re, sys, textwrap, unittest
from pathlib import Path
CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_witness_owned_transport_current_v6 as current


def seal(row):
    raw = json.dumps(row["producer_graph"], sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode()
    row["producer_metadata"]["source_graph"] = {
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    row["producer_metadata"]["historical_domains"] = current.graph_compat.identity(
        current.graph_compat.encoded(row["producer_graph"].get("historical_domains", {})))
    return row


def fixture():
    # Synthetic values exercise only the post-reader shape contract.
    head, root = "a" * 40, "/explicit-metadata-fixture"
    identity = {"bytes": 19, "sha256": "2" * 64}
    roots = {role: "/explicit-history-" + role for role in current.HISTORICAL_ROOT_FIELDS}
    graph = dict(schema=current.GRAPH_SCHEMA, expected_head=head, source_root=root, source_tree="b"*40,
                 workspace_members=3, locked_registry_packages=2, resolved_registry_packages=1,
                 native_execution_qualified=False, whole_chain_native=False,
                 default_normalized_graph={"bytes": 17, "sha256": "1" * 64},
                 historical_roots=roots, historical_root=roots["baseline"],
                 historical_commit=current.graph_compat.ROOTS["baseline"][0],
                 historical_tree=current.graph_compat.ROOTS["baseline"][1],
                 historical_domains={role: {"head": pair[0], "tree": pair[1],
                     "artifacts": {"fixture": {**identity, "git_blob": "c"*40}},
                     "source_maps": dict(identity), "normalized_payload": dict(identity)}
                     for role, pair in current.graph_compat.ROOTS.items()},
                 phase2_commit="56eb81595334cead1980e5efc7a1370cd2175728",
                 phase2_tree="1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6",
                 reader_closure={"fixture.py": dict(identity)}, graph_keys=sorted(current.graph_compat.GRAPH_KEYS),
                 normalized_graphs={name:dict(identity) for name in current.graph_compat.GRAPH_KEYS},
                 selected_consumers={name:{} for name in ("current_executor_profile_only","current_executor_native_both",
                                                          "current_bench_profile_only","current_bench_native_both")},
                 authority_graph_count=12,
                 metadata_capture_contract={"metadata_commands":12,"tool_version_commands":2,"raw_streams":28})
    for name in ("authority", "normalized_graph_archive", "full_source_binding", "producer_lock",
                 "combined_source_epoch", "current_product_inputs"):
        graph[name] = dict(identity)
    meta = dict(schema=current.METADATA_SCHEMA, expected_head=head, workspace_members=3,
                locked_registry_packages=2, resolved_registry_packages=1,
                locked_archives={"fixture-a": dict(identity), "fixture-b": dict(identity)},
                normalized_graph=copy.deepcopy(graph["default_normalized_graph"]),
                combined_source_epoch=copy.deepcopy(graph["combined_source_epoch"]),
                current_product_inputs=copy.deepcopy(graph["current_product_inputs"]),
                metadata_value_verified=True, raw_command_receipt_required=True,
                registry_extracted_sources_verified=False, native_execution_qualified=False)
    fields, env = {}, {}
    for role, (field, key) in current.HISTORICAL_ROOT_FIELDS.items():
        fields[field] = roots[role]
        env[key] = roots[role]
    return seal(dict(schema=current.INPUT_SCHEMA, status="PASS", source_unchanged=True,
                     expected_head=head, root=root, workspace_members=3, locked_archive_count=2,
                     producer_graph=graph, producer_metadata=meta, env=env, **fields))


class ReceiptShapes(unittest.TestCase):
    def test_explicit_shape_fixture_has_no_native_claim(self):
        self.assertEqual(current.require_current_profile(fixture())["authority"],
                         "scripts/ci/hia_exact_ci_graph_v65.py")

    def test_legacy_and_incomplete_records_are_refused(self):
        cases = [None, [], True, {}, {"producer_graph": []}]
        for group in (None, "producer_graph", "producer_metadata"):
            row=fixture();(row if group is None else row[group])["schema"]="historical-v42"
            cases.append(seal(row))
        for row in cases:
            with self.subTest(row=row), self.assertRaises(ValueError):
                current.require_current_profile(row)

    def test_counts_are_complete_positive_integers(self):
        fields=[(g,n) for g in ("producer_graph","producer_metadata")
                for n in ("workspace_members","locked_registry_packages","resolved_registry_packages")]
        fields += [(None,"workspace_members"),(None,"locked_archive_count")]
        for group,name in fields:
            for value in (None,False,True,"3",3.0,0,-1,999):
                row=fixture();(row if group is None else row[group])[name]=value;seal(row)
                with self.subTest(group=group,name=name,value=value), self.assertRaisesRegex(ValueError,"counts"):
                    current.require_current_profile(row)

    def test_canonical_identities_bind_the_complete_graph(self):
        for group,name in (("producer_metadata","source_graph"),
                           ("producer_metadata","normalized_graph"),
                           ("producer_graph","default_normalized_graph")):
            for value in (None,{},{"bytes":True,"sha256":"1"*64},
                          {"bytes":1,"sha256":"z"*64},
                          {"bytes":1,"sha256":"1"*64,"extra":0}):
                row=fixture();row[group][name]=value
                with self.subTest(group=group,name=name,value=value), self.assertRaises(ValueError):
                    current.require_current_profile(row)
        row=fixture();row["producer_graph"]["unbound_change"]="substitution"
        with self.assertRaisesRegex(ValueError,"complete graph identities"):
            current.require_current_profile(row)
        row=fixture();row["producer_metadata"]["normalized_graph"]["sha256"]="2"*64
        with self.assertRaisesRegex(ValueError,"complete graph identities"):
            current.require_current_profile(row)

    def test_source_heads_roots_and_preparation_must_agree(self):
        for group in (None,"producer_graph","producer_metadata"):
            for value in (None,True,"b"*40,"a"*39):
                row=fixture();(row if group is None else row[group])["expected_head"]=value;seal(row)
                with self.subTest(group=group,value=value), self.assertRaisesRegex(ValueError,"heads"):
                    current.require_current_profile(row)
        for group,key,value in (("producer_graph","source_root","/another"),
                                (None,"status","FAIL"),(None,"source_unchanged",1)):
            row=fixture();(row if group is None else row[group])[key]=value;seal(row)
            with self.subTest(key=key),self.assertRaises(ValueError):
                current.require_current_profile(row)

    def test_scope_claims_use_literal_booleans(self):
        fields=[("producer_graph","native_execution_qualified",False),
                ("producer_graph","whole_chain_native",False),
                ("producer_metadata","native_execution_qualified",False),
                ("producer_metadata","registry_extracted_sources_verified",False),
                ("producer_metadata","metadata_value_verified",True),
                ("producer_metadata","raw_command_receipt_required",True)]
        for group,name,expected in fields:
            for value in (None,0,1,"false",[],not expected):
                row=fixture();row[group][name]=value;seal(row)
                with self.subTest(group=group,name=name,value=value),self.assertRaisesRegex(ValueError,"scope"):
                    current.require_current_profile(row)

    def test_archive_roster_is_complete(self):
        for value in (None,[],{},{"one":{}}):
            row=fixture();row["producer_metadata"]["locked_archives"]=value
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,"roster"):
                current.require_current_profile(row)


class OriginalExecutionPreservation(unittest.TestCase):
    def test_original_execution_functions_are_unchanged(self):
        path=current.ROOT/"scripts/ci/run_generation_witness_owned_transport_current_v4.py"
        raw=path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "184ab236b5b989025d93d19015ad3a9b54552b7871d2cb601775c3ba9040595c")
        old={n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
        new={n.name:n for n in ast.parse(Path(current.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)}
        for name in ("retained_driver","qualify","main"):
            with self.subTest(name=name):
                observed=copy.deepcopy(new["_qualify_current" if name=="qualify" else name])
                observed.name=name
                self.assertEqual(ast.dump(old[name],include_attributes=False),
                                 ast.dump(observed,include_attributes=False))

    def test_complete_reader_precedes_shape_validation(self):
        node=next(n for n in ast.parse(Path(current.__file__).read_bytes()).body
                  if isinstance(n,ast.FunctionDef) and n.name=="load_current_inputs")
        calls=[n for n in ast.walk(node) if isinstance(n,ast.Call)]
        full=[n for n in calls if ast.unparse(n.func)=="inputs.load_inputs"]
        shape=[n for n in calls if ast.unparse(n.func)=="require_current_profile"]
        self.assertEqual(len(full),1);self.assertEqual(len(shape),1)
        self.assertEqual([ast.unparse(a) for a in full[0].args],["path","ROOT","expected_head"])
        self.assertLess(full[0].lineno,shape[0].lineno)

class MergedHistoricalAdmission(unittest.TestCase):
    def test_four_receipt_and_environment_roots_are_exact(self):
        for role,(field,key) in current.HISTORICAL_ROOT_FIELDS.items():
            for where in ("descriptor","receipt","environment"):
                row=fixture()
                target=row["producer_graph"]["historical_roots"] if where=="descriptor" else (row if where=="receipt" else row["env"])
                target[role if where=="descriptor" else (field if where=="receipt" else key)]="/wrong-history"
                seal(row)
                with self.subTest(role=role,where=where),self.assertRaises(ValueError):
                    current.require_current_profile(row)

    def test_historical_domains_keep_actual_commit_and_tree(self):
        for role in current.graph_compat.ROOTS:
            for field in ("head","tree"):
                row=fixture();row["producer_graph"]["historical_domains"][role][field]="c"*40;seal(row)
                with self.subTest(role=role,field=field),self.assertRaises(ValueError):
                    current.require_current_profile(row)
        for field in ("historical_commit","historical_tree","phase2_commit","phase2_tree"):
            row=fixture();row["producer_graph"][field]="c"*40;seal(row)
            with self.subTest(field=field),self.assertRaises(ValueError):
                current.require_current_profile(row)

    def test_aliases_nested_and_noncanonical_roots_are_refused(self):
        for value in ("/explicit-metadata-fixture", "/explicit-metadata-fixture/sub",
                      "/explicit-history-baseline", "/explicit-history-baseline/sub",
                      "/part/../other", "relative", True):
            row=fixture();role="incoming";field,key=current.HISTORICAL_ROOT_FIELDS[role]
            row["producer_graph"]["historical_roots"][role]=value;row[field]=value;row["env"][key]=value;seal(row)
            with self.subTest(value=value),self.assertRaises(ValueError):
                current.require_current_profile(row)

    def test_missing_extra_history_or_changed_metadata_binding_is_refused(self):
        for field in ("historical_roots","historical_domains"):
            for action in ("missing","extra"):
                row=fixture();value=row["producer_graph"][field]
                if action=="missing":value.pop("baseline")
                else:value["undeclared"]={"head":"d"*40,"tree":"e"*40}
                seal(row)
                with self.subTest(field=field,action=action),self.assertRaises(ValueError):
                    current.require_current_profile(row)
        row=fixture();row["producer_metadata"]["historical_domains"]["sha256"]="3"*64
        with self.assertRaises(ValueError):current.require_current_profile(row)

    def test_public_execution_enters_verified_scope_before_retained_body(self):
        nodes={n.name:n for n in ast.parse(Path(current.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)}
        body=[n for n in nodes["qualify"].body if not isinstance(n,ast.Expr)]
        self.assertEqual(len(body),1);self.assertIsInstance(body[0],ast.With)
        self.assertEqual(ast.unparse(body[0].items[0].context_expr),"inputs.verified_imports(ROOT, expected_head)")
        self.assertEqual(ast.unparse(body[0].body[0].value),
                         "_qualify_current(input_receipt, expected_head, output, original_root)")
        required={"scripts/ci/run_generation_witness_owned_transport_current_v6.py",
                  "scripts/ci/test_generation_witness_owned_transport_current_v6.py",
                  ".github/workflows/generation-witness-owned-transport-current-v6.yml",
                  "scripts/ci/hia_exact_ci_inputs_v65.py","scripts/ci/hia_exact_current_graph_v65.py"}
        self.assertTrue(required<=set(current.CI_FILES))

    def test_bootstrap_uses_current_git_and_full_reader_before_shape(self):
        nodes={n.name:n for n in ast.parse(Path(current.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)}
        text=ast.unparse(nodes["_committed_module"])
        for literal in ("ls-tree","rev-parse","HEAD","st_nlink","100755"):
            self.assertIn(literal,text)
        call=next(n for n in ast.walk(nodes["require_current_profile"])
                  if isinstance(n,ast.Call) and ast.unparse(n.func)=="require_historical_context")
        self.assertEqual([ast.unparse(a)for a in call.args],["prepared"])


    def test_workflow_receipt_programs_use_verified_source_execution(self):
        path=Path(current.__file__).resolve().parents[2]/".github/workflows/generation-witness-owned-transport-current-v6.yml"
        programs=re.findall(r"<<'PY'\n(.*?)^          PY$",path.read_text(),re.M|re.S)
        self.assertEqual(len(programs),2)
        actual={n.name:n for n in ast.parse(Path(current.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)}
        for number,program in enumerate(programs):
            tree=ast.parse(textwrap.dedent(program))
            imports=[alias.name for node in ast.walk(tree) if isinstance(node,ast.Import)for alias in node.names]
            self.assertNotIn("hia_exact_ci_inputs_v65",imports)
            functions={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
            self.assertEqual(ast.dump(functions["_committed_module"],include_attributes=False),
                             ast.dump(actual["_committed_module"],include_attributes=False))
            contexts=[n for n in tree.body if isinstance(n,ast.With)
                      and ast.unparse(n.items[0].context_expr.func)=="inputs.verified_imports"]
            self.assertEqual(len(contexts),1)
            calls=[n for n in ast.walk(tree)if isinstance(n,ast.Call)
                   and ast.unparse(n.func)in("inputs.load_inputs","inputs.source_snapshot")]
            self.assertTrue(calls)
            for call in calls:
                self.assertGreater(call.lineno,contexts[0].lineno)
                self.assertLessEqual(call.end_lineno,contexts[0].end_lineno)
            if number==0:
                unit=next(n for n in ast.walk(tree)if isinstance(n,ast.FunctionDef)and n.name=="unit_command")
                scope={"sys":sys}
                exec(compile(ast.Module(body=[unit],type_ignores=[]),"workflow-unit-command","exec"),scope)
                command=scope["unit_command"](["test_generation_witness_owned_transport_current_v6"],16,
                                             Path("/syntax-only-not-created.json"),"a"*40)
                child=ast.parse(command[-1])
                nested=next(n for n in child.body if isinstance(n,ast.With))
                self.assertEqual(ast.unparse(nested.items[0].context_expr.func),"inputs.verified_imports")
                methods=next(n for n in ast.walk(child)if isinstance(n,ast.Call)
                             and ast.unparse(n.func)=="unittest.defaultTestLoader.loadTestsFromNames")
                self.assertGreater(methods.lineno,nested.lineno)
                self.assertLessEqual(methods.end_lineno,nested.end_lineno)
                exits=[n for n in ast.walk(child)if isinstance(n,ast.Raise)
                       and isinstance(n.exc,ast.Call)and ast.unparse(n.exc.func)=="SystemExit"]
                self.assertEqual(len(exits),1)
                self.assertIn(exits[0],child.body)
                self.assertGreater(exits[0].lineno,nested.end_lineno)
                self.assertFalse(any(isinstance(n,ast.Raise)and isinstance(n.exc,ast.Call)
                                     and ast.unparse(n.exc.func)=="SystemExit"for n in ast.walk(nested)))



class CombinedWitnessAdmission(unittest.TestCase):
    def test_combined_epoch_and_products_cannot_change_identity_or_type(self):
        for name in ("combined_source_epoch", "current_product_inputs"):
            for value in (None, {}, {"bytes": True, "sha256": "a"*64},
                          {"bytes": 19, "sha256": "3"*64}):
                row = fixture()
                row["producer_metadata"][name] = value
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    current.require_current_profile(row)

    def test_all_ten_roles_and_four_graph_domains_remain_explicit(self):
        self.assertEqual(set(current.HISTORICAL_ROOT_FIELDS),
            {"baseline","source_parent","incoming","publication_parent","subreaper","T","S","D","N","phase2"})
        self.assertEqual(set(current.graph_compat.ROOTS), {"baseline","source_parent","incoming","node_parent"})
        self.assertEqual(current.graph_compat.ROOTS["node_parent"][0],
                         "825a83e79108ec509cdd21e20d318c9f91711945")

    def test_complete_new_receipt_fields_are_not_optional(self):
        for group in ("producer_graph","producer_metadata"):
            for name in ("combined_source_epoch","current_product_inputs"):
                row = fixture()
                del row[group][name]
                seal(row)
                with self.subTest(group=group,name=name), self.assertRaises(ValueError):
                    current.require_current_profile(row)
        row = fixture()
        row["producer_metadata"]["undeclared"] = 0
        with self.assertRaises(ValueError):
            current.require_current_profile(row)

    def test_workflow_supplies_actual_graph_control_environment(self):
        path=Path(current.__file__).resolve().parents[2]/".github/workflows/generation-witness-owned-transport-current-v6.yml"
        program=textwrap.dedent(re.findall(r"<<'PY'\n(.*?)^          PY$",path.read_text(),re.M|re.S)[0])
        tree=ast.parse(program)
        context=next(n for n in tree.body if isinstance(n,ast.With))
        assignments=[n for n in context.body if isinstance(n,ast.Assign)
                     and any(isinstance(t,ast.Name)and t.id in("roots","control_env")for t in n.targets)]
        update=next(n for n in context.body if isinstance(n,ast.Expr)and isinstance(n.value,ast.Call)
                    and ast.unparse(n.value.func)=="control_env.update")
        import types
        roots={role:"/explicit-"+role for role,_,_ in current.graph_compat.ROOT_PARAMETERS}
        env={name:roots[role] for role,_,name in current.graph_compat.ROOT_PARAMETERS}
        env.update(CARGO_HOME="/explicit-cargo-home",EXPECTED_HEAD="a"*40)
        namespace={"Path":Path,"os":types.SimpleNamespace(environ=env),"root":Path("/explicit-current"),
                   "graph_output":Path("/explicit-graph"),"env":env,
                   "inputs":types.SimpleNamespace(ROOT_PARAMETERS=current.graph_compat.ROOT_PARAMETERS)}
        exec(compile(ast.Module(body=[*assignments,update],type_ignores=[]),str(path),"exec"),namespace)
        actual=namespace["control_env"]
        for role,arg,_ in current.graph_compat.ROOT_PARAMETERS:
            self.assertEqual(actual["HIA_V65_"+arg.upper()],roots[role])
        self.assertEqual(actual["HIA_V65_CARGO_HOME"],env["CARGO_HOME"])
        self.assertIn('timeout-minutes: 90',path.read_text())
        self.assertIn('44741f8fbd3315f1a2abdc567d715149cbdac898',path.read_text())
        self.assertIn('f33d8da316de8fdf27b504371f1a5310997ff548',path.read_text())

if __name__=="__main__":
    unittest.main()
