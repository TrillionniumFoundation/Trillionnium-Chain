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
TRANSITION_PRIOR_MAIN_SHA256 = "2b0de21bfac0fe11ca3b20dd63f7d7ab10422d67bbd8483a6c8bc5908db8f8b7"
TRANSITION_PREFIX = b"#[cfg(worker_decisions_hia)]\nfn run_adapter_with_retry_inner<F, S>("
TRANSITION_CALL = b"trnm_worker_task_state_boundary::adapter_retry::transaction_transition("
TRANSITION_REGION_BYTES = 2250
TRANSITION_REGION_SHA256 = "e0d3697c5072b6914982ebda3202766038a64f9699c30b14954373f9f8390580"
TRANSITION_ORIGINAL_BYTES = 1685
TRANSITION_ORIGINAL_SHA256 = "f0710e29e70832f35da9a770c2d314f49c8fe11f4303b541d35870bac2015b5e"
TRANSITION_GATES = (
    (b"pub(crate) fn reputation_signal_from_delta(delta: i32) -> Option<ReputationSignal> {",
     b"#[cfg(any(not(worker_decisions_hia), test))]\npub(crate) fn reputation_signal_from_delta(delta: i32) -> Option<ReputationSignal> {"),
    (b"const RC_NONCE_REJECTED: i32 = 10;",
     b"#[cfg(any(not(worker_decisions_hia), test))]\nconst RC_NONCE_REJECTED: i32 = 10;"),
    (b"const RC_SLO_VIOLATION: i32 = 11;",
     b"#[cfg(any(not(worker_decisions_hia), test))]\nconst RC_SLO_VIOLATION: i32 = 11;"),
    (b"fn is_deterministic_rejection(rc: i32) -> bool {",
     b"#[cfg(any(not(worker_decisions_hia), test))]\nfn is_deterministic_rejection(rc: i32) -> bool {"),
    (b"#[cfg(any(worker_decisions_hia, test))]\nfn backoff_delay_ms(",
     b"#[cfg(test)]\nfn backoff_delay_ms("),
)
LLM_TRANSITION_PRIOR_MAIN_BYTES = 78376
LLM_TRANSITION_PRIOR_MAIN_SHA256 = "1cf2391fcb6c2d12d34b735d4724ce8eab61e71a6541f08158466e5e079e52bb"
LLM_TRANSITION_PREFIX = b"#[cfg(worker_decisions_hia)]\nfn run_llm_adapter_with_retry_inner<F, S>("
LLM_TRANSITION_CALL = b"trnm_worker_task_state_boundary::adapter_retry::llm_transition("
LLM_TRANSITION_REGION_BYTES = 1887
LLM_TRANSITION_REGION_SHA256 = "7e28ca87f80d7571ee8498b77bff7b1ed8cd39511782ce1bdf666456a9a5f902"
LLM_TRANSITION_PREVIOUS_BYTES = 1412
LLM_TRANSITION_PREVIOUS_SHA256 = "c5edf7720926078f314cbd6b69368596e2482f49f2c5700a04aa1ecc65765704"


def require(value, message):
    if not value:
        raise ValueError(message)


def _recover_shell_worker_main(raw):
    """Project only the exact integrated shell increment before old recovery."""
    if b"fn is_forbidden_shell_program_original(" not in raw:
        return raw
    path = ROOT / "hia/tests/worker_shell_program_integrated_original.py"
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Integrated shell recovery helper is missing or aliased")
    before = path.stat()
    body = path.read_bytes()
    after = path.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields)
            and len(body) == 2409
            and sha256(body).hexdigest() == "fb21b4462a63f39f6c4b6fb3fb8585825ec263422298472d0d20b4978c036849",
            "Integrated shell recovery helper differs")
    from hia.tests import worker_shell_program_integrated_original as shell
    require(Path(shell.__file__).resolve() == path,
            "Integrated shell recovery helper belongs to another checkout")
    return shell.recover_source(ROOT, MAIN, raw)


def recover_llm_transition_worker_main(raw):
    """Undo only the complete LLM transition and recover the frozen prior main.

    Reconstruct the preceding selected policy consumer from its independently
    frozen original, then verify both the old region and complete predecessor.
    All older readers and their historical source identities remain unchanged.
    """
    raw = _recover_shell_worker_main(raw)
    if LLM_TRANSITION_PREFIX not in raw:
        require(LLM_TRANSITION_CALL not in raw,
                "Worker LLM transition selection region differs")
        return raw
    require(raw.count(LLM_TRANSITION_PREFIX) == 1,
            "Worker LLM transition selection region differs")
    start = raw.index(LLM_TRANSITION_PREFIX)
    end = raw.index(b"\n}", start) + 2
    selected = raw[start:end]
    if (len(selected) == LLM_TRANSITION_PREVIOUS_BYTES
            and sha256(selected).hexdigest() == LLM_TRANSITION_PREVIOUS_SHA256):
        require(LLM_TRANSITION_CALL not in raw,
                "Worker LLM transition selection region differs")
        return raw
    require(len(selected) == LLM_TRANSITION_REGION_BYTES
            and sha256(selected).hexdigest() == LLM_TRANSITION_REGION_SHA256,
            "Worker LLM transition selection region differs")
    try:
        previous = active_functions(raw)["run_llm_adapter_with_retry_inner"]
    except AssertionError as error:
        raise ValueError("Retained Worker retry declarations differ") from error
    previous = b"#[cfg(worker_decisions_hia)]\n" + previous.replace(
        b"run_llm_adapter_with_retry_inner_original<", b"run_llm_adapter_with_retry_inner<", 1
    )
    original_decision = (
        b"let should_retry = err.kind == AdapterErrorKind::Retriable && attempt < max_retries;"
    )
    selected_decision = b"""let policy = trnm_worker_task_state_boundary::adapter_retry::policy(
                    backoff_ms,
                    attempt,
                    max_retries,
                    err.kind == AdapterErrorKind::Retriable,
                )
                .expect("selected native Worker retry policy refused its typed request");
                let should_retry = policy.should_retry;"""
    original_delay = b"let delay_ms = exp_backoff_delay_ms_original(backoff_ms, attempt);"
    require(previous.count(original_decision) == previous.count(original_delay) == 1,
            "Recovered prior Worker LLM policy declaration differs")
    previous = previous.replace(original_decision, selected_decision, 1).replace(
        original_delay, b"let delay_ms = policy.delay_ms;", 1)
    require(len(previous) == LLM_TRANSITION_PREVIOUS_BYTES
            and sha256(previous).hexdigest() == LLM_TRANSITION_PREVIOUS_SHA256,
            "Recovered prior Worker LLM policy declaration differs")
    raw = raw[:start] + previous + raw[end:]
    require(len(raw) == LLM_TRANSITION_PRIOR_MAIN_BYTES
            and sha256(raw).hexdigest() == LLM_TRANSITION_PRIOR_MAIN_SHA256,
            "Recovered complete prior Worker main differs: LLM transition")
    return raw


def recover_transition_worker_main(raw):
    """Undo only the exact complete transaction-transition consumer increment.

    The predecessor loop is recovered from the independently frozen original
    declaration using the same two identifier substitutions as its historical
    native-delay consumer. Both regions and the complete numeric predecessor
    remain fixed; no historical declaration or whole-file pin is replaced.
    """
    raw = recover_llm_transition_worker_main(raw)
    if TRANSITION_PREFIX not in raw:
        require(TRANSITION_CALL not in raw,
                "Worker retry selection region differs: transaction_transition")
        return raw
    require(raw.count(TRANSITION_PREFIX) == 1,
            "Worker retry selection region differs: transaction_transition")
    start = raw.index(TRANSITION_PREFIX)
    end = raw.index(b"\n}", start) + 2
    selected = raw[start:end]
    if (len(selected) == TRANSITION_ORIGINAL_BYTES
            and sha256(selected).hexdigest() == TRANSITION_ORIGINAL_SHA256):
        return raw
    require(len(selected) == TRANSITION_REGION_BYTES
            and sha256(selected).hexdigest() == TRANSITION_REGION_SHA256,
            "Worker retry selection region differs: transaction_transition")
    try:
        original = active_functions(raw)["run_adapter_with_retry_inner"]
    except AssertionError as error:
        raise ValueError("Retained Worker retry declarations differ") from error
    original = b"#[cfg(worker_decisions_hia)]\n" + original.replace(
        b"run_adapter_with_retry_inner_original<", b"run_adapter_with_retry_inner<", 1
    ).replace(b"backoff_delay_ms_original(", b"backoff_delay_ms(", 1)
    require(len(original) == TRANSITION_ORIGINAL_BYTES
            and sha256(original).hexdigest() == TRANSITION_ORIGINAL_SHA256,
            "Recovered Worker retry declaration differs")
    raw = raw[:start] + original + raw[end:]
    for previous, current in TRANSITION_GATES:
        require(raw.count(current) == 1,
                "Recovered complete prior Worker main differs: transition declaration gate")
        raw = raw.replace(current, previous, 1)
    require(sha256(raw).hexdigest() == TRANSITION_PRIOR_MAIN_SHA256,
            "Recovered complete prior Worker main differs: transaction transition")
    return raw


def recover_original_worker_main(raw):
    raw = recover_transition_worker_main(raw)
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
    if LLM_TRANSITION_CALL in path.read_bytes():
        binding["llm_attempt_transition_inverse"] = {
            "prior_complete_main_sha256": LLM_TRANSITION_PRIOR_MAIN_SHA256,
            "selected_region_sha256": LLM_TRANSITION_REGION_SHA256,
            "prior_region_sha256": LLM_TRANSITION_PREVIOUS_SHA256,
        }
    if TRANSITION_CALL in path.read_bytes():
        binding["transaction_transition_inverse"] = {
            "prior_complete_main_sha256": TRANSITION_PRIOR_MAIN_SHA256,
            "selected_region_sha256": TRANSITION_REGION_SHA256,
            "prior_region_sha256": TRANSITION_ORIGINAL_SHA256,
        }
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


# Strict shell inverse before the unchanged transaction/LLM/numeric readers.
_recover_fourteenth_transition_worker_main = recover_transition_worker_main

def recover_transition_worker_main(raw):
    from hia.tests import worker_audit_shell_projection as shell
    if b"worker_shell_program_hia" in raw:
        raw = shell.inverse(MAIN, raw)
    return _recover_fourteenth_transition_worker_main(raw)

_fourteenth_main_binding = original_main_binding

def original_main_binding(root=ROOT):
    from hia.tests import worker_audit_shell_projection as shell
    root = Path(root)
    live, previous = shell.capture(root)
    capsule = root / "hia/tests/worker_retry_main_fourteenth_parent_original.py"
    shell.require(shell.identity(shell.read_regular(capsule)) == (13790, 'ae78cbe709f200f4952b31b56310165ce34764f59f3e1b3419087bcbcb618e10'),
                  "fourteenth Worker retry reader capsule differs")
    result = _fourteenth_main_binding(root)
    shell.require(shell.capture(root) == (live, previous), "Worker shell source changed during main binding")
    result["shell_program_projection_applied"] = True
    result["shell_program_parent_main_sha256"] = shell.identity(previous[MAIN])[1]
    return result
