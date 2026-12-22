"""Invert only the exact ordinary diagnostic formatter selection.

The resulting complete main must equal the previously admitted retry main.
The retry reader then independently recovers its older complete historical pin.
No current wrapper, caller, or neighboring source change becomes an oracle.
"""
from hashlib import sha256

from hia.tests.worker_active_error_truncate_original import (
    FORMATTER, declaration, original_functions,
)

RETRY_MAIN_SHA256 = "8e9804a49445841eb21018956eccf5a05ef6888126aaca609feb5005d3a864f0"
RETAINED_MARKER = b"fn truncate_for_error_original("
PREFIX = b"fn truncate_for_error("
REGION_BYTES = 746
REGION_SHA256 = "1927172951083a6ceff112a688d6aed986c5870e5f5b3752a372f64e7ccfa9cf"
TEST_MODULE = b"#[cfg(test)]\nmod tests_error_truncate;\n\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def recover_retry_worker_main(raw):
    from hia.tests.worker_retry_main_original import recover_transition_worker_main
    raw = recover_transition_worker_main(raw)
    if b"fn resolve_u32_original(" in raw or b"fn resolve_u64_original(" in raw:
        from hia.tests.worker_numeric_config_main_original import recover_clock_worker_main
        raw = recover_clock_worker_main(raw)
    if b"pub(crate) fn now_ms_original()" in raw:
        from hia.tests.worker_clock_main_original import recover_previous_worker_main
        raw = recover_previous_worker_main(raw)
    try:
        name, _ = original_functions(raw)
    except AssertionError as error:
        raise ValueError("Retained Worker diagnostic declarations differ") from error
    if sha256(raw).hexdigest() == RETRY_MAIN_SHA256:
        require(name == "truncate_for_error", "Prior Worker diagnostic name differs")
        return raw
    require(name == "truncate_for_error_original", "Retained Worker diagnostic name is missing")
    original = declaration(raw, name)
    require(raw.count(PREFIX) == 1 and raw.count(RETAINED_MARKER) == 1
            and raw.count(original) == 1, "Worker diagnostic selection boundary is ambiguous")
    start, end = raw.index(PREFIX), raw.index(original) + len(original)
    region = raw[start:end]
    require(len(region) == REGION_BYTES and sha256(region).hexdigest() == REGION_SHA256,
            "Worker diagnostic selection region differs")
    canonical = original.replace(RETAINED_MARKER, PREFIX, 1)
    require(sha256(canonical).hexdigest() == FORMATTER,
            "Recovered Worker diagnostic declaration differs")
    raw = raw[:start] + canonical + raw[end:]
    require(raw.count(TEST_MODULE) == 1, "Worker diagnostic test-module boundary differs")
    raw = raw.replace(TEST_MODULE, b"", 1)
    require(sha256(raw).hexdigest() == RETRY_MAIN_SHA256,
            "Recovered complete prior Worker main differs")
    original_functions(raw)
    return raw
