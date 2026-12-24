//! Test-only native/original comparison inside a complete current Worker.

#[cfg(worker_decisions_hia)]
compile_error!("The original truncation reference requires the default Worker profile");

use serde::Deserialize;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::io::Write;

// NativeModule emits the stock byte-test wrapper. Its u64 result packs the
// wrapper ABI status and the raw HIA u32 status; both must be zero here.
unsafe extern "C" {
    #[link_name = "f0"]
    fn native_truncate(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u64;
}

#[derive(Deserialize)]
struct Case {
    text: String,
    maximum: u64,
}

#[test]
#[ignore = "requires explicit private fixture and output paths"]
fn compare_active_error_truncate() {
    let input = std::env::var_os("TRNM_HIA_ACTIVE_TRUNCATE_INPUT").expect("input path");
    let output = std::env::var_os("TRNM_HIA_ACTIVE_TRUNCATE_OUTPUT").expect("output path");
    let cases: Vec<Case> = serde_json::from_slice(&std::fs::read(input).expect("read corpus"))
        .expect("typed UTF-8 corpus");
    let mut observations = Vec::new();
    for (index, case) in cases.iter().enumerate() {
        let maximum = usize::try_from(case.maximum).expect("target-width scalar limit");
        let original = crate::truncate_for_error(&case.text, maximum);
        let mut request = Vec::with_capacity(16 + case.text.len());
        request.extend_from_slice(b"WET00002");
        request.extend_from_slice(&case.maximum.to_le_bytes());
        request.extend_from_slice(case.text.as_bytes());
        let expected_request = request.clone();
        let mut rendered = vec![0xa5u8; 8 + original.len() + 17];
        let mut scratch = [0x7du8; 19];
        // SAFETY: all complete live extents are disjoint. This private entry
        // uses caller-owned spans and retains no pointer after return.
        let status = unsafe {
            native_truncate(
                request.as_ptr(),
                request.len(),
                rendered.as_mut_ptr(),
                rendered.len(),
                scratch.as_mut_ptr(),
                scratch.len(),
            )
        };
        assert_eq!(status, 0, "native contract refusal at case {index}");
        assert_eq!(request, expected_request, "input changed at case {index}");
        assert_eq!(scratch, [0x7d; 19], "scratch changed at case {index}");
        let width = u64::from_le_bytes(rendered[..8].try_into().expect("width bytes"));
        assert_eq!(
            width,
            original.len() as u64,
            "width differs at case {index}"
        );
        assert_eq!(
            &rendered[8..8 + original.len()],
            original.as_bytes(),
            "exact original rendering differs at case {index}"
        );
        assert_eq!(&rendered[8 + original.len()..], &[0xa5; 17]);
        observations.push(json!({
            "index": index,
            "input_bytes": case.text.len(),
            "maximum": case.maximum,
            "output_bytes": original.len(),
            "input_sha256": format!("{:x}", Sha256::digest(case.text.as_bytes())),
            "output_sha256": format!("{:x}", Sha256::digest(original.as_bytes()))
        }));
    }
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)
        .expect("new observation output");
    serde_json::to_writer_pretty(
        &mut file,
        &json!({
            "schema": "trnm.worker-active-error-truncate-observation.v1",
            "cases": observations,
            "original_calls": cases.len(),
            "native_calls": cases.len(),
            "all_exact_bytes_equal": true,
            "native_fallback_used": false
        }),
    )
    .expect("write complete observation");
    file.write_all(b"\n").expect("finish observation");
    println!("active Worker truncation exact cases={}", cases.len());
}
