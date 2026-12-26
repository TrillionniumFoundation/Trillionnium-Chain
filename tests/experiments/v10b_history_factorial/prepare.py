"""Append a single ignored test module only in a clean, detached, disposable V10b checkout."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
SCALE=HERE.parent/"v10b_history_scaling"
sys.path.insert(0,str(SCALE))
import run as scaling

REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PATH="trillionnium/crates/trnm-pon-node/src/store/native_authenticated/history_arithmetic/tests.rs"
ORIGINAL="819a67f4346289d7ae72608dc3975ed6105a6845e39e3084c7734ecedd679916"
RUNNER="42499221e802ebe6dcfaef9c1267cc2eb1fe22147b4d792481b584a7d21a7e1f"
CALLER="57ad6f875a4f9786bc88541c82842f0ae6b23bc33dba1971d98ecb42016c1fc2"
TEST="store::native_authenticated::history_arithmetic::tests::fixed_snapshot::retained_history_factorial"
PATCHED="980daa309ac652bb8ad8da91462f73adee3e091f6fa5f18a09cfbbb10f8f9219"
check=scaling.check


def digest(raw):
    return sha256(raw).hexdigest()


def module():
    owner,prior=scaling.load()
    src=scaling.generated(owner)
    check(digest(src)==CALLER and prior.sha(SCALE/"run.py")==RUNNER,"pinned replay")
    text=src.decode()
    i=text.index("    println!(")
    j=text.index("json!({",i)
    k=text.index("\n    );\n}",j)
    text=text[:i]+"""    let ordinary = """+text[j:k]+""";
    drop(a);
    let factors = factorial(b, &archive);
    let result = json!({"replay": ordinary, "factors": factors});
    let mut raw = serde_json::to_vec(&result).unwrap();
    raw.push(b'\\n');
    let destination = std::env::var_os("TRNM_FACTOR_OUTPUT").unwrap();
    let mut file = std::fs::OpenOptions::new().write(true).create_new(true)
        .open(destination).unwrap();
    std::io::Write::write_all(&mut file,&raw).unwrap();
    file.sync_all().unwrap();"""+text[k+7:]
    begin=text.index("fn main() {")
    end=text.index("    let size: u64",begin)
    text=text[:begin]+"""#[test]
#[ignore = "isolated read-only history measurement"]
fn retained_history_factorial() {
    let dir = tempfile::tempdir().unwrap();
    let producer = dir.path().join("producer");
    let receiver = dir.path().join("peer");
    let batch = std::env::var("TRNM_FACTOR_BATCH").unwrap();
    let length = std::env::var("TRNM_FACTOR_LENGTH").unwrap();
    assert!(matches!(length.as_str(), "16" | "128"));
    let args = ["", batch.as_str(), "8", "legacy", "1", length.as_str()];
"""+text[end:]
    for old,replacement,count in [
        ('open("producer",','open(producer.to_str().unwrap(),',2),
        ('open("peer",','open(receiver.to_str().unwrap(),',3),
        ('use trnm_pon_node::{','use crate::{',1),
        ('include!("transfers.rs");',(scaling.BASE/"transfers.rs").read_text().rstrip(),1),
    ]:
        check(text.count(old)==count,"insertion "+old)
        text=text.replace(old,replacement)
    check('file.sync_all().unwrap();\n}' in text,"function ending")
    return ('\nmod fixed_snapshot {\n'+text+'\n'+(HERE/"factor.rs.in").read_text()+'}\n').encode()


def candidate(root):
    pristine=subprocess.check_output(["git","show","HEAD:"+PATH],cwd=root)
    check(digest(pristine)==ORIGINAL,"original test file")
    return pristine+module()


def audit(root,changed):
    cmd=lambda *args:subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(cmd("rev-parse","HEAD")==REV and not cmd("branch","--show-current"),"detached V10b")
    check(not cmd("diff","--cached","--name-only") and
          cmd("diff","--name-only")== (PATH if changed else ""),"only the ignored test addition")
    check(not cmd("ls-files","--others","--exclude-standard","--","trillionnium","config"),"clean inputs")
    p=root/PATH
    check(p.resolve()==p and p.stat().st_nlink==1,"independent test file")
    check(digest(p.read_bytes())==(PATCHED if changed else ORIGINAL),"test file")
    return p


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.copy.resolve()
    if args.apply_to_copy:
        target=audit(root,False)
        data=candidate(root)
        check(digest(data)==PATCHED,"exact test-only change")
        target.write_bytes(data)
        audit(root,True)
    print(TEST,digest(candidate(root)))
