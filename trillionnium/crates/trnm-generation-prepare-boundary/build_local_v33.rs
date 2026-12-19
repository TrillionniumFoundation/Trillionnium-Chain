use std::{env, fs, path::Path, process::Command};

pub(super) fn build(root: &Path, parent_output: &Path) {
    let output = parent_output.join("local-mutation-v33");
    if output.exists() {
        fs::remove_dir_all(&output).expect("Remove the prior Cargo-generated V33 object directory");
    }
    fs::create_dir(&output).expect("Create the fresh Cargo-generated V33 object directory");
    let backend = env::var("TRNM_HIA_PREPARE_BACKEND").expect("Explicit HIA compiler backend");
    let python = env::var_os("TRNM_HIA_PYTHON").unwrap_or_else(|| "python3".into());
    let mut command = Command::new(python);
    command
        .arg("-B")
        .arg(root.join("hia/platform/generation_streaming_local_mutation_v33/build_static.py"))
        .arg("--repository-root")
        .arg(root)
        .arg("--output")
        .arg(&output)
        .arg("--backend")
        .arg(&backend)
        .env("PYTHONDONTWRITEBYTECODE", "1");
    if backend == "selfhost" {
        command
            .arg("--compiler")
            .arg(env::var_os("TRNM_HIA_PREPARE_COMPILER").expect("Pinned native compiler"))
            .arg("--compiler-sha256")
            .arg(env::var("TRNM_HIA_PREPARE_COMPILER_SHA256").expect("Pinned compiler digest"));
    }
    let result = command
        .output()
        .expect("Start the pinned V33 HIA compiler driver");
    fs::write(output.join("v33-build.stdout"), &result.stdout).expect("Retain V33 compiler stdout");
    fs::write(output.join("v33-build.stderr"), &result.stderr).expect("Retain V33 compiler stderr");
    assert!(
        result.status.success(),
        "V33 native local-mutation compiler refused the source: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    println!("cargo:rustc-link-search=native={}", output.display());
    println!("cargo:rustc-link-lib=static=trnm_generation_local_mutation_v33");
}
