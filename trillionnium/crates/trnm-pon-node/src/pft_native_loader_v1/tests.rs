use super::*;

const CANDIDATE: &[u8] = include_bytes!(
    "../../../../../evidence/pft-candidate-readback-20261128/SYNTHETIC_CANDIDATE.json"
);
const FEATURES: &[u8] =
    include_bytes!("../../../../../evidence/pft-native-loader-20261128/SYNTHETIC_FEATURES.json");
const EXPECTED: &[u8] =
    include_bytes!("../../../../../evidence/pft-native-loader-20261128/SYNTHETIC_EXPECTED.json");

fn expected() -> PftNativeExpectationsV1 {
    let e: Value = serde_json::from_slice(EXPECTED).unwrap();
    let p = |key: &str| pin(&e[key]).unwrap();
    PftNativeExpectationsV1 {
        profile: PROFILE.into(),
        model: core::PftModelDescriptorV1 {
            schema: core::MODEL_SCHEMA.into(),
            family: core::FAMILY.into(),
            numeric_profile: core::PROFILE.into(),
            candidate_sha256: p("candidate_sha256"),
            contract_sha256: p("contract_sha256"),
            head: p("head"),
            weight_sha256: p("weight_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            dimension: 2,
            outputs: 2,
        },
        input: core::PftInputDescriptorV1 {
            schema: core::INPUT_SCHEMA.into(),
            candidate_sha256: p("candidate_sha256"),
            weight_sha256: p("weight_sha256"),
            contract_sha256: p("contract_sha256"),
            feature_program_sha256: p("feature_program_sha256"),
            normalization_sha256: p("normalization_sha256"),
            time_semantics_sha256: p("time_semantics_sha256"),
            request_id: p("request_id"),
            source_sha256: p("source_sha256"),
            row_ids_sha256: p("row_ids_sha256"),
            feature_packet_sha256: p("feature_packet_sha256"),
            rows: 2,
            dimension: 2,
        },
        parent_model_sha256: p("parent_model_sha256"),
        objective_sha256: p("objective_sha256"),
        feature_binary_sha256: p("feature_binary_sha256"),
    }
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

#[test]
fn public_fixture_has_independent_pins_known_octets_and_owned_inputs() {
    let mut c = CANDIDATE.to_vec();
    let mut f = FEATURES.to_vec();
    let mut e = expected();
    let loaded = load_pinned_pft(&c, &f, &e).unwrap();
    c.fill(0);
    f.fill(0);
    e.model.weight_sha256 = [99; 32];
    let output = loaded.predict().unwrap();
    assert_eq!(output.shape(), [2, 2]);
    assert_eq!(
        hex(&output.to_le_bytes()),
        "000000000000004000000000000014c000000000000010c00000000000002440"
    );
    assert_eq!(
        loaded.expectations().model.weight_sha256,
        expected().model.weight_sha256
    );
}

#[test]
fn every_separately_retained_pin_is_required() {
    for index in 0..20 {
        let mut e = expected();
        let p = match index {
            0 => &mut e.model.candidate_sha256,
            1 => &mut e.model.contract_sha256,
            2 => &mut e.model.head,
            3 => &mut e.model.weight_sha256,
            4 => &mut e.model.feature_program_sha256,
            5 => &mut e.model.normalization_sha256,
            6 => &mut e.model.time_semantics_sha256,
            7 => &mut e.input.candidate_sha256,
            8 => &mut e.input.weight_sha256,
            9 => &mut e.input.contract_sha256,
            10 => &mut e.input.feature_program_sha256,
            11 => &mut e.input.normalization_sha256,
            12 => &mut e.input.time_semantics_sha256,
            13 => &mut e.input.request_id,
            14 => &mut e.input.source_sha256,
            15 => &mut e.input.row_ids_sha256,
            16 => &mut e.input.feature_packet_sha256,
            17 => &mut e.parent_model_sha256,
            18 => &mut e.objective_sha256,
            _ => &mut e.feature_binary_sha256,
        };
        *p = [7; 32];
        assert!(
            load_pinned_pft(CANDIDATE, FEATURES, &e).is_err(),
            "pin {index}"
        );
    }
    let mut e = expected();
    e.profile.push('x');
    assert!(load_pinned_pft(CANDIDATE, FEATURES, &e).is_err());
}

#[test]
fn numeric_private_maps_remain_objects_with_arbitrary_precision() {
    let value = json::parse(br#"{"$serde_json::private::Number":"2"}"#).unwrap();
    assert!(value.is_object());
    assert_eq!(real(&value), Err(NativePftErrorV1::Numeric));
    for raw in [
        "NaN",
        "Infinity",
        "-Infinity",
        "1.2.3",
        "01",
        "-",
        "2true",
        "[1,]",
        "{\"x\":1,}",
        "true false",
    ] {
        assert_eq!(
            json::parse(raw.as_bytes()),
            Err(NativePftErrorV1::Json),
            "{raw}"
        );
    }
    assert_eq!(json::parse(b"\"\xff\""), Err(NativePftErrorV1::Json));
    assert_eq!(json::parse(br#""\ud800""#), Err(NativePftErrorV1::Json));
    match json::parse(b"1e400") {
        Ok(value) => assert_eq!(real(&value), Err(NativePftErrorV1::Numeric)),
        Err(error) => assert_eq!(error, NativePftErrorV1::Json),
    }
}

#[test]
fn parser_and_packet_allocation_limits_are_checked() {
    let depth = format!("{}0{}", "[".repeat(9), "]".repeat(9));
    let string = format!("\"{}\"", "a".repeat(131071));
    let number = "1".repeat(129);
    let fields = format!(
        "{{{}}}",
        (0..33)
            .map(|n| format!("\"x{n}\":0"))
            .collect::<Vec<_>>()
            .join(",")
    );
    let nodes = format!("[{}0]", "0,".repeat(299999));
    for raw in [depth, string, number, fields, nodes] {
        assert_eq!(json::parse(raw.as_bytes()), Err(NativePftErrorV1::Limit));
    }
    let big = vec![b' '; MAX_BYTES + 1];
    assert!(matches!(
        load_pinned_pft(&big, FEATURES, &expected()),
        Err(NativePftErrorV1::Limit)
    ));
    assert!(matches!(
        load_pinned_pft(CANDIDATE, &big, &expected()),
        Err(NativePftErrorV1::Limit)
    ));
}

#[path = "adversarial_tests.rs"]
mod adversarial_tests;

#[test]
fn decimal_tokens_preserve_independently_retained_binary64_bits() {
    // The first four tokens include actual historical trained weights. The
    // remaining controls exercise signed zero, ties-to-even and normal bounds.
    for (raw, bits) in [
        ("-0.049923862734365276", 0xbfa9_8f9e_db77_dae8),
        ("1.2341369357799903", 0x3ff3_bf06_5f1f_5f12),
        ("-4.9923862734365276e-2", 0xbfa9_8f9e_db77_dae8),
        ("1.2341369357799903E+0", 0x3ff3_bf06_5f1f_5f12),
        ("-0.0", 0x8000_0000_0000_0000),
        ("0e0", 0x0000_0000_0000_0000),
        (
            "1.00000000000000011102230246251565404236316680908203125",
            0x3ff0_0000_0000_0000,
        ),
        (
            "1.00000000000000033306690738754696212708950042724609375",
            0x3ff0_0000_0000_0002,
        ),
        ("2.2250738585072014e-308", 0x0010_0000_0000_0000),
        ("1.7976931348623157e308", 0x7fef_ffff_ffff_ffff),
    ] {
        let value = json::parse(raw.as_bytes()).unwrap();
        assert_eq!(real(&value).unwrap().to_bits(), bits, "{raw}");
    }
}

#[test]
fn decimal_fix_retains_integer_classification_and_strict_grammar() {
    for (raw, value) in [
        ("0", 0),
        ("9007199254740993", 9_007_199_254_740_993),
        ("18446744073709551615", u64::MAX),
    ] {
        assert_eq!(json::parse(raw.as_bytes()).unwrap().as_u64(), Some(value));
    }
    assert_eq!(
        json::parse(b"-9223372036854775808").unwrap().as_i64(),
        Some(i64::MIN)
    );
    for raw in ["1.0", "1e0", "-1", "18446744073709551616"] {
        assert_eq!(json::parse(raw.as_bytes()).unwrap().as_u64(), None, "{raw}");
    }
    for raw in ["+1", "01", "-01", "1.", "1e", "1e+", "1e--1", "1_0"] {
        assert_eq!(
            json::parse(raw.as_bytes()),
            Err(NativePftErrorV1::Json),
            "{raw}"
        );
    }
    assert_eq!(
        real(&json::parse(b"2.225073858507201e-308").unwrap()),
        Err(NativePftErrorV1::Numeric)
    );
}

#[test]
fn exact_historical_candidate_keeps_all_123_weight_bytes() {
    // Exact retained training output: synthetic-source HCSN n8/seed17011,
    // four original shards and 192 rows. This is not a live-user or utility claim.
    const HISTORICAL: &[u8] = include_bytes!(
        "../../../../../evidence/pft-historical-selected-readout-20261128/HISTORICAL_CANDIDATE.json"
    );
    let pin_literal = |value: &str| pin(&Value::String(value.into())).unwrap();
    let candidate = pin_literal("001f322da2ac470f83a9e502971b79e47c0dca3baa9211fc4abd10ba10b115ae");
    let contract = pin_literal("c9312e832c0cbbe661a83f382ab02b210e703e9fa4db9be45067958e36f26a53");
    let parent = pin_literal("44532502094f9623841e0278f4e449f93bd235f28f8ceb3c26f6e7b526b92ec6");
    let weights = pin_literal("3ec311f81f5323c74e114e6433813b5dbc8ea90a3dc3d191bde48f42fa42f022");
    assert_eq!(hash(HISTORICAL), candidate);
    let descriptor = inspect_selected_candidate(HISTORICAL, candidate, contract, parent).unwrap();
    assert_eq!((descriptor.dimension, descriptor.outputs), (41, 3));
    assert_eq!(descriptor.weight_sha256, weights);
    let value = json::parse(HISTORICAL).unwrap();
    let bytes = matrix(&value["weight"], 41, 3).unwrap();
    assert_eq!(bytes.len(), 123 * 8);
    assert_eq!(hash(&bytes), weights);
}
