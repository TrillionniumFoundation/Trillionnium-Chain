//! Explicit Q1 arms for a new finite idle-wait comparison. This module does not
//! alter the library's legacy path, source owners, budgets or timing boundary.
use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Arm {
    Legacy,
    BoundedSleep,
    SocketReadiness,
}

impl Arm {
    pub(super) fn parse(value: &str) -> Option<Self> {
        match value {
            "legacy" => Some(Self::Legacy),
            "bounded-sleep" => Some(Self::BoundedSleep),
            "socket-readiness" => Some(Self::SocketReadiness),
            _ => None,
        }
    }

    fn label(self) -> &'static str {
        match self {
            Self::Legacy => "L",
            Self::BoundedSleep => "S",
            Self::SocketReadiness => "P",
        }
    }

    fn kind(self) -> &'static str {
        match self {
            Self::Legacy => "legacy-fixed-sleep-1ms",
            Self::BoundedSleep => "bounded-sleep-1ms-v1",
            Self::SocketReadiness => "socket-readiness-1ms-with-cooldown-v1",
        }
    }

    #[cfg(unix)]
    pub(super) fn controller(self) -> Option<CellBep52StorageWaitV1> {
        let kind = match self {
            Self::Legacy => return None,
            Self::BoundedSleep => CellBep52StorageWaitKindV1::BoundedSleep1ms,
            Self::SocketReadiness => CellBep52StorageWaitKindV1::SocketReadiness1ms,
        };
        Some(CellBep52StorageWaitV1::new(schedule(), kind))
    }
}

pub(super) fn schedule() -> CellBep52StorageServiceScheduleV1 {
    CellBep52StorageServiceScheduleV1::PerPeerBurst(CellBep52StorageServiceQuantumV1::SingleStep)
}

pub(super) fn observation(
    arm: Arm,
    applicable: bool,
    normal_batch_phase: bool,
    report: Option<Value>,
) -> Value {
    let report = report.unwrap_or(Value::Null);
    let legacy = applicable && arm == Arm::Legacy;
    let complete = if applicable && !legacy {
        report["schema"] == "trnm-bep52-idle-wait-observation-v1"
            && report["wait_kind"] == arm.kind()
            && report["complete"] == true
            && report["legacy_no_progress_sleep_applicable"] == false
    } else {
        report.is_null()
    };
    json!({
        "schema":"trnm-bep52-idle-wait-arm-observation-v1",
        "arm":arm.label(),"requested_wait_kind":arm.kind(),
        "applicable":applicable,
        "legacy_no_progress_sleep_applicable":legacy,
        "legacy_sleep_measurement_present":legacy && normal_batch_phase,
        "report":report,"complete_declared_scope":complete,
        "new_wait_scope":"whole helper, including descriptor projection and owner checks; no exclusive poll or guard-sleep duration is measured",
        "legacy_sleep_scope":"original NoProgressSleep span only; different scope from the new helper",
        "serialization_after_complete_transfer":true,
        "readiness_is_progress_or_received_bytes":false,
        "not_applicable_control":"window_w64 remains on its original API"
    })
}

pub(super) fn preregistration(arm: Arm, normal_batch_phase: bool) -> Value {
    json!({
        "schema":"trnm-bep52-idle-wait-selection-v1",
        "flag":"--idle-wait-v1","arm":arm.label(),"wait_kind":arm.kind(),
        "fixed_schedule":"per_peer_burst","maximum_steps_per_peer_round":1,
        "applies_to_modes":["parallel_1_w64","parallel_2_w64"],
        "unchanged_control_mode":"window_w64",
        "legacy_sleep_measurement_enabled":arm == Arm::Legacy && normal_batch_phase,
        "legacy_sleep_phase_is_applicable":arm == Arm::Legacy,
        "new_helper_measurement_enabled":arm != Arm::Legacy,
        "same_new_helper_measurements_for_S_and_P":true,
        "S_over_L_is_observer_and_deadline_projection_diagnostic":true,
        "report_retained_after_fetch_error":true,
        "no_per_poll_or_per_guard_exclusive_time_claim":true,
        "per_wait_request_cap_ns":1_000_000,
        "guard_boundary":"remaining part of the original slice only, consumed once after another unproductive round; no extension",
        "source_owners_limits_and_original_readback_unchanged":true,
        "default_or_core_source_changed":false,
        "source_sha256":{
            "observer_waiting":hex::encode(Sha256::digest(include_bytes!("waiting.rs"))),
            "core_idle_wait":hex::encode(Sha256::digest(include_bytes!("../../src/cell/bep52_storage/peer/parallel/idle_wait.rs")))
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn error_prefix_report_is_retained_but_incomplete_is_not_success() {
        let prefix = json!({"schema":"trnm-bep52-idle-wait-observation-v1",
            "wait_kind":"socket-readiness-1ms-with-cooldown-v1",
            "complete":false,"legacy_no_progress_sleep_applicable":false,
            "counts":{"poll_calls":3,"poll_other_errors":1},"wall_ns":null});
        let wrapped = observation(Arm::SocketReadiness, true, true, Some(prefix.clone()));
        assert_eq!(wrapped["report"], prefix);
        assert_eq!(wrapped["complete_declared_scope"], false);
        assert_eq!(wrapped["legacy_no_progress_sleep_applicable"], false);
    }

    #[test]
    fn bounded_sleep_and_readiness_cannot_be_mislabelled() {
        let report = json!({"schema":"trnm-bep52-idle-wait-observation-v1",
            "wait_kind":"bounded-sleep-1ms-v1","complete":true,
            "legacy_no_progress_sleep_applicable":false});
        assert_eq!(
            observation(Arm::SocketReadiness, true, true, Some(report.clone()))
                ["complete_declared_scope"],
            false
        );
        assert_eq!(
            observation(Arm::BoundedSleep, true, true, Some(report))["complete_declared_scope"],
            true
        );
        assert_eq!(
            observation(Arm::BoundedSleep, true, true, None)["complete_declared_scope"],
            false
        );
    }

    #[test]
    fn control_and_legacy_paths_have_no_fabricated_new_wait_report() {
        for arm in [Arm::Legacy, Arm::BoundedSleep, Arm::SocketReadiness] {
            let control = observation(arm, false, true, None);
            assert_eq!(control["complete_declared_scope"], true);
            assert_eq!(control["legacy_no_progress_sleep_applicable"], false);
            assert_eq!(control["legacy_sleep_measurement_present"], false);
            assert!(control["report"].is_null());
        }
        let legacy = observation(Arm::Legacy, true, true, None);
        assert_eq!(legacy["legacy_no_progress_sleep_applicable"], true);
        assert_eq!(legacy["legacy_sleep_measurement_present"], true);
        assert!(legacy["report"].is_null());
        let sensitivity = observation(Arm::Legacy, true, false, None);
        assert_eq!(sensitivity["legacy_sleep_measurement_present"], false);
    }
}
