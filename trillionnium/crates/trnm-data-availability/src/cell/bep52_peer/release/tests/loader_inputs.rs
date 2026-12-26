use super::*;
use crate::cell::CellLoaderContextV1;
use std::hint::black_box;

/// The pre-cache current() body is the behavioral oracle. In particular, the
/// policy checks below are made by the original complete-version verifier,
/// independently of the cache's equality predicate.
fn uncached_current(
    session: &mut CellBep52ReleaseSessionV2<'_>,
    pin: [u8; 64],
    expected: &CellVersionLoaderContextV1<'_>,
) -> CellResultV1<()> {
    session.session.check(session.limits.deadline)?;
    require(pin == session.commitment, "BEP52 release current plan pin")?;
    session.plan.version.verify_for_loader(expected)
}

fn compare_current(
    cached: &mut CellBep52ReleaseSessionV2<'_>,
    original: &mut CellBep52ReleaseSessionV2<'_>,
    pin: [u8; 64],
    expected: &CellVersionLoaderContextV1<'_>,
    label: &str,
) -> Result<(), String> {
    let oracle = uncached_current(original, pin, expected).map_err(|error| error.to_string());
    let actual = cached
        .current(pin, expected)
        .map_err(|error| error.to_string());
    assert_eq!(actual, oracle, "{label}");
    oracle
}

fn exact_budgets(
    version: &CellVersionManifestV1,
    closure: &CellReleaseClosureV1,
    owner: &mut CellLoaderContextV1,
) {
    owner.max_payload_bytes = closure.files().iter().map(|file| file.payload_bytes).sum();
    owner.max_chunks = version
        .manifests()
        .iter()
        .filter(|manifest| {
            closure
                .files()
                .iter()
                .any(|file| file.manifest == manifest.id())
        })
        .map(|manifest| manifest.chunks().len() as u64)
        .sum();
}

#[test]
fn release_loader_input_cache_matches_original_verifier_for_owner_policies() {
    type PolicyEdit = (&'static str, fn(&mut CellLoaderContextV1));
    let incompatible_policies: &[PolicyEdit] = &[
        ("closure id", |owner| owner.closure_id[0] ^= 1),
        ("family", |owner| owner.context.family.push_str("-other")),
        ("base", |owner| owner.context.base[0] ^= 1),
        ("parent", |owner| owner.context.parent[0] ^= 1),
        ("tokenizer", |owner| owner.context.tokenizer[0] ^= 1),
        ("layout", |owner| owner.context.layout[0] ^= 1),
        ("runtime", |owner| owner.context.runtime[0] ^= 1),
        ("generation", |owner| owner.selected_generation += 1),
        ("loader profile", |owner| owner.loader_profile[0] ^= 1),
        ("required roles", |owner| owner.required_roles.clear()),
        ("payload budget", |owner| owner.max_payload_bytes = 0),
        ("chunk budget", |owner| owner.max_chunks = 0),
    ];
    for extended in [false, true] {
        let (_directory, store, snapshot) = if extended {
            nine_member_fixture()
        } else {
            fixture()
        };
        let deadline = Instant::now() + Duration::from_secs(120);
        let plan = plan(&store, &snapshot, deadline);
        let pin = plan.commitment();
        let (model, environment) = owners(&snapshot);
        let admitted = owner_expected(&snapshot, &model, &environment);
        let reservation = limits(&plan, deadline, 9, 1);
        let mut cached =
            CellBep52ReleaseSessionV2::new([71; 32], &plan, pin, &admitted.version, reservation)
                .unwrap();
        let mut original =
            CellBep52ReleaseSessionV2::new([72; 32], &plan, pin, &admitted.version, reservation)
                .unwrap();

        // Construct legitimate policies independently: larger budgets, exact
        // sufficient budgets, reordered roles, and a smaller required-role set
        // all remain acceptable under the original public verifier.
        for policy in 0..5 {
            let mut current_model = model.clone();
            let mut current_environment = environment.clone();
            match policy {
                1 => {
                    current_model.max_payload_bytes *= 2;
                    current_model.max_chunks *= 2;
                    current_environment.max_payload_bytes *= 2;
                    current_environment.max_chunks *= 2;
                }
                2 => {
                    exact_budgets(
                        plan.version(),
                        plan.version().model().closure(),
                        &mut current_model,
                    );
                    exact_budgets(
                        plan.version(),
                        plan.version().environment(),
                        &mut current_environment,
                    );
                }
                3 => current_model.required_roles.reverse(),
                4 => current_model.required_roles = vec![CellFileRoleV1::Base],
                _ => {}
            }
            let expected = owner_expected(&snapshot, &current_model, &current_environment);
            assert!(compare_current(
                &mut cached,
                &mut original,
                pin,
                &expected.version,
                "acceptable owner policy",
            )
            .is_ok());
        }
        for (label, edit) in incompatible_policies {
            for change_model in [false, true] {
                let mut current_model = model.clone();
                let mut current_environment = environment.clone();
                edit(if change_model {
                    &mut current_model
                } else {
                    &mut current_environment
                });
                let expected = owner_expected(&snapshot, &current_model, &current_environment);
                assert!(
                    compare_current(&mut cached, &mut original, pin, &expected.version, label,)
                        .is_err()
                );
            }
        }
        let mut smaller_model = model.clone();
        smaller_model.max_chunks = 1;
        let smaller = owner_expected(&snapshot, &smaller_model, &environment);
        assert!(compare_current(
            &mut cached,
            &mut original,
            pin,
            &smaller.version,
            "positive insufficient chunk budget",
        )
        .is_err());
        let mut other_version = owner_expected(&snapshot, &model, &environment);
        other_version.version.commitment[0] ^= 1;
        assert!(compare_current(
            &mut cached,
            &mut original,
            pin,
            &other_version.version,
            "changed version commitment",
        )
        .is_err());
        let mut other_pin = pin;
        other_pin[0] ^= 1;
        assert!(compare_current(
            &mut cached,
            &mut original,
            other_pin,
            &admitted.version,
            "changed release pin",
        )
        .is_err());
        assert!(compare_current(
            &mut cached,
            &mut original,
            pin,
            &admitted.version,
            "original policy remains admitted",
        )
        .is_ok());

        // Cancellation is still live, and a reset of the external flag does
        // not reset either operation owner's existing cancellation latch.
        for cancelled in [true, false] {
            cached
                .cancellation_handle()
                .store(cancelled, Ordering::Release);
            original
                .cancellation_handle()
                .store(cancelled, Ordering::Release);
            assert!(compare_current(
                &mut cached,
                &mut original,
                pin,
                &admitted.version,
                "live cancellation and retained latch",
            )
            .is_err());
        }
        for session in [&cached, &original] {
            assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
            assert_eq!(
                session.readback_usage(),
                &CellBep52ReleaseReadUsageV2::default()
            );
            assert_eq!(session.deadline(), deadline);
        }
    }
}

fn timed_checks(
    session: &mut CellBep52ReleaseSessionV2<'_>,
    pin: [u8; 64],
    expected: &CellVersionLoaderContextV1<'_>,
    iterations: u64,
    cached: bool,
) -> u128 {
    let start = Instant::now();
    for _ in 0..iterations {
        let result = if cached {
            session.current(black_box(pin), black_box(expected))
        } else {
            uncached_current(session, black_box(pin), black_box(expected))
        };
        black_box(result).unwrap();
    }
    start.elapsed().as_nanos()
}

/// A bounded metadata-only observation, with no timing assertion. This is not
/// a payload, network, consensus-TPS or learning-throughput benchmark.
#[test]
fn release_loader_input_cache_normal_metadata_timing() {
    let (_directory, store, snapshot) = nine_member_fixture();
    let deadline = Instant::now() + Duration::from_secs(120);
    let plan = plan(&store, &snapshot, deadline);
    let pin = plan.commitment();
    let (model, environment) = owners(&snapshot);
    let expected = owner_expected(&snapshot, &model, &environment);
    let mut session = CellBep52ReleaseSessionV2::new(
        [73; 32],
        &plan,
        pin,
        &expected.version,
        limits(&plan, deadline, 9, 1),
    )
    .unwrap();
    let iterations = 128;
    for round in 0..4 {
        let cached_first = round % 2 == 1;
        let first = timed_checks(
            &mut session,
            pin,
            &expected.version,
            iterations,
            cached_first,
        );
        let second = timed_checks(
            &mut session,
            pin,
            &expected.version,
            iterations,
            !cached_first,
        );
        let (cached_ns, uncached_ns) = if cached_first {
            (first, second)
        } else {
            (second, first)
        };
        println!(
            "{{\"profile\":\"cell-bep52-release-metadata-current-v1\",\"members\":{},\"metadata_bytes\":{},\"round\":{round},\"iterations\":{iterations},\"cached_first\":{cached_first},\"cached_ns\":{cached_ns},\"uncached_ns\":{uncached_ns}}}",
            plan.version().manifests().len(),
            plan.version().encode().len(),
        );
    }
    assert_eq!(session.usage(), &CellBep52PeerUsageV1::default());
    assert_eq!(
        session.readback_usage(),
        &CellBep52ReleaseReadUsageV2::default()
    );
    assert_eq!(session.deadline(), deadline);
}
