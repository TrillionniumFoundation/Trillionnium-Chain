#[cfg(target_os = "linux")]
#[path = "support/hepta_cell_head_v1.rs"]
pub mod hepta_cell_head_v1;
#[cfg(target_os = "linux")]
#[path = "support/hepta_head_grading.rs"]
pub mod hepta_head_grading;

#[cfg(target_os = "linux")]
use hepta_head_grading::process_owner::FixedProcessOwner;
#[cfg(target_os = "linux")]
use hepta_head_grading::{
    admit_panel_identity, admit_panel_request, grade_with_retained_labels, process_entry,
    validate_retained_labels, ProcessLimits,
};
#[cfg(target_os = "linux")]
use serde_json::Value;
#[cfg(target_os = "linux")]
use sha2::{Digest, Sha256};
#[cfg(target_os = "linux")]
use std::{io::Read, path::Path};
#[cfg(target_os = "linux")]
use trnm_pon_node::Result;

#[cfg(target_os = "linux")]
fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    // Actual same ELF worker dispatch; no caller can replace the pinned binary.
    if args.len() == 6 {
        return process_entry::run(&args);
    }
    if args.len() != 4 || args[0] != "fresh-owner" {
        return Err("usage: fresh-owner ROOT BUNDLE CASE".into());
    }
    let root = Path::new(&args[1]);
    let mut bundle_raw = Vec::new();
    std::fs::File::open(&args[2])?
        .take(1_048_577)
        .read_to_end(&mut bundle_raw)?;
    if bundle_raw.len() > 1_048_576 {
        return Err("fresh grading bundle bound".into());
    }
    let bundle: Value = serde_json::from_slice(&bundle_raw)?;
    if bundle["schema"] != "trnm-fresh-authored-head-grading-controls-v1"
        || ![
            "unsigned-gain",
            "signed-gain",
            "unique-gain",
            "signed-tie",
            "unique-tie",
            "uncertainty-abstain",
        ]
        .contains(&args[3].as_str())
    {
        return Err("explicit fresh grading positive case required".into());
    }
    let case = &bundle["cases"][&args[3]];
    let bytes = |key: &str| -> Vec<u8> {
        hex::decode(case[key].as_str().expect("fresh fixture bytes")).unwrap()
    };
    let worker = bytes("worker");
    let pair = bytes("contract");
    let parent = bytes("parent");
    let candidate = bytes("candidate");
    let pin: [u8; 32] = bytes("worker_sha256").try_into().unwrap();
    let inputs = [
        worker.as_slice(),
        pair.as_slice(),
        parent.as_slice(),
        candidate.as_slice(),
    ];
    let admit = || admit_panel_identity(&worker, pin, &pair, &parent, &candidate);
    let target = [71u8; 32];
    let operation = [42u8; 32];
    assert!(ProcessLimits::new(0, 30_000_000_000).is_err());
    let owner = FixedProcessOwner::create(root, target, ProcessLimits::new(5, 30_000_000_000)?)?;
    let result = owner.execute(operation, inputs, admit()?)?;
    let expected = &case["expected"];
    let (prediction, refusal, obs) = result.consume();
    let observation = serde_json::to_value(obs)?;
    if let Some(prediction) = prediction {
        let output = serde_json::to_value(&prediction)?;
        assert_eq!(output["rows"], expected["prediction_rows"]);
        assert_eq!(output["action_rule"], expected["action_rule"]);
        assert_eq!(
            admit_panel_request(&worker, pin)?.uses_unique_maximum(),
            expected["unique"].as_bool().unwrap()
        );
        // Independent fresh grader only after the real worker returns; labels never
        // enter FixedProcessOwner::execute or any child input.
        let plan = bytes("plan");
        let exposure = bytes("exposure");
        let plan_pin: [u8; 32] = bytes("plan_sha256").try_into().unwrap();
        let exposure_pin: [u8; 32] = bytes("exposure_sha256").try_into().unwrap();
        validate_retained_labels(&admit()?, &plan, &exposure)?;
        let counts = serde_json::to_value(
            grade_with_retained_labels(&prediction, &plan, plan_pin, &exposure, exposure_pin)?
                .retained_counts(),
        )?;
        for key in [
            "future",
            "retention",
            "future_success_count_delta",
            "old_parent_successes_preserved",
        ] {
            assert_eq!(counts[key], expected[key]);
        }
        assert!(refusal.is_none());
        assert_eq!(observation["requested_process_cpu_seconds"], 5);
        assert!(observation["kernel_preexec_sha256"].is_array());
        assert!(observation["cpu_ns"].as_u64().unwrap() > 0);
        assert!(observation["wall_ns"].as_u64().unwrap() > 0);
        assert!(observation["wall_ns"].as_u64().unwrap() < 30_000_000_000);
        assert_eq!(
            observation["scope"],
            "owned collector wait4 plus reaped descendants; excludes caller preparation and GPU"
        );
        let attempt = root.join("attempts").join(hex::encode(operation));
        let kernel_raw = std::fs::read(attempt.join("owned/KERNEL_PREEXEC.json"))?;
        let kernel: Value = serde_json::from_slice(&kernel_raw)?;
        assert_eq!(kernel["requested_cpu_seconds"], 5);
        assert_eq!(kernel["installed_cpu_seconds"], 5);
        assert_eq!(kernel["core_limits"], serde_json::json!([0, 0]));
        assert_eq!(kernel["no_new_privs"], 1);
        for key in ["CapAmb", "CapEff", "CapInh", "CapPrm"] {
            assert_eq!(kernel["capability_sets"][key], 0);
        }
        assert_eq!(kernel["memfd_seals"], 15);
        assert_eq!(
            observation["kernel_preexec_sha256"],
            serde_json::to_value(<[u8; 32]>::from(Sha256::digest(&kernel_raw)))?
        );
        let report: Value =
            serde_json::from_slice(&std::fs::read(attempt.join("owned/RESULT.json"))?)?;
        assert_eq!(report["status"], "COMPLETED_OUTPUT_SHAPE");
        for key in [
            "adoption_authorized",
            "cost_completeness_verified",
            "current_hepta_source_permission",
            "evaluation_purpose_authorized",
            "final_use_authorized",
            "full_task_tree_cpu_cap",
            "independent_label_owner",
            "nanosecond_contract_cap",
            "production_activation",
            "settlement_authorized",
            "useful_work_authorized",
        ] {
            assert_eq!(report[key], false);
        }
        let reopened = FixedProcessOwner::open(root, target)?;
        assert!(reopened.execute(operation, inputs, admit()?).is_err());
        assert!(FixedProcessOwner::open(root, [72u8; 32]).is_err());
        let other_op = [43u8; 32];
        let mut changed = candidate.clone();
        changed.push(b' ');
        let invalid = [
            worker.as_slice(),
            pair.as_slice(),
            parent.as_slice(),
            changed.as_slice(),
        ];
        let reopened = FixedProcessOwner::open(root, target)?;
        assert!(reopened.execute(other_op, invalid, admit()?).is_err());
        assert!(!root.join("attempts").join(hex::encode(other_op)).exists());
        assert_eq!(std::fs::read_dir(root.join("attempts"))?.count(), 1);
        println!(
            "{}",
            serde_json::json!({"status":"PASS","profile":output["profile"],
                         "rows":output["rows"].as_array().unwrap().len(),
                         "observation":observation,"repeat_refused":true,"wrong_target_refused":true,"changed_input_refused_before_dispatch":true,"kernel_seals_verified":true,"all_authority_flags_false":true})
        );
        Ok(())
    } else {
        eprintln!(
            "{}",
            serde_json::json!({"status":"REFUSED","refusal":refusal,
                     "observation":observation})
        );
        Err("fresh owner bridge did not release a live prediction".into())
    }
}

#[cfg(not(target_os = "linux"))]
fn main() -> trnm_pon_node::Result<()> {
    Err("HEAD_PROCESS_OWNER_UNSUPPORTED".into())
}
