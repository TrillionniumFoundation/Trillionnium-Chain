//! Direct/experimental LLVM packed ABI only; never call private E3 this way.
unsafe extern "C" {
    fn f0(i: *const u8, n: usize, o: *mut u8, m: usize, s: *mut u8, k: usize) -> u64;
}
static RO: [u8; 56] = [0; 56];
fn main() {
    let mut o = [0xa5u8; 80];
    let mut s = [0xce; 32];
    let rc = unsafe { f0(RO.as_ptr(), 56, o.as_mut_ptr(), 80, s.as_mut_ptr(), 32) };
    assert_eq!(rc, 0);
    let mut expected = [0xa5; 80];
    for (c, v) in expected[..64]
        .chunks_exact_mut(8)
        .zip([1u64, 54, 1, 20, 0, 0, 16, 0])
    {
        c.copy_from_slice(&v.to_le_bytes());
    }
    assert_eq!(o, expected);
    assert_eq!(s, [0xce; 32]);
    let mut b = [0x9a; 192];
    let mut r = [0; 4];
    unsafe {
        r[0] = f0(
            RO.as_ptr(),
            (1 << 20) + 1,
            b.as_mut_ptr(),
            64,
            b.as_mut_ptr().add(96),
            32,
        );
        r[1] = f0(
            std::ptr::null(),
            1,
            b.as_mut_ptr(),
            64,
            b.as_mut_ptr().add(96),
            32,
        );
        r[2] = f0(
            usize::MAX as *const u8,
            2,
            b.as_mut_ptr(),
            64,
            b.as_mut_ptr().add(96),
            32,
        );
        r[3] = f0(
            RO.as_ptr(),
            56,
            b.as_mut_ptr(),
            64,
            b.as_mut_ptr().add(32),
            32,
        );
    }
    assert_eq!(r, [1 << 32, 2 << 32, 3 << 32, 4 << 32]);
    assert_eq!(b, [0x9a; 192]);
    println!("Direct static readonly input and four external guard controls passed");
}
