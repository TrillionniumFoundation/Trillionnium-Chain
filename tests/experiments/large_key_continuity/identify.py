#!/usr/bin/env python3
"""Verify the immutable code and selector facts of these continuity observations."""
import argparse,hashlib,subprocess,json,os
from pathlib import Path
from observe import PIN,CASES,BINARY,digest
BASE=Path(__file__).resolve().parent
FILES=['trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates/trnm-pon-node/Cargo.toml','trillionnium/crates/trnm-pon-node/src/continuity_tests.rs','trillionnium/crates/trnm-pon-node/src/store.rs','trillionnium/crates/trnm-pon-node/src/store/historical_commitment.rs','trillionnium/crates/trnm-pon-node/src/store/capacity_observation.rs','trillionnium/crates/trnm-protocol/src/pon_wire.rs','trillionnium/crates/trnm-protocol/src/pon_state.rs','trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs','trillionnium/crates/trnm-mvcc-fee/src/pon_commitment.rs','trillionnium/crates/trnm-mvcc-fee/src/continuity_v1.rs','trillionnium/crates/trnm-mvcc-fee/src/continuity_v1/capacity_range_tests.rs','scripts/ci/check_required_native_test.py']
def identify(git):
    params=['git','-C',str(git),'ls-tree',PIN,'--',*FILES]
    lines=subprocess.check_output(params,text=True,env=dict(os.environ,GIT_NO_LAZY_FETCH='1')).splitlines()
    observed={q[3]:q[2] for line in lines if (q:=line.split()) and q[1]=='blob'}
    assert set(observed)==set(FILES)
    return {'commit':PIN,'blobs':observed,'selectors':CASES,'node_test_binary_sha256':BINARY}
def verify(target,checkout,reader=None):
    assert set(target['blobs'])==set(FILES) and target['commit']==PIN and target['selectors']==CASES
    for path,sha in target['blobs'].items():
        local=checkout/path
        if path==FILES[-1] and reader is not None:local=reader
        data=local.read_bytes()
        digest_id=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        assert digest_id==sha,path
    print('verified',len(FILES),'pinned source, lock, manifest and reader blobs')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('checkout',type=Path)
    p.add_argument('--reader',type=Path)
    p.add_argument('--git',type=Path)
    a=p.parse_args()
    known=json.loads((BASE/'identity.json').read_text())
    if a.git:assert identify(a.git)==known
    verify(known,a.checkout,a.reader)
