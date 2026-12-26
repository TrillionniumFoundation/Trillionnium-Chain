"""Generate a test-only DDL selector, one insertion timer and an ignored replay test."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
FACTOR=HERE.parent/"v10b_history_factorial"
sys.path.insert(0,str(FACTOR))
import prepare

digest,check=prepare.digest,prepare.check
SOURCE="trillionnium/crates/trnm-pon-node/src/store.rs"
ORIGINAL="a3fc532afc98ca0e95d3a48da43e261350e1b2f120d7780b252be74e448ce7a4"
FIXTURE="db0a446de97affaae08523d258b7e0b95c55e25ad5c274d60f8c8a09f6ad8434"
TEST=prepare.TEST.replace("fixed_snapshot::retained_history_factorial","delta_layout::measure_delta_layout")
DDL="CREATE TABLE deltas(block BLOB NOT NULL,key TEXT NOT NULL,before BLOB,after BLOB,PRIMARY KEY(block,key))"
OWNER="a22e0af5f7d9c38a6335b8ffd65f603e81073c6fa9a45feb202704555833ffbc"
MODULE="a43c4a2827971e1523729db132d444b85c05299b4c08617ef0683cec377341f4"
PATCHED="cee00d1e79f87679d397877e4b6b04706bc49af06160bb98b6e9a5572766e0c1"


def once(text,old,new):
    check(text.count(old)==1,"single source anchor "+old)
    return text.replace(old,new)


def changes():
    # This selector is set once, by the ignored test only, before the first open.
    # The original schema ID and exact DDL checks continue to use self.ddl().
    yield "impl StateBackend {",(HERE/"selector.rs.in").read_text()+"\n"
    yield "        match self {\n            Self::Legacy => ddl(),",f"""        #[cfg(test)]
        if self == Self::AuthenticatedV1 && EXPERIMENT_KEYED.get().copied() == Some(true) {{
            let original = format!("{{}}{{}}", ddl(), native_authenticated::DDL);
            let pattern = "{DDL};";
            assert_eq!(original.matches(pattern).count(), 1);
            return original.replace(pattern, "{DDL} WITHOUT ROWID;");
        }}
"""
    yield "            {\n                let mut insert = tx.prepare_cached(\"INSERT INTO deltas","""            #[cfg(test)]
            let trial_timer = (self.state_backend == StateBackend::AuthenticatedV1
                && EXPERIMENT_KEYED.get().is_some()).then(std::time::Instant::now);
"""
    yield "            // Authenticated admission otherwise reconstructs","""            #[cfg(test)]
            if let Some(start) = trial_timer {
                let elapsed: u64 = start.elapsed().as_nanos().try_into().unwrap();
                EXPERIMENT_INSERT.with(|cell| {
                    assert!(cell.replace(Some((expected_deltas.len(),elapsed))).is_none());
                });
            }
"""


def owner(raw):
    check(digest(raw)==ORIGINAL,"original owner")
    text=raw.decode()
    for mark,addition in changes():
        check(addition.startswith("#[cfg(test)]") or addition.startswith("            #[cfg(test)]")
              or addition.startswith("        #[cfg(test)]"),"test-only changes")
        text=once(text,mark,addition+mark)
    return text.encode()


def module():
    raw=prepare.module()
    check(digest(raw)==FIXTURE,"original caller")
    text=once(raw.decode(),"mod fixed_snapshot {","mod delta_layout {")
    text=once(text,"isolated read-only history measurement","fresh ledgers with two independent schema identities")
    text=once(text,"fn retained_history_factorial() {","""fn measure_delta_layout() {
    let layout=std::env::var("TRNM_LAYOUT").unwrap();
    assert!(matches!(layout.as_str(),"rowid"|"keyed"));
    let keyed=layout=="keyed";
    crate::store::EXPERIMENT_KEYED.set(keyed).unwrap();
    let mut inserts=Vec::new();""")
    text=once(text,"let opened = ns(started);","""let opened = ns(started);
    let initial_pages=sizes(&b.db);""")
    text=once(text,"let remote_admit = ns(t);","""let remote_admit = ns(t);
        let measured=crate::store::EXPERIMENT_INSERT.with(|cell|cell.take()).unwrap();
        assert!(measured.1>0 && measured.1<=remote_admit);
        inserts.push(measured);""")
    text=once(text,"    drop(a);\n    drop(b);","    drop(a);\n    let t_receiver=Instant::now();\n    drop(b);\n    let receiver_close=ns(t_receiver);")
    text=once(text,"    let b = open(receiver.to_str()", "    let t_receiver=Instant::now();\n    let b = open(receiver.to_str()")
    text=once(text,"let reopened = ns(t);","let receiver_reopen=ns(t_receiver);\n    let reopened = ns(t);")
    text=once(text,"    drop(a);\n    let factors", """    let rows=logical(&b);
    assert_eq!(rows,logical(&a));
    assert_eq!(rows.len(),inserts.iter().map(|v|v.0).sum::<usize>());
    let report=json!({"layout":layout,"initial":initial_pages,"final":details(&b,keyed,tip),
        "receiver_close":receiver_close,"receiver_reopen":receiver_reopen,
        "inserts":inserts,"rows":rows.len(),"logical":digest(&serde_json::to_vec(&rows).unwrap())});
    drop(rows);
    drop(a);
    let factors""")
    text=once(text,'json!({"replay": ordinary, "factors": factors})',
              'json!({"replay":ordinary,"factors":factors,"layout":report})')
    text=once(text,"vec![16, 48, 64, 128]","vec![48,128]")
    text=once(text,"[0usize,7,1,6,2,5,3,4].into_iter()", "[0usize,4].into_iter()")
    text=once(text,"let mask = (round+code)%8;","let mask = (4*round+code)%8;")
    for s in ("records","packets"):
        bit=1 if s=="records" else 2
        text=once(text,f"if mask & {bit} != 0 {{ cache.history.{s}.clear(); }}","")
    return (text.rstrip()[:-1]+"\n"+(HERE/"layout.rs.in").read_text()+"}\n").encode()


def candidate(root):
    orig=lambda path:subprocess.check_output(["git","show","HEAD:"+path],cwd=root)
    test=orig(prepare.PATH)
    check(digest(test)==prepare.ORIGINAL,"original tests")
    return {SOURCE: owner(orig(SOURCE)),prepare.PATH:test+module()}


def check_input(root,data):
    pins={SOURCE:OWNER,prepare.PATH:PATCHED}
    check(digest(module())==MODULE,"generated ignored test")
    check({name:digest(blob) for name,blob in data.items()}==pins,"generated copies")
    for name in data:
        p=root/name
        check(p.resolve()==p and p.stat().st_nlink==1,"independent paths")


def apply(root):
    prepare.audit(root,False)
    data=candidate(root)
    check_input(root,data)
    for name,blob in data.items():
        (root/name).write_bytes(blob)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    diff=subprocess.check_output(["git","diff","--name-only"],cwd=root,text=True)
    check(sorted(diff.splitlines())==sorted(data) and
          all((root/k).read_bytes()==v for k,v in data.items()),"only the two test files")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--apply-to-copy",action="store_true")
    a=p.parse_args()
    root=a.root.resolve()
    if a.apply_to_copy:
        apply(root)
    data=candidate(root)
    check_input(root,data)
    print(TEST,OWNER,MODULE,PATCHED)
