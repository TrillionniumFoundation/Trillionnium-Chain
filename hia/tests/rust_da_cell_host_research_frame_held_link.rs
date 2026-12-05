// Appended only to the frozen temporary original V1 sender test crate.
#[cfg(test)]
static HIA_CHB1_SENT_FRAME_BYTES: std::sync::atomic::AtomicUsize =
    std::sync::atomic::AtomicUsize::new(0);

#[cfg(test)]
pub(super) fn hia_fixture_native_outgoing_len() -> usize {
    HIA_CHB1_SENT_FRAME_BYTES.load(Ordering::SeqCst)
}

#[cfg(test)]
pub(super) fn hia_fixture_native_outgoing_frame(packet: &[u8], original: &[u8]) -> Vec<u8> {
    const CAP: usize = MAX_CELL_RESEARCH_FD_HEADER_V1 + 4;
    assert!((84..=131072).contains(&packet.len()));
    assert!((5..=CAP).contains(&original.len()));
    let mut native = vec![0xa5u8; CAP];
    let mut scratch = vec![0xc3u8; CAP];
    let returned = trnm_chb1_fixed_bridge::compose(packet, &mut native, &mut scratch);
    assert_eq!(returned, original.len() as u64);
    assert_eq!(&native[..original.len()], original);
    assert!(native[original.len()..].iter().all(|&b| b==0xa5));
    assert_eq!(HIA_CHB1_SENT_FRAME_BYTES.swap(original.len(), Ordering::SeqCst),0);
    native.truncate(original.len());
    native
}
