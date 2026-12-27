"""Switch to a native authenticated reader of a consistent local backup."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"v10b_parent_replay"))
import walk as w
check,digest,BASE,previous,scaling=w.check,w.digest,w.BASE,w.previous,w.scaling
PIN="798a492a1039c066c37ce84cdf070288588f792226a82edf729dfa75c52b5bd2"

# Only synthetic development stores are used. The new directory is private
# and fresh. The serving handle stays open without a concurrent block write.
BACKUP="""import os,sqlite3,sys
from pathlib import Path
from contextlib import closing
source,dest=map(Path,sys.argv[1:])
assert source!=dest and source.is_dir()
os.umask(0o077)
dest.mkdir(mode=0o700)
db=dest/"native.sqlite"
with closing(sqlite3.connect((source/"native.sqlite").resolve().as_uri()+"?mode=ro",uri=True))as inp:
 with closing(sqlite3.connect(db))as out:
  inp.backup(out)
  n=out.execute("pragma page_count").fetchone()[0]
  size=out.execute("pragma page_size").fetchone()[0]
assert db.stat().st_size==n*size
print(n*size,sqlite3.sqlite_version)
"""


def generate():
    data=w.generate()
    check(digest(data)==w.PIN,"prior observer")
    s=data.decode()
    def change(a,b):
        nonlocal s
        check(s.count(a)==1,"one replacement")
        s=s.replace(a,b)
    change('let reuse=std::env::args().nth(9).unwrap()=="reuse";','let reuse=true;')
    change('assert!(mode=="repeat" || mode=="reuse");',
           '''assert!(mode=="serial" || mode=="copy");
    let mut store="joining".to_owned();''')
    change('anchor,base,base_tip);','anchor,base,base_tip,&mut store,mode=="copy");')
    change('base_tip:Hash) -> (Node,Value)', 'base_tip:Hash,store:&mut String,copy:bool) -> (Node,Value)')
    change('''    let leave=ns(anchor);
    drop(node);
    let closed=ns(anchor);
    let node=open("joining",cfg,true,8);''','''    let start=ns(anchor);
    let (old,copied,version)=if copy {
        let next=format!("joining-{}",window+1);
        let task=std::process::Command::new("/usr/bin/python3")
            .args(["-I","-B","-c",r###"'''+BACKUP+'''"###,store.as_str(),&next])
            .output().unwrap();
        assert!(task.status.success(),"{}",String::from_utf8_lossy(&task.stderr));
        let out=String::from_utf8(task.stdout).unwrap();
        let fields:Vec<_>=out.split_whitespace().collect();
        assert_eq!(fields.len(),2);
        let size:u64=fields[0].parse().unwrap();
        assert!(size>0);
        *store=next;
        (Some(node),size,fields[1].to_owned())
    } else {
        drop(node);
        (None,0,String::new())
    };
    let prepared=ns(anchor);
    let node=open(store,cfg,true,8);''')
    change('''    (node,json!({"times":[entered,leave,closed,reopened,qualify],"bytes":size,''',
        '''    let mut checked=Vec::new();
    if let Some(retiring)=old.as_ref() {
        assert_eq!(retiring.read_active().unwrap(),active);
        check_response(retiring,&live[omit],view,control,&mut checked,cfg);
        assert_eq!(checked[0],recovered[0]);
        assert!(checked[0][3]==true);
    }
    let retired=ns(anchor);
    drop(old);
    let released=ns(anchor);
    (node,json!({"times":[entered,start,prepared,reopened,qualify],"bytes":size,
                 "retired":retired,"released":released,"old_probe":checked,
                 "copy_bytes":copied,"sqlite":version,''')
    change('''    let source=open("producer",cfg,false,8);
    let peer=open("joining",cfg,true,8);''','''    let source=open("producer",cfg,false,8);
    let peer=open(&store,cfg,true,8);''')
    return s.encode()
