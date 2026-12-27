//! Public test vectors only. No installation, signing, or key custody in this reader.
use std::collections::BTreeMap;
use std::fs;
use serde_json::{json,Value};
use trnm_release_bundle::pq_release::*;
use PqReleaseRoleV1::{CellManifest as M, CellActivation as A, NodeSoftware, ProtocolConfiguration};

const ROLES:[PqReleaseRoleV1;4]=[NodeSoftware,ProtocolConfiguration,M,A];
const KEY:&str="9b5b994c370716273b6896aca1bfb61538f7eedd08ea77d776a88329601ccd03";
const TIMES:[u64;5]=[20,21,30,31,32];
fn digest(s:&str)->[u8;32] { hex::decode(s).unwrap().try_into().unwrap() }

fn publication(a:&PqReleaseAuthorityV1,i:usize)->PqReleaseMetadataV1 {
    let role=match i {0|3=>M,1|4=>A,_=>panic!("role")};
    PqReleaseMetadataV1{
        network_id:[12;32],role,root_generation:a.root_generation(),role_version:a.role_version(role)+1,
        expires_at:if role==M {800}else{900},expected_checkpoint:a.checkpoint(),
        previous_content:a.current_content(role),content:digest(KEY),approved_content_rollback:false
    }
}

fn roster(row:&Value,generation:u64,previous:[u8;32])->PqReleaseRootV1 {
    let parts=row.as_array().unwrap();
    assert_eq!(parts.len(),5);
    let load=|v:&Value| {
        let data=v.as_array().unwrap();
        assert_eq!(data.len(),2);
        let mut keys=BTreeMap::new();
        for r in data {
            let id=digest(r[0].as_str().unwrap());
            let spki=hex::decode(r[1].as_str().unwrap()).unwrap();
            assert!(keys.insert(id,spki).is_none());
        }
        PqReleaseRoleKeysV1{threshold:2,keys}
    };
    PqReleaseRootV1{network_id:[12;32],generation,expires_at:1000,previous_root_digest:previous,
        offline_root:load(&parts[0]),roles:ROLES.into_iter().zip(parts[1..].iter().map(load)).collect()}
}

fn read_sigs(v:&Value)->Vec<PqReleaseSignatureV1> {
    let parts=v.as_array().unwrap();
    assert_eq!(parts.len(),2);
    parts.iter().map(|r|PqReleaseSignatureV1{
        key_id:digest(r[0].as_str().unwrap()),signature:hex::decode(r[1].as_str().unwrap()).unwrap()
    }).collect()
}

fn restore(pin:[u8;32],front:[u8;32],n:usize)->PqReleaseAuthorityV1 {
    let read=|s:&str|->Value {serde_json::from_slice(&fs::read(s).unwrap()).unwrap()};
    let root=roster(&read("initial.json"),1,[0;32]);
    let mut a=PqReleaseAuthorityV1::bootstrap_pinned(root.clone(),pin,10).unwrap();
    let mut history=Vec::new();
    for (i,&observed_at) in TIMES[..n].iter().enumerate() {
        let event=read(&format!("event-{i}.json"));
        if i==2 {
            let next=roster(&event[0],2,a.root_digest());
            let old_signatures=read_sigs(&event[1]);
            let new_signatures=read_sigs(&event[2]);
            a.rotate_root(next.clone(),&old_signatures,&new_signatures,observed_at).unwrap();
            history.push(PqReleaseEventV1::RootRotation{root:next,old_signatures,new_signatures,observed_at});
        } else {
            let metadata=publication(&a,i);
            let signatures=read_sigs(&event);
            let accepted=a.accept(&metadata,&signatures,observed_at).unwrap();
            assert_eq!(accepted.content(),digest(KEY));
            assert_eq!(accepted.checkpoint(),a.checkpoint());
            history.push(PqReleaseEventV1::Release{metadata,signatures,observed_at});
        }
    }
    assert_eq!(a.checkpoint(),front);
    let b=PqReleaseAuthorityV1::recover_pinned(root,pin,10,&history,front).unwrap();
    assert_eq!(b.checkpoint(),front);
    assert_eq!(a.root_digest(),b.root_digest());
    for r in ROLES {
        assert_eq!(a.role_version(r),b.role_version(r));
        assert_eq!(a.current_content(r),b.current_content(r));
    }
    b
}

#[cfg(not(issuer))]
fn main(){
    let args:Vec<_>=std::env::args().skip(1).collect();
    let n:usize=args[0].parse().unwrap();
    let front=digest(&args[2]);
    let now:u64=args[3].parse().unwrap();
    let owner=restore(digest(&args[1]),front,n);
    let state=|r|match owner.check_current(r,digest(KEY),front,now) {
        Ok(())=>"current",
        Err(PqReleaseErrorV1::NotCurrent)=>"absent",
        Err(PqReleaseErrorV1::WrongAuthority)=>"prior root",
        Err(PqReleaseErrorV1::Expired)=>"expired",
        Err(PqReleaseErrorV1::UnpublishedActivation)=>"manifest unavailable",
        e=>panic!("unexpected {e:?}")
    };
    assert_eq!(owner.role_version(NodeSoftware),0);
    assert_eq!(owner.role_version(ProtocolConfiguration),0);
    println!("{}",json!({"n":n,"at":now,"generation":owner.root_generation(),"versions":[
        owner.role_version(M),owner.role_version(A)],"current":[state(M),state(A)],"key":KEY,
        "checkpoint":hex::encode(owner.checkpoint()),"root":hex::encode(owner.root_digest())}));
}
