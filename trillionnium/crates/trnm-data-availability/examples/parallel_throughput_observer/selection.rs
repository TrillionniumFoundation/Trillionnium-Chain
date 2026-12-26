//! Explicit scheduling for a bounded subset of the existing normal observer.
//! Selection occurs before fixture creation or network effects. Resource policy
//! remains the original matrix policy; a subset never qualifies that full matrix.
use super::{
    waiting, CellBep52StorageServiceQuantumV1, CellBep52StorageServiceScheduleV1, Matrix,
    PAYLOAD_SIZES,
};

pub(super) const USAGE: &str = "usage: parallel_throughput_observer [--matched-io-v2 [--ready-batch-v1 | --ready-quantum-v1 <1|64> [--normal-batch-phase-v1] | --ready-schedule-v1 <burst|round-robin> <1|64> [--normal-batch-phase-v1] | --idle-wait-v1 <legacy|bounded-sleep|socket-readiness> [--normal-batch-phase-v1] | --normal-phase-v1 [--publication-trace-v1]] [--single-condition-v1 <8388608|33554432> <window_w64|parallel_1_w64|parallel_2_w64> <off|on>]]; idle-wait requires Unix and fixes burst Q1; phase flags require Linux and normal-phase-observer feature; --ready-batch-trace-v1 may select only ready-batch/ready-quantum, not other phase or schedule/wait diagnostics; ready-batch excludes per-chunk phase diagnostics";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Condition {
    pub(super) payload_bytes: usize,
    pub(super) mode: &'static str,
    pub(super) budget_on: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct Case {
    pub(super) mode: &'static str,
    pub(super) budget_on: bool,
    pub(super) repeat: u32,
}

pub(super) struct Invocation {
    pub(super) matrix: Matrix,
    pub(super) normal_phase: bool,
    pub(super) normal_batch_phase: bool,
    pub(super) publication_trace: bool,
    pub(super) ready_batch: bool,
    pub(super) ready_batch_trace: bool,
    pub(super) service_quantum: Option<CellBep52StorageServiceQuantumV1>,
    pub(super) service_schedule: Option<CellBep52StorageServiceScheduleV1>,
    pub(super) idle_wait_arm: Option<waiting::Arm>,
    pub(super) condition: Option<Condition>,
}

impl Invocation {
    pub(super) fn parse(arguments: &[String]) -> Result<Self, &'static str> {
        if arguments.is_empty() {
            return Ok(Self {
                matrix: Matrix::Original,
                normal_phase: false,
                normal_batch_phase: false,
                publication_trace: false,
                ready_batch: false,
                ready_batch_trace: false,
                service_quantum: None,
                service_schedule: None,
                idle_wait_arm: None,
                condition: None,
            });
        }
        if arguments[0] != "--matched-io-v2" {
            return Err(USAGE);
        }
        let mut result = Self {
            matrix: Matrix::MatchedIo,
            normal_phase: false,
            normal_batch_phase: false,
            publication_trace: false,
            ready_batch: false,
            ready_batch_trace: false,
            service_quantum: None,
            service_schedule: None,
            idle_wait_arm: None,
            condition: None,
        };
        let mut next = 1;
        if arguments.get(next).is_some_and(|v| v == "--idle-wait-v1") {
            if !cfg!(unix) {
                return Err(USAGE);
            }
            result.idle_wait_arm = Some(
                arguments
                    .get(next + 1)
                    .and_then(|name| waiting::Arm::parse(name))
                    .ok_or(USAGE)?,
            );
            result.service_schedule = Some(waiting::schedule());
            result.service_quantum = Some(CellBep52StorageServiceQuantumV1::SingleStep);
            result.ready_batch = true;
            next += 2;
        }
        if arguments.get(next).is_some_and(|v| v == "--ready-batch-v1") {
            if result.ready_batch {
                return Err(USAGE);
            }
            result.ready_batch = true;
            next += 1;
        }
        if arguments
            .get(next)
            .is_some_and(|v| v == "--ready-quantum-v1")
        {
            if result.ready_batch {
                return Err(USAGE);
            }
            result.service_quantum = Some(match arguments.get(next + 1).map(String::as_str) {
                Some("1") => CellBep52StorageServiceQuantumV1::SingleStep,
                Some("64") => CellBep52StorageServiceQuantumV1::UpTo64Steps,
                _ => return Err(USAGE),
            });
            result.ready_batch = true;
            next += 2;
        }
        if arguments
            .get(next)
            .is_some_and(|v| v == "--ready-schedule-v1")
        {
            if result.ready_batch {
                return Err(USAGE);
            }
            let quantum = match arguments.get(next + 2).map(String::as_str) {
                Some("1") => CellBep52StorageServiceQuantumV1::SingleStep,
                Some("64") => CellBep52StorageServiceQuantumV1::UpTo64Steps,
                _ => return Err(USAGE),
            };
            result.service_schedule = Some(match arguments.get(next + 1).map(String::as_str) {
                Some("burst") => CellBep52StorageServiceScheduleV1::PerPeerBurst(quantum),
                Some("round-robin") => CellBep52StorageServiceScheduleV1::RoundRobin(quantum),
                _ => return Err(USAGE),
            });
            result.service_quantum = Some(quantum);
            result.ready_batch = true;
            next += 3;
        }
        if arguments
            .get(next)
            .is_some_and(|v| v == "--ready-batch-trace-v1")
        {
            if !result.ready_batch
                || result.service_schedule.is_some()
                || result.idle_wait_arm.is_some()
                || !cfg!(all(feature = "normal-phase-observer", target_os = "linux"))
            {
                return Err(USAGE);
            }
            result.ready_batch_trace = true;
            next += 1;
        }
        if arguments
            .get(next)
            .is_some_and(|v| v == "--normal-batch-phase-v1")
        {
            if result.ready_batch_trace
                || result.service_quantum.is_none()
                || !cfg!(all(feature = "normal-phase-observer", target_os = "linux"))
            {
                return Err(USAGE);
            }
            result.normal_batch_phase = true;
            next += 1;
        }
        if arguments
            .get(next)
            .is_some_and(|v| v == "--normal-phase-v1")
        {
            if result.ready_batch
                || !cfg!(all(feature = "normal-phase-observer", target_os = "linux"))
            {
                return Err(USAGE);
            }
            result.normal_phase = true;
            next += 1;
            if arguments
                .get(next)
                .is_some_and(|v| v == "--publication-trace-v1")
            {
                result.publication_trace = true;
                next += 1;
            }
        }
        if next == arguments.len() {
            return Ok(result);
        }
        if arguments.len() != next + 4 || arguments[next] != "--single-condition-v1" {
            return Err(USAGE);
        }
        let payload_bytes = match arguments[next + 1].as_str() {
            "8388608" => PAYLOAD_SIZES[0],
            "33554432" => PAYLOAD_SIZES[1],
            _ => return Err(USAGE),
        };
        let mode = result
            .matrix
            .modes()
            .iter()
            .copied()
            .find(|mode| *mode == arguments[next + 2])
            .ok_or(USAGE)?;
        let budget_on = match arguments[next + 3].as_str() {
            "off" => false,
            "on" => true,
            _ => return Err(USAGE),
        };
        result.condition = Some(Condition {
            payload_bytes,
            mode,
            budget_on,
        });
        Ok(result)
    }

    pub(super) fn payload_sizes(&self) -> Vec<usize> {
        match self.condition {
            Some(condition) => vec![condition.payload_bytes],
            None => PAYLOAD_SIZES.to_vec(),
        }
    }

    pub(super) fn schema(&self) -> &'static str {
        if self.idle_wait_arm.is_some() {
            return match (self.normal_batch_phase, self.condition.is_some()) {
                (true, true) => "trnm-bep52-idle-wait-batch-phase-selected-throughput-owned-v1",
                (true, false) => "trnm-bep52-idle-wait-batch-phase-throughput-owned-v1",
                (false, true) => "trnm-bep52-idle-wait-selected-throughput-owned-v1",
                (false, false) => "trnm-bep52-idle-wait-throughput-owned-v1",
            };
        }
        if self.service_schedule.is_some() {
            return match (self.normal_batch_phase, self.condition.is_some()) {
                (true, true) => {
                    "trnm-bep52-ready-scheduled-batch-phase-selected-throughput-owned-v1"
                }
                (true, false) => "trnm-bep52-ready-scheduled-batch-phase-throughput-owned-v1",
                (false, true) => "trnm-bep52-ready-scheduled-selected-throughput-owned-v1",
                (false, false) => "trnm-bep52-ready-scheduled-throughput-owned-v1",
            };
        }
        if self.ready_batch_trace && self.condition.is_some() {
            "trnm-bep52-ready-batch-traced-selected-throughput-owned-v1"
        } else if self.ready_batch_trace {
            "trnm-bep52-ready-batch-traced-throughput-owned-v1"
        } else if self.normal_batch_phase && self.condition.is_some() {
            "trnm-bep52-ready-quantum-batch-phase-selected-throughput-owned-v1"
        } else if self.normal_batch_phase {
            "trnm-bep52-ready-quantum-batch-phase-throughput-owned-v1"
        } else if self.service_quantum.is_some() && self.condition.is_some() {
            "trnm-bep52-ready-quantum-selected-throughput-owned-v1"
        } else if self.service_quantum.is_some() {
            "trnm-bep52-ready-quantum-throughput-owned-v1"
        } else if self.ready_batch && self.condition.is_some() {
            "trnm-bep52-ready-batch-selected-throughput-owned-v1"
        } else if self.ready_batch {
            "trnm-bep52-ready-batch-throughput-owned-v1"
        } else if self.condition.is_some() {
            "trnm-bep52-selected-condition-throughput-owned-v1"
        } else {
            self.matrix.schema()
        }
    }

    /// This is the original rotation and off/on order, filtered before execution.
    /// Every selected condition still runs all three repetitions under one owner.
    pub(super) fn cases(&self) -> Vec<Case> {
        let modes = self.matrix.modes();
        let mut cases = Vec::new();
        for repeat in 0..3 {
            for shift in 0..modes.len() {
                let mode = modes[(shift + repeat as usize) % modes.len()];
                for arm in 0..2 {
                    let budget_on = !(arm + shift + repeat as usize).is_multiple_of(2);
                    if self.condition.is_none_or(|condition| {
                        mode == condition.mode && budget_on == condition.budget_on
                    }) {
                        cases.push(Case {
                            mode,
                            budget_on,
                            repeat,
                        });
                    }
                }
            }
        }
        cases
    }

    /// Planned use differs from the unchanged original admission ceiling.
    pub(super) fn expected_connections(&self, peer: usize, budget_on: bool) -> u64 {
        self.cases()
            .iter()
            .filter(|case| {
                case.budget_on == budget_on
                    && (peer == 0 || (peer == 1 && case.mode == "parallel_2_w64"))
            })
            .count() as u64
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn idle_wait_arms_keep_fixed_q1_matrix_and_cumulative_owner_counts() {
        let old = parse(&["--matched-io-v2", "--ready-schedule-v1", "burst", "1"]).unwrap();
        for name in ["legacy", "bounded-sleep", "socket-readiness"] {
            let result = parse(&["--matched-io-v2", "--idle-wait-v1", name]);
            if !cfg!(unix) {
                assert!(result.is_err());
                continue;
            }
            let candidate = result.unwrap();
            assert_eq!(candidate.cases(), old.cases());
            assert_eq!(candidate.payload_sizes(), old.payload_sizes());
            assert_eq!(
                candidate.cases().len() * candidate.payload_sizes().len(),
                36
            );
            assert_eq!(candidate.service_schedule, Some(waiting::schedule()));
            assert_eq!(
                candidate.service_quantum,
                Some(CellBep52StorageServiceQuantumV1::SingleStep)
            );
            assert!(candidate.ready_batch);
            assert_eq!(
                candidate.schema(),
                "trnm-bep52-idle-wait-throughput-owned-v1"
            );
            for peer in 0..2 {
                for budget in [false, true] {
                    assert_eq!(
                        candidate.expected_connections(peer, budget),
                        old.expected_connections(peer, budget)
                    );
                    assert_eq!(
                        candidate.matrix.source_connections(peer),
                        old.matrix.source_connections(peer)
                    );
                }
            }
        }
        assert!(old.idle_wait_arm.is_none());
    }

    #[test]
    fn idle_wait_cannot_silently_choose_another_quantum_or_ambiguous_path() {
        for args in [
            vec!["--idle-wait-v1", "legacy"],
            vec!["--matched-io-v2", "--idle-wait-v1"],
            vec!["--matched-io-v2", "--idle-wait-v1", "other"],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "socket-readiness",
                "64",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "legacy",
                "--ready-batch-v1",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "bounded-sleep",
                "--ready-quantum-v1",
                "64",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "socket-readiness",
                "--ready-schedule-v1",
                "round-robin",
                "64",
            ],
            vec![
                "--matched-io-v2",
                "--ready-schedule-v1",
                "burst",
                "1",
                "--idle-wait-v1",
                "legacy",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "legacy",
                "--idle-wait-v1",
                "bounded-sleep",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "legacy",
                "--normal-phase-v1",
            ],
        ] {
            assert!(parse(&args).is_err(), "{args:?}");
        }
    }

    #[test]
    fn idle_wait_batch_observation_requires_feature_without_altering_selected_repeats() {
        for name in ["legacy", "bounded-sleep", "socket-readiness"] {
            let result = parse(&[
                "--matched-io-v2",
                "--idle-wait-v1",
                name,
                "--normal-batch-phase-v1",
                "--single-condition-v1",
                "8388608",
                "parallel_2_w64",
                "on",
            ]);
            if cfg!(unix) && cfg!(all(feature = "normal-phase-observer", target_os = "linux")) {
                let invocation = result.unwrap();
                assert!(invocation.normal_batch_phase);
                assert_eq!(invocation.cases().len(), 3);
                assert_eq!(invocation.payload_sizes(), vec![8388608]);
                assert_eq!(invocation.expected_connections(0, true), 3);
                assert_eq!(invocation.expected_connections(1, true), 3);
                assert_eq!(invocation.expected_connections(0, false), 0);
                assert_eq!(invocation.matrix.source_connections(0), 9);
                assert_eq!(invocation.matrix.source_connections(1), 3);
                assert_eq!(
                    invocation.schema(),
                    "trnm-bep52-idle-wait-batch-phase-selected-throughput-owned-v1"
                );
            } else {
                assert!(result.is_err());
            }
        }
    }

    #[test]
    fn scheduled_choices_are_explicit_and_keep_the_original_case_matrix() {
        let original = parse(&["--matched-io-v2", "--ready-quantum-v1", "1"]).unwrap();
        assert!(original.service_schedule.is_none());
        for name in ["burst", "round-robin"] {
            for quantum in ["1", "64"] {
                let candidate =
                    parse(&["--matched-io-v2", "--ready-schedule-v1", name, quantum]).unwrap();
                assert_eq!(
                    candidate
                        .service_schedule
                        .unwrap()
                        .quantum()
                        .maximum()
                        .to_string(),
                    quantum
                );
                assert_eq!(candidate.cases(), original.cases());
                assert_eq!(candidate.payload_sizes(), original.payload_sizes());
                assert_ne!(candidate.schema(), original.schema());
                assert!(candidate.ready_batch);
                let mut arguments = vec!["--matched-io-v2", "--ready-schedule-v1", name, quantum];
                arguments.extend(["--normal-batch-phase-v1"]);
                assert_eq!(
                    parse(&arguments).is_ok(),
                    cfg!(all(feature = "normal-phase-observer", target_os = "linux"))
                );
                arguments.extend(["--single-condition-v1", "33554432", "parallel_2_w64", "on"]);
                assert_eq!(
                    parse(&arguments).is_ok(),
                    cfg!(all(feature = "normal-phase-observer", target_os = "linux"))
                );
            }
        }
        for arguments in [
            vec!["--ready-schedule-v1", "round-robin", "64"],
            vec!["--matched-io-v2", "--ready-schedule-v1", "round-robin"],
            vec!["--matched-io-v2", "--ready-schedule-v1", "other", "64"],
            vec!["--matched-io-v2", "--ready-schedule-v1", "round-robin", "2"],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "1",
                "--ready-schedule-v1",
                "burst",
                "64",
            ],
            vec![
                "--matched-io-v2",
                "--ready-schedule-v1",
                "burst",
                "64",
                "--ready-quantum-v1",
                "1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-schedule-v1",
                "burst",
                "64",
                "--normal-phase-v1",
            ],
        ] {
            assert!(parse(&arguments).is_err(), "{arguments:?}");
        }
    }

    fn parse(values: &[&str]) -> Result<Invocation, &'static str> {
        Invocation::parse(
            &values
                .iter()
                .map(|value| (*value).to_owned())
                .collect::<Vec<_>>(),
        )
    }

    #[test]
    fn full_matrix_schedule_and_owner_counts_are_retained() {
        let original = parse(&[]).unwrap();
        let matched = parse(&["--matched-io-v2"]).unwrap();
        assert_eq!(original.payload_sizes(), PAYLOAD_SIZES);
        assert_eq!(matched.payload_sizes(), PAYLOAD_SIZES);
        assert_eq!(original.cases().len(), 24);
        assert_eq!(matched.cases().len(), 18);
        assert_eq!(original.schema(), Matrix::Original.schema());
        assert_eq!(matched.schema(), Matrix::MatchedIo.schema());
        let first: Vec<_> = matched
            .cases()
            .into_iter()
            .take(6)
            .map(|case| (case.mode, case.budget_on, case.repeat))
            .collect();
        assert_eq!(
            first,
            vec![
                ("window_w64", false, 0),
                ("window_w64", true, 0),
                ("parallel_1_w64", true, 0),
                ("parallel_1_w64", false, 0),
                ("parallel_2_w64", false, 0),
                ("parallel_2_w64", true, 0),
            ]
        );
        for invocation in [original, matched] {
            for peer in 0..2 {
                for arm in [false, true] {
                    assert_eq!(
                        invocation.expected_connections(peer, arm),
                        invocation.matrix.source_connections(peer)
                    );
                }
            }
        }
    }

    #[test]
    fn each_selected_condition_keeps_three_repeats_and_declared_peers() {
        for payload in ["8388608", "33554432"] {
            for mode in Matrix::MatchedIo.modes() {
                for arm in ["off", "on"] {
                    let invocation = parse(&[
                        "--matched-io-v2",
                        "--single-condition-v1",
                        payload,
                        mode,
                        arm,
                    ])
                    .unwrap();
                    let condition = invocation.condition.unwrap();
                    assert_eq!(
                        invocation.payload_sizes(),
                        vec![payload.parse::<usize>().unwrap()]
                    );
                    assert_eq!(
                        invocation.cases(),
                        (0..3)
                            .map(|repeat| Case {
                                mode: condition.mode,
                                budget_on: arm == "on",
                                repeat
                            })
                            .collect::<Vec<_>>()
                    );
                    assert_eq!(invocation.expected_connections(0, arm == "on"), 3);
                    assert_eq!(
                        invocation.expected_connections(1, arm == "on"),
                        if *mode == "parallel_2_w64" { 3 } else { 0 }
                    );
                    assert_eq!(invocation.expected_connections(0, arm != "on"), 0);
                    assert_eq!(invocation.expected_connections(1, arm != "on"), 0);
                    assert_ne!(invocation.schema(), Matrix::MatchedIo.schema());
                }
            }
        }
    }

    #[test]
    fn invalid_selection_refuses_before_any_fixture_or_network_action() {
        for values in [
            vec!["--single-condition-v1", "33554432", "parallel_2_w64", "on"],
            vec!["--matched-io-v2", "--single-condition-v1"],
            vec![
                "--matched-io-v2",
                "--single-condition-v1",
                "33554433",
                "parallel_2_w64",
                "on",
            ],
            vec![
                "--matched-io-v2",
                "--single-condition-v1",
                "33554432",
                "legacy_w1",
                "on",
            ],
            vec![
                "--matched-io-v2",
                "--single-condition-v1",
                "33554432",
                "parallel_2_w64",
                "true",
            ],
            vec![
                "--matched-io-v2",
                "--single-condition-v1",
                "33554432",
                "parallel_2_w64",
                "on",
                "--repetitions=1",
            ],
            vec!["--matched-io-v2", "--publication-trace-v1"],
        ] {
            assert!(parse(&values).is_err());
        }
    }

    #[test]
    fn observation_feature_and_flag_dependency_are_retained() {
        let result = parse(&[
            "--matched-io-v2",
            "--normal-phase-v1",
            "--publication-trace-v1",
            "--single-condition-v1",
            "33554432",
            "parallel_2_w64",
            "on",
        ]);
        if cfg!(all(feature = "normal-phase-observer", target_os = "linux")) {
            let invocation = result.unwrap();
            assert!(invocation.normal_phase && invocation.publication_trace);
            assert_eq!(invocation.cases().len(), 3);
        } else {
            assert!(result.is_err());
        }
    }

    #[test]
    fn service_quantum_accepts_only_fixed_choices_without_changing_original_schedule() {
        let batch = parse(&["--matched-io-v2", "--ready-batch-v1"]).unwrap();
        assert_eq!(batch.service_quantum, None);
        for (name, maximum) in [("1", 1), ("64", 64)] {
            let invocation = parse(&["--matched-io-v2", "--ready-quantum-v1", name]).unwrap();
            assert_eq!(invocation.service_quantum.unwrap().maximum(), maximum);
            assert!(invocation.ready_batch);
            assert_eq!(invocation.cases(), batch.cases());
            assert_eq!(invocation.payload_sizes(), batch.payload_sizes());
            assert_ne!(invocation.schema(), batch.schema());
            for peer in 0..2 {
                for metered in [false, true] {
                    assert_eq!(
                        invocation.expected_connections(peer, metered),
                        batch.expected_connections(peer, metered)
                    );
                }
            }
            let selected = parse(&[
                "--matched-io-v2",
                "--ready-quantum-v1",
                name,
                "--single-condition-v1",
                "33554432",
                "parallel_2_w64",
                "on",
            ])
            .unwrap();
            assert_eq!(selected.cases().len(), 3);
            assert_ne!(selected.schema(), invocation.schema());
        }
        for arguments in [
            vec!["--ready-quantum-v1", "64"],
            vec!["--matched-io-v2", "--ready-quantum-v1"],
            vec!["--matched-io-v2", "--ready-quantum-v1", "0"],
            vec!["--matched-io-v2", "--ready-quantum-v1", "2"],
            vec!["--matched-io-v2", "--ready-quantum-v1", "65"],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--normal-phase-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--publication-trace-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--ready-quantum-v1",
                "64",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--ready-batch-v1",
            ],
        ] {
            assert!(parse(&arguments).is_err());
        }
    }

    #[test]
    fn ready_batch_keeps_original_schedule_but_has_a_distinct_observation_scope() {
        let original = parse(&["--matched-io-v2"]).unwrap();
        let batch = parse(&["--matched-io-v2", "--ready-batch-v1"]).unwrap();
        assert!(batch.ready_batch);
        assert!(!batch.normal_phase && !batch.publication_trace);
        assert_eq!(batch.cases(), original.cases());
        assert_eq!(batch.payload_sizes(), original.payload_sizes());
        assert_ne!(batch.schema(), original.schema());
        for peer in 0..2 {
            for metered in [false, true] {
                assert_eq!(
                    batch.expected_connections(peer, metered),
                    original.expected_connections(peer, metered)
                );
            }
        }
        let selected = parse(&[
            "--matched-io-v2",
            "--ready-batch-v1",
            "--single-condition-v1",
            "33554432",
            "parallel_2_w64",
            "on",
        ])
        .unwrap();
        assert_eq!(selected.cases().len(), 3);
        assert_ne!(selected.schema(), batch.schema());
        for args in [
            vec!["--ready-batch-v1"],
            vec!["--matched-io-v2", "--ready-batch-v1", "--normal-phase-v1"],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--publication-trace-v1",
            ],
            vec!["--matched-io-v2", "--normal-phase-v1", "--ready-batch-v1"],
        ] {
            assert!(parse(&args).is_err());
        }
    }

    #[test]
    fn batch_phase_requires_explicit_quantum_and_feature_with_original_schedule() {
        for quantum in ["1", "64"] {
            let original = parse(&["--matched-io-v2", "--ready-quantum-v1", quantum]).unwrap();
            let args = [
                "--matched-io-v2",
                "--ready-quantum-v1",
                quantum,
                "--normal-batch-phase-v1",
            ];
            let result = parse(&args);
            if cfg!(all(feature = "normal-phase-observer", target_os = "linux")) {
                let observed = result.unwrap();
                assert!(
                    observed.normal_batch_phase
                        && !observed.normal_phase
                        && !observed.publication_trace
                );
                assert_eq!(observed.service_quantum, original.service_quantum);
                assert_eq!(observed.cases(), original.cases());
                assert_eq!(observed.payload_sizes(), original.payload_sizes());
                assert_ne!(observed.schema(), original.schema());
                for peer in 0..2 {
                    for metered in [false, true] {
                        assert_eq!(
                            observed.expected_connections(peer, metered),
                            original.expected_connections(peer, metered)
                        );
                    }
                }
                let mut selected = args.to_vec();
                selected.extend(["--single-condition-v1", "33554432", "parallel_2_w64", "on"]);
                let selected = parse(&selected).unwrap();
                assert_eq!(selected.cases().len(), 3);
                assert_ne!(selected.schema(), observed.schema());
            } else {
                assert!(result.is_err());
            }
        }
        for args in [
            vec!["--matched-io-v2", "--normal-batch-phase-v1"],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--normal-batch-phase-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--normal-batch-phase-v1",
                "--normal-phase-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--normal-batch-phase-v1",
                "--publication-trace-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--normal-batch-phase-v1",
                "--normal-batch-phase-v1",
            ],
        ] {
            assert!(parse(&args).is_err());
        }
    }
    #[test]
    fn batch_trace_requires_explicit_feature_and_batch_selection() {
        let plain = parse(&["--matched-io-v2", "--ready-quantum-v1", "64"]).unwrap();
        assert!(!plain.ready_batch_trace);
        let traced = parse(&[
            "--matched-io-v2",
            "--ready-quantum-v1",
            "64",
            "--ready-batch-trace-v1",
        ]);
        if cfg!(all(feature = "normal-phase-observer", target_os = "linux")) {
            let traced = traced.unwrap();
            assert!(traced.ready_batch_trace);
            assert_eq!(traced.cases(), plain.cases());
            assert_eq!(traced.service_quantum, plain.service_quantum);
            assert_ne!(traced.schema(), plain.schema());
            let batch = parse(&[
                "--matched-io-v2",
                "--ready-batch-v1",
                "--ready-batch-trace-v1",
                "--single-condition-v1",
                "8388608",
                "parallel_1_w64",
                "off",
            ])
            .unwrap();
            assert_eq!(batch.cases().len(), 3);
            assert!(batch.ready_batch_trace);
            assert!(!batch.normal_phase && !batch.publication_trace);
        } else {
            assert!(traced.is_err());
        }
        for arguments in [
            vec!["--matched-io-v2", "--ready-batch-trace-v1"],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--ready-batch-trace-v1",
                "--normal-phase-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--ready-batch-trace-v1",
                "--publication-trace-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-batch-v1",
                "--ready-batch-trace-v1",
                "--ready-batch-trace-v1",
            ],
        ] {
            assert!(parse(&arguments).is_err());
        }
    }
    #[test]
    fn independent_trace_declines_mixed_diagnostic_schemas() {
        for args in [
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--ready-batch-trace-v1",
                "--normal-batch-phase-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-quantum-v1",
                "64",
                "--normal-batch-phase-v1",
                "--ready-batch-trace-v1",
            ],
            vec![
                "--matched-io-v2",
                "--ready-schedule-v1",
                "round-robin",
                "64",
                "--ready-batch-trace-v1",
            ],
            vec![
                "--matched-io-v2",
                "--idle-wait-v1",
                "socket-readiness",
                "--ready-batch-trace-v1",
            ],
        ] {
            assert!(parse(&args).is_err());
        }
    }
}
