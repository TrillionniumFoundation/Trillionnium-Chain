use std::{collections::BTreeMap, fs, path::Path, process::Command};

const PROFILE: &str = "TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE";
const REPORT: &str = "selfhost-linux-x64-report-v1";

fn run(
    workload: &str,
    strategy: &str,
    n: &str,
    repeats: &str,
    profile: Option<&str>,
    persist: bool,
) -> String {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_trnm-bench"));
    cmd.env_remove(PROFILE).args([
        "--txs",
        n,
        "--keys",
        "9",
        "--workload",
        workload,
        "--strategy",
        strategy,
        "--read-fanout",
        "4",
        "--write-every",
        "3",
        "--determinism-repeats",
        repeats,
    ]);
    if persist {
        cmd.arg("--profile");
    }
    if let Some(p) = profile {
        cmd.env(PROFILE, p);
    }
    let out = cmd.output().unwrap();
    assert!(out.status.success(), "{:?}", out.stderr);
    assert!(out.stderr.is_empty());
    String::from_utf8(out.stdout).unwrap()
}
fn fields(stdout: &str) -> BTreeMap<&str, &str> {
    stdout
        .lines()
        .filter_map(|line| line.split_once('='))
        .collect()
}

// Independently reconstruct exact original fixed point from the actual ordinary
// CLI output and compare with the bytes the native candidate actually wrote.
fn readback(stdout: &str) {
    let f = fields(stdout);
    assert!(
        !f.contains_key("profile.report.persist_error"),
        "{}",
        f.get("profile.report.persist_error").unwrap_or(&"")
    );
    assert_eq!(f["profile.report.elapsed_ms"], f["elapsed_ms"]);
    assert_eq!(
        f["profile.report.capture_stamp"],
        f["profile.report.capture_started_at_epoch"]
    );
    assert_eq!(
        f["profile.report.capture_stamp_epoch"],
        f["profile.report.capture_started_at_epoch"]
    );
    let epoch = f["profile.report.capture_started_at_epoch"]
        .parse::<u64>()
        .unwrap();
    let name = format!("executor-profile-summary-{epoch}.txt");
    assert_eq!(f["profile.report.artifact_basename"], name);
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../run/bench")
        .join(name);
    assert_eq!(
        path.canonicalize().unwrap(),
        Path::new(f["profile.report.path"])
    );
    let mut line_count = 0;
    let mut byte_count = 0;
    let expected = loop {
        let candidate = format!(
            "{stdout}profile.report.output_line_count={line_count}\nprofile.report.output_bytes={byte_count}\n"
        );
        let next = (candidate.lines().count(), candidate.len());
        if next == (line_count, byte_count) {
            break candidate;
        }
        (line_count, byte_count) = next;
    };
    assert_eq!(fs::read(path).unwrap(), expected.as_bytes());
}

#[test]
fn ordinary_report_profile_real_original_and_native_persistence_matrix() {
    if !cfg!(feature = "hia-profile-report-native") {
        let output = run("classic", "original", "65", "0", Some(REPORT), true);
        let f = fields(&output);
        assert!(f["profile.report.persist_error"].contains("profile unavailable"));
        assert!(!f.contains_key("profile.report.path"));
        assert!(!f.contains_key("profile.report.artifact_basename"));
    } else {
        for workload in ["classic", "mixed", "hot-streak"] {
            for strategy in [
                "original",
                "footprint-desc",
                "write-first",
                "write-last",
                "hot-bucket-interleave",
                "auto-adaptive",
                "aggressive-greedy",
            ] {
                for (n, repeats) in [("65", "0"), ("513", "1")] {
                    let original = run(workload, strategy, n, repeats, None, true);
                    readback(&original);
                    let native = run(workload, strategy, n, repeats, Some(REPORT), true);
                    readback(&native);
                    let a = fields(&original);
                    let b = fields(&native);
                    for (key, value) in a {
                        if matches!(
                            key,
                            "elapsed_ms"
                                | "profile.report.capture_started_at_epoch"
                                | "profile.report.capture_started_at_iso"
                                | "profile.report.capture_stamp"
                                | "profile.report.capture_stamp_epoch"
                                | "profile.report.elapsed_ms"
                                | "profile.report.path"
                                | "profile.report.artifact_basename"
                        ) {
                            continue;
                        }
                        assert_eq!(b[key], value, "{workload}/{strategy}/{n}/{key}");
                    }
                }
            }
        }
    }
    let o = run("mixed", "original", "65", "0", Some(REPORT), false);
    assert!(!fields(&o).contains_key("profile.report.persist_error"));
    assert!(!fields(&o).contains_key("profile.report.path"));
}
