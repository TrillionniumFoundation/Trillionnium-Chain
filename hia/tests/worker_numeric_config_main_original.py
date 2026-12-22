"""Invert only the exact ninth numeric dispatch to the complete eighth main.

All eight retained declarations keep their historical hashes. Only the two
resolver declaration names change. No wrapper body is admitted as an oracle.
The result is the exact 921e3c... clock main; older projections remain separate.
"""
from hashlib import sha256
from pathlib import Path

from hia.tests.worker_numeric_config_original import canonical_declarations

CLOCK_MAIN_SHA256 = "921e3c287ee0a18a49e3c4e3e9864b122f8931dd5a63557294d637a24a83819f"
PREFIX = b"// BEGIN retained numeric configuration and selected dispatch v2\n"
SUFFIX = b"// END retained numeric configuration and selected dispatch v2\n\n"
REGION_BYTES = 2681
REGION_SHA256 = "47540443d14c894cfa828e7593987fbc25b95ae08b282264d09146dd2572469a"
ORIGINAL_REGION_BYTES = 1429
ORIGINAL_REGION_SHA256 = "c513a3d4aefb99aaf89c1e8fce75f9792cf1c5d9fb57bd03d4434c51cc0500b3"
ORDER = ("trim_config_numeric_value", "normalize_config_numeric_value",
         "parse_u32_with_min", "parse_u64_with_min", "resolve_u32", "resolve_u64")
TEST_MODULE = b"#[cfg(test)]\nmod tests_numeric_config;\n\n"


def require(value, message):
    if not value:
        raise ValueError(message)


def recover_clock_worker_main(raw):
    from hia.tests.worker_retry_main_original import recover_transition_worker_main
    raw = recover_transition_worker_main(raw)
    functions = canonical_declarations(raw)
    if sha256(raw).hexdigest() == CLOCK_MAIN_SHA256:
        return raw
    require(raw.count(PREFIX) == raw.count(SUFFIX) == 1,
            "Worker numeric selection boundary is absent or duplicated")
    start, end = raw.index(PREFIX), raw.index(SUFFIX) + len(SUFFIX)
    region = raw[start:end]
    require(len(region) == REGION_BYTES and sha256(region).hexdigest() == REGION_SHA256,
            "Worker numeric selection region differs")
    canonical = b"\n\n".join(functions[name] for name in ORDER) + b"\n\n"
    require(len(canonical) == ORIGINAL_REGION_BYTES
            and sha256(canonical).hexdigest() == ORIGINAL_REGION_SHA256,
            "Recovered original numeric region differs")
    raw = raw[:start] + canonical + raw[end:]
    require(raw.count(TEST_MODULE) == 1, "Worker numeric test-module boundary differs")
    raw = raw.replace(TEST_MODULE, b"", 1)
    require(sha256(raw).hexdigest() == CLOCK_MAIN_SHA256,
            "Recovered complete prior Worker main differs")
    canonical_declarations(raw)
    return raw


def binding():
    return {"prior_complete_main_sha256": CLOCK_MAIN_SHA256,
            "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "region_sha256": REGION_SHA256,
            "original_region_sha256": ORIGINAL_REGION_SHA256,
            "test_module_sha256": sha256(TEST_MODULE).hexdigest()}
