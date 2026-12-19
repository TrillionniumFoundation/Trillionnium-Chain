//! Inert public RootStatement V3 identity fixture for every original action.
//! It never signs, applies, revokes, installs, or activates anything.
#[allow(dead_code)]
#[path = "rust_root_recovery_checkpoint_reference.rs"]
mod fixture;
use std::io::{self, Write};
use trnm_release_bundle::root_recovery_v3::{ReleaseIntentV3 as I, ReleaseUseV3 as U,
    RootActionV3 as A, RootErrorV3 as E, RootPolicyV3 as P, RootStatementV3 as S};

fn row(w: &mut impl Write, wire: &[u8]) {
    let result = S::decode(wire).and_then(|s| {
        assert_eq!(s.encode().unwrap(), wire);
        s.operation_id()
    });
    let (status, out) = match result {
        Ok(bytes) => (0, bytes.to_vec()),
        Err(E::Context) => (9, vec![]),
        Err(E::Intent) => (10, vec![]),
        Err(e) => (fixture::status(e), vec![]),
    };
    w.write_all(&status.to_le_bytes()).unwrap();
    w.write_all(&(wire.len() as u32).to_le_bytes()).unwrap();
    w.write_all(wire).unwrap();
    w.write_all(&out).unwrap();
}

// Raw fixture framing permits malformed values to reach the actual unchanged
// decoder. These helpers do not classify, canonicalize or compute an identity.
fn framed_action(base: &[u8], tag: u8, payload: &[u8]) -> Vec<u8> {
    let mut out = base[..235].to_vec();
    out.push(tag);
    out.extend((payload.len() as u32).to_be_bytes());
    out.extend(payload);
    out
}

fn intent_wire(kind: u8, bundle: &[u8], contract: &[u8], digest: [u8; 64],
               size: u64, attempt: [u8; 32]) -> Vec<u8> {
    let mut out = b"TRNM/RootRecovery/ReleaseIntent/v3\0".to_vec();
    out.push(kind);
    out.extend((bundle.len() as u32).to_be_bytes());
    out.extend(bundle);
    out.extend((contract.len() as u32).to_be_bytes());
    out.extend(contract);
    out.extend(digest);
    out.extend(size.to_be_bytes());
    out.extend(attempt);
    out
}

fn main() {
    let mut w = io::stdout().lock();
    let p = P{roster: fixture::roster(3), expires_at_unix:65536};
    let s = S { scope:[1;64], generation:3, sequence:256,
        predecessor:[2;64], nonce:[3;32], valid_from_unix:255,
        expires_at_unix:256, action:A::Rotate{next:p.clone()} };
    let rotate = s.encode().unwrap();
    row(&mut w,&rotate);
    let recover = S{action:A::Recover{next:p.clone()},..s.clone()}.encode().unwrap();
    row(&mut w,&recover);
    let change = S{action:A::PolicyChange{next:p.clone()},..s.clone()}.encode().unwrap();
    row(&mut w,&change);
    let successor = P{roster:fixture::roster(17),expires_at_unix:65536};
    row(&mut w,&S{action:A::Rotate{next:successor},..s.clone()}.encode().unwrap());
    row(&mut w,&S{sequence:257,..s.clone()}.encode().unwrap());
    row(&mut w,&S{valid_from_unix:u64::MAX-1,expires_at_unix:u64::MAX,..s.clone()}.encode().unwrap());

    let mut bad=rotate.clone();
    bad[107..115].fill(0);
    row(&mut w,&bad); // zero generation, original Context
    let mut bad=rotate.clone();
    bad[219..227].copy_from_slice(&256u64.to_be_bytes());
    row(&mut w,&bad); // equal endpoint, original Context
    let mut bad=rotate.clone();
    bad[268..276].fill(0);
    row(&mut w,&bad); // original nested policy expiry failure
    let mut bad=rotate.clone();
    bad[236..240].copy_from_slice(&16385u32.to_be_bytes());
    row(&mut w,&bad); // original nested extent cap
    row(&mut w,&rotate[..rotate.len()-1]);
    let mut bad=rotate.clone();
    bad.push(0);
    row(&mut w,&bad);
    let mut bad=rotate.clone();
    bad[187..219].fill(0); // invalid outer nonce
    bad[314]=9; // unknown fixed roster family has earlier priority
    row(&mut w,&bad);

    // All release uses and the full original part/size bounds are admitted by
    // the original public ReleaseIntentV3 and RootStatementV3 value methods.
    for kind in [U::Install, U::Launch, U::FinalUse] {
        let intent = I::from_bytes(kind, b"bundle\0\xff", b"contract", b"artifact", [7;32]).unwrap();
        row(&mut w, &S {action:A::Normal{intent}, ..s.clone()}.encode().unwrap());
    }
    let large = I {kind:U::FinalUse, bundle:vec![0xff;8192], contract:vec![0;8192],
        artifact_sha512:[0x80;64], artifact_size:64*1024*1024, attempt:[0xff;32]};
    row(&mut w, &S {action:A::Normal{intent:large}, ..s.clone()}.encode().unwrap());

    let intent = intent_wire(1, b"bundle", b"contract", [4;64], 1, [5;32]);
    let normal = framed_action(&rotate,1,&intent);
    row(&mut w,&normal);
    for payload in [
        intent_wire(0,b"bundle",b"contract",[4;64],1,[5;32]),
        intent_wire(4,b"bundle",b"contract",[4;64],1,[5;32]),
        intent_wire(1,b"",b"contract",[4;64],1,[5;32]),
        intent_wire(1,b"bundle",b"",[4;64],1,[5;32]),
        intent_wire(1,b"bundle",b"contract",[0;64],1,[5;32]),
        intent_wire(1,b"bundle",b"contract",[4;64],0,[5;32]),
        intent_wire(1,b"bundle",b"contract",[4;64],64*1024*1024+1,[5;32]),
        intent_wire(1,b"bundle",b"contract",[4;64],1,[0;32]),
        intent_wire(1,&vec![1;8193],b"contract",[4;64],1,[5;32]),
        intent_wire(1,b"bundle",&vec![1;8193],[4;64],1,[5;32]),
    ] {
        row(&mut w,&framed_action(&rotate,1,&payload));
    }
    for cut in [0,34,35,36,39,40,45,46,49,50,57,58,121,122,129,130,161] {
        assert!(cut < intent.len());
        row(&mut w,&framed_action(&rotate,1,&intent[..cut]));
    }
    let mut bad_intent=intent.clone();
    bad_intent.push(0); // nested trailing bytes
    row(&mut w,&framed_action(&rotate,1,&bad_intent));
    bad_intent=intent.clone();
    bad_intent[0]^=1;
    row(&mut w,&framed_action(&rotate,1,&bad_intent));
    bad_intent=vec![0;16641];
    row(&mut w,&framed_action(&rotate,1,&bad_intent));
    let mut bad=normal.clone();
    bad[236..240].copy_from_slice(&32769u32.to_be_bytes());
    row(&mut w,&bad); // outer blob capacity before absent body
    bad=normal.clone();
    bad[276..280].copy_from_slice(&8193u32.to_be_bytes());
    bad[187..219].fill(0);
    row(&mut w,&bad); // nested capacity before invalid enclosing context
    bad=framed_action(&rotate,1,&intent_wire(1,b"",b"contract",[4;64],1,[5;32]));
    bad.push(0);
    bad[187..219].fill(0);
    row(&mut w,&bad); // nested Intent before outer exhaustion or context
    bad=normal.clone();
    bad.push(0);
    bad[187..219].fill(0);
    row(&mut w,&bad); // outer exhaustion before Context
    for (begin,end) in [(43,107),(107,115),(115,123),(123,187),(187,219)] {
        let mut bad=normal.clone();
        bad[begin..end].fill(0);
        row(&mut w,&bad);
    }
    bad=normal.clone();
    bad[219..227].copy_from_slice(&256u64.to_be_bytes());
    row(&mut w,&bad);

    // Count admission, exact exhaustion and typed Context precede Revoke's
    // nonzero/strict-order predicate in the original decode -> encode path.
    let mut revokes=Vec::new();
    for count in 1..=6u8 {
        let keys=(1..=count).map(|i| {let mut key=[0;64];key[63]=i;key}).collect();
        let wire=S {action:A::Revoke{keys},..s.clone()}.encode().unwrap();
        row(&mut w,&wire);
        revokes.push(wire);
    }
    let revoke=revokes[1].clone();
    row(&mut w,&S {action:A::Revoke{keys:vec![[0x7f;64],[0x80;64]]},..s.clone()}.encode().unwrap());
    for count in [0,7,255] {
        let mut bad=revoke[..237].to_vec();
        bad[236]=count;
        bad[187..219].fill(0);
        row(&mut w,&bad);
    }
    bad=revoke.clone();
    bad[237..301].fill(0);
    row(&mut w,&bad);
    bad[187..219].fill(0);
    row(&mut w,&bad);
    bad.push(0);
    row(&mut w,&bad);
    bad=revoke.clone();
    bad[301..365].copy_from_slice(&revoke[237..301]);
    row(&mut w,&bad); // duplicate after 63 equal prefix bytes
    bad=revoke.clone();
    bad[237..301].copy_from_slice(&revoke[301..365]);
    bad[301..365].copy_from_slice(&revoke[237..301]);
    row(&mut w,&bad);
    for cut in [0,42,43,106,107,114,115,122,123,186,187,218,219,226,227,234,235,236,237,300,301,364] {
        row(&mut w,&revoke[..cut]);
    }
    bad=revoke.clone();
    bad.push(0);
    row(&mut w,&bad);
    bad=revoke.clone();
    bad[235]=6;
    row(&mut w,&bad);
    bad=revoke.clone();
    bad[235]=255;
    row(&mut w,&bad);
}
