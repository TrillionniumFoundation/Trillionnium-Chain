use std::sync::atomic::{AtomicU64,AtomicU8,Ordering};
static RETURN: AtomicU64 = AtomicU64::new(0);
static MUTATE: AtomicU8 = AtomicU8::new(0);
#[path = "/home/qq/chain-hia-c9ac-20261223/trillionnium/crates/trnm-worker-task-state-boundary/src/audit_path_format.rs"] mod boundary;
#[unsafe(no_mangle)]
unsafe extern "C" fn trnm_worker_audit_path_format_hia_v1(_: *const u8,_: usize,output:*mut u8,output_len:usize,scratch:*mut u8,scratch_len:usize)->u64 {
    match MUTATE.load(Ordering::SeqCst) {
        1 => { assert!(output_len>0); unsafe{*output=0}; },
        2 => { assert!(scratch_len>0); unsafe{*scratch=0}; },
        _ => {}
    }
    RETURN.load(Ordering::SeqCst)
}
#[test]
fn packed_status_and_mutable_guard_contract() {
    let path=b"example.md";
    for (status,expected) in [(0,false),(1,true)] {
        RETURN.store(status,Ordering::SeqCst);
        assert_eq!(boundary::is_markdown(path).unwrap(),expected);
    }
    for low in [2,3,0xffff_fffe,0xffff_ffff] {
        RETURN.store(low,Ordering::SeqCst);
        assert!(boundary::is_markdown(path).is_err(),"invalid low={low}");
    }
    for high in [1_u64,2,3,0x8000_0000,0xffff_ffff] {
        for low in [0_u64,1,2,0xffff_ffff] {
            RETURN.store((high<<32)|low,Ordering::SeqCst);
            assert!(boundary::is_markdown(path).is_err(),"high={high}, low={low}");
        }
    }
    for mutation in [1,2] {
        MUTATE.store(mutation,Ordering::SeqCst);
        for low in [0,1] {
            RETURN.store(low,Ordering::SeqCst);
            assert!(boundary::is_markdown(path).is_err(),"guard mutation={mutation}, low={low}");
        }
    }
}
