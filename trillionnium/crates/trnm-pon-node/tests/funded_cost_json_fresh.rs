//! Development-only independent funded COST JSON framing and private-file input controls.
//! Extracted from d64c2dc9 + sibling 4681cbe1; no replay, historical data, or payment.
use serde_json::{json, Map, Number, Value};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet};
use std::fs::{self, OpenOptions};
use std::io::Read;
#[cfg(unix)]
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::Path;
const MAX_JSON: usize = 4 * 1024 * 1024;
const MAX_TOTAL: usize = 128 * 1024 * 1024;
type Checked<T> = Result<T, String>;

fn need(ok: bool, code: &str) -> Checked<()> {
    if ok {
        Ok(())
    } else {
        Err(code.to_owned())
    }
}
fn sha(raw: &[u8]) -> String {
    hex::encode(Sha256::digest(raw))
}
fn uint(value: &Value) -> Checked<u64> {
    value
        .as_u64()
        .ok_or_else(|| "OWNED_COST_INTEGER".to_owned())
}
fn parse(raw: &[u8]) -> Checked<Value> {
    let mut parser = StrictJson { raw, position: 0 };
    let value = parser.value(0)?;
    parser.space();
    need(parser.position == raw.len(), "OWNED_COST_JSON")?;
    Ok(value)
}

// Frame actual JSON containers before decoding scalars. Under serde_json's
// workspace-unified arbitrary_precision feature, deserialize_any reports some
// numeric tokens through a private map visitor. Treating that callback as a
// real object hides nonfinite numbers; treating a matching object key as a
// number would let supplied JSON objects impersonate numeric COST fields.
struct StrictJson<'a> {
    raw: &'a [u8],
    position: usize,
}
impl StrictJson<'_> {
    fn space(&mut self) {
        while self
            .raw
            .get(self.position)
            .is_some_and(|byte| b" \t\r\n".contains(byte))
        {
            self.position += 1;
        }
    }
    fn take(&mut self, byte: u8) -> Checked<()> {
        self.space();
        need(
            self.raw.get(self.position) == Some(&byte),
            "OWNED_COST_JSON",
        )?;
        self.position += 1;
        Ok(())
    }
    fn string(&mut self) -> Checked<String> {
        self.space();
        let end = string_end(self.raw, self.position).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        let text = serde_json::from_slice(&self.raw[self.position..end])
            .map_err(|_| "OWNED_COST_JSON".to_owned())?;
        self.position = end;
        Ok(text)
    }
    fn number(&mut self) -> Checked<Value> {
        let start = self.position;
        while self
            .raw
            .get(self.position)
            .is_some_and(|byte| !b" \t\r\n,]}".contains(byte))
        {
            self.position += 1;
        }
        let token = &self.raw[start..self.position];
        // Number owns the original JSON numeric grammar. This invocation sees
        // only a literal numeric token, never a caller-supplied object.
        let grammar: Number =
            serde_json::from_slice(token).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        need(grammar.as_f64().is_some(), "OWNED_COST_JSON")?;
        let text = std::str::from_utf8(token).map_err(|_| "OWNED_COST_JSON".to_owned())?;
        if let Ok(value) = text.parse::<u64>() {
            return Ok(Value::Number(value.into()));
        }
        if text != "-0" {
            if let Ok(value) = text.parse::<i64>() {
                return Ok(Value::Number(value.into()));
            }
        }
        // Decimal/exponent tokens and negative zero must remain non-integer
        // values, so uint cannot accept them after Cargo feature unification.
        let value = text
            .parse::<f64>()
            .map_err(|_| "OWNED_COST_JSON".to_owned())?;
        Number::from_f64(value)
            .map(Value::Number)
            .ok_or_else(|| "OWNED_COST_JSON".to_owned())
    }
    fn value(&mut self, depth: usize) -> Checked<Value> {
        self.space();
        match self.raw.get(self.position) {
            Some(b'"') => self.string().map(Value::String),
            Some(b'{') => {
                // Retain serde_json's original maximum of 127 nested containers.
                need(depth < 127, "OWNED_COST_JSON")?;
                self.position += 1;
                let mut values = Map::new();
                self.space();
                if self.raw.get(self.position) == Some(&b'}') {
                    self.position += 1;
                    return Ok(Value::Object(values));
                }
                loop {
                    need(values.len() < 8192, "OWNED_COST_JSON")?;
                    let key = self.string()?;
                    need(!values.contains_key(&key), "OWNED_COST_JSON")?;
                    self.take(b':')?;
                    values.insert(key, self.value(depth + 1)?);
                    self.space();
                    if self.raw.get(self.position) == Some(&b'}') {
                        self.position += 1;
                        return Ok(Value::Object(values));
                    }
                    self.take(b',')?;
                }
            }
            Some(b'[') => {
                need(depth < 127, "OWNED_COST_JSON")?;
                self.position += 1;
                let mut values = Vec::new();
                self.space();
                if self.raw.get(self.position) == Some(&b']') {
                    self.position += 1;
                    return Ok(Value::Array(values));
                }
                loop {
                    need(values.len() < 65_536, "OWNED_COST_JSON")?;
                    values.push(self.value(depth + 1)?);
                    self.space();
                    if self.raw.get(self.position) == Some(&b']') {
                        self.position += 1;
                        return Ok(Value::Array(values));
                    }
                    self.take(b',')?;
                }
            }
            Some(b'-' | b'0'..=b'9') => self.number(),
            _ => {
                for (literal, value) in [
                    (b"true".as_slice(), Value::Bool(true)),
                    (b"false".as_slice(), Value::Bool(false)),
                    (b"null".as_slice(), Value::Null),
                ] {
                    if self.raw[self.position..].starts_with(literal) {
                        self.position += literal.len();
                        return Ok(value);
                    }
                }
                Err("OWNED_COST_JSON".to_owned())
            }
        }
    }
}

// Extract an already strictly parsed top-level value without reformatting its
// float spelling. Existing Python policy hashes cover those exact canonical
// bytes; no binary64-to-decimal equivalence or new JSON numeric domain is assumed.
fn whitespace(raw: &[u8], cursor: &mut usize) {
    while *cursor < raw.len() && raw[*cursor].is_ascii_whitespace() {
        *cursor += 1;
    }
}
fn string_end(raw: &[u8], start: usize) -> Checked<usize> {
    need(raw.get(start) == Some(&b'"'), "OWNED_COST_JSON_SPAN")?;
    let mut i = start + 1;
    while i < raw.len() {
        match raw[i] {
            b'"' => return Ok(i + 1),
            b'\\' => i += 2,
            _ => i += 1,
        }
    }
    Err("OWNED_COST_JSON_SPAN".to_owned())
}
fn value_end(raw: &[u8], start: usize) -> Checked<usize> {
    match raw.get(start) {
        Some(b'"') => string_end(raw, start),
        Some(b'{') | Some(b'[') => {
            let mut depth = 1usize;
            let mut i = start + 1;
            while i < raw.len() {
                match raw[i] {
                    b'"' => {
                        i = string_end(raw, i)?;
                        continue;
                    }
                    b'{' | b'[' => depth += 1,
                    b'}' | b']' => {
                        depth -= 1;
                        if depth == 0 {
                            return Ok(i + 1);
                        }
                    }
                    _ => {}
                }
                i += 1;
            }
            Err("OWNED_COST_JSON_SPAN".to_owned())
        }
        Some(_) => {
            let mut i = start;
            while i < raw.len() && !raw[i].is_ascii_whitespace() && !b",}]".contains(&raw[i]) {
                i += 1;
            }
            need(i > start, "OWNED_COST_JSON_SPAN")?;
            Ok(i)
        }
        None => Err("OWNED_COST_JSON_SPAN".to_owned()),
    }
}
fn member<'a>(raw: &'a [u8], name: &str) -> Checked<&'a [u8]> {
    let mut i = 0;
    whitespace(raw, &mut i);
    need(raw.get(i) == Some(&b'{'), "OWNED_COST_JSON_SPAN")?;
    i += 1;
    loop {
        whitespace(raw, &mut i);
        let end = string_end(raw, i)?;
        let key: String =
            serde_json::from_slice(&raw[i..end]).map_err(|_| "OWNED_COST_JSON_SPAN".to_owned())?;
        i = end;
        whitespace(raw, &mut i);
        need(raw.get(i) == Some(&b':'), "OWNED_COST_JSON_SPAN")?;
        i += 1;
        whitespace(raw, &mut i);
        let start = i;
        i = value_end(raw, i)?;
        if key == name {
            return Ok(&raw[start..i]);
        }
        whitespace(raw, &mut i);
        need(raw.get(i) == Some(&b','), "OWNED_COST_JSON_MEMBER")?;
        i += 1;
    }
}

struct Inputs {
    root: std::path::PathBuf,
    total: usize,
    pins: BTreeMap<String, String>,
}
impl Inputs {
    fn read(&mut self, relative: &str, limit: usize, empty: bool) -> Checked<Vec<u8>> {
        let relative_path = Path::new(relative);
        need(
            !relative_path.is_absolute()
                && relative_path
                    .components()
                    .all(|c| matches!(c, std::path::Component::Normal(_))),
            "OWNED_COST_PATH",
        )?;
        let mut path = self.root.clone();
        for component in relative_path.components() {
            path.push(component.as_os_str());
            let meta = fs::symlink_metadata(&path).map_err(|_| "OWNED_COST_FILE".to_owned())?;
            need(!meta.file_type().is_symlink(), "OWNED_COST_FILE")?;
        }
        let mut options = OpenOptions::new();
        options.read(true);
        #[cfg(unix)]
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC);
        #[cfg(not(unix))]
        return Err("OWNED_COST_UNSUPPORTED_FILE_PROFILE".to_owned());
        let mut file = options
            .open(&path)
            .map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let before = file.metadata().map_err(|_| "OWNED_COST_FILE".to_owned())?;
        need(
            before.is_file() && (empty || before.len() > 0) && before.len() <= limit as u64,
            "OWNED_COST_FILE_LIMIT",
        )?;
        #[cfg(unix)]
        need(before.nlink() == 1, "OWNED_COST_FILE")?;
        let mut raw = Vec::new();
        file.by_ref()
            .take(limit as u64 + 1)
            .read_to_end(&mut raw)
            .map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let after = file.metadata().map_err(|_| "OWNED_COST_FILE".to_owned())?;
        let named = fs::symlink_metadata(&path).map_err(|_| "OWNED_COST_FILE".to_owned())?;
        need(
            raw.len() as u64 == before.len() && raw.len() <= limit && named.is_file(),
            "OWNED_COST_FILE_CHANGED",
        )?;
        #[cfg(unix)]
        {
            let identity = |m: &fs::Metadata| {
                (
                    m.dev(),
                    m.ino(),
                    m.len(),
                    m.mtime(),
                    m.mtime_nsec(),
                    m.ctime(),
                    m.ctime_nsec(),
                    m.nlink(),
                )
            };
            need(
                identity(&before) == identity(&after) && identity(&before) == identity(&named),
                "OWNED_COST_FILE_CHANGED",
            )?;
        }
        self.total = self
            .total
            .checked_add(raw.len())
            .ok_or("OWNED_COST_TOTAL")?;
        need(self.total <= MAX_TOTAL, "OWNED_COST_TOTAL")?;
        self.pins.insert(relative.to_owned(), sha(&raw));
        Ok(raw)
    }
    fn json(&mut self, name: &str, limit: usize) -> Checked<(Vec<u8>, Value)> {
        let raw = self.read(name, limit, false)?;
        let value = parse(&raw)?;
        Ok((raw, value))
    }
}

#[test]
fn strict_json_and_integer_control_refuse_ambiguous_costs() {
    for raw in [
        br#"{"x":1,"x":2}"#.as_slice(),
        br#"{"a":{"x":1,"x":2}}"#,
        br#"{"x":NaN}"#,
        br#"{"x":1e999}"#,
    ] {
        assert!(
            parse(raw).is_err(),
            "accepted {:?}",
            String::from_utf8_lossy(raw)
        );
    }
    for value in [json!(true), json!(-1), json!(1.0), json!("1")] {
        assert!(uint(&value).is_err());
    }
    assert_eq!(uint(&json!(u64::MAX)).unwrap(), u64::MAX);
}

#[test]
fn strict_numeric_tokens_keep_their_types_with_unified_features() {
    for raw in [b"1.0".as_slice(), b"1e0", b"-0", b"0.0", b"-0.0"] {
        let value = parse(raw).unwrap();
        assert!(value.is_number(), "numeric token became an object: {raw:?}");
        assert!(
            uint(&value).is_err(),
            "non-unsigned token became a cost: {raw:?}"
        );
    }
    for (raw, expected) in [(b"0".as_slice(), 0), (b"18446744073709551615", u64::MAX)] {
        assert_eq!(uint(&parse(raw).unwrap()).unwrap(), expected);
    }
    for raw in [
        b"18446744073709551616".as_slice(),
        b"-1",
        b"-9223372036854775809",
    ] {
        assert!(
            uint(&parse(raw).unwrap()).is_err(),
            "out-of-range cost: {raw:?}"
        );
    }
    assert_eq!(parse(b"1e-07").unwrap().as_f64(), Some(1e-7));
}

#[test]
fn strict_numeric_private_objects_and_strings_cannot_impersonate_costs() {
    for raw in [
        br#"{"$serde_json::private::Number":"1"}"#.as_slice(),
        br#"{"$serde_json::private::Number":"1e999"}"#,
        br#"{"$serde_json::private::Number":"1","ordinary":2}"#,
    ] {
        let value = parse(raw).unwrap();
        assert!(value.is_object());
        assert!(uint(&value).is_err());
    }
    let value = parse(br#"{"quoted":"1e999","array":["-Infinity",1.25]}"#).unwrap();
    assert_eq!(value["quoted"].as_str(), Some("1e999"));
    assert_eq!(value["array"][0].as_str(), Some("-Infinity"));
    assert_eq!(value["array"][1].as_f64(), Some(1.25));
    assert!(uint(&value["quoted"]).is_err());
}

#[test]
fn strict_numeric_overflow_and_framing_are_refused_at_every_depth() {
    for raw in [
        b"1e999".as_slice(),
        b"-1e999",
        b"[0,{\"x\":1e999}]",
        br#"{"x":1,"\u0078":2}"#,
        br#"{"a":[{"x":1,"x":2}]}"#,
        b"[1,]",
        b"{\"x\":1,}",
        b"{\"x\":1]",
        b"01",
        b"-",
        b"true false",
        b"1true",
        b"1.2.3",
        b"\x0b0",
        b"0\x0c",
        br#""\ud800""#,
        b"\"\xff\"",
    ] {
        assert!(parse(raw).is_err(), "accepted malformed JSON: {raw:?}");
    }
    assert!(parse("9".repeat(400).as_bytes()).is_err());
}

#[test]
fn strict_json_retains_original_container_and_input_bounds() {
    let array = |count| format!("[{}]", vec!["0"; count].join(","));
    assert_eq!(
        parse(array(65_536).as_bytes())
            .unwrap()
            .as_array()
            .unwrap()
            .len(),
        65_536
    );
    assert!(parse(array(65_537).as_bytes()).is_err());
    let object = |count| {
        format!(
            "{{{}}}",
            (0..count)
                .map(|i| format!("\"k{i}\":0"))
                .collect::<Vec<_>>()
                .join(",")
        )
    };
    assert_eq!(
        parse(object(8192).as_bytes())
            .unwrap()
            .as_object()
            .unwrap()
            .len(),
        8192
    );
    assert!(parse(object(8193).as_bytes()).is_err());
    let nested = |count| format!("{}0{}", "[".repeat(count), "]".repeat(count));
    assert!(parse(nested(127).as_bytes()).is_ok());
    assert!(parse(nested(128).as_bytes()).is_err());
    // File limits belong to Inputs::read: FROZEN and PAIRED_INPUT retain their
    // original 16 MiB allowance, while ordinary COST JSON remains at 4 MiB.
    let root = tempfile::tempdir().unwrap();
    let bytes = format!("{}0", " ".repeat(MAX_JSON));
    fs::write(root.path().join("FROZEN.json"), bytes).unwrap();
    let mut inputs = Inputs {
        root: root.path().to_owned(),
        total: 0,
        pins: BTreeMap::new(),
    };
    assert_eq!(
        inputs.read("FROZEN.json", MAX_JSON, false).unwrap_err(),
        "OWNED_COST_FILE_LIMIT"
    );
    let raw = inputs.read("FROZEN.json", 16 * 1024 * 1024, false).unwrap();
    assert_eq!(parse(&raw).unwrap(), json!(0));
}
#[test]
fn raw_policy_member_keeps_original_float_and_escaped_string_bytes() {
    let raw = br#"{"first":{"quoted":"\"}"},"policy":{"t":1e-07,"x":[1,{"k":"v"}]},"z":0}"#;
    parse(raw).unwrap();
    assert_eq!(
        member(raw, "policy").unwrap(),
        br#"{"t":1e-07,"x":[1,{"k":"v"}]}"#
    );
    assert!(member(raw, "missing").is_err());
}
#[test]
fn wire_numbers_keep_scalar_types_and_reject_overflow() {
    for raw in [b"0".as_slice(), b"1", b"18446744073709551615"] {
        let value = parse(raw).unwrap();
        assert!(value.is_number());
        assert_eq!(uint(&value).unwrap().to_string().as_bytes(), raw);
    }
    for raw in [
        b"1.0".as_slice(),
        b"1e0",
        b"-0",
        b"-1",
        b"18446744073709551616",
        b"true",
        br#""1""#,
    ] {
        assert!(uint(&parse(raw).unwrap()).is_err(), "{raw:?}");
    }
    let nested = parse(br#"{"policy":{"cleanup":1e-3},"values":[1.5,-2.5,0]}"#).unwrap();
    assert_eq!(nested["policy"]["cleanup"].as_f64(), Some(0.001));
    assert_eq!(nested["values"][0].as_f64(), Some(1.5));
    assert_eq!(nested["values"][1].as_f64(), Some(-2.5));
    for raw in [
        b"1e999".as_slice(),
        b"-1e999",
        br#"{"x":[1e999]}"#,
        br#"{"x":-1e999}"#,
    ] {
        assert!(parse(raw).is_err(), "{raw:?}");
    }
}

#[test]
fn numeric_marker_objects_never_become_cost_scalars() {
    for raw in [
        br#"{"$serde_json::private::Number":"1"}"#.as_slice(),
        br#"{"\u0024serde_json::private::Number":"1"}"#,
    ] {
        let value = parse(raw).unwrap();
        assert!(value.is_object());
        assert_eq!(value["$serde_json::private::Number"], "1");
        assert!(uint(&value).is_err());
    }
    let raw = br#"{"cpu_ns":{"$serde_json::private::Number":"1"},"nested":[{"$serde_json::private::Number":"1e999"}]}"#;
    let value = parse(raw).unwrap();
    assert!(uint(&value["cpu_ns"]).is_err());
    assert!(value["nested"][0].is_object());
    assert_eq!(value["nested"][0]["$serde_json::private::Number"], "1e999");
}

#[test]
fn wire_json_framing_keeps_duplicate_depth_and_collection_limits() {
    for raw in [
        br#"{"x":1,"\u0078":2}"#.as_slice(),
        br#"{"a":[{"x":1,"x":2}]}"#,
        b"00",
        b"+1",
        b"1.",
        b"1e",
        b"truefalse",
        b"[1,]",
        br#"{"x":1,}"#,
        b"[1",
        b"[}",
        b"null null",
        b"\x0b1",
        b"1\x0c",
        b"\"\\uD800\"",
    ] {
        assert!(parse(raw).is_err(), "{raw:?}");
    }
    let depth = format!("{}0{}", "[".repeat(128), "]".repeat(128));
    assert!(parse(depth.as_bytes()).is_err());
    let legal = format!("[{}0]", "0,".repeat(65_535));
    assert_eq!(
        parse(legal.as_bytes()).unwrap().as_array().unwrap().len(),
        65_536
    );
    let too_many = format!("[{}0]", "0,".repeat(65_536));
    assert!(parse(too_many.as_bytes()).is_err());
    let members = (0..8192)
        .map(|i| format!("\"{i}\":0"))
        .collect::<Vec<_>>()
        .join(",");
    assert_eq!(
        parse(format!("{{{members}}}").as_bytes())
            .unwrap()
            .as_object()
            .unwrap()
            .len(),
        8192
    );
    assert!(parse(format!("{{{members},\"extra\":0}}").as_bytes()).is_err());
}

// Independent supplied wait4 wire relation; does not authenticate kernel observations.
fn object(value: &Value) -> Checked<&Map<String, Value>> {
    value
        .as_object()
        .ok_or_else(|| "OWNED_COST_OBJECT".to_owned())
}
fn string(value: &Value) -> Checked<&str> {
    value.as_str().ok_or_else(|| "OWNED_COST_STRING".to_owned())
}
fn fields(value: &Value, expected: &str) -> Checked<()> {
    let actual: BTreeSet<&str> = object(value)?.keys().map(String::as_str).collect();
    let expected: BTreeSet<&str> = expected.split_whitespace().collect();
    need(actual == expected, "OWNED_COST_FIELDS")
}
fn bounded(value: &Value, low: u64, high: u64) -> Checked<u64> {
    let number = uint(value)?;
    need((low..=high).contains(&number), "OWNED_COST_RANGE")?;
    Ok(number)
}
fn raw_wait4_layout() -> Value {
    json!({
        "c_int_bytes":4,"c_long_bytes":8,"pointer_bytes":8,"timeval_bytes":16,"rusage_bytes":144,
        "timeval_offsets":{"tv_sec":0,"tv_usec":8},
        "rusage_offsets":{"ru_utime":0,"ru_stime":16,"ru_maxrss":32,"ru_ixrss":40,"ru_idrss":48,
            "ru_isrss":56,"ru_minflt":64,"ru_majflt":72,"ru_nswap":80,"ru_inblock":88,"ru_oublock":96,
            "ru_msgsnd":104,"ru_msgrcv":112,"ru_nsignals":120,"ru_nvcsw":128,"ru_nivcsw":136}
    })
}
fn raw_wait4_abi(value: &Value) -> Checked<()> {
    fields(
        value,
        "schema system machine byteorder glibc_version layout",
    )?;
    need(
        value["schema"] == "trnm-linux-glibc-lp64-rusage-v1"
            && value["system"] == "linux"
            && value["machine"] == "x86_64"
            && value["byteorder"] == "little"
            && value["layout"] == raw_wait4_layout(),
        "OWNED_COST_RAW_TIMEVAL_ABI",
    )?;
    let version = string(&value["glibc_version"])?;
    let parts: Vec<_> = version.split('.').collect();
    need(
        (2..=3).contains(&parts.len())
            && parts.iter().all(|part| {
                !part.is_empty()
                    && part.len() <= 3
                    && part.as_bytes().iter().all(u8::is_ascii_digit)
            }),
        "OWNED_COST_RAW_TIMEVAL_ABI",
    )?;
    for item in object(&value["layout"])?.values() {
        if item.is_object() {
            for integer in object(item)?.values() {
                uint(integer)?;
            }
        } else {
            uint(item)?;
        }
    }
    Ok(())
}
fn completed_raw_wait4_cpu(
    value: &Value,
    abi: &Value,
    collector_pid: u64,
    started: u64,
    completed: u64,
) -> Checked<u64> {
    fields(value, "schema abi requested_pid returned_pid options status observed_monotonic_ns user system rusage_wire_hex")?;
    raw_wait4_abi(&value["abi"])?;
    need(
        value["schema"] == "trnm-owned-caller-wait4-timeval-v1"
            && value["abi"] == *abi
            && bounded(&value["requested_pid"], 1, i32::MAX as u64)? == collector_pid
            && uint(&value["returned_pid"])? == collector_pid
            && uint(&value["options"])? == 1
            && uint(&value["status"])? == 0,
        "OWNED_COST_RAW_TIMEVAL_OWNERSHIP",
    )?;
    let observed = uint(&value["observed_monotonic_ns"])?;
    need(
        started <= observed && observed <= completed,
        "OWNED_COST_RAW_TIMEVAL_CLOCK",
    )?;
    let wire = string(&value["rusage_wire_hex"])?;
    need(
        wire.len() == 288
            && wire
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)),
        "OWNED_COST_RAW_TIMEVAL_WIRE",
    )?;
    let raw = hex::decode(wire).map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
    let mut total = 0_u64;
    for (name, offset) in [("user", 0_usize), ("system", 16_usize)] {
        fields(&value[name], "seconds microseconds")?;
        let seconds = uint(&value[name]["seconds"])?;
        let microseconds = uint(&value[name]["microseconds"])?;
        need(
            microseconds < 1_000_000,
            "OWNED_COST_RAW_TIMEVAL_NORMALIZATION",
        )?;
        let seconds_bytes: [u8; 8] = raw[offset..offset + 8]
            .try_into()
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let microseconds_bytes: [u8; 8] = raw[offset + 8..offset + 16]
            .try_into()
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let supplied_seconds = u64::try_from(i64::from_le_bytes(seconds_bytes))
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        let supplied_microseconds = u64::try_from(i64::from_le_bytes(microseconds_bytes))
            .map_err(|_| "OWNED_COST_RAW_TIMEVAL_WIRE".to_owned())?;
        need(
            seconds == supplied_seconds && microseconds == supplied_microseconds,
            "OWNED_COST_RAW_TIMEVAL_WIRE",
        )?;
        let part = seconds
            .checked_mul(1_000_000_000)
            .and_then(|ns| {
                microseconds
                    .checked_mul(1_000)
                    .and_then(|us| ns.checked_add(us))
            })
            .ok_or("OWNED_COST_RAW_TIMEVAL_OVERFLOW")?;
        total = total
            .checked_add(part)
            .ok_or("OWNED_COST_RAW_TIMEVAL_OVERFLOW")?;
    }
    // This verifies supplied bytes. It does not authenticate the libc/kernel
    // observation. The collector's already-inclusive child rows are not added.
    Ok(total)
}

#[test]
fn raw_timeval_integer_math_refuses_malformed_and_coordinated_counters() {
    let abi = json!({"schema":"trnm-linux-glibc-lp64-rusage-v1","system":"linux",
        "machine":"x86_64","byteorder":"little","glibc_version":"2.35","layout":raw_wait4_layout()});
    let record = |values: [i64; 4]| {
        let mut wire = vec![0_u8; 144];
        for (index, number) in values.iter().enumerate() {
            wire[index * 8..index * 8 + 8].copy_from_slice(&number.to_le_bytes());
        }
        json!({"schema":"trnm-owned-caller-wait4-timeval-v1","abi":abi.clone(),
            "requested_pid":123,"returned_pid":123,"options":1,"status":0,
            "observed_monotonic_ns":15,"rusage_wire_hex":hex::encode(wire),
            "user":{"seconds":values[0],"microseconds":values[1]},
            "system":{"seconds":values[2],"microseconds":values[3]}})
    };
    let good = record([2, 3, 1, 4]);
    assert_eq!(
        completed_raw_wait4_cpu(&good, &abi, 123, 10, 20).unwrap(),
        3_000_007_000
    );
    assert_eq!(
        completed_raw_wait4_cpu(&record([0, 0, 0, 0]), &abi, 123, 10, 20).unwrap(),
        0
    );
    for (field, replacement) in [
        ("seconds", json!(true)),
        ("seconds", json!(2.0)),
        ("seconds", json!(-1)),
        ("microseconds", json!(1_000_000)),
        ("microseconds", json!("3")),
    ] {
        let mut bad = good.clone();
        bad["user"][field] = replacement;
        assert!(completed_raw_wait4_cpu(&bad, &abi, 123, 10, 20).is_err());
    }
    for (field, replacement) in [
        ("returned_pid", json!(124)),
        ("options", json!(0)),
        ("status", json!(1)),
        ("observed_monotonic_ns", json!(21)),
        ("rusage_wire_hex", json!("00")),
    ] {
        let mut bad = good.clone();
        bad[field] = replacement;
        assert!(completed_raw_wait4_cpu(&bad, &abi, 123, 10, 20).is_err());
    }
    let mut changed_number = good.clone();
    changed_number["user"]["microseconds"] = json!(4);
    assert!(completed_raw_wait4_cpu(&changed_number, &abi, 123, 10, 20).is_err());
    let mut changed_wire = good.clone();
    changed_wire["rusage_wire_hex"] = record([2, 4, 1, 4])["rusage_wire_hex"].clone();
    assert!(completed_raw_wait4_cpu(&changed_wire, &abi, 123, 10, 20).is_err());
    for values in [
        [i64::MAX, 0, 0, 0],
        [18_446_744_073, 0, 1, 0],
        [0, 1_000_000, 0, 0],
        [-1, 0, 0, 0],
    ] {
        assert!(completed_raw_wait4_cpu(&record(values), &abi, 123, 10, 20).is_err());
    }
    let mut wrong_abi = abi.clone();
    wrong_abi["layout"]["c_long_bytes"] = json!(4);
    assert!(completed_raw_wait4_cpu(&good, &wrong_abi, 123, 10, 20).is_err());
    let mut wrong_nested = good.clone();
    wrong_nested["abi"]["layout"]["timeval_offsets"]["tv_usec"] = json!(8.0);
    assert!(completed_raw_wait4_cpu(&wrong_nested, &abi, 123, 10, 20).is_err());
    // Coordinated high-level statements cannot alter the original supplied raw sum.
    let forged_all_counters = 3_000_008_000_u64;
    assert_ne!(
        completed_raw_wait4_cpu(&good, &abi, 123, 10, 20).unwrap(),
        forged_all_counters
    );
}

#[test]
fn fresh_file_json_preserves_exact_bytes_and_refuses_ambiguous_input() {
    let root = tempfile::tempdir().unwrap();
    let raw = br#"{"integer":1,"float":1e0,"text":"fresh-only"}"#;
    fs::write(root.path().join("fresh.json"), raw).unwrap();
    fs::write(root.path().join("duplicate.json"), br#"{"x":1,"x":2}"#).unwrap();
    let mut inputs = Inputs {
        root: root.path().to_owned(),
        total: 0,
        pins: BTreeMap::new(),
    };
    let (actual, parsed) = inputs.json("fresh.json", MAX_JSON).unwrap();
    assert_eq!(actual, raw);
    assert_eq!(inputs.pins["fresh.json"], sha(raw));
    assert_eq!(uint(&parsed["integer"]).unwrap(), 1);
    assert!(uint(&parsed["float"]).is_err());
    assert!(inputs.json("duplicate.json", MAX_JSON).is_err());
    assert!(inputs.json("../fresh.json", MAX_JSON).is_err());
}
