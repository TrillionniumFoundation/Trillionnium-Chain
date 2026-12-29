#!/usr/bin/env python3
"""V4 receipt-shape and source-preservation controls; fixtures qualify no native execution."""
import ast, copy, hashlib, json, sys, unittest
from pathlib import Path
CI = Path(__file__).resolve().parent
sys.path.insert(0, str(CI))
import run_generation_witness_owned_transport_current_v4 as current


def seal(row):
    raw = json.dumps(row["producer_graph"], sort_keys=True, separators=(",", ":"),
                     ensure_ascii=True, allow_nan=False).encode()
    row["producer_metadata"]["source_graph"] = {
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return row


def fixture():
    # Synthetic counts exercise only the post-reader shape contract.
    head, root = "a" * 40, "/explicit-metadata-fixture"
    graph = dict(schema=current.GRAPH_SCHEMA, expected_head=head, source_root=root,
                 workspace_members=3, locked_registry_packages=2, resolved_registry_packages=1,
                 native_execution_qualified=False, whole_chain_native=False,
                 default_normalized_graph={"bytes": 17, "sha256": "1" * 64})
    meta = dict(schema=current.METADATA_SCHEMA, expected_head=head, workspace_members=3,
                locked_registry_packages=2, resolved_registry_packages=1,
                locked_archives={"fixture-a": {}, "fixture-b": {}},
                normalized_graph=copy.deepcopy(graph["default_normalized_graph"]),
                metadata_value_verified=True, raw_command_receipt_required=True,
                registry_extracted_sources_verified=False, native_execution_qualified=False)
    return seal(dict(schema=current.INPUT_SCHEMA, status="PASS", source_unchanged=True,
                     expected_head=head, root=root, workspace_members=3, locked_archive_count=2,
                     producer_graph=graph, producer_metadata=meta))


class ReceiptShapes(unittest.TestCase):
    def test_explicit_shape_fixture_has_no_native_claim(self):
        self.assertEqual(current.require_current_profile(fixture())["authority"],
                         "scripts/ci/hia_exact_ci_graph_v63.py")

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
        path=current.ROOT/"scripts/ci/run_generation_witness_owned_transport_current_v3.py"
        raw=path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "0fe663a8df8812a3e32246eefb04a563750070623cc5bd8e1fb3b2deec9cc16c")
        old={n.name:n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
        new={n.name:n for n in ast.parse(Path(current.__file__).read_bytes()).body if isinstance(n,ast.FunctionDef)}
        for name in ("retained_driver","qualify","main"):
            with self.subTest(name=name):
                self.assertEqual(ast.dump(old[name],include_attributes=False),
                                 ast.dump(new[name],include_attributes=False))

    def test_complete_reader_precedes_shape_validation(self):
        node=next(n for n in ast.parse(Path(current.__file__).read_bytes()).body
                  if isinstance(n,ast.FunctionDef) and n.name=="load_current_inputs")
        calls=[n for n in ast.walk(node) if isinstance(n,ast.Call)]
        full=[n for n in calls if ast.unparse(n.func)=="inputs.load_inputs"]
        shape=[n for n in calls if ast.unparse(n.func)=="require_current_profile"]
        self.assertEqual(len(full),1);self.assertEqual(len(shape),1)
        self.assertEqual([ast.unparse(a) for a in full[0].args],["path","ROOT","expected_head"])
        self.assertLess(full[0].lineno,shape[0].lineno)


if __name__=="__main__":
    unittest.main()
