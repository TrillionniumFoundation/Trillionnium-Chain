#![cfg(target_os = "linux")]
use rustix::process::{getrlimit, setrlimit, Resource, Rlimit};
use std::process::Command;
use trnm_pon_node::process_cpu_ceiling::{install_absolute_process_cpu_ceiling, CpuCeilingError};

#[test]
fn invalid_public_limits_cannot_turn_into_an_unlimited_or_mutated_process() {
    let cpu = getrlimit(Resource::Cpu);
    let core = getrlimit(Resource::Core);
    for seconds in [0, 31, u64::MAX] {
        assert_eq!(
            install_absolute_process_cpu_ceiling(seconds).unwrap_err(),
            CpuCeilingError::Budget
        );
        assert_eq!(getrlimit(Resource::Cpu), cpu);
        assert_eq!(getrlimit(Resource::Core), core);
    }
}

#[test]
#[ignore = "called explicitly in a fresh disposable process by inherited_limit_is_not_renewed"]
fn inherited_limit_child() {
    assert_eq!(
        std::env::var("TRNM_SHARED_CPU_CHILD").as_deref(),
        Ok("inherited")
    );
    let original = Rlimit {
        current: Some(1),
        maximum: Some(1),
    };
    setrlimit(Resource::Cpu, original).unwrap();
    let installed = install_absolute_process_cpu_ceiling(30).unwrap();
    assert_eq!(installed.seconds(), 1);
    assert_eq!(getrlimit(Resource::Cpu), original);
    assert_eq!(
        getrlimit(Resource::Core),
        Rlimit {
            current: Some(0),
            maximum: Some(0)
        }
    );
    let again = install_absolute_process_cpu_ceiling(30).unwrap();
    assert_eq!(again.seconds(), 1);
    assert_eq!(getrlimit(Resource::Cpu), original);
    eprintln!("actual-shared-cpu-readback seconds=1 requested=30 reentry=30 core=0");
}

#[test]
fn inherited_limit_is_not_renewed() {
    let output = Command::new(std::env::current_exe().unwrap())
        .args([
            "--ignored",
            "--exact",
            "inherited_limit_child",
            "--nocapture",
        ])
        .env("TRNM_SHARED_CPU_CHILD", "inherited")
        .output()
        .unwrap();
    let stderr = String::from_utf8(output.stderr).unwrap();
    eprintln!(
        "actual shared-limit child exit={:?}\n{stderr}",
        output.status
    );
    assert!(output.status.success());
    assert!(stderr.contains("actual-shared-cpu-readback seconds=1 requested=30 reentry=30 core=0"));
}
