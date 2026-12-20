"""Read exact original workflow bytes after explicit consumer-helper renames.

The original full-file identity and declaration identities remain unchanged.
Only the three stated cfg attributes, two original-helper signature spellings,
exact marked dispatch insertion, and appended selected tests are separated from
the retained original. The
current complete consumer is independently bound by the static source manifest.
"""
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = "trillionnium/crates/trnm-worker-agent/src/workflow_ops.rs"
ORIGINAL_SHA256 = "4f77f09be956af006e3d240297b34dabdf2a0a5131f22c72bc0e2bfb47cda2e5"
MARKER = b"\n// BEGIN SELECTED WORKFLOW TEMPLATE CONSUMER V1\n"
SELECTED_TEST_BYTES = 3106
SELECTED_TEST_SHA256 = "6b1b4333f51dcd57ea440e2cefb147cb8b427b68aa443ee36ec7563475c5e697"
DISPATCH_START = b"// BEGIN SELECTED WORKFLOW TEMPLATE DISPATCH V1\n"
DISPATCH_END = b"// END SELECTED WORKFLOW TEMPLATE DISPATCH V1\n\n"
DISPATCH_SHA256 = "ccef054779439a6f51e84fba6451e19497ac67b27c0c8ea5333544b2cd88a406"
CFG = b"#[cfg(any(not(worker_decisions_hia), test))]\n"
FUNCTIONS = {
    b"fn command_shell_token(": "9bf3f57a59ec67e9f804631887bcf842a38fd68ce5313e9832a82df9c14f776d",
    b"pub(crate) fn commit_template(": "c8359d8e650e0b326adff9b6a6ffde944af9f527d2835fac640c6818763c7c6c",
    b"pub(crate) fn reveal_template(": "55cea84f506ef07d88d096372d6c6c54d12057ddcd63601880b66bf65f38cfed",
}


def require(value, message):
    if not value:
        raise ValueError(message)


def original_workflow_bytes(raw):
    if sha256(raw).hexdigest() != ORIGINAL_SHA256:
        require(raw.count(MARKER) == 1, "Selected workflow marker is absent or duplicated")
        retained, selected = raw.split(MARKER)
        require(selected.startswith(b"#[cfg(all(test, worker_decisions_hia))]\nmod native_workflow_template_tests {"),
                "Selected workflow tests are absent")
        require(len(selected) == SELECTED_TEST_BYTES
                and sha256(selected).hexdigest() == SELECTED_TEST_SHA256,
                "Selected workflow tests differ")
        require(raw.count(DISPATCH_START) == raw.count(DISPATCH_END) == 1,
                "Selected workflow dispatch boundary differs")
        prefix, dispatch_tail = retained.split(DISPATCH_START)
        dispatch, suffix = dispatch_tail.split(DISPATCH_END)
        require(sha256(dispatch).hexdigest() == DISPATCH_SHA256
                and suffix.startswith(b"#[cfg(test)]\nmod tests {"),
                "Selected workflow dispatch bytes or placement differ")
        retained = prefix + suffix
        mappings = (
            (CFG + b"fn command_shell_token(", b"fn command_shell_token("),
            (CFG + b"pub(crate) fn commit_template_original(", b"pub(crate) fn commit_template("),
            (CFG + b"pub(crate) fn reveal_template_original(", b"pub(crate) fn reveal_template("),
        )
        for old, new in mappings:
            require(retained.count(old) == 1, "Original workflow helper boundary differs")
            retained = retained.replace(old, new, 1)
        # Rustfmt wraps the longer retained helper names. Admit only these two
        # exact signature spellings; all original body and other file bytes
        # still have to match the unchanged full-file hash below.
        for old, new in (
            (b"pub(crate) fn commit_template(\n    task_id: u64,\n    worker: &str,\n    commit_hash: &str,\n    nonce: u64,\n) -> String {",
             b"pub(crate) fn commit_template(task_id: u64, worker: &str, commit_hash: &str, nonce: u64) -> String {"),
            (b"pub(crate) fn reveal_template(\n    task_id: u64,\n    result_hash: &str,\n    salt_hex: &str,\n) -> String {",
             b"pub(crate) fn reveal_template(task_id: u64, result_hash: &str, salt_hex: &str) -> String {"),
        ):
            if old in retained:
                require(retained.count(old) == 1, "Ambiguous retained workflow signature")
                retained = retained.replace(old, new, 1)
        raw = retained
    require(sha256(raw).hexdigest() == ORIGINAL_SHA256, "Retained original workflow file differs")
    for marker, expected in FUNCTIONS.items():
        require(raw.count(marker) == 1, "Original workflow declaration is ambiguous")
        start = raw.index(marker)
        end = raw.index(b"\n}", start) + 2
        require(sha256(raw[start:end]).hexdigest() == expected, "Original workflow declaration differs")
    return raw


def read_original_workflow(path=None):
    path = ROOT / WORKFLOW if path is None else Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original workflow source is missing or aliased")
    return original_workflow_bytes(path.read_bytes())


def read_original_input(root, relative):
    path = Path(root) / relative
    if str(relative) == WORKFLOW:
        return read_original_workflow(path)
    if str(relative) == "trillionnium/crates/trnm-worker-agent/src/main.rs":
        from hia.tests.worker_retry_main_original import read_original_main
        return read_original_main(path)
    return path.read_bytes()


def original_workflow_binding(root=ROOT):
    path = Path(root) / WORKFLOW
    read_original_workflow(path)
    return {
        "retained_file_sha256": ORIGINAL_SHA256,
        "active_file_sha256": sha256(path.read_bytes()).hexdigest(),
        "reader_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "declarations": {marker.decode(): digest for marker, digest in FUNCTIONS.items()},
    }
