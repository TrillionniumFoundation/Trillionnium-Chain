use std::{env, fs, path::Path, process::Command};

pub(super) fn build(root: &Path, output: &Path, backend: &str) {
    let native = output.join("v37-bulk-prepare");
    if native.exists() {
        fs::remove_dir_all(&native).expect("Remove the prior Cargo-generated V37 object directory");
    }
    fs::create_dir(&native).expect("Create the fresh Cargo-generated V37 object directory");
    let source = root.join("hia/platform/generation_bulk_consumer_v37/build_static.py");
    let python = env::var_os("TRNM_HIA_PYTHON").unwrap_or_else(|| "python3".into());
    let result = Command::new(python)
        .arg("-B")
        .arg(source)
        .arg("--repository-root")
        .arg(root)
        .arg("--output")
        .arg(&native)
        .arg("--backend")
        .arg(backend)
        .env("PYTHONDONTWRITEBYTECODE", "1")
        .output()
        .expect("Start the pinned checked-fold and prepare HIA compiler driver");
    fs::write(output.join("v37-build.stdout"), &result.stdout)
        .expect("Retain V37 native compiler stdout");
    fs::write(output.join("v37-build.stderr"), &result.stderr)
        .expect("Retain V37 native compiler stderr");
    assert!(
        result.status.success(),
        "V37 native compiler refused the source: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    println!("cargo:rustc-link-search=native={}", native.display());
    println!("cargo:rustc-link-lib=static=trnm_generation_bulk_prepare_v37");
}
