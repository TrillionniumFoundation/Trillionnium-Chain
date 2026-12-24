"""Invert only the exact eighth clock dispatch to the complete admitted main.

This outer projection returns 285748d9... verbatim. The existing diagnostic and
retry projections must still independently reach 8e9804... and 479ab60....
"""
from hashlib import sha256
from pathlib import Path
import re

PREVIOUS_MAIN_SHA256 = "285748d9e78721ce93c5111d8419dd37c6d7b894fe3c1aa64eb22f637de27ea9"
NOW_MS_SHA256 = "51e3cd4aa82c750f98dee2f37147a0fc847fcd5adc76c26a2f4cbfd419883805"
RETAINED_MARKER = b"pub(crate) fn now_ms_original()"
PREFIX = b"pub(crate) fn now_ms()"
TEST_MODULE = b"#[cfg(test)]\nmod tests_clock;\n\n"
ORIGINAL_HEADER = b'use anyhow::{anyhow, Result};\nuse clap::Parser;\nuse serde::{Deserialize, Serialize};\nuse sha2::{Digest, Sha256};\n#[cfg(test)]\nuse std::collections::BTreeMap;\nuse std::{\n    collections::HashSet,\n    env, fs,\n    path::{Path, PathBuf},\n    process::Output,\n    thread,\n    time::{Duration, SystemTime, UNIX_EPOCH},\n};\n'
SELECTED_HEADER = b'use anyhow::{anyhow, Result};\nuse clap::Parser;\nuse serde::{Deserialize, Serialize};\nuse sha2::{Digest, Sha256};\n#[cfg(test)]\nuse std::collections::BTreeMap;\n#[cfg(any(not(worker_decisions_hia), test))]\nuse std::time::{SystemTime, UNIX_EPOCH};\nuse std::{\n    collections::HashSet,\n    env, fs,\n    path::{Path, PathBuf},\n    process::Output,\n    thread,\n    time::Duration,\n};\n'
REGION_BYTES = 415
REGION_SHA256 = 'ad603d230fe747bac04b1f4ece943a7c8bbdc0e923cf237a35075b95cf457631'


def require(value, message):
    if not value:
        raise ValueError(message)


def declaration(raw, name):
    signature = ("pub(crate) fn " + name + "()").encode()
    rows = re.findall(rb"^" + re.escape(signature) + rb".*?^\}\n", raw,
                      re.MULTILINE | re.DOTALL)
    require(len(rows) == 1 and raw.count(signature) == 1,
            "Retained Worker clock declaration is absent or duplicated")
    return rows[0]


def recover_previous_worker_main(raw):
    from hia.tests.worker_retry_main_original import recover_transition_worker_main
    raw = recover_transition_worker_main(raw)
    if sha256(raw).hexdigest() == PREVIOUS_MAIN_SHA256:
        require(sha256(declaration(raw, "now_ms")).hexdigest() == NOW_MS_SHA256,
                "Previous Worker clock declaration differs")
        return raw
    original = declaration(raw, "now_ms_original")
    canonical = original.replace(RETAINED_MARKER, PREFIX, 1)
    require(sha256(canonical).hexdigest() == NOW_MS_SHA256,
            "Retained Worker clock declaration differs")
    require(raw.count(PREFIX) == 1 and raw.count(original) == 1,
            "Worker clock selection boundary is ambiguous")
    start, end = raw.index(PREFIX), raw.index(original) + len(original)
    region = raw[start:end]
    require(len(region) == REGION_BYTES and sha256(region).hexdigest() == REGION_SHA256,
            "Worker clock selection region differs")
    raw = raw[:start] + canonical + raw[end:]
    require(raw.startswith(SELECTED_HEADER), "Worker clock selected import header differs")
    raw = ORIGINAL_HEADER + raw[len(SELECTED_HEADER):]
    require(raw.count(TEST_MODULE) == 1, "Worker clock test-module boundary differs")
    raw = raw.replace(TEST_MODULE, b"", 1)
    require(sha256(raw).hexdigest() == PREVIOUS_MAIN_SHA256,
            "Recovered complete prior Worker main differs")
    return raw


def binding():
    return {"prior_complete_main_sha256": PREVIOUS_MAIN_SHA256,
            "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "retained_clock_sha256": NOW_MS_SHA256,
            "region_sha256": REGION_SHA256,
            "selected_header_sha256": sha256(SELECTED_HEADER).hexdigest(),
            "test_module_sha256": sha256(TEST_MODULE).hexdigest()}
