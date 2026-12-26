"""Extend the exact 128-block source observer with an independent joining receiver."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_bootstrap_service"))
import bootstrap

c=bootstrap.v.c
previous,scaling=c.previous,c.scaling
BASE=c.BASE
check,digest=c.check,c.digest
PIN="17ffc86626e70c6fbd06002c14f52f473765c9b8f7b12733b2888fcadf45be7d"


def generate():
    raw=c.scaling.generated(c.previous.OLD)
    check(digest(raw)==c.PARENT,"pinned original observer")
    text=raw.decode()
    begin=text.index("    assert_eq!(x.ancestry_checked, view.height);")
    end=text.index("\n    (\n",begin)
    extra=c.replace((HERE/"catchup.rs.in").read_text(),"    // FULL_RESPONSE_CHECK",text[begin:end])
    text=c.replace(text,"let mut archive = Vec::new();","""let mut archive = Vec::new();
    let mut states=Vec::new();
    let mut delayed=Vec::new();""")
    text=c.replace(text,"        archive.push((tip, bytes));","        states.push(x.clone());\n        archive.push((tip, bytes));")
    text=c.replace(text,"                observed.push(value);","""                observed.push(value);
                retain_expected(&a,entry,cfg.genesis_time()+10*h.max(horizon-1),&mut delayed);""")
    text=c.replace(text,"        reread.push(value);","""        reread.push(value);
        retain_expected(&a,item,now,&mut delayed);""")
    text=c.replace(text,"    println!(",'''    drop(a);
    drop(b);
    let joining=catchup(&cfg,workers,size,&archive,&batches,&states,&delayed);
    println!(''')
    text=c.replace(text,'"history":{"batch":size','"joining":joining,\n            "history":{"batch":size')
    return (text+"\n"+extra).encode()


def plans(smoke):
    if smoke:
        yield 64,16
    else:
        for batch in (64,256,256,64,64,256):
            yield batch,128
