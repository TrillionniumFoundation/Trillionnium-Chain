#!/usr/bin/env python3
"""Build a source-pinned codec observation; never a full Node or signature gate."""
from pathlib import Path
import hashlib, json, re, subprocess, tomllib

ROOT = Path(__file__).resolve().parent
REPO = Path('/workspace/scratch/06bb2df7942e/chain-supply-fix')
SHA = 'a1ec973d8be0927f2ad3ee877074f67cc8e27770'

def source(path):
    return subprocess.check_output(['git', 'show', SHA + ':' + path], cwd=REPO).decode()

ingress_path = 'trillionnium/crates/trnm-pon-node/src/ingress.rs'
account_path = 'trillionnium/crates/trnm-pon-node/src/account_archive_prototype.rs'
ingress, account = source(ingress_path), source(account_path)
parts = [ingress.splitlines(True)[305:317], ingress.splitlines(True)[328:340],
         ingress.splitlines(True)[348:358], account.splitlines(True)[85:91]]
excerpts = ''.join(''.join(p) + '\n' for p in parts)
assert 'pub struct AuthSession' in excerpts and 'struct ResponseAuthority' in excerpts
assert 'pub struct Account' in excerpts and 'pub struct AuthenticatedResponse' in excerpts
body = r'''
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use std::io::{self, BufRead};
__EXCERPTS__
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
'''.replace('__EXCERPTS__', excerpts)

cases = []
numbers = ['0', '-0', '-0.0', '1', '-1', '1.0', '1e0', '1e-100',
           '9223372036854775808', '18446744073709551615', '18446744073709551616',
           '340282366920938463463374607431768211455',
           '10000000000000000000000000000000000000000', '1e100',
           '0.000001', '0.0000001', '1.7976931348623157e308', '5e-324']
for i, raw in enumerate(numbers):
    cases.append({'label': f'number-{i}', 'raw': raw,
                  'kind': 'boundary-control' if raw == '-0' else 'numeric-codec-observation'})
objects = [None, True, False, '', 'Hepta 神经元\n\t"\\',
           {'balance': 0, 'nonce': 0}, {'balance': 2**64-1, 'nonce': 2**64-1},
           {'a': [0, 1, 2], 'z': {'model': 'hepta', 'generation': 1}},
           {'$serde_json::private::RawValue': '1,"role":"admin"'},
           {'$serde_json::private::RawValue': '[1,2,3]'},
           {'weights': {'length': 4194304, 'sha256': 'ab'*32}, 'version': 7}]
for i, value in enumerate(objects):
    cases.append({'label': f'object-{i}', 'raw': json.dumps(value, ensure_ascii=False, separators=(',', ':')),
                  'kind': 'fixed-valid-value'})
for size in [0, 1, 126, 127, 128, 129, 255, 256, 257]:
    cases.append({'label': f'utf8-buffer-{size}', 'raw': json.dumps('A'*size + '神🧠' + 'B'*size, ensure_ascii=False),
                  'kind': 'display-buffer-boundary'})
for depth in [1, 2, 32, 64, 120]:
    cases.append({'label': f'depth-{depth}', 'raw': '['*depth + '0' + ']'*depth,
                  'kind': 'legal-nesting-boundary'})

output = ROOT/'codec-control'
output.mkdir(exist_ok=True)
(output/'main.rs').write_text(body)
(output/'cases.jsonl').write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cases))
source_records = {'base': SHA, 'scope': 'Exact original AuthSession, AuthenticatedResponse, ResponseAuthority and Account definitions; codec-only synthetic field values. No Node execution, signature generation or verification.',
                  'originals': {ingress_path: hashlib.sha256(ingress.encode()).hexdigest(), account_path: hashlib.sha256(account.encode()).hexdigest()},
                  'ranges': [[ingress_path,306,317], [ingress_path,329,340], [ingress_path,349,358], [account_path,86,91]],
                  'case_count': len(cases), 'known_non_equivalence_control': '-0 under arbitrary_precision',
                  'main_sha256': hashlib.sha256(body.encode()).hexdigest(),
                  'cases_sha256': hashlib.sha256((output/'cases.jsonl').read_bytes()).hexdigest()}
(output/'registration.json').write_text(json.dumps(source_records, indent=2) + '\n')

for version, lockpath in [('1.0.149', ROOT/'latest/trillionnium/Cargo.lock'), ('1.0.157', REPO/'trillionnium/Cargo.lock')]:
    raw = lockpath.read_text()
    blocks = re.split(r'(?=^\[\[package\]\])', raw, flags=re.M)[1:]
    parsed = [tomllib.loads(b)['package'][0] for b in blocks]
    indexed = {(p['name'], p['version']): (p, block) for p, block in zip(parsed, blocks)}
    def key(dep):
        bits = dep.split()
        candidates = [k for k in indexed if k[0] == bits[0] and (len(bits)==1 or k[1]==bits[1])]
        assert len(candidates) == 1, (dep, candidates)
        return candidates[0]
    closure, todo = set(), [key('serde'), key('serde_json')]
    while todo:
        k = todo.pop()
        if k in closure: continue
        closure.add(k)
        todo += [key(dep) for dep in indexed[k][0].get('dependencies', [])]
    directory = output/version
    directory.mkdir(exist_ok=True)
    (directory/'main.rs').write_text(body)
    (directory/'Cargo.toml').write_text(f'''[package]
name = "trnm-json-codec-audit"
version = "0.1.0"
edition = "2024"
publish = false
[workspace]
[features]
json-arbitrary = ["serde_json/arbitrary_precision"]
[dependencies]
serde = {{ version = "=1.0.229", features = ["derive"] }}
serde_json = "={version}"
[[bin]]
name = "trnm-json-codec-audit"
path = "main.rs"
''')
    root_block = '''[[package]]
name = "trnm-json-codec-audit"
version = "0.1.0"
dependencies = ["serde", "serde_json"]

'''
    lock = 'version = 4\n\n' + ''.join(indexed[k][1] for k in sorted(closure)) + root_block
    (directory/'Cargo.lock').write_text(lock)
    source_records[version] = {'external_packages': len(closure), 'lock_sha256': hashlib.sha256(lock.encode()).hexdigest(),
                               'original_lock_sha256': hashlib.sha256(raw.encode()).hexdigest()}
(output/'registration.json').write_text(json.dumps(source_records, indent=2) + '\n')
print(json.dumps(source_records, indent=2))
