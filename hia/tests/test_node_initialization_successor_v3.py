"""Exact V3 admission negatives and small real archive parsing controls."""
import copy, json, tempfile, unittest
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a,source_census as c

def raw(j):return (json.dumps(j,sort_keys=True,indent=2)+"\n").encode()
def fakepin():return a.identity(b"review")
def scope():
    modes=lambda:{"modified":[],"added":[],"admitted":[]}
    paths={role:modes() for role in (*a.ROLES,"coordination")}
    paths["coordination"]["added"]=[a.SCOPE]
    for role,path in (("transport","trillionnium/crates/trnm-transport/build.rs"),
                      ("da","trillionnium/crates/trnm-data-availability/build.rs"),
                      ("worker","trillionnium/crates/trnm-worker-agent/build.rs")):
        paths[role]["modified"]=[path]
    build={n:fakepin() for n in a.BUILD_ENTRIES}
    dynamic={p+"/build.rs":{"paths":[p+"/Cargo.toml"],"env":["NATIVE_PROFILE"],"raw":fakepin(),"generated":{}}
             for p in (*a.PACKAGE_ROOTS["worker"],*a.PACKAGE_ROOTS["da"],a.PACKAGE_ROOTS["transport"][0])}
    for label,source in a.WORKER_LINKER_SOURCE.items():
        f=f"debug/build/trnm-worker-task-state-boundary-{'1'*16}/out/{label}_{fakepin()['sha256'][:16]}.ld"
        dynamic[a.WORKER_AGENT_BUILD]["generated"][f]={"source":source,"identity":fakepin()}
    artifacts={k:{"path":v,"encoded":fakepin(),"archive":fakepin(),"members":{"member.o":fakepin()},
                  "receipt":{"path":a.RECEIPTS[k],"identity":fakepin()}} for k,v in a.ARTIFACTS.items()}
    evidence={r:{"path":{"worker":"hia/qualification/worker-test/report.json",
                         "transport":"hia/qualification/tcp-frame-test/report.json",
                         "da":"hia/qualification/fixed-hash32-text-test/report.json"}[r],
                  "identity":fakepin(),"fields":{"schema":"actual-test"},
                  "artifacts":sorted(k for k in a.ARTIFACTS if k.startswith(r+":"))} for r in a.ROLES}
    cli={"lock":{"path":a.CLI_LOCK,"identity":fakepin()},"binding":{"path":a.CLI_BINDING,"identity":fakepin()},
         "report":{"path":"hia/qualification/worker-cli-test/report.json","identity":fakepin(),"fields":{"schema":"actual"}},
         "source_count":924,"build_source_count":498,"frozen_helper_count":9,"native_symbol_count":41,"import_free_object_count":2}
    return {"schema":a.SCOPE_SCHEMA,"parent":"a"*40,"tree":"b"*40,"paths":paths,
            "build_scripts":build,"packages":[],"dynamic_inputs":dynamic,"artifacts":artifacts,"machine_evidence":evidence,"worker_cli":cli}
def review(s):
    merged=a.scope_paths(s);b=raw(s)
    return {"schema":a.REVIEW_SCHEMA,"base_commit":s["parent"],"scope_sha256":a.identity(b)["sha256"],
            "modified":{n:{"before":a.identity(b"old"),"after":a.identity(b"new")} for n in merged["modified"]},
            "added":{n:(a.identity(b) if n==a.SCOPE else fakepin()) for n in merged["added"]},
            "admitted":{n:fakepin() for n in merged["admitted"]}}
def check(s,r):
    x=raw(s);y=raw(r)
    return a.validate_review(x,a.identity(x)["sha256"],y,a.identity(y)["sha256"])

class V3AdmissionTests(unittest.TestCase):
    def test_scope_and_review_exact_roster_reject_unreviewed_or_protected_paths(self):
        s=scope();r=review(s);check(s,r)
        x=copy.deepcopy(r);x["added"]["hia/tests/unknown.py"]=fakepin()
        with self.assertRaises(ValueError):check(s,x)
        x=copy.deepcopy(r);x["base_commit"]="c"*40
        with self.assertRaises(ValueError):check(s,x)
        for path in (next(iter(a.GENERATED)),"hia/platform/node_initialization_successor_v2/rebind.py",
                     "trillionnium/crates/unknown/build.rs","../outside","/etc/passwd","hia/tests/a\nb"):
            x=scope();x["paths"]["worker"]["added"]=[path]
            with self.subTest(path=path),self.assertRaises(ValueError):a.scope_paths(x)
        x=scope();x["build_scripts"]["trillionnium/crates/unknown/build.rs"]=fakepin()
        with self.assertRaises(ValueError):a.scope_paths(x)
        x=scope();x["artifacts"]["worker:shell"]["receipt"]["path"]="hia/qualification/worker-other/report.json"
        with self.assertRaises(ValueError):a.scope_paths(x)
        x=copy.deepcopy(r);name=next(iter(x["modified"]));x["modified"][name]["after"]=x["modified"][name]["before"]
        with self.assertRaises(ValueError):check(s,x)
        with self.assertRaises(ValueError):a.validate_review(raw(s),"0"*64,raw(r),a.identity(raw(r))["sha256"])

    def test_dynamic_cargo_exact_paths_and_no_external_or_glob(self):
        raw=b"cargo::rerun-if-changed=/actual/repo/crates/a/a.rs\ncargo:rerun-if-changed=../../shared.toml\ncargo:rerun-if-env-changed=PROFILE\n"
        paths,env=a.dynamic_paths(raw,"/actual/repo","crates/a")
        self.assertEqual(paths,("crates/a/a.rs","shared.toml"));self.assertEqual(env,("PROFILE",))
        for path in ("../../../outside","/other/root/x","a/*.rs","a/[x]","a\\b"):
            with self.subTest(path=path),self.assertRaises(ValueError):a.resolve_rerun("/actual/repo","crates/a",path)
        with self.assertRaises(ValueError):a.dynamic_paths(b"cargo:rerun-if-env-changed=BAD VAR\n","/actual/repo","crates/a")

    def test_actual_dynamic_output_hash_and_dependency_physical_read(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/"crate").mkdir();(root/"crate/a.rs").write_bytes(b"source")
            evidence=root/"selected-output";raw=b"cargo:rerun-if-changed=a.rs\ncargo:rerun-if-env-changed=PROFILE\n";evidence.write_bytes(raw)
            build="crate/build.rs"
            scope={"dynamic_inputs":{build:{"paths":["crate/a.rs"],"env":["PROFILE"],"raw":a.identity(raw),"generated":{}}}}
            locator={build:{"producer_root":"/producer","output":str(evidence)}}
            self.assertEqual(a.verify_dynamic(root,scope,locator),{"crate/a.rs"})
            bad=copy.deepcopy(scope);bad["dynamic_inputs"][build]["paths"]=[]
            with self.assertRaises(ValueError):a.verify_dynamic(root,bad,locator)
            evidence.write_bytes(raw+b"\n")
            with self.assertRaises(ValueError):a.verify_dynamic(root,scope,locator)
            evidence.write_bytes(raw);(root/"crate/a.rs").unlink();(root/"crate/a.rs").symlink_to(evidence)
            with self.assertRaises(ValueError):a.verify_dynamic(root,scope,locator)

    def test_only_exact_generated_worker_linker_artifacts_not_external_sources(self):
        with tempfile.TemporaryDirectory() as td:
            parent=Path(td);root=parent/"src";root.mkdir();target=parent/"target";target.mkdir()
            generated={};lines=[]
            for label,source in a.WORKER_LINKER_SOURCE.items():
                payload=label.encode();pin=a.identity(payload)
                src=root/source;src.parent.mkdir(parents=True,exist_ok=True);src.write_bytes(payload)
                rel=f"debug/build/trnm-worker-task-state-boundary-{'a'*16}/out/{label}_{pin['sha256'][:16]}.ld"
                dest=target/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(payload)
                generated[rel]={"source":source,"identity":pin};lines.append("cargo::rerun-if-changed="+str(dest))
            raw=("\n".join(lines)+"\n").encode();package=a.WORKER_AGENT_BUILD.rsplit("/",1)[0]
            self.assertEqual(a.dynamic_with_generated(root,raw,str(root),package,generated,str(target)),((),(),tuple(sorted(generated))))
            with self.assertRaises(ValueError):a.dynamic_with_generated(root,raw+("cargo::rerun-if-changed="+str(parent/"other")+"\n").encode(),str(root),package,generated,str(target))
            p=next(iter(generated));(target/p).write_bytes(b"wrong")
            with self.assertRaises(ValueError):a.dynamic_with_generated(root,raw,str(root),package,generated,str(target))

    def test_archive_no_thin_bad_member_duplicate_or_tampered_receipt(self):
        obj=bytearray(64);obj[:6]=b"\x7fELF\x02\x01";obj[16:18]=(1).to_bytes(2,"little");obj[18:20]=(62).to_bytes(2,"little")
        def entry(name,data):
            h=name.encode().ljust(16)+b"0".ljust(12)+b"0".ljust(6)+b"0".ljust(6)+b"644".ljust(8)+str(len(data)).encode().ljust(10)+b"`\n"
            return h+bytes(data)+(b"\n" if len(data)%2 else b"")
        archive=b"!<arch>\n"+entry("one.o/",obj)
        self.assertEqual(a.archive_members(archive),{"one.o":a.identity(obj)})
        for raw in (b"!<thin>\n",archive[:-1],archive+entry("one.o/",obj),b"!<arch>\n"+entry("../evil/",obj),
                    b"!<arch>\n"+entry("bad.o/",b"not ELF")):
            with self.subTest(raw=raw[:30]),self.assertRaises(ValueError):a.archive_members(raw)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);enc=(archive.hex()+"\n").encode();(root/"a.hex").write_bytes(enc);(root/"receipt").write_bytes(b"actual")
            record={"path":"a.hex","encoded":a.identity(enc),"archive":a.identity(archive),
                    "members":a.archive_members(archive),"receipt":{"path":"receipt","identity":a.identity(b"actual")}}
            self.assertEqual(a.verify_artifact(root,record),a.identity(archive))
            (root/"receipt").write_bytes(b"tampered")
            with self.assertRaises(ValueError):a.verify_artifact(root,record)

    def test_unknown_build_and_local_dependency_alias_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);crate=root/"trillionnium/crates/trnm-transport";crate.mkdir(parents=True)
            (crate/"Cargo.toml").write_text("[package]\nname='x'\n")
            (crate/"build.rs").write_bytes(b"known")
            self.assertEqual(c.active_builds(root,{"trillionnium/crates/trnm-transport/Cargo.toml":{"package":{"name":"x"}}}),
                             {"trillionnium/crates/trnm-transport/build.rs":a.identity(b"known")})
            self.assertEqual(c.local_dependency(root,"trillionnium/crates","trnm-transport"),"trillionnium/crates/trnm-transport/Cargo.toml")
            (crate/"other.rs").write_bytes(b"unknown")
            with self.assertRaises(ValueError):c.active_builds(root,{"trillionnium/crates/trnm-transport/Cargo.toml":{"package":{"name":"x","build":"other.rs"}}})
            (root/"trillionnium/crates/alias").symlink_to(crate, target_is_directory=True)
            with self.assertRaises(ValueError):c.local_dependency(root,"trillionnium/crates","alias")
            with self.assertRaises(ValueError):c.local_dependency(root,"trillionnium/crates","../../../outside")

    def test_registry_exact_three_existing_rows_append_only(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/"hia").mkdir()
            names=sorted(a.REGISTRY_IDS)
            before={"schema":"registry","caller_extensions":[],"native_foundations":[
                {"id":n,"scope":"original","sources":["hia/source"+str(i)+".hepta"],"tests":["hia/old"+str(i)],
                 "node_integration_complete":False,"retirement_accepted":False} for i,n in enumerate(names)]}
            before["native_foundations"].append({"id":"other","scope":"keep"})
            after=copy.deepcopy(before);expected=set()
            for i,row in enumerate(after["native_foundations"][:3]):
                row["scope"]+="; actual selected observation, no closure"
                p="hia/new"+str(i);row["tests"].append(p);(root/p).write_bytes(b"witness");expected.add(p)
            a.validate_registry(root,raw(before),raw(after),expected)
            for mutate in (lambda x:x["native_foundations"][0].update(node_integration_complete=True),
                           lambda x:x["native_foundations"][0].update(sources=["hia/other.hepta"]),
                           lambda x:x["native_foundations"][0].update(scope="replacement"),
                           lambda x:x["native_foundations"][0].update(tests=["hia/new0"]),
                           lambda x:x["native_foundations"][3].update(scope="changed"),
                           lambda x:x.update(caller_extensions=["changed"])):
                bad=copy.deepcopy(after);mutate(bad)
                with self.assertRaises(ValueError):a.validate_registry(root,raw(before),raw(bad),expected)
            bad=copy.deepcopy(after);bad["native_foundations"][0]["tests"].append("trillionnium/outside")
            with self.assertRaises(ValueError):a.validate_registry(root,raw(before),raw(bad),expected)
            (root/"hia/new0").unlink();(root/"hia/new0").symlink_to(root/"hia/new1")
            with self.assertRaises(ValueError):a.validate_registry(root,raw(before),raw(after),expected)

    def test_pq_exact_two_required_additions_and_unchanged_old_roster(self):
        old={"schema":"corpus","historical":{"keep":True},
             "current_source_transition_20261224_v1":{"keep":"v1"},
             "current_source_transition_20261224_v2":{"keep":"v2"},
             "pinned_blobs":{f"old/{i}":a.git_blob(b"old") for i in range(3756)},
             "required_paths":[f"old/{i}" for i in range(3660)]}
        oldraw=raw(old);new=copy.deepcopy(old);changed="old/0"
        new["pinned_blobs"][changed]=a.git_blob(b"current")
        review={"modified":{changed:{"before":a.identity(b"old"),"after":a.identity(b"current")}},
                "added":{p:a.identity(b"new CI") for p in a.PQ_NEW_REQUIRED}}
        capture={changed:(b"current",None),**{p:(b"new CI",None) for p in a.PQ_NEW_REQUIRED}}
        for p in a.PQ_NEW_REQUIRED:new["pinned_blobs"][p]=a.git_blob(b"new CI")
        new["required_paths"]+=list(a.PQ_NEW_REQUIRED)
        new[a.PQ_TRANSITION]={"schema":"trnm-pq-reviewed-current-source-transition-v1",
            "previous_source_commit":"a"*40,"previous_corpus":a.full_identity(oldraw),
            "current_pinned_blob_changes":{changed:{"previous":a.full_identity(b"old"),"current":a.full_identity(b"current")}},
            "added_pinned_blobs":{p:a.full_identity(b"new CI") for p in a.PQ_NEW_REQUIRED},
            "required_path_additions":list(a.PQ_NEW_REQUIRED),"previous_required_path_count":3660,
            "required_path_count":3662,"unchanged_pinned_blob_count":3755,
            "prior_source_records_are_current_acceptance":False,"cryptographic_acceptance":False,
            "production_activation":False,"whole_chain_native_qualification":False}
        self.assertEqual(a.validate_pq_transition(oldraw,raw(new),review,capture,"a"*40),1)
        for mutate in (lambda x:x["pinned_blobs"].update({"unknown/new":a.git_blob(b"new")}),
                       lambda x:x["pinned_blobs"].pop("old/1"),
                       lambda x:x["pinned_blobs"].update({"old/1":a.git_blob(b"unreviewed")}),
                       lambda x:x["required_paths"].pop(0),
                       lambda x:x["required_paths"].reverse(),
                       lambda x:x["current_source_transition_20261224_v2"].update(keep="changed"),
                       lambda x:x[a.PQ_TRANSITION].update(production_activation=True),
                       lambda x:x[a.PQ_TRANSITION]["added_pinned_blobs"][a.PQ_NEW_REQUIRED[0]].update(sha256="0"*64)):
            bad=copy.deepcopy(new);mutate(bad)
            with self.assertRaises(ValueError):a.validate_pq_transition(oldraw,raw(bad),review,capture,"a"*40)

    def test_expected_map_refuses_old_pin_substitution_generated_cycle(self):
        old={"root.txt":a.identity(b"old")}
        r={"modified":{"root.txt":{"before":a.identity(b"old"),"after":a.identity(b"new")}},"added":{},"admitted":{}}
        self.assertEqual(c.expected_map(old,r),{"root.txt":a.identity(b"new")})
        bad=copy.deepcopy(r);bad["modified"]["root.txt"]["before"]=a.identity(b"not old")
        with self.assertRaises(ValueError):c.expected_map(old,bad)
        bad=copy.deepcopy(r);bad["admitted"]["root.txt"]=old["root.txt"]
        with self.assertRaises(ValueError):c.expected_map(old,bad)
        bad=copy.deepcopy(r);bad["added"][next(iter(a.GENERATED))]=fakepin()
        with self.assertRaises(ValueError):c.expected_map(old,bad)

if __name__=="__main__":unittest.main()
