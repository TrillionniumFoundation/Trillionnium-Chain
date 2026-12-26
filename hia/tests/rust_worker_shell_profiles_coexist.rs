//! Distinct original full-path and observed-leaf HIA owners in one native ELF.
#![deny(unsafe_op_in_unsafe_fn)]

#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program.rs"]
pub mod shell_program;
#[path = "../../trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program_leaf.rs"]
pub mod shell_program_leaf;

use std::path::Path;

#[test]
fn full_path_and_leaf_owners_keep_distinct_contracts_when_linked_together() {
    // Passing this full path directly to the leaf owner must not silently
    // acquire the independent full-path owner's basename semantics.
    let program = "/usr/bin/BaSh///./.";
    assert!(shell_program::is_forbidden(program.as_bytes()).unwrap());
    assert!(!shell_program_leaf::is_forbidden(program).unwrap());

    // The decisions caller retains exactly the original Rust Path observation.
    for program in [
        "sh",
        "/usr/bin/BaSh///./.",
        "dir/../PowerShell",
        "中/FISH",
        "\\cmd",
        "bash.exe",
        "bash/..",
        "",
        "/",
        "sh\0",
        "ＳＨ",
    ] {
        let leaf = Path::new(program)
            .file_name()
            .and_then(|value| value.to_str())
            .unwrap_or(program);
        assert_eq!(
            shell_program::is_forbidden(program.as_bytes()).unwrap(),
            shell_program_leaf::is_forbidden(leaf).unwrap(),
            "program={program:?}, observed leaf={leaf:?}"
        );
    }
}
