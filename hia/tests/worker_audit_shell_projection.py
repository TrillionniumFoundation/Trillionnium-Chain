"""Strict active Worker shell projection to exact fourteenth audit parent.

A previously qualified source is never accepted as active. Only the exact
selected source identities and exact edit inverse can yield old bytes.
Historical suites execute in an isolated, fully owned temporary source view.
"""
from hashlib import sha256
from pathlib import Path
import tempfile
import types

from hia.tests import worker_shell_integration_inverse as leaf_integration

ROOT = Path(__file__).resolve().parents[2]
CAPSULE = "hia/tests/worker_audit_fourteenth_parent_original.py"
CAPSULE_IDENTITY = (92921, 'ecf8f70cbbeaae04ed3b54fe74c180c650fb29231e672ebfd9ac0501e5794855')
ROWS = {'trillionnium/crates/trnm-worker-agent/src/main.rs': ((79113, '367f9330ab8e2459a712ef98f978bcb132fe12c4098d2f2768ffa4824b679ee3'), (78851, '047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c')), 'trillionnium/crates/trnm-worker-agent/src/command_runtime_parse.rs': ((1271, '1e71661e37996bec208bedf9c538ff657e109295cc326e0a2d19ddf5a9ab018d'), (1009, '53152cd5e0592a07eafb05bde85a2772f0c6ab3172973f865c868ed392b41306')), 'trillionnium/crates/trnm-worker-agent/src/llm_runtime_exec.rs': ((3055, 'e2987844b9f91d8fdd279dc05e5a42111f75ed7abd7adbe82e572c8bf4d9efb1'), (2793, '072f3009ae60be221e19603e2e077f4d804b18560c088acccde1d7f77dddd1d2')), 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs': ((5993, '877116457eca81032cd965928353622da005e3ae617e2c06ebf0bd479f5fb78b'), (5567, 'c1414e769a4c6d2be7d573d78fa4dba4c0915cad08c77ad71329a158364b63c1'))}
EXTRA = {'trillionnium/crates/trnm-worker-task-state-boundary/src/shell_program.rs': (1678, '60879fcf46953df8448915d2cc421342320e7002af6b99d1eb09ce0ce4c3ac6e'), 'hia/src/worker_agent/shell_program_classification.hepta': (5672, '9d4be2a21b580ff3c386f588719dfb0329c17149007cd70841fd0df88885fd3f'), 'hia/tests/test_worker_shell_program.py': (6633, '9d030a4561f27a9c85fc09623d63f8a558dafe6a61165a758f008ef8a66498ec')}

EXTRA['hia/tests/worker_audit_shell_projection_before_journal.py'] = (6677, '54f7ed134256d7d2adc26dc1d422056373aa384b68aef38beaabd7b7bf1efb26')

EXTRA['hia/tests/worker_audit_shell_projection_before_byte_extent.py'] = (7267, 'cb7e6be4a8e5df72a2d537d34ec9ab0dc09f0157c2837f185399502979b0d598')

EXTRA['hia/tests/worker_audit_shell_projection_before_line_break_and_blank.py'] = (7880, '1248a275e4daf8a732edc460b15dfc5b810391159abe732b558f79727eb882d8')

EXTRA['hia/tests/worker_audit_shell_projection_before_read_framing.py'] = (8972, '65012729b73964f706fb77b1d815d6f01822b81cea429885c9817e933279967a')

CFG = b"#[cfg(any(not(worker_shell_program_hia), test))]\n"
DECLARATION = b"fn is_forbidden_shell_program("
OLD = b"    if is_forbidden_shell_program(&program) {"
NEW = (b"    #[cfg(not(worker_shell_program_hia))]\n"
       b"    let forbidden = is_forbidden_shell_program(&program);\n"
       b"    #[cfg(worker_shell_program_hia)]\n"
       b"    let forbidden = trnm_worker_task_state_boundary::shell_program::is_forbidden(program.as_bytes())?;\n"
       b"    if forbidden {")
READ_FRAMING_LIB_ADDITION = b'#[cfg(worker_journal_read_framing_hia)]\npub mod journal_read_framing;\n\n'
READ_FRAMING_LIB_PARENT = (5922, 'cee49e9d1f5b7c3af7e0abf66c7a706aa857d848f19b92d3cb860c722a1d1984')
BLANK_RECORD_LIB_ADDITION = b'#[cfg(worker_journal_blank_record_hia)]\npub mod journal_blank_record;\n\n'
BLANK_RECORD_LIB_PARENT = (5851, 'ad48c96095410ace4cd7072c2395dd16e9971a23395cfc7f4d7fcd9083980758')
LINE_BREAK_LIB_ADDITION = b'#[cfg(worker_journal_append_line_break_hia)]\npub mod journal_append_line_break;\n\n'
LINE_BREAK_LIB_PARENT = (5770, '88c080b93d3453dc3e0d5a925f24a7f8910943c885d26cb9beeddda898e9ca48')

BYTE_EXTENT_LIB_ADDITION = b'#[cfg(worker_journal_byte_extent_hia)]\npub mod journal_byte_extent;\n\n'
BYTE_EXTENT_LIB_PARENT = (5701, 'c1ac54de14ba28092009c92c784ea1224fed83fbdbc6d674795930d5f770992c')

JOURNAL_LIB_ADDITION = b'#[cfg(worker_journal_record_capacity_hia)]\npub mod journal_record_capacity;\n\n'
JOURNAL_LIB_PARENT = (5624, 'e9604ca2ba2c750fd2acf4625c8206802d81a7167304c538617663013089b522')

LIB_ADDITION = b"#[cfg(worker_shell_program_hia)]\npub mod shell_program;\n\n"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def identity(raw):
    return len(raw), sha256(raw).hexdigest()

def read_regular(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(p.is_symlink() for p in (path, *path.parents)),
            "Worker shell source missing or aliased: " + str(path))
    return path.read_bytes()

def inverse(name, raw):
    require(name in ROWS, "unknown Worker shell projection path")
    if name in leaf_integration.SOURCES:
        require(leaf_integration.identity(raw) == leaf_integration.contract()["sources"][name]["current"],
                "active Worker shell source identity differs: " + name)
        raw = leaf_integration.inverse(name, raw)
    active, parent = ROWS[name]
    require(identity(raw) == active, "active Worker shell source identity differs: " + name)
    if name.endswith("/lib.rs"):
        require(raw.count(READ_FRAMING_LIB_ADDITION) == 1, "read-framing module declaration differs")
        raw = raw.replace(READ_FRAMING_LIB_ADDITION, b"", 1)
        require(identity(raw) == READ_FRAMING_LIB_PARENT, "exact previous blank-record library differs")
        require(raw.count(BLANK_RECORD_LIB_ADDITION) == 1, "blank-record module declaration differs")
        raw = raw.replace(BLANK_RECORD_LIB_ADDITION, b"", 1)
        require(identity(raw) == BLANK_RECORD_LIB_PARENT, "exact line-break library differs")
        require(raw.count(LINE_BREAK_LIB_ADDITION) == 1, "line-break module declaration differs")
        raw = raw.replace(LINE_BREAK_LIB_ADDITION, b"", 1)
        require(identity(raw) == LINE_BREAK_LIB_PARENT, "exact prior byte-extent library differs")
        require(raw.count(BYTE_EXTENT_LIB_ADDITION) == 1, "byte-extent module declaration differs")
        raw = raw.replace(BYTE_EXTENT_LIB_ADDITION, b"", 1)
        require(identity(raw) == BYTE_EXTENT_LIB_PARENT, "exact preceding journal library differs")
        require(raw.count(JOURNAL_LIB_ADDITION) == 1, "journal module declaration differs")
        raw = raw.replace(JOURNAL_LIB_ADDITION, b"", 1)
        require(identity(raw) == JOURNAL_LIB_PARENT, "exact previous shell library differs")
        require(raw.count(LIB_ADDITION) == 1, "shell module declaration differs")
        old = raw.replace(LIB_ADDITION, b"", 1)
    else:
        declaration = (b"pub(crate) " if name.endswith("/command_runtime_parse.rs") else b"") + DECLARATION
        require(raw.count(CFG + declaration) == 1 and raw.count(NEW) == 1,
                "shell parser substitution differs")
        old = raw.replace(CFG + declaration, declaration, 1).replace(NEW, OLD, 1)
    require(identity(old) == parent, "recovered Worker shell parent identity differs: " + name)
    return old

def capture(root):
    root = Path(root)
    live = leaf_integration.capture(root)
    live.update({name: read_regular(root / name) for name in (*ROWS, *EXTRA, CAPSULE)})
    for name, expected in EXTRA.items():
        raw = (leaf_integration.inverse(name, live[name])
               if name in leaf_integration.SOURCES else live[name])
        require(identity(raw) == expected, "Worker shell support source differs: " + name)
    require(identity(live[CAPSULE]) == CAPSULE_IDENTITY, "fourteenth audit capsule identity differs")
    return live, {name: inverse(name, live[name]) for name in ROWS}

def write(root, relative, raw):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)

def historical_reader(root, raw):
    require(identity(raw) == CAPSULE_IDENTITY, "fourteenth reader capsule identity differs")
    file = root / "hia/tests/worker_audit_original.py"
    write(root, file.relative_to(root), raw)
    module = types.ModuleType("hia.tests.verified_fourteenth_private_original")
    module.__file__ = str(file)
    exec(compile(raw, str(file), "exec"), module.__dict__)
    require(module.ROOT == root, "fourteenth private reader root differs")
    return module

def binding(root=ROOT):
    root = Path(root)
    live, previous = capture(root)
    with tempfile.TemporaryDirectory(prefix="trnm-audit-shell-projection-") as name:
        fixture = Path(name)
        frozen = historical_reader(fixture, live[CAPSULE])
        support = (frozen.AUDIT, frozen.PATH_FORMAT_BOUNDARY, frozen.PATH_FORMAT_NATIVE,
                   frozen.QUERY_OFFSETS_BOUNDARY, frozen.QUERY_OFFSETS_NATIVE,
                   frozen.LOOKUP_BOUNDARY, frozen.LOOKUP_NATIVE,
                   frozen.INDEX_VALIDATION_BOUNDARY, frozen.INDEX_VALIDATION_NATIVE,
                   frozen.QUERY_BOUNDARY, frozen.PROVENANCE_BOUNDARY, frozen.PROVENANCE_NATIVE,
                   *(row[0] for row in frozen.QUERY_NATIVE_SOURCES))
        support_bytes = {relative: read_regular(root / relative) for relative in support}
        for relative, raw in {**support_bytes, **previous}.items():
            write(fixture, relative, raw)
        result = frozen.original_audit_binding(fixture)
        require(all(read_regular(fixture / relative) == value
                    for relative, value in {**support_bytes, **previous}.items()),
                "fourteenth fixture mutated while binding")
    require(capture(root) == (live, previous), "active Worker shell source changed during binding")
    require(all(read_regular(root / relative) == value for relative, value in support_bytes.items()),
            "active audit support changed during binding")
    result.update({
        "shell_program_projection_applied": True,
        "leaf_integration_projection_applied": True,
        "leaf_integration_predecessor_commit": leaf_integration.PREDECESSOR,
        "leaf_integration_contract_sha256": leaf_integration.CONTRACT_SHA256,
        "shell_program_active_sources": {name: {"bytes": size, "sha256": digest}
                                         for name, (size, digest) in ( (n, identity(live[n])) for n in ROWS )},
        "shell_program_parent_sources": {name: {"bytes": size, "sha256": digest}
                                         for name, (size, digest) in ( (n, ROWS[n][1]) for n in ROWS )},
    })
    return result
