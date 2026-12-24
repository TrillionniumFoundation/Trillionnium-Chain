"""Install the non-test signed-h1 qualification example in disposable Node trees."""
import hashlib
import json
from pathlib import Path
import sys

from .build import git, need
from .prepare_node import BASE, CALL, SELECT, STORE

NODE = STORE.parents[1]
SIGNED = "hia/tests/rust_sqlite_auth_delta_writer_test.rs"
TABLES = "hia/tests/rust_persistent_full_owner_probe.rs"
TARGET = NODE / "examples/auth_delta_candidate_signed_h1.rs"
ANCHOR = b'    let settings=Settings::development_with_profiles(Some(1),"legacy-first-two-v3",SIGNED_TASK_PROFILE).unwrap();\n'
TRACE = b'''
thread_local! {
    static DELTA_PHASE: Cell<(usize, bool)> = const { Cell::new((0, false)) };
}

pub(super) fn with_delta_progress<T>(
    run: impl FnOnce(&mut dyn FnMut() -> Result<()>) -> Result<T>,
    progress: &mut dyn FnMut() -> Result<()>,
) -> Result<T> {
    run(&mut || {
        DELTA_PHASE.with(|p| p.set((p.get().0 + 1, true)));
        let result = progress();
        DELTA_PHASE.with(|p| p.set((p.get().0, false)));
        result
    })
}
'''
BODY = b'''
    assert_eq!(extent,4752);
    // In a feature-enabled normal build every actual row must select ADF/DTR2,
    // rather than accidentally exercising the original out-of-profile fallback.
    assert!(rows.len() <= 131072 && rows.iter().all(|(key,before,after)|
        key.len() <= 160 && before.as_ref().is_none_or(|v|v.len()<=4096)
            && after.as_ref().is_none_or(|v|v.len()<=4096)));
    assert_eq!(initial.len(),12);
    let check_committed=|held:&Node| {
        assert_eq!(super::native_authenticated::deltas(&held.db,id).unwrap(),rows);
        let state=held.state_at(id).unwrap();
        let record=super::native_authenticated::load(&held.db,id).unwrap();
        super::native_authenticated::verify_state(&held.db,&settings,id,&state,&mut||Ok(())).unwrap();
        super::native_authenticated::verify_history_with_cache(&held.db,&settings,id,&mut||Ok(()),None).unwrap();
        (owner_hash(&record),tables(held))
    };
    let want=check_committed(&old);
    let mut cuts = Vec::new();
    for cut in 1..=2 {
        DELTA_PHASE.with(|phase| phase.set((0,false)));
        let result=held.admit_work_checked_with_progress(WorkCheckedPacket::verify(packet.clone()).unwrap(),
            100_000,&|point| {
                if point==ExecutionProgress::BeforeDurableCommit &&
                   DELTA_PHASE.with(|phase| phase.get()==(cut,true)) {
                    return Err("PUBLIC_REQUEST_CANCELLED".into());
                }
                Ok(())
            });
        let error=result.unwrap_err().to_string();
        assert_eq!(error,"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(DELTA_PHASE.with(|phase| phase.get()),(cut,false));
        assert_eq!(tables(&held),initial);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
        drop(held);
        held=open(held_dir.path());
        let cold=tables(&held);
        assert_eq!(cold,initial);
        assert!(super::native_authenticated::load(&held.db,id).is_err());
        cuts.push((cut,error,cold));
    }
    DELTA_PHASE.with(|phase| phase.set((0,false)));
    assert_eq!(held.admit(&packet,100_000).unwrap(),id);
    assert_eq!(DELTA_PHASE.with(|phase| phase.get()),(2,false));
    assert_eq!(check_committed(&held),want);
    drop(old); drop(held);
    let cold_original = open(old_dir.path());
    let cold_held = open(held_dir.path());
    let cold_want = check_committed(&cold_original);
    let cold = check_committed(&cold_held);
    // The ordinary original may activate the retained tip at cold startup.
    // Match all twelve cold tables against a separately cold-opened owner.
    assert_eq!(cold,cold_want);
    assert_eq!(cold.0,want.0);
    assert_eq!(cold_original.active().unwrap(),(id,1));
    assert_eq!(cold_held.active().unwrap(),(id,1));
    println!("{}",serde_json::json!({"schema":"trnm.auth-node-signed-h1-qualification.v1",
        "block":hex::encode(id), "row_count":rows.len(), "wide_extent":extent,
        "cancel_cold":cuts,"record_sha256":cold.0,"warm_table_digests":want.1,"cold_table_digests":cold.1}));
}
'''
BAD_BODY = b'''
    assert_eq!(initial.len(),12);
    let clean=|node:&Node| {
        assert_eq!(node.active().unwrap(),(settings.genesis(),0));
        assert_eq!(tables(node),initial);
        assert!(super::native_authenticated::load(&node.db,id).is_err());
    };
    clean(&held);
    DELTA_PHASE.with(|phase|phase.set((0,false)));
    let cancelled=held.admit_work_checked_with_progress(
        WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point| {
            if point==ExecutionProgress::BeforeDurableCommit &&
               DELTA_PHASE.with(|phase|phase.get()==(1,true)) {
                return Err("PUBLIC_REQUEST_CANCELLED".into());
            }
            Ok(())
        }).unwrap_err();
    assert_eq!(cancelled.to_string(),"PUBLIC_REQUEST_CANCELLED");
    assert!(!cancelled.requires_owner_stop());
    assert_eq!(DELTA_PHASE.with(|phase|phase.get()),(1,false));
    clean(&held);
    drop(held);
    held=open(held_dir.path());
    clean(&held);
    let cancel_cold=tables(&held);

    DELTA_PHASE.with(|phase|phase.set((0,false)));
    let refused=held.admit(&packet,100_000).unwrap_err();
    assert_eq!(refused.to_string(),"NATIVE_AUTH_DELTA_CANDIDATE_INTEGRITY");
    assert_eq!(refused.kind(),crate::error::ErrorKind::LocalStructure);
    assert!(refused.requires_owner_stop());
    assert_eq!(DELTA_PHASE.with(|phase|phase.get()),(1,false));
    clean(&held);
    let warm=tables(&held);
    drop(held);
    let cold=open(held_dir.path());
    clean(&cold);
    println!("{}",serde_json::json!({
        "schema":"trnm.auth-node-signed-h1-bad-embedded-dtr2.v1",
        "block":hex::encode(id), "cancel":cancelled.to_string(),"cancel_delta_pulses":1,
        "refusal":refused.to_string(),"refuse_delta_pulses":1,
        "owner_stop":true,"initial":initial,"cancel_cold":cancel_cold,
        "refuse_warm":warm,"refuse_cold":tables(&cold)
    }));
}
'''
LIB_SUFFIX = b'''
#[doc(hidden)]
pub fn run_isolated_auth_delta_signed_h1_qualification() {
    store::qualify_auth_signed_h1::run();
}
'''


def frozen(path):
    return git("show", f"{BASE}:{path}")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def append(tree, path, suffix):
    file = tree / path
    before = frozen(path)
    need(file.read_bytes() == before, f"unexpected source before qualification append: {path}")
    file.write_bytes(before + suffix)


def run(receipt, *, bad_embedded_dtr2=False):
    module = NODE / "src/store/qualify_auth_signed_h1.rs"
    store = NODE / "src/store.rs"
    auth = STORE / "native_authenticated.rs"
    leaf = frozen(SIGNED).split(b"fn private_native_auth_dtr2_signed_h1_streams_a_real_wide_row() {", 1)[1]
    _, rest = leaf.split(ANCHOR)
    common = ANCHOR + rest.split(b"    let wide_count=")[0]
    body = BODY
    if bad_embedded_dtr2:
        marker = b"    assert_eq!(old.admit(&packet,100_000).unwrap(),id);\n"
        need(common.count(marker) == 1, "wrong frozen pre-admission anchor")
        common = common.split(marker, 1)[0]
        body = BAD_BODY
    table_helper = frozen(TABLES).split(b"struct OwnerWitness {")[0].replace(
        b"use std::sync::atomic::Ordering;\n", b"")
    example = b"""fn main() {
    assert_eq!(std::env::args_os().count(),1,"isolated qualification takes no arguments");
    trnm_pon_node::run_isolated_auth_delta_signed_h1_qualification();
}
"""
    module_bytes = b"use super::*;\nuse trnm_crypto_primitives::{sign_hex, signing_key_from_hex};\n" \
        b"use trnm_protocol::pon_wire::Envelope;\n" \
        b"use trnm_crypto_primitives::qualified_work_task::verify_development_admission;\n" \
        + table_helper + TRACE + b"pub(crate) fn run() {\n" + common + body
    results = {}
    routes = (("candidate", SELECT),) if bad_embedded_dtr2 else (("original", CALL), ("candidate", SELECT))
    for mode, call in routes:
        tree = Path(receipt[mode])
        root = tree.parent
        need(tree.name == mode and root.name.startswith("trnm-auth-node-candidate-")
             and root.parent == Path("/tmp") and root.stat().st_mode & 0o777 == 0o700
             and all(not p.is_symlink() for p in (tree, root, *root.parents))
             and tree.is_dir(), "expected private disposable preparer tree")
        old = (tree / auth).read_bytes()
        need(old.count(call) == 1 and
             (old == frozen(auth) if mode == "original" else
              hashlib.sha256(old).hexdigest() == receipt["candidate_inputs"][str(auth)]),
             "unexpected previously prepared Auth splice")
        for path,data in ((module,module_bytes),(TARGET,example)):
            with (tree / path).open("xb") as f:
                f.write(data)
        append(tree, store, b"\npub(crate) mod qualify_auth_signed_h1;\n")
        append(tree, NODE / "src/lib.rs", LIB_SUFFIX)
        wrapped = call.replace(b"delta_root_with_progress(&rows, progress)", b"super::qualify_auth_signed_h1::with_delta_progress(|p| delta_root_with_progress(&rows, p), progress)").replace(
            b"auth_delta_candidate::root(&rows, progress)", b"super::qualify_auth_signed_h1::with_delta_progress(|p| auth_delta_candidate::root(&rows, p), progress)")
        (tree / auth).write_bytes(old.replace(call,wrapped))
        results[mode] = {str(p):sha(tree / p) for p in (module,TARGET,store,auth,NODE / "src/lib.rs")}
    return results


if __name__ == "__main__":
    need(sys.argv[1:] in ([], ["--bad-embedded-dtr2"]), "pass the exact preparer receipt on stdin")
    receipt = json.load(sys.stdin)
    need(receipt["schema"] == "trnm.auth-node-source-candidate.v1" and
         receipt["package"]["original_qualification"] == BASE, "wrong source receipt")
    print(json.dumps(run(receipt, bad_embedded_dtr2=len(sys.argv) == 2), sort_keys=True))
