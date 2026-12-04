// Only the explicitly enabled isolated ABI fixture links these objects.
#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(all(trnm_w1_static_fixture, not(all(target_os = "linux", target_arch = "x86_64"))))]
compile_error!("W1 static fixture supports stock x86_64 Linux only");

#[cfg(trnm_w1_static_fixture)]
mod fixture {
    use std::io::{Read, Write};
    type Native = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;
    type Frame = [u8; 768];
    type Fragment = [u8; 256];

    unsafe extern "C" {
        fn trnm_w1_tile_direct_v1(
            input: *const u8, input_len: u64, output: *mut u8, output_len: u64,
            scratch: *mut u8, scratch_len: u64,
        ) -> u64;
        fn trnm_w1_tile_selfhost_v1(
            input: *const u8, input_len: u64, output: *mut u8, output_len: u64,
            scratch: *mut u8, scratch_len: u64,
        ) -> u64;
    }

    // This foreign owner's symbol must remain independent of the two W1 symbols.
    #[unsafe(no_mangle)]
    #[inline(never)]
    pub extern "C" fn f0(probe: u64) -> u64 {
        probe ^ 0x5731_5354_4154_4943
    }

    // Fixed, disjoint caller-owned spans. Failed tiles do not publish a result.
    // The function pointer can only come from the fixture-owned static link.
    fn tile(native: Native, input: &Frame) -> Result<Fragment, u64> {
        let mut output = [0xa5; 256];
        let mut scratch = [0x5a; 19];
        // SAFETY: the inspected, pinned implementation is synchronous, has the
        // six-word borrowed-byte ABI and cannot alias these three stack borrows.
        let status = unsafe {
            native(input.as_ptr(), 768, output.as_mut_ptr(), 256, scratch.as_mut_ptr(), 19)
        };
        assert_eq!(scratch, [0x5a; 19]);
        if status != 0 {
            assert_eq!(output, [0xa5; 256]);
            return Err(status);
        }
        Ok(output)
    }

    pub fn run() {
        assert_eq!(f0(std::hint::black_box(0)), 0x5731_5354_4154_4943);
        let mut input = std::io::stdin().lock();
        let mut out = std::io::stdout().lock();
        let mut count = [0; 4];
        input.read_exact(&mut count).unwrap();
        let count = u32::from_le_bytes(count);
        assert!((1..=4096).contains(&count));
        for _ in 0..count {
            let mut frame = [0; 768];
            input.read_exact(&mut frame).unwrap();
            for native in [trnm_w1_tile_direct_v1 as Native, trnm_w1_tile_selfhost_v1 as Native] {
                match tile(native, &frame) {
                    Ok(result) => {
                        out.write_all(&0u64.to_le_bytes()).unwrap();
                        out.write_all(&result).unwrap();
                    }
                    Err(status) => {
                        out.write_all(&status.to_le_bytes()).unwrap();
                        out.write_all(&[0xa5; 256]).unwrap();
                    }
                }
            }
        }
        assert_eq!(input.read(&mut [0]).unwrap(), 0);
    }
}

#[cfg(trnm_w1_static_fixture)]
fn main() {
    fixture::run();
}

#[cfg(not(trnm_w1_static_fixture))]
fn main() {}
