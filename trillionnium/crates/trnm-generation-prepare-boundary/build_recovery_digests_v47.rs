use std::{env, fs, path::Path, process::Command};

pub(super) fn build(root: &Path, parent_output: &Path) {
    let backend = env::var("TRNM_HIA_PREPARE_BACKEND").expect("Explicit HIA compiler backend");
    let python = env::var_os("TRNM_HIA_PYTHON").unwrap_or_else(|| "python3".into());
    for role in ["context", "checkpoint"] {
        let output = parent_output.join(format!("recovery-{role}-v47"));
        if output.exists() {
            fs::remove_dir_all(&output)
                .expect("Remove the prior Cargo-generated V47 digest object directory");
        }
        fs::create_dir(&output)
            .expect("Create the fresh Cargo-generated V47 digest object directory");
        let mut command = Command::new(&python);
        command
            .arg("-B")
            .arg(root.join("hia/platform/generation_recovery_digests_v47/build_static.py"))
            .arg("--repository-root")
            .arg(root)
            .arg("--role")
            .arg(role)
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
            .expect("Start the pinned V47 HIA digest compiler driver");
        fs::write(output.join("v47-build.stdout"), &result.stdout)
            .expect("Retain V47 digest compiler stdout");
        fs::write(output.join("v47-build.stderr"), &result.stderr)
            .expect("Retain V47 digest compiler stderr");
        assert!(
            result.status.success(),
            "V47 native recovery {role} compiler refused the source: {}",
            String::from_utf8_lossy(&result.stderr)
        );
        println!("cargo:rustc-link-search=native={}", output.display());
        println!("cargo:rustc-link-lib=static=trnm_generation_recovery_{role}_v47");
    }
}
