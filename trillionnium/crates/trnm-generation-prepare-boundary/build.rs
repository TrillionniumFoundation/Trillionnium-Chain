use std::{env, path::PathBuf};

#[cfg(not(feature = "checked-bulk-fold"))]
use std::{fs, process::Command};

#[cfg(feature = "checked-bulk-fold")]
mod build_bulk_v37;
#[cfg(feature = "checked-bulk-fold")]
mod build_checkpoint_v45;
#[cfg(feature = "dispatch")]
mod build_dispatch_v40;
#[cfg(feature = "local-mutation")]
mod build_local_v33;
#[cfg(feature = "payment")]
mod build_payment_v41;
#[cfg(feature = "checked-bulk-fold")]
mod build_readback_v44;
#[cfg(feature = "checked-bulk-fold")]
mod build_recovery_digests_v47;
#[cfg(feature = "payment")]
mod build_reobserve_v43;
#[cfg(feature = "settlement")]
mod build_settlement_v42;
#[cfg(feature = "verify")]
mod build_verify_v39;

fn main() {
    if env::var_os("CARGO_FEATURE_NATIVE").is_none() {
        return;
    }
    let target = env::var("TARGET").expect("Cargo TARGET");
    assert_eq!(
        target, "x86_64-unknown-linux-gnu",
        "V32 native prepare is qualified only for Linux x86_64 GNU"
    );
    let manifest =
        PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest directory"));
    let root = manifest.ancestors().nth(3).expect("Chain repository root");
    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let backend = env::var("TRNM_HIA_PREPARE_BACKEND").expect(
        "Set TRNM_HIA_PREPARE_BACKEND to the explicitly qualified direct or selfhost compiler",
    );
    assert!(
        matches!(backend.as_str(), "direct" | "selfhost"),
        "Unknown V32 native compiler profile"
    );
    #[cfg(feature = "checked-bulk-fold")]
    build_bulk_v37::build(root, &output, &backend);
    #[cfg(not(feature = "checked-bulk-fold"))]
    {
        let source = root.join("hia/platform/generation_streaming_prepare_v32");
        let python = env::var_os("TRNM_HIA_PYTHON").unwrap_or_else(|| "python3".into());
        let result = Command::new(python)
            .arg("-B")
            .arg(source.join("build_static.py"))
            .arg("--output")
            .arg(&output)
            .arg("--backend")
            .arg(backend)
            .env("PYTHONDONTWRITEBYTECODE", "1")
            .output()
            .expect("Start the pinned HIA compiler driver");
        fs::write(output.join("v32-build.stdout"), &result.stdout)
            .expect("Retain native compiler stdout");
        fs::write(output.join("v32-build.stderr"), &result.stderr)
            .expect("Retain native compiler stderr");
        assert!(
            result.status.success(),
            "V32 native prepare compiler refused the source: {}",
            String::from_utf8_lossy(&result.stderr)
        );
        println!("cargo:rustc-link-search=native={}", output.display());
        println!("cargo:rustc-link-lib=static=trnm_generation_prepare_v32");
    }
    #[cfg(feature = "local-mutation")]
    build_local_v33::build(root, &output);
    #[cfg(feature = "verify")]
    build_verify_v39::build(root, &output);
    #[cfg(feature = "dispatch")]
    build_dispatch_v40::build(root, &output);
    #[cfg(feature = "payment")]
    build_payment_v41::build(root, &output);
    #[cfg(feature = "checked-bulk-fold")]
    build_readback_v44::build(root, &output);
    #[cfg(feature = "checked-bulk-fold")]
    build_checkpoint_v45::build(root, &output);
    #[cfg(feature = "checked-bulk-fold")]
    build_recovery_digests_v47::build(root, &output);
    #[cfg(feature = "payment")]
    build_reobserve_v43::build(root, &output);
    #[cfg(feature = "settlement")]
    build_settlement_v42::build(root, &output);
    println!("cargo:rustc-link-lib=c");
    println!("cargo:rerun-if-changed={}", root.join("hia").display());
    for name in [
        "HIA_TOOLCHAIN_ROOT",
        "TRNM_HIA_PREPARE_BACKEND",
        "TRNM_HIA_PREPARE_COMPILER",
        "TRNM_HIA_PREPARE_COMPILER_SHA256",
        "TRNM_HIA_PYTHON",
    ] {
        println!("cargo:rerun-if-env-changed={name}");
    }
}
