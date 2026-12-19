// Independent fixture bridge. Never included inside the unsafe-free DA crate.
#[link(name = "trnm_chb1_fixture", kind = "static")]
unsafe extern "C" {
    #[link_name = "f0"]
    fn native(
        packet: *const u8, packet_len: usize,
        out: *mut u8, out_len: usize,
        scratch: *mut u8, scratch_len: usize,
    ) -> u64;
}

pub fn compose(packet: &[u8], out: &mut [u8], scratch: &mut [u8]) -> u64 {
    assert!((84..=131072).contains(&packet.len()));
    assert_eq!((out.len(), scratch.len()), (131076, 131076));
    // Rust's safe reference API guarantees disjoint loans and exact capacities.
    // Link and fixture setup independently pin an import/relocation-free f0.
    unsafe { native(packet.as_ptr(), packet.len(), out.as_mut_ptr(), out.len(),
                    scratch.as_mut_ptr(), scratch.len()) }
}
