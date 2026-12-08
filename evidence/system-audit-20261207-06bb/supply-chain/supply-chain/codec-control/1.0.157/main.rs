
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use std::io::{self, BufRead};
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AuthSession {
    pub network: String,
    pub parameters: String,
    pub genesis: String,
    pub profile: String,
    pub peer: String,
    pub server: String,
    pub session: String,
    pub generation: u64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AuthenticatedResponse {
    pub schema: String,
    pub session: AuthSession,
    pub replay_nonce: u64,
    pub request_digest: String,
    pub terminal: bool,
    pub ok: bool,
    pub value: Value,
    pub signature: String,
}

#[derive(Serialize)]
struct ResponseAuthority<'a> {
    schema: &'static str,
    session: &'a AuthSession,
    replay_nonce: u64,
    request_digest: &'a str,
    terminal: bool,
    ok: bool,
    value: &'a Value,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Account {
    pub balance: u64,
    pub nonce: u64,
}


#[derive(Deserialize)]
struct Case { label: String, raw: String }
fn emit(label: &str, operation: &str, canonical: bool, bytes: &[u8]) {
    let encoded: String = bytes.iter().map(|b| format!("{b:02x}")).collect();
    println!("{label}\t{operation}\t{canonical}\t{encoded}");
}
fn session() -> AuthSession {
    AuthSession { network: "01".repeat(32), parameters: "02".repeat(32),
        genesis: "03".repeat(32), profile: "04".repeat(32), peer: "05".repeat(32),
        server: "06".repeat(32), session: "07".repeat(32), generation: 1 }
}
fn main() {
    for line in io::stdin().lock().lines() {
        let case: Case = serde_json::from_str(&line.unwrap()).unwrap();
        match serde_json::from_str::<Value>(&case.raw) {
            Err(error) => emit(&case.label, "parse_error", false, error.to_string().as_bytes()),
            Ok(value) => {
                let bytes = serde_json::to_vec(&value).unwrap();
                emit(&case.label, "value", bytes == case.raw.as_bytes(), &bytes);
                emit(&case.label, "display", false, value.to_string().as_bytes());
                emit(&case.label, "pretty", false, format!("{value:#}").as_bytes());
                let decoded: Value = serde_json::from_value(value.clone()).unwrap();
                emit(&case.label, "from_value_value", false, &serde_json::to_vec(&decoded).unwrap());
                let wrapped = Value::Object(serde_json::Map::from_iter([
                    ("balance".to_owned(), value.clone()), ("nonce".to_owned(), Value::from(0_u64))]));
                match Account::deserialize(&wrapped) {
                    Ok(account) => emit(&case.label, "account", true, &serde_json::to_vec(&account).unwrap()),
                    Err(_) => emit(&case.label, "account", false, b"rejected"),
                }
                let state = BTreeMap::from([("ordinary:payload".to_owned(), value.clone())]);
                emit(&case.label, "state", false, &serde_json::to_vec(&state).unwrap());
                let auth = session();
                let request_digest = "08".repeat(32);
                let authority = ResponseAuthority { schema: "trnm-authenticated-response-v1",
                    session: &auth, replay_nonce: 1, request_digest: &request_digest,
                    terminal: true, ok: true, value: &value };
                emit(&case.label, "response_preimage", false, &serde_json::to_vec(&authority).unwrap());
                // Only the codec is observed. This fixed placeholder is not a valid
                // signature and no cryptographic verification is claimed here.
                let envelope = AuthenticatedResponse { schema: "trnm-authenticated-response-v1".into(),
                    session: auth, replay_nonce: 1, request_digest,
                    terminal: true, ok: true, value, signature: "codec-only-not-a-signature".into() };
                let wire = serde_json::to_vec(&envelope).unwrap();
                let decoded: AuthenticatedResponse = serde_json::from_slice(&wire).unwrap();
                emit(&case.label, "typed_envelope_roundtrip", true, &serde_json::to_vec(&decoded).unwrap());
            }
        }
    }
}
