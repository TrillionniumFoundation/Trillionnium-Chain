// Standalone, test-only bridge. Not compiled into the unsafe-free DA library.
#[link(name = "trnm_adoption_replay_fixture", kind = "static")]
unsafe extern "C" {
    #[link_name = "f0"]
    fn native(
        packet: *const u8, packet_len: usize,
        out: *mut u8, out_len: usize,
        scratch: *mut u8, scratch_len: usize,
    ) -> u64;
}

pub fn check(packet: &[u8], out: &mut [u8; 17], scratch: &mut [u8; 23]) -> u64 {
    assert!((8..=2120).contains(&packet.len()));
    // Safe Rust references enforce the three disjoint, bounded loans.
    // The fixture pins the import-free native artifact at the linked address.
    unsafe { native(packet.as_ptr(), packet.len(), out.as_mut_ptr(), out.len(),
                    scratch.as_mut_ptr(), scratch.len()) }
}
