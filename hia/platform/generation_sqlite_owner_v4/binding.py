"""Exact inherited control bodies and original existing-schema policy binding."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
ROOT = HIA.parent
EXPECTED = {
    "schema": "trnm.hia.generation-owner-configured-bindings.v4",
    "held_entry": {
        "source": "platform/generation_sqlite_held_snapshot_v3/snapshot.hepta",
        "entry": "f0",
        "delegate": "platform/generation_sqlite_owner_v4/held_binding.hepta",
        "function": "gcf_held_step",
        "body_sha256": "9ce22c95ae994fb8f130fe4a1a28926e12d4a8ce9ba4d5b73181c3ad28500a4f",
    },
    "carrier_source": "platform/generation_sqlite_owner_v3/carrier.c",
    "carrier_sha256": "a090fca859aa2b7970dd3016a2ed9f422a1ebe57bc7adf3586117d13d2f4e203",
    "original_generation_source": "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs",
    "original_generation_sha256": "05f0896425d3495124758396c3513d52949f29550e84eef7fe9d6790715c2257",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(value, reason):
    if not value:
        raise ValueError(reason)


def policy_queries(original):
    text = original.decode()
    def value(name):
        [literal] = re.findall(r"const " + name + r': &str = ("[^\n]*");', text)
        return json.loads(literal)
    [app] = re.findall(r"const APP: i64 = (0x[0-9a-fA-F_]+);", text)
    application = int(app.replace("_", ""), 16)
    def quoted(value):
        return "'" + value.replace("'", "''") + "'"
    schema = (
        f"SELECT CASE WHEN (SELECT application_id FROM pragma_application_id)={application} "
        "AND (SELECT user_version FROM pragma_user_version)=2 AND "
        "(SELECT sql FROM sqlite_master WHERE type='table' AND name='native_generation_meta_v2')="
        + quoted(value("META")) + " AND "
        "(SELECT sql FROM sqlite_master WHERE type='table' AND name='native_generation_events_v2')="
        + quoted(value("EVENTS")) + " AND "
        "(SELECT count(*) FROM sqlite_master WHERE name NOT GLOB 'sqlite_*')=2 THEN 1 ELSE 0 END")
    return [b"PRAGMA synchronous=FULL", b"PRAGMA synchronous", b"PRAGMA busy_timeout",
            b"PRAGMA trusted_schema", schema.encode(), b"PRAGMA journal_mode=WAL"]


def bind_sources():
    metadata = HERE / "binding.json"
    need(json.loads(metadata.read_bytes()) == EXPECTED, "Configured profile binding inventory changed")
    row = EXPECTED["held_entry"]
    source, delegate = HIA / row["source"], HIA / row["delegate"]
    carrier, modified = HIA / EXPECTED["carrier_source"], HERE / "carrier.c"
    original = ROOT / EXPECTED["original_generation_source"]
    native = HERE / "snapshot.hepta"
    paths = (metadata, source, delegate, carrier, modified, original, native, Path(__file__).resolve())
    need(all(not path.is_symlink() for path in paths), "Linked configured profile source")
    inputs = {path: path.read_bytes() for path in paths}
    bodies = list(re.finditer(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", inputs[source]))
    need(len(bodies) == 1, "Held entry is missing or ambiguous")
    body = bodies[0].group()
    need(sha(body) == row["body_sha256"], "Held entry body changed")
    header = b"hia-asm.v1 hepta.hia.program.v8 trnm_generation_owner_configured_binding_v4\n"
    need(inputs[delegate] == header + body.replace(b"fn f0(", b"fn gcf_held_step(", 1),
         "Configured delegate changed its inherited body")
    need(sha(inputs[carrier]) == EXPECTED["carrier_sha256"], "Inherited mechanical carrier changed")
    admitted = inputs[carrier].replace(b"trnm_generation_sqlite_owner_v3", b"trnm_generation_sqlite_owner_v4")
    before = b"if (action == 1) return op == 2 || op == 8 || op == 15;"
    after = b"if (action == 1) return op == 2 || op == 4 || op == 8 || op == 15;"
    need(admitted.count(before) == 1, "Ambiguous inherited opcode allowlist")
    need(inputs[modified] == admitted.replace(before, after, 1),
         "Configured carrier changed more than its export and busy-timeout transport")
    need(sha(inputs[original]) == EXPECTED["original_generation_sha256"], "Original generation source changed")
    queries = policy_queries(inputs[original])
    for index, wanted in enumerate(queries):
        matches = list(re.finditer(rb"(?ms)^fn gcf_sql_" + str(index).encode() + rb"\(.*?^end\n", inputs[native]))
        need(len(matches) == 1, "Policy SQL declaration differs")
        declaration = matches[0].group()
        [size] = re.findall(rb'length:u64 = const\(\) \{"value":([0-9]+)\}', declaration)
        words = re.findall(rb'word([0-9]+):u64 = const\(\) \{"value":([0-9]+)\}', declaration)
        need([int(offset) for offset, _ in words] == list(range(0, len(wanted), 8)), "Policy SQL word order differs")
        encoded = b"".join(int(value).to_bytes(8, "little") for _, value in words)
        need(int(size) == len(wanted) and encoded[:len(wanted)] == wanted
             and not any(encoded[len(wanted):]), "Policy SQL differs from original schema/configuration")
    return inputs
