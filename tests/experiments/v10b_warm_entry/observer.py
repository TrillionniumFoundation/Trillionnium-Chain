"""Run a retained prefix and its continuation as separate original V10b node owners."""
import argparse
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_bootstrap_native"))
import native_observer as prior
helper=prior.previous.CALLER
check=prior.check
PIN="9d5f6b3f6bf9d03d1a3ea839c1c72d3b8b48b0b4403e439d30f4de9973c8e1f7"


def generate():
    data=prior.generate()
    check(prior.digest(data)==prior.PIN,"pinned original")
    src=data.decode()
    def change(a,b):
        nonlocal src
        check(src.count(a)==1,"one match "+a[:80])
        src=src.replace(a,b)
    change("    let size: u64 = args[1].parse().unwrap();",
           '''    if args[1]=="join" { return from_fixture(&args); }
    let size: u64 = args[1].parse().unwrap();''')
    change("let joining=catchup(&cfg,workers,size,&archive,&batches,&states,&delayed);",
           "let joining=write_fixture(&archive,&batches,&states,&delayed);")
    change("expected:&[Vec<u8>]) -> Value {","expected:&[Vec<u8>],first:u64,end:u64) -> Value {")
    change('    let initial=counters(&node);',(D/"prefix.rs.in").read_text()+'    let initial=counters(&node);')
    change("    for (idx,(id,bytes)) in archive.iter().enumerate() {",
           "    for (idx,(id,bytes)) in archive.iter().enumerate().take(end as usize).skip(first as usize) {")
    change("    assert_eq!(bindings,[n,0,n,0,0]);","    assert_eq!(bindings,[end-first,0,end-first,0,0]);")
    change("    assert_eq!(observed.len() as u64,size*loaded(n));",
           "    assert_eq!(observed.len() as u64,size*(loaded(end.saturating_sub(6))-loaded(first.saturating_sub(6))));")
    change('    let closed=ns(started);\n    let node=open("joining",cfg,true,workers);',
           '''    let closed=ns(started);
    if end<n {
        assert_eq!(first,0);
        return json!({"available":available,"opened":opened,"skipped":skipped,
                      "rows":rows,"probes":probes,"bindings":bindings,"closed":closed,
                      "responses":responses,"distinct":observed.len()});
    }
    let node=open("joining",cfg,true,workers);''')
    change('json!({"opened":opened,"release":release,',
           'json!({"available":available,"skipped":skipped,"opened":opened,"release":release,')
    return (src+"\n"+(D/"archive.rs.in").read_text()).encode()


def build(root,stream,workspace):
    source=generate()
    check(prior.digest(source)==PIN,"caller")
    info=helper.sources()["candidate"]
    original=json.loads((prior.HERE/"observations/full.json").read_bytes())["build"]
    workspace.mkdir()
    (workspace/"observer.rs").write_bytes(source)
    (workspace/"transfers.rs").write_bytes((prior.scaling.BASE/"transfers.rs").read_bytes())
    helper.HERE=workspace
    exe,meta,files=helper.build(root,stream,workspace/"build",info)
    check(all(meta[k]==original[k] for k in ("revision","rustc","profiles","linked","cargo_json")),
          "same original stream and V10b libraries")
    check(all(helper.sha(p)==meta["linked"][k]for k,p in files.items()),"library bytes")
    (workspace/"build.json").write_bytes(helper.compact(dict(original=prior.PIN,test=PIN,build=meta)))
    (workspace/"exe").write_text(str(exe))
    print("built",meta["binary"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("stream",type=Path)
    p.add_argument("workspace",type=Path)
    args=p.parse_args()
    build(args.root.resolve(),args.stream.resolve(),args.workspace.resolve())
