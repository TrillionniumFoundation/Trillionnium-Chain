use std::{env, path::PathBuf, process::Command};
fn main() {
    let out = PathBuf::from(env::var("OUT_DIR").unwrap());
    let obj = out.join("observations.o");
    let archive = out.join("libbounded_observations.a");
    assert!(Command::new("/usr/bin/cc")
        .args([
            "-std=c11",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pthread",
            "-c",
            "observations.c",
            "-o"
        ])
        .arg(&obj)
        .status()
        .unwrap()
        .success());
    assert!(Command::new("/usr/bin/ar")
        .arg("crsD")
        .arg(&archive)
        .arg(&obj)
        .status()
        .unwrap()
        .success());
    let native = env::var("BOUNDED_READ_ARCHIVE_DIR").expect("actual candidate archive directory");
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-search=native={native}");
    println!("cargo:rustc-link-lib=static=bounded_observations");
    println!("cargo:rustc-link-lib=static=trnm_worker_bounded_read_exact");
    println!("cargo:rustc-link-lib=pthread");
    println!("cargo:rustc-link-arg=-Wl,--wrap=trnm_worker_bounded_read_exact_once_v1");
    println!("cargo:rustc-link-arg=-Wl,--wrap=read");
    println!("cargo:rerun-if-changed=observations.c");
    println!("cargo:rerun-if-env-changed=BOUNDED_READ_ARCHIVE_DIR");
}
