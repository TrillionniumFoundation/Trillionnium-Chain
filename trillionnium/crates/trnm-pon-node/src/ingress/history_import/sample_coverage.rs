//! Coverage in reported harness-clock coordinates, never request CPU attribution.
//! Equal timestamps do not prove physical simultaneity or cgroup continuity.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct NativeWindow {
    pub(super) started_ns: Option<u64>,
    pub(super) ended_ns: Option<u64>,
    pub(super) wall_ns: Option<u64>,
    pub(super) completed: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct SampleWindow {
    pub(super) started_ns: u64,
    pub(super) ended_ns: u64,
    pub(super) wall_ns: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeSampleCoverageStateV1 {
    Unknown,
    Partial,
    ReportedClockEdgesCoincide,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeSampleCoverageErrorV1 {
    NativeActionIncomplete,
    OriginalSamplesUnqualified,
    MissingNativeStart,
    MissingNativeEnd,
    MissingNativeWall,
    MissingBeforeSample,
    MissingAfterSample,
    ReversedNativeWindow,
    InvalidSampleOrder,
    NativeWallMismatch,
    BeforeWallMismatch,
    AfterWallMismatch,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeRequestCpuCauseV1 {
    Unknown,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize)]
pub struct NativeSampleCoverageV1 {
    pub schema: &'static str,
    pub status: NativeSampleCoverageStateV1,
    pub error: Option<NativeSampleCoverageErrorV1>,
    pub native_wall_ns: Option<u64>,
    pub prefix_ns: Option<u64>,
    pub before_read_ns: Option<u64>,
    pub interior_ns: Option<u64>,
    pub after_read_ns: Option<u64>,
    pub tail_ns: Option<u64>,
    pub possible_uncovered_prefix_ns: Option<u64>,
    pub possible_uncovered_tail_ns: Option<u64>,
    pub counter_separation_min_ns: Option<u64>,
    pub counter_separation_max_ns: Option<u64>,
    pub reported_clock_edges_coincide: Option<bool>,
    pub exact_request_cpu_ns: Option<u64>,
    pub qualification: bool,
    pub cause: NativeRequestCpuCauseV1,
}

impl NativeSampleCoverageV1 {
    fn unknown(error: NativeSampleCoverageErrorV1) -> Self {
        Self {
            schema: "pon-native-sample-wall-coverage-v1",
            status: NativeSampleCoverageStateV1::Unknown,
            error: Some(error),
            native_wall_ns: None,
            prefix_ns: None,
            before_read_ns: None,
            interior_ns: None,
            after_read_ns: None,
            tail_ns: None,
            possible_uncovered_prefix_ns: None,
            possible_uncovered_tail_ns: None,
            counter_separation_min_ns: None,
            counter_separation_max_ns: None,
            reported_clock_edges_coincide: None,
            exact_request_cpu_ns: None,
            qualification: false,
            cause: NativeRequestCpuCauseV1::Unknown,
        }
    }
}

/// The caller must establish the common harness epoch and retain original
/// sample qualification. This helper cannot authenticate clocks or CPU owners.
pub(super) fn partition(
    native: NativeWindow,
    before: Option<SampleWindow>,
    after: Option<SampleWindow>,
    original_samples_qualified: bool,
) -> NativeSampleCoverageV1 {
    use NativeSampleCoverageErrorV1 as Error;
    if !native.completed {
        return NativeSampleCoverageV1::unknown(Error::NativeActionIncomplete);
    }
    if !original_samples_qualified {
        return NativeSampleCoverageV1::unknown(Error::OriginalSamplesUnqualified);
    }
    let Some(s) = native.started_ns else {
        return NativeSampleCoverageV1::unknown(Error::MissingNativeStart);
    };
    let Some(e) = native.ended_ns else {
        return NativeSampleCoverageV1::unknown(Error::MissingNativeEnd);
    };
    let Some(wall) = native.wall_ns else {
        return NativeSampleCoverageV1::unknown(Error::MissingNativeWall);
    };
    let Some(before) = before else {
        return NativeSampleCoverageV1::unknown(Error::MissingBeforeSample);
    };
    let Some(after) = after else {
        return NativeSampleCoverageV1::unknown(Error::MissingAfterSample);
    };
    if e < s {
        return NativeSampleCoverageV1::unknown(Error::ReversedNativeWindow);
    }
    if s > before.started_ns
        || before.started_ns > before.ended_ns
        || before.ended_ns > after.started_ns
        || after.started_ns > after.ended_ns
        || after.ended_ns > e
    {
        return NativeSampleCoverageV1::unknown(Error::InvalidSampleOrder);
    }
    if wall != e - s {
        return NativeSampleCoverageV1::unknown(Error::NativeWallMismatch);
    }
    if before.wall_ns != before.ended_ns - before.started_ns {
        return NativeSampleCoverageV1::unknown(Error::BeforeWallMismatch);
    }
    if after.wall_ns != after.ended_ns - after.started_ns {
        return NativeSampleCoverageV1::unknown(Error::AfterWallMismatch);
    }
    let edges_coincide = before.started_ns == s
        && before.ended_ns == s
        && after.started_ns == e
        && after.ended_ns == e;
    // All differences are nonnegative after the complete ordering checks.
    NativeSampleCoverageV1 {
        schema: "pon-native-sample-wall-coverage-v1",
        status: if edges_coincide {
            NativeSampleCoverageStateV1::ReportedClockEdgesCoincide
        } else {
            NativeSampleCoverageStateV1::Partial
        },
        error: None,
        native_wall_ns: Some(wall),
        prefix_ns: Some(before.started_ns - s),
        before_read_ns: Some(before.ended_ns - before.started_ns),
        interior_ns: Some(after.started_ns - before.ended_ns),
        after_read_ns: Some(after.ended_ns - after.started_ns),
        tail_ns: Some(e - after.ended_ns),
        possible_uncovered_prefix_ns: Some(before.ended_ns - s),
        possible_uncovered_tail_ns: Some(e - after.started_ns),
        counter_separation_min_ns: Some(after.started_ns - before.ended_ns),
        counter_separation_max_ns: Some(after.ended_ns - before.started_ns),
        reported_clock_edges_coincide: Some(edges_coincide),
        exact_request_cpu_ns: None,
        qualification: false,
        cause: NativeRequestCpuCauseV1::Unknown,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn native(start: u64, end: u64) -> NativeWindow {
        NativeWindow {
            started_ns: Some(start),
            ended_ns: Some(end),
            wall_ns: Some(end - start),
            completed: true,
        }
    }

    fn sample(start: u64, end: u64) -> SampleWindow {
        SampleWindow {
            started_ns: start,
            ended_ns: end,
            wall_ns: end - start,
        }
    }

    fn assert_no_attribution(value: &NativeSampleCoverageV1) {
        assert_eq!(value.schema, "pon-native-sample-wall-coverage-v1");
        assert_eq!(value.exact_request_cpu_ns, None);
        assert!(!value.qualification);
        assert_eq!(value.cause, NativeRequestCpuCauseV1::Unknown);
    }

    fn assert_unknown(value: &NativeSampleCoverageV1, error: NativeSampleCoverageErrorV1) {
        assert_no_attribution(value);
        assert_eq!(value.status, NativeSampleCoverageStateV1::Unknown);
        assert_eq!(value.error, Some(error));
        assert_eq!(value.reported_clock_edges_coincide, None);
        assert!([
            value.native_wall_ns,
            value.prefix_ns,
            value.before_read_ns,
            value.interior_ns,
            value.after_read_ns,
            value.tail_ns,
            value.possible_uncovered_prefix_ns,
            value.possible_uncovered_tail_ns,
            value.counter_separation_min_ns,
            value.counter_separation_max_ns,
        ]
        .into_iter()
        .all(|number| number.is_none()));
    }

    #[test]
    fn long_tail_partitions_the_measured_window() {
        let value = partition(
            native(10, 115),
            Some(sample(13, 15)),
            Some(sample(18, 20)),
            true,
        );
        assert_eq!(value.status, NativeSampleCoverageStateV1::Partial);
        assert_eq!(value.error, None);
        assert_eq!(value.native_wall_ns, Some(105));
        let pieces = [
            value.prefix_ns.unwrap(),
            value.before_read_ns.unwrap(),
            value.interior_ns.unwrap(),
            value.after_read_ns.unwrap(),
            value.tail_ns.unwrap(),
        ];
        assert_eq!(pieces, [3, 2, 3, 2, 95]);
        assert_eq!(pieces.iter().sum::<u64>(), 105);
        assert_eq!(value.possible_uncovered_prefix_ns, Some(5));
        assert_eq!(value.possible_uncovered_tail_ns, Some(97));
        assert_eq!(value.counter_separation_min_ns, Some(3));
        assert_eq!(value.counter_separation_max_ns, Some(7));
        assert_eq!(value.reported_clock_edges_coincide, Some(false));
        assert_no_attribution(&value);
    }

    #[test]
    fn reader_widths_make_zero_outer_gaps_partial() {
        let value = partition(
            native(10, 20),
            Some(sample(10, 12)),
            Some(sample(17, 20)),
            true,
        );
        assert_eq!(value.prefix_ns, Some(0));
        assert_eq!(value.tail_ns, Some(0));
        assert_eq!(value.before_read_ns, Some(2));
        assert_eq!(value.after_read_ns, Some(3));
        assert_eq!(value.possible_uncovered_prefix_ns, Some(2));
        assert_eq!(value.possible_uncovered_tail_ns, Some(3));
        assert_eq!(value.status, NativeSampleCoverageStateV1::Partial);
        assert_eq!(value.reported_clock_edges_coincide, Some(false));
        assert_no_attribution(&value);
    }

    #[test]
    fn reported_clock_coincidence_never_qualifies_request_cpu() {
        let value = partition(
            native(10, 20),
            Some(sample(10, 10)),
            Some(sample(20, 20)),
            true,
        );
        assert_eq!(
            value.status,
            NativeSampleCoverageStateV1::ReportedClockEdgesCoincide
        );
        assert_eq!(value.reported_clock_edges_coincide, Some(true));
        assert_eq!(value.possible_uncovered_prefix_ns, Some(0));
        assert_eq!(value.possible_uncovered_tail_ns, Some(0));
        assert_eq!(value.interior_ns, Some(10));
        assert_eq!(value.counter_separation_min_ns, Some(10));
        assert_eq!(value.counter_separation_max_ns, Some(10));
        assert_no_attribution(&value);
    }

    #[test]
    fn missing_reversed_and_inconsistent_windows_are_unknown() {
        use NativeSampleCoverageErrorV1 as Error;
        let good = native(10, 20);
        let before = Some(sample(11, 12));
        let after = Some(sample(18, 19));
        for (bad, error) in [
            (
                NativeWindow {
                    started_ns: None,
                    ..good
                },
                Error::MissingNativeStart,
            ),
            (
                NativeWindow {
                    ended_ns: None,
                    ..good
                },
                Error::MissingNativeEnd,
            ),
            (
                NativeWindow {
                    wall_ns: None,
                    ..good
                },
                Error::MissingNativeWall,
            ),
            (
                NativeWindow {
                    ended_ns: Some(9),
                    ..good
                },
                Error::ReversedNativeWindow,
            ),
            (
                NativeWindow {
                    wall_ns: Some(9),
                    ..good
                },
                Error::NativeWallMismatch,
            ),
        ] {
            assert_unknown(&partition(bad, before, after, true), error);
        }
        assert_unknown(
            &partition(good, None, after, true),
            Error::MissingBeforeSample,
        );
        assert_unknown(
            &partition(good, before, None, true),
            Error::MissingAfterSample,
        );
        for bad in [
            SampleWindow {
                started_ns: 12,
                ended_ns: 11,
                wall_ns: 0,
            },
            sample(9, 11),
            sample(17, 19),
        ] {
            assert_unknown(
                &partition(good, Some(bad), after, true),
                Error::InvalidSampleOrder,
            );
        }
        assert_unknown(
            &partition(good, before, Some(sample(19, 21)), true),
            Error::InvalidSampleOrder,
        );
        assert_unknown(
            &partition(
                good,
                Some(SampleWindow {
                    wall_ns: 0,
                    ..sample(11, 12)
                }),
                after,
                true,
            ),
            Error::BeforeWallMismatch,
        );
        assert_unknown(
            &partition(
                good,
                before,
                Some(SampleWindow {
                    wall_ns: 2,
                    ..sample(18, 19)
                }),
                true,
            ),
            Error::AfterWallMismatch,
        );
    }

    #[test]
    fn unfinished_or_unqualified_samples_are_unknown() {
        let good = native(10, 20);
        let before = Some(sample(11, 12));
        let after = Some(sample(18, 19));
        assert_unknown(
            &partition(
                NativeWindow {
                    completed: false,
                    ..good
                },
                before,
                after,
                true,
            ),
            NativeSampleCoverageErrorV1::NativeActionIncomplete,
        );
        assert_unknown(
            &partition(good, before, after, false),
            NativeSampleCoverageErrorV1::OriginalSamplesUnqualified,
        );
    }
}
