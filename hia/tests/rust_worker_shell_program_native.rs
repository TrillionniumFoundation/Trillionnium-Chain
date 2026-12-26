//! Finite functional equivalence against the complete frozen Rust classifier.
#![deny(unsafe_op_in_unsafe_fn)]

extern crate self as trnm_worker_task_state_boundary;
#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_leaf.rs"]
pub mod shell_program_leaf;
include!("worker_shell_program_selected.rs");

unsafe extern "C" {
    #[link_name = "trnm_worker_shell_leaf_hia_v1"]
    fn raw_classifier(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}

fn parity(program: &str) {
    assert_eq!(
        is_forbidden_shell_program(program),
        is_forbidden_shell_program_original(program),
        "program={program:?}"
    );
}

fn raw(bytes: &[u8], output_len: usize, scratch_len: usize) -> u32 {
    let input = bytes.to_vec();
    let mut output = vec![0xa5; output_len + 34];
    let mut scratch = vec![0x7d; scratch_len + 34];
    // SAFETY: complete live disjoint spans, with 17 extra guard bytes on each
    // side of both mutable extents. Even empty spans use valid array pointers.
    let value = unsafe {
        raw_classifier(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr().add(17),
            output_len,
            scratch.as_mut_ptr().add(17),
            scratch_len,
        )
    };
    assert_eq!(input, bytes);
    assert!(output.iter().all(|byte| *byte == 0xa5));
    assert!(scratch.iter().all(|byte| *byte == 0x7d));
    assert!(value <= 1, "noncanonical full u32 verdict {value}");
    value
}

#[test]
fn original_names_all_ascii_case_variants() {
    let mut cases = 0;
    for name in SHELL_NAMES {
        for mask in 0..(1usize << name.len()) {
            let mut bytes = name.as_bytes().to_vec();
            for (index, byte) in bytes.iter_mut().enumerate() {
                if mask & (1usize << index) != 0 {
                    *byte = byte.to_ascii_uppercase();
                }
            }
            let program = String::from_utf8(bytes).unwrap();
            assert!(is_forbidden_shell_program_original(&program));
            parity(&program);
            cases += 1;
        }
    }
    assert_eq!(cases, 1140);
}

#[test]
fn exact_boundaries_and_path_observation() {
    for name in SHELL_NAMES {
        for prefix in ["", "/", "/bin/", "./", "../", "dir//./", "dir/../"] {
            for suffix in ["", "/", "///./", "/..", "/child", ".exe", ".bak", "x", "\0"] {
                parity(&format!("{prefix}{name}{suffix}"));
            }
        }
        for value in [
            format!("x{name}"),
            format!(" {name}"),
            format!("{name} "),
            format!("prefix\\{name}"),
            format!("/parent/{name}/."),
            format!("/{name}/../{name}"),
        ] {
            parity(&value);
        }
    }
    for path in [
        "", ".", "..", "/", "///", "././", "/./", "/..", "\\", "\0", "python3", "busybox",
    ] {
        parity(path);
    }
}

#[test]
fn unicode_and_long_original_programs() {
    for program in [
        "ßh",
        "ſh",
        "ＳＨ",
        "PОWERSHELL",
        "😀bash",
        "bash😀",
        "中/SH",
        "é/poWerShell",
        "básh",
        "fiſh",
        "sh\0",
        "\0sh",
        "SH\u{200d}",
    ] {
        parity(program);
    }
    let long_leaf = "x".repeat(1 << 20) + "sh";
    parity(&long_leaf);
    let long_path = "part/".repeat(1 << 15) + "PoWeRsHeLl///./";
    assert!(is_forbidden_shell_program_original(&long_path));
    parity(&long_path);
}

#[test]
fn seeded_utf8_program_differential() {
    let tokens = [
        "",
        "sh",
        "BASH",
        "PwSh",
        "cmd",
        "powershell",
        "x",
        "/",
        "//",
        ".",
        "..",
        "\\",
        "\0",
        ".exe",
        "中",
        "ß",
        "😀",
        " ",
        "\t",
        "\n",
        "fish",
        "ksh",
    ];
    let mut state = 0x913b_8089_6320_0021u64;
    for _ in 0..2048 {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let count = (state >> 32) as usize % 13;
        let mut program = String::new();
        for _ in 0..count {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            program.push_str(tokens[(state >> 32) as usize % tokens.len()]);
        }
        parity(&program);
    }
}

#[test]
fn raw_full_byte_domain_and_untouched_spans() {
    // This raw-byte oracle is a literal projection of the original eleven ASCII
    // names, generated from the pinned Rust body. It is separate from the main
    // functional oracle, which retains all original Path behavior above.
    let expected = |bytes: &[u8]| -> u32 {
        u32::from(
            SHELL_NAMES
                .iter()
                .any(|name| bytes.eq_ignore_ascii_case(name.as_bytes())),
        )
    };
    let mut cases = 0;
    for name in SHELL_NAMES {
        for position in 0..name.len() {
            for byte in 0u16..=255 {
                let mut bytes = name.as_bytes().to_vec();
                bytes[position] = byte as u8;
                assert_eq!(raw(&bytes, 7, 17), expected(&bytes), "{bytes:?}");
                cases += 1;
            }
        }
    }
    assert_eq!(cases, 11264);
    for input in [
        &b""[..],
        &b"SH"[..],
        &b"python3"[..],
        &b"PowerShell"[..],
        &b"sh\0"[..],
        &[255, 0][..],
    ] {
        for output_len in [0, 1, 7, 32] {
            for scratch_len in [0, 1, 17, 33] {
                assert_eq!(raw(input, output_len, scratch_len), expected(input));
            }
        }
    }
}
