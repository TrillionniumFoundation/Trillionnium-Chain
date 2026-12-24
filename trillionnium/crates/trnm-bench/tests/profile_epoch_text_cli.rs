use std::{collections::BTreeMap, fs, path::Path, process::Command};

const PROFILE: &str = "TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE";

fn run(root: &Path, profile: Option<&str>, persist: bool) -> BTreeMap<String, String> {
    let mut command = Command::new(env!("CARGO_BIN_EXE_trnm-bench"));
    command
        .current_dir(root)
        .env_remove(PROFILE)
        .args(["--txs", "8", "--keys", "4"]);
    if persist {
        command.arg("--profile");
    }
    if let Some(profile) = profile {
        command.env(PROFILE, profile);
    }
    let output = command.output().unwrap();
    assert!(output.status.success(), "{:?}", output.stderr);
    String::from_utf8(output.stdout)
        .unwrap()
        .lines()
        .filter_map(|line| line.split_once('='))
        .map(|(k, v)| (k.into(), v.into()))
        .collect()
}

fn read_report(report: &BTreeMap<String, String>) {
    assert!(!report.contains_key("profile.report.persist_error"));
    let epoch = report["profile.report.capture_started_at_epoch"]
        .parse::<u64>()
        .unwrap();
    let name = format!("executor-profile-summary-{epoch}.txt");
    assert_eq!(report["profile.report.artifact_basename"], name);
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../run/bench")
        .join(&name);
    assert_eq!(
        Path::new(&report["profile.report.path"]),
        path.canonicalize().unwrap()
    );
    let raw = fs::read(&path).unwrap();
    let text = String::from_utf8(raw).unwrap();
    assert!(text.ends_with('\n'));
    let fields: BTreeMap<_, _> = text
        .lines()
        .filter_map(|line| line.split_once('='))
        .collect();
    assert_eq!(
        fields["profile.report.output_line_count"]
            .parse::<usize>()
            .unwrap(),
        text.lines().count()
    );
    assert_eq!(
        fields["profile.report.output_bytes"]
            .parse::<usize>()
            .unwrap(),
        text.len()
    );
    assert_eq!(fields["profile.report.artifact_basename"], name);
}

#[test]
fn ordinary_cli_persistence_resolves_explicit_epoch_profile_without_fallback() {
    let root = std::env::temp_dir().join(format!("trnm-bench-epoch-cli-{}", std::process::id()));
    fs::create_dir(&root).unwrap();
    let default = run(&root, None, true);
    read_report(&default);
    let explicit = run(&root, Some("rust-v1"), true);
    read_report(&explicit);
    let native = run(&root, Some("selfhost-linux-x64-v1"), true);
    if cfg!(feature = "hia-profile-epoch-text-native") {
        read_report(&native);
    } else {
        assert!(native["profile.report.persist_error"].contains("profile unavailable"));
        assert!(!native.contains_key("profile.report.path"));
        assert!(!native.contains_key("profile.report.artifact_basename"));
    }
    let invalid = run(&root, Some("unqualified"), true);
    assert!(invalid.contains_key("profile.report.persist_error"));
    assert!(!invalid.contains_key("profile.report.path"));
    assert!(!invalid.contains_key("profile.report.artifact_basename"));
    let no_profile = run(&root, Some("unqualified"), false);
    assert!(!no_profile.contains_key("profile.report.persist_error"));
    assert!(!no_profile.contains_key("profile.report.path"));
    for key in ["determinism.input_sha256", "determinism.groups_sha256"] {
        for record in [&explicit, &native, &invalid, &no_profile] {
            assert_eq!(default[key], record[key]);
        }
    }
    fs::remove_dir_all(root).unwrap();
}
