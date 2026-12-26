"""Generate an operation-local borrowed wire view for complete packet checks."""
import argparse
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PATH="trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"
ORIGINAL="276a4aa30c511d2556f16e0c1aad34de3b7359b44cb6080b62d744596dc40340"


def check(value,reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def once(src,old,new):
    check(src.count(old)==1,old)
    return src.replace(old,new)


LIB="trillionnium/crates/trnm-pon-node/src/lib.rs"
LIB_SHA="0d9a2d655397ea31c056a448a5da8d826820cba6f9f44e77b3bca015ee0e7f50"


def functions(lib):
    check(digest(lib)==LIB_SHA,"original V10b packet codec")
    s=lib.decode()
    start=s.index("pub fn sequence_root(")
    seq=s[start:s.index("\n}",start)+2]
    seq=once(seq,"pub fn sequence_root(tag: &str, items: &[Vec<u8>])",
             "pub(super) fn projected_root(tag: &str, items: &[&[u8]])")
    seq=once(seq,'format!("{tag}-leaf").as_bytes()','leaf_tag.as_bytes()')
    seq=once(seq,'format!("{tag}-node").as_bytes()','node_tag.as_bytes()')
    seq=once(seq,"    let mut leaves:",'''    let leaf_tag = if items.is_empty() { String::new() } else { format!("{tag}-leaf") };
    let mut leaves:''')
    seq=once(seq,"    while leaves.len() > 1 {",'''    let node_tag = if leaves.len() > 1 { format!("{tag}-node") } else { String::new() };
    while leaves.len() > 1 {''')
    start=s.index("    pub fn decode(bytes: &[u8]) -> Result<Self> {",s.index("impl Packet {"))
    decoder=s[start:s.index("\n}",start)+2]
    decoder=once(decoder,"pub fn decode(bytes: &[u8])","pub(super) fn decode(bytes: &'a [u8])")
    decoder=once(decoder,"Self::transaction_wire(tx)?;","Packet::transaction_wire(tx)?;")
    decoder=once(decoder,"transactions.push(tx.to_vec());","transactions.push(tx);")
    decoder=once(decoder,"proof: bytes[pos..].to_vec(),","proof: &bytes[pos..],")
    decoder=once(decoder,"pub fn id(","pub(super) fn id(")
    head="""mod dev_packet_view {
use crate::{ensure, Error, Result, Header, Hash, hash, Packet, HEADER_BYTES, pon_work};

pub(super) struct View<'a> {
    pub(super) header: Header,
    pub(super) transactions: Vec<&'a [u8]>,
    pub(super) proof: &'a [u8],
}
impl<'a> View<'a> {
"""
    return head+decoder+"\n\n"+seq+"\n}\n"


def render(raw,lib):
    check(digest(raw)==ORIGINAL,"V10b reader")
    s=raw.decode()
    ix=s.index("            None => {\n                let packet = Packet::decode(&raw)?;")
    end=s.index("\n            }",ix)+14
    original=s[ix:end]
    changed=once(original,"None => {","None if cache.is_some() && PACKET_MODE.get() != 0 => {")
    changed=once(changed,"Packet::decode(&raw)?","dev_packet_view::View::decode(&raw)?")
    changed=once(changed,"sequence_root(","dev_packet_view::projected_root(")
    last="                (packet.header, packet_id, transactions, None)"
    changed=once(changed,last,(HERE/"shadow.rs.in").read_text()+last)
    s=once(s,original,changed+"\n"+original)
    return (s+"\n"+(HERE/"counters.rs.in").read_text()+"\n"+functions(lib)).encode()


def audit(root,patched):
    git=lambda *args:subprocess.check_output(["git",*args],cwd=root)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(git("rev-parse","HEAD").decode().strip()==REV and not git("branch","--show-current").strip(),"detached")
    check(not git("diff","--cached","--name-only"),"unchanged index")
    check(git("diff","--name-only").decode().splitlines()==([PATH] if patched else []),"selected input only")
    check(not git("ls-files","--others","--exclude-standard","--","trillionnium","config"),"no extras")
    p=root/PATH
    check(p.resolve()==p and p.stat().st_nlink==1,"ordinary file")
    raw=git("show","HEAD:"+PATH)
    changed=render(raw,(root/LIB).read_bytes())
    check(p.read_bytes()==(changed if patched else raw),"exact reader")
    return raw,changed


def pins(root,patched):
    return {PATH:digest(audit(root,patched)[1])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.root.resolve()
    old,new=audit(root,False)
    if args.apply_to_copy:
        (root/PATH).write_bytes(new)
        print(pins(root,True))
    else:
        print("".join(unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),
                                  "a/"+PATH,"b/"+PATH)),end="")
