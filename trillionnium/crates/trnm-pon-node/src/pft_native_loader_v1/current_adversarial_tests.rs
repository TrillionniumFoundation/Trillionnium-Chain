use super::*;

// Current, separately authored integer controls; no historical weight payload.
const CANDIDATE: &[u8] =
    include_bytes!("../../tests/fixtures/pft-fresh-current-v1/fresh-candidate.json");
const FEATURES: &[u8] =
    include_bytes!("../../tests/fixtures/pft-fresh-current-v1/fresh-first.json");
const EXPECTED: &[u8] =
    include_bytes!("../../tests/fixtures/pft-fresh-current-v1/fresh-first-expected.json");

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
        "0000000000c055400000000000004d400000000000804e400000000000006740"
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

#[test]
fn decimal_tokens_preserve_independently_retained_binary64_bits() {
    // Synthetic decimal tokens and exact signed-zero, tie and range controls.
    for (raw, bits) in [
        ("-0.125", 0xbfc0_0000_0000_0000),
        ("1.25E+0", 0x3ff4_0000_0000_0000),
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

use serde_json::json;

fn fixture() -> (Value, Value, PftNativeExpectationsV1) {
    (
        json::parse(CANDIDATE).unwrap(),
        json::parse(FEATURES).unwrap(),
        expected(),
    )
}

// Negative controls may repin the outer packet to reach an inner validation.
fn changed(c: &Value, f: &Value, e: &PftNativeExpectationsV1) -> Result<LoadedPftReadoutV1> {
    let (c, f) = (
        serde_json::to_vec(c).unwrap(),
        serde_json::to_vec(f).unwrap(),
    );
    let mut e = e.clone();
    e.model.candidate_sha256 = hash(&c);
    e.input.candidate_sha256 = hash(&c);
    e.input.feature_packet_sha256 = hash(&f);
    load_pinned_pft(&c, &f, &e)
}

fn head(c: &mut Value, h: &Value, e: &mut PftNativeExpectationsV1) {
    let raw = serde_json::to_string(h).unwrap();
    e.model.head = hash(raw.as_bytes());
    c["head"] = json!(hex(&e.model.head));
    c["head_material_canonical_json"] = json!(raw);
}

fn contract(c: &mut Value, e: &mut PftNativeExpectationsV1) {
    let raw = serde_json::to_string(&c["contract"]).unwrap();
    e.model.contract_sha256 = hash(raw.as_bytes());
    c["contract_sha256"] = json!(hex(&e.model.contract_sha256));
    c["contract_canonical_json"] = json!(raw);
    let mut h = json::parse(
        c["head_material_canonical_json"]
            .as_str()
            .unwrap()
            .as_bytes(),
    )
    .unwrap();
    h["contract_sha256"] = c["contract_sha256"].clone();
    head(c, &h, e);
}

#[test]
fn duplicate_and_unknown_fields_refuse_at_all_schema_levels() {
    for raw in [
        br#"{"a":1,"a":2}"#.as_slice(),
        br#"{"a":1,"\u0061":2}"#,
        br#"{"outer":{"a":1,"a":2}}"#,
    ] {
        assert_eq!(json::parse(raw), Err(NativePftErrorV1::DuplicateKey));
    }
    for key in ["contract_canonical_json", "head_material_canonical_json"] {
        let (mut c, f, mut e) = fixture();
        let raw = "{\"a\":1,\"a\":2}";
        let digest = hash(raw.as_bytes());
        c[key] = json!(raw);
        if key == "contract_canonical_json" {
            c["contract_sha256"] = json!(hex(&digest));
            e.model.contract_sha256 = digest;
        } else {
            c["head"] = json!(hex(&digest));
            e.model.head = digest;
        }
        assert!(matches!(
            changed(&c, &f, &e),
            Err(NativePftErrorV1::DuplicateKey)
        ));
    }
    for level in 0..4 {
        let (mut c, mut f, mut e) = fixture();
        match level {
            0 => c["unknown"] = json!(true),
            1 => f["unknown"] = json!(true),
            2 => {
                c["contract"]["unknown"] = json!(true);
                contract(&mut c, &mut e);
            }
            _ => {
                let mut h = json::parse(
                    c["head_material_canonical_json"]
                        .as_str()
                        .unwrap()
                        .as_bytes(),
                )
                .unwrap();
                h["unknown"] = json!(true);
                head(&mut c, &h, &mut e);
            }
        }
        assert!(matches!(changed(&c, &f, &e), Err(NativePftErrorV1::Fields)));
    }
}

#[test]
fn contract_types_ranges_constants_and_raw_strings_are_pinned() {
    for (key, value) in [
        ("epoch", json!(true)),
        ("epoch", json!(0.5)),
        ("epoch", json!(u64::MAX)),
        ("dimension", json!(0)),
        ("dimension", json!(1025)),
        ("outputs", json!(33)),
        ("regularizer", json!(-0.0)),
        ("regularizer", json!(-1)),
        ("regularizer", json!(1e-310)),
        ("schema", json!("v2")),
        ("model_family", json!("int257")),
        ("dtype", json!("f32")),
        ("aggregation", json!("unordered")),
        ("statistics_validation", json!("none")),
    ] {
        let (mut c, f, mut e) = fixture();
        c["contract"][key] = value;
        contract(&mut c, &mut e);
        assert!(changed(&c, &f, &e).is_err(), "{key}");
    }
    let (mut c, f, e) = fixture();
    c["contract"]["epoch"] = json!(1);
    assert!(matches!(
        changed(&c, &f, &e),
        Err(NativePftErrorV1::Contract)
    ));
    c["contract_canonical_json"] = json!("{}");
    assert!(matches!(changed(&c, &f, &e), Err(NativePftErrorV1::Pin)));
}

#[test]
fn head_membership_order_revision_count_and_payloads_are_strict() {
    for case in 0..9 {
        let (mut c, f, mut e) = fixture();
        let mut h = json::parse(
            c["head_material_canonical_json"]
                .as_str()
                .unwrap()
                .as_bytes(),
        )
        .unwrap();
        match case {
            0 => {
                c["revision"] = json!(2);
                let a = h["batches"].as_array_mut().unwrap();
                a.push(json!(["a-before-first", "a".repeat(64)]));
            }
            1 => {
                c["revision"] = json!(2);
                let a = h["batches"].as_array_mut().unwrap();
                a.push(a[0].clone());
            }
            2 => h["batches"][0][0] = json!("invalid/ID"),
            3 => h["batches"][0][1] = json!("A".repeat(64)),
            4 => h["contract_sha256"] = json!("a".repeat(64)),
            5 => c["revision"] = json!(0),
            6 => c["count"] = json!(0),
            7 => c["count"] = json!(200001),
            _ => h["batches"] = json!([]),
        }
        head(&mut c, &h, &mut e);
        assert!(changed(&c, &f, &e).is_err(), "head case {case}");
    }
}

#[test]
fn scalar_types_shapes_and_le_weight_bytes_cannot_be_substituted() {
    for raw in [
        "true",
        "null",
        "{}",
        "1e-310",
        r#"{"$serde_json::private::Number":"1.0"}"#,
    ] {
        let value = json::parse(raw.as_bytes()).unwrap();
        for feature in [false, true] {
            let (mut c, mut f, e) = fixture();
            if feature {
                f["features"][0][0] = value.clone();
            } else {
                c["weight"][0][0] = value.clone();
            }
            assert!(
                matches!(changed(&c, &f, &e), Err(NativePftErrorV1::Numeric)),
                "{raw}"
            );
        }
    }
    for case in 0..7 {
        let (mut c, mut f, e) = fixture();
        match case {
            0 => c["weight"][1][1] = json!(0.0),
            1 => c["weight"][0][1] = json!(0.0),
            2 => c["weight_shape"] = json!([2, 3]),
            3 => c["weight"][0] = json!([1]),
            4 => f["features"][0] = json!([1]),
            5 => f["features"][0][0] = json!(3.0),
            _ => c["weight_encoding"] = json!("float64-be-c-rowmajor"),
        }
        assert!(changed(&c, &f, &e).is_err(), "matrix case {case}");
    }
}

#[test]
fn feature_rows_request_source_and_semantics_are_independent() {
    for case in 0..9 {
        let (c, mut f, e) = fixture();
        match case {
            0 => f["row_ids"][1] = f["row_ids"][0].clone(),
            1 => f["row_ids"].as_array_mut().unwrap().reverse(),
            2 => f["row_ids"][0] = json!("not-a-digest"),
            3 => f["row_ids"] = json!([]),
            n => {
                f[[
                    "request_id",
                    "source_sha256",
                    "feature_program_sha256",
                    "normalization_sha256",
                    "time_semantics_sha256",
                ][n - 4]] = json!("a".repeat(64))
            }
        }
        assert!(changed(&c, &f, &e).is_err(), "feature case {case}");
    }
}
