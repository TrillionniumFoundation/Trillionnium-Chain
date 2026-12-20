"""Recover the exact frozen Worker main after the explicit retry selection.

This reader never promotes a selected wrapper to an original. It accepts only
the unchanged historical main or the four precise retry regions and test-module
declaration described below. Every retained declaration is checked before
recovery, and the recovered complete file must equal the historical hash.
"""
from hashlib import sha256
from pathlib import Path
import re

from hia.tests.worker_active_retry_original import FROZEN_FUNCTIONS, active_functions

ROOT = Path(__file__).resolve().parents[2]
MAIN = "trillionnium/crates/trnm-worker-agent/src/main.rs"
ORIGINAL_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
TEST_MODULE = b"#[cfg(all(test, unix))]\nmod tests_adapter_retry;\n\n"
REGIONS = {
    'backoff_delay_ms': (b'#[cfg(any(worker_decisions_hia, test))]\nfn backoff_delay_ms(', 711, '2c1c8efba55722cb893efee4f828b7e704e3a36315a3af237a32625e7540d287'),
    'exp_backoff_delay_ms': (b'#[cfg(test)]\nfn exp_backoff_delay_ms(', 280, '9d78b24346d0b85c0a10b22809329c49071ccecbfed3479ecf2643393500513f'),
    'run_adapter_with_retry_inner': (b'#[cfg(not(worker_decisions_hia))]\nfn run_adapter_with_retry_inner<F, S>(', 3749, '73e554bdb523ead7f88b959035e362dc46ac7b1fe26b08240cf1d82f5557c67a'),
    'run_llm_adapter_with_retry_inner': (b'#[cfg(not(worker_decisions_hia))]\nfn run_llm_adapter_with_retry_inner<F, S>(', 2981, 'b75333555a606c2dfe5837b14eb427d5f83cee77e2c89fa620ede6c09bab07d1'),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def recover_original_worker_main(raw):
    if b"fn resolve_u32_original(" in raw or b"fn resolve_u64_original(" in raw:
        from hia.tests.worker_numeric_config_main_original import recover_clock_worker_main
        raw = recover_clock_worker_main(raw)
    if b"pub(crate) fn now_ms_original()" in raw:
        from hia.tests.worker_clock_main_original import recover_previous_worker_main
        raw = recover_previous_worker_main(raw)
    if b"fn truncate_for_error_original(" in raw:
        from hia.tests.worker_error_truncate_main_original import recover_retry_worker_main
        raw = recover_retry_worker_main(raw)
    try:
        functions = active_functions(raw)
    except AssertionError as error:
        raise ValueError("Retained Worker retry declarations differ") from error
    if sha256(raw).hexdigest() != ORIGINAL_SHA256:
        for name, (prefix, length, expected) in REGIONS.items():
            original = functions[name]
            require(original.startswith(("fn " + name + "_original").encode()),
                    "Incomplete retained Worker retry names")
            require(raw.count(prefix) == 1 and raw.count(original) == 1,
                    "Worker retry selection boundary is ambiguous")
            start = raw.index(prefix)
            end = raw.index(original) + len(original)
            selected = raw[start:end]
            require(len(selected) == length and sha256(selected).hexdigest() == expected,
                    "Worker retry selection region differs: " + name)
            canonical = original
            for sibling in FROZEN_FUNCTIONS:
                canonical = re.sub(rb"\b" + sibling.encode() + rb"_original(?=[(<])",
                                   sibling.encode(), canonical)
            require(sha256(canonical).hexdigest() == FROZEN_FUNCTIONS[name],
                    "Recovered Worker retry declaration differs")
            raw = raw[:start] + canonical + raw[end:]
        require(raw.count(TEST_MODULE) == 1, "Worker retry test-module boundary differs")
        raw = raw.replace(TEST_MODULE, b"", 1)
    require(sha256(raw).hexdigest() == ORIGINAL_SHA256,
            "Recovered complete original Worker main differs")
    active_functions(raw)
    return raw


def read_original_main(path=None):
    path = ROOT / MAIN if path is None else Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original Worker main is missing or aliased")
    return recover_original_worker_main(path.read_bytes())


def read_original_input(root, relative):
    path = Path(root) / relative
    return read_original_main(path) if str(relative) == MAIN else path.read_bytes()


def original_main_binding(root=ROOT):
    path = Path(root) / MAIN
    read_original_main(path)
    guard = Path(__file__).with_name("worker_active_retry_original.py")
    binding = {"retained_file_sha256": ORIGINAL_SHA256,
            "active_file_sha256": sha256(path.read_bytes()).hexdigest(),
            "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "declaration_guard_sha256": sha256(guard.read_bytes()).hexdigest(),
            "declarations": dict(FROZEN_FUNCTIONS)}
    if b"fn truncate_for_error_original(" in path.read_bytes():
        from hia.tests import worker_error_truncate_main_original as truncate
        source_guard = Path(truncate.__file__).with_name("worker_active_error_truncate_original.py")
        binding["diagnostic_inverse"] = {
            "prior_complete_main_sha256": truncate.RETRY_MAIN_SHA256,
            "reader_sha256": sha256(Path(truncate.__file__).read_bytes()).hexdigest(),
            "declaration_guard_sha256": sha256(source_guard.read_bytes()).hexdigest(),
            "region_sha256": truncate.REGION_SHA256,
        }
    if b"pub(crate) fn now_ms_original()" in path.read_bytes():
        from hia.tests import worker_clock_main_original as clock
        binding["clock_inverse"] = clock.binding()
    if b"fn resolve_u32_original(" in path.read_bytes():
        from hia.tests import worker_numeric_config_original as numeric
        binding["numeric_inverse"] = numeric.binding(root)
    return binding
