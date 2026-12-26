"""Show a one-file diff or apply it to an explicitly designated clean detached test copy."""
import argparse
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import subprocess

REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PATH="trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"
ORIGINAL="276a4aa30c511d2556f16e0c1aad34de3b7359b44cb6080b62d744596dc40340"
PATCHED="326dbf24629cb6f370230841ef75dc84ce18780441329cc422ca1dbe707c55c9"


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def render(raw):
    check(digest(raw)==ORIGINAL,"pinned original native reader")
    src=raw.decode()
    lo=src.index("        let (parent, height, work, packet, state): StoredBlockRow",src.index("fn native_block_with_cache("))
    hi=src.index("        if id == settings.genesis()",lo)
    src=src[:lo]+"""        let (parent, height, work, packet, state, cached) = db
            .prepare_cached(NATIVE_BLOCK_SQL)?
            .query_row([id.as_slice()], |row| {
                let parent: Option<Vec<u8>> = row.get(0)?;
                let height: u64 = row.get(1)?;
                let work: Vec<u8> = row.get(2)?;
                // Only borrow a BLOB here. Every other SQL type keeps the original
                // typed conversion, including NULL, before reading column four.
                let borrowed = match cache {
                    Some(cache) if id != settings.genesis() => match row.get_ref(3)? {
                        rusqlite::types::ValueRef::Blob(raw) => Some((cache, raw)),
                        _ => None,
                    },
                    _ => None,
                };
                let mut packet: Option<Vec<u8>> = if borrowed.is_some() {
                    None
                } else {
                    row.get(3)?
                };
                let state: Vec<u8> = row.get(4)?;
                Ok((|| -> Result<_> {
                    let parent = parent.map(bytes32).transpose()?;
                    let state = bytes32(state)?;
                    let work = consensus::Work::from_bytes(bytes64(work)?);
                    // Retain the exact original lookup and accounting. On a miss,
                    // own these same bytes before releasing the SQL row.
                    let cached = borrowed.and_then(|(cache, raw)| {
                        let found = cache.history.packet(settings, id, raw);
                        if found.is_none() {
                            packet = Some(raw.to_vec());
                        }
                        found
                    });
                    Ok((parent, height, work, packet, state, cached))
                })())
            })??;
"""+src[hi:]
    lo=src.index('        let raw = packet.ok_or("NATIVE_STATE_PACKET")?;',lo)
    hi=src.index('        let (header, packet_id, transactions, cached_digest)',lo)
    src=src[:lo]+src[hi:]
    old="                let packet = Packet::decode(&raw)?;"
    check(src.index(old,lo)<src.index("        let h = &header;",lo),"miss decode")
    src=src[:lo]+src[lo:].replace(old,"""                let raw = packet.as_deref().ok_or("NATIVE_STATE_PACKET")?;
                let packet = Packet::decode(raw)?;""",1)
    lo=src.index("        let digest =",lo)
    hi=src.index("        Ok(NativeBlock {",lo)
    src=src[:lo]+"""        let digest = if let Some(digest) = cached_digest {
            // A hit already has a retained entry. The original can_retain(key)
            // refuses a duplicate, with no callbacks between these two sites.
            digest
        } else {
            let raw = packet.ok_or("NATIVE_STATE_PACKET")?;
            let digest = hash(b"native-authenticated-packet-v1", &[&raw]);
            if let Some(cache) = cache {
                cache.history.retain_packet(
                    settings,
                    id,
                    raw,
                    history_arithmetic::PacketMath {
                        header,
                        id: packet_id,
                        transactions,
                        digest,
                    },
                );
            }
            digest
        };
"""+src[hi:]
    return src.encode()


def diff(raw):
    return "".join(unified_diff(raw.decode().splitlines(True),render(raw).decode().splitlines(True),
                                "a/"+PATH,"b/"+PATH))


def audit(root,patched):
    git=lambda *args:subprocess.check_output(["git",*args],cwd=root,text=True).strip()
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(git("rev-parse","HEAD")==REV and git("branch","--show-current")=="","detached V10b")
    check(not git("diff","--cached","--name-only"),"clean index")
    check(git("diff","--name-only")== (PATH if patched else ""),"one selected file")
    check(not git("ls-files","--others","--exclude-standard","--","trillionnium","config"),"no extra input files")
    p=root/PATH
    check(p.resolve()==p and p.stat().st_nlink==1,"independent ordinary source file")
    raw=subprocess.check_output(["git","show","HEAD:"+PATH],cwd=root)
    changed=render(raw)
    check(digest(changed)==PATCHED and p.read_bytes()==(changed if patched else raw),"native reader identity")
    return changed


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    a=parser.parse_args()
    root=a.root.resolve()
    if a.apply_to_copy:
        data=audit(root,False)
        (root/PATH).write_bytes(data)
        audit(root,True)
        print(REV,PATH,PATCHED)
    else:
        print(diff((root/PATH).read_bytes()),end="")
