"""Generate a single opt-in test from the pinned originals. No change to a production module."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
FACTOR=HERE.parent/"v10b_history_factorial"
sys.path.insert(0,str(FACTOR))
import prepare

check,digest=prepare.check,prepare.digest
PARENT="trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"
INPUT="276a4aa30c511d2556f16e0c1aad34de3b7359b44cb6080b62d744596dc40340"
FIXTURE="db0a446de97affaae08523d258b7e0b95c55e25ad5c274d60f8c8a09f6ad8434"
TEST=prepare.TEST.replace("fixed_snapshot::retained_history_factorial","delta_stages::measure_delta_stages")
PATH=prepare.PATH
PATCHED="e332c23d1f60046838533aacaf1d98119c3342634ca07a05818c9d60508909df"
ADDED="4f36f355069656b72ae19380cb0095c92975c13cd64a459965e278e0c313fa8e"


def once(source,old,new):
    check(source.count(old)==1,"unambiguous source site "+old)
    return source.replace(old,new)


def observed(src):
    def body(mark):
        at=src.index(mark)
        return src[at:src.index("\n}",at)+2]+"\n"
    f=body("fn visit_deltas(")+body("fn stored_delta_root_observed(")
    f+=body("fn verify_record(")+body("pub(super) fn verify_history_with_readback(")
    # The second check of genesis inside verify_state_with_readback stays original.
    for k in ("visit_deltas","stored_delta_root_observed","verify_record","verify_history_with_readback"):
        f=once(f,"fn "+k+"(","fn measured_"+k+"(meter:&super::Meter,")
    f=once(f,"= visit_deltas(db","= measured_visit_deltas(meter,db")
    f=once(f,"= stored_delta_root_observed(","= measured_stored_delta_root_observed(meter,")
    f=once(f,"verify_record(db, settings, &record, progress, cache)?;",
           "measured_verify_record(meter,db, settings, &record, progress, cache)?;")
    def region(text,index,start,end=None):
        stop=start if end is None else end
        i=text.index(start)
        j=text.index(stop,i)+len(stop)
        check(text.count(start)==1,"unambiguous timed region")
        return (text[:i]+f"let tick{index}=meter.begin({index});\n"+text[i:j]+
                f"\nmeter.finish({index},tick{index});"+text[j:])
    f=region(f,0,"let mut statement = local(db.prepare_cached(DELTA_ROWS_SQL).map_err(Error::from))?;",
             "let mut rows = local(statement.query([id.as_slice()]).map_err(Error::from))?;")
    f=once(f,"while let Some(row) = local(rows.next().map_err(Error::from))? {",
           """while let Some(row) = {
                let tick1=meter.begin(1);
                let value=local(rows.next().map_err(Error::from))?;
                meter.finish(1,tick1);
                value
            } {""")
    f=region(f,2,"for (column, bound) in [(3, 160)",'"NATIVE_STATE_DELTA",\n            )?;')
    f=region(f,3,"let value: Value = serde_json::from_slice(bytes)?;")
    f=region(f,4,'ensure(canonical(&value)? == *bytes, "NATIVE_STATE_DELTA_BYTES")?;')
    f=once(f,"let leaf = match material.leaf(&row) {","""let candidate = {
                let tick5=meter.begin(5);
                let value=material.leaf(&row);
                meter.finish(5,tick5);
                value
            };
            let leaf = match candidate {""")
    f=once(f,"None => tree.leaf(&row)?,","""None => {
                    let tick6=meter.begin(6);
                    let value=tree.leaf(&row)?;
                    meter.finish(6,tick6);
                    value
                },""")
    for index,statement in enumerate(("tree.push_leaf(leaf);","material.retain(row, leaf);",
            "let root = tree.finish();",
            "let mut material = cache.map(|(settings, cache)| cache.history.delta_pass(settings, id));",
            "material.finish();"),7):
        f=region(f,index,statement)
    return ("mod observed {\nuse super::super::super::super::*;\n"+f+"}\n")


def module(raw):
    check(digest(raw)==INPUT,"unchanged original read path")
    base=prepare.module()
    check(digest(base)==FIXTURE,"pinned parent measurement harness")
    text=base.decode()
    text=once(text,"mod fixed_snapshot {","mod delta_stages {")
    text=once(text,"fn retained_history_factorial()","fn measure_delta_stages()")
    text=once(text,"vec![16, 48, 64, 128]","vec![48,128]")
    for line in ("if mask & 1 != 0 { cache.history.records.clear(); }",
                 "if mask & 2 != 0 { cache.history.packets.clear(); }"):
        text=once(text,line,"")
    text=once(text,"let mut cuts = 0u64;","""let mut cuts = 0u64;
                let meter = Meter { mode: mask & 3, ..Meter::default() };""")
    text=once(text,"""verify_history_with_cache(&tx, cfg, tip, &mut || {
                    cuts += 1;
                    Ok(())
                }, Some(cache)).unwrap();""","""let mut callback = || {
                    cuts += 1;
                    Ok(())
                };
                if meter.mode == 0 {
                    verify_history_with_cache(&tx, cfg, tip, &mut callback, Some(cache)).unwrap();
                } else {
                    observed::measured_verify_history_with_readback(
                        &meter, &tx, cfg, tip, &mut callback, Some(cache), None).unwrap();
                }""")
    text=once(text,"reference_cuts,warm,start,end,delta]","reference_cuts,warm,start,end,delta,meter.snapshot()]")
    return (text.rstrip()[:-1]+"\n"+(HERE/"meter.rs.in").read_text()+observed(raw.decode())+"}\n").encode()


def candidate(root):
    original=subprocess.check_output(["git","show","HEAD:"+PATH],cwd=root)
    check(digest(original)==prepare.ORIGINAL,"test base")
    return original+module((root/PARENT).read_bytes())


def apply(root):
    dest=prepare.audit(root,False)
    data=candidate(root)
    check(digest(data)==PATCHED and digest(module((root/PARENT).read_bytes()))==ADDED,"test pin")
    dest.write_bytes(data)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    changed=subprocess.check_output(["git","diff","--name-only"],cwd=root,text=True).splitlines()
    check(changed==[PATH] and dest.read_bytes()==data,"isolated appended test")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.copy.resolve()
    if args.apply_to_copy:
        apply(root)
    print(TEST,digest(candidate(root)),digest(module((root/PARENT).read_bytes())))
