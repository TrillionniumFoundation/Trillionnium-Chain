"""Compile literal current-default declarations against the retained observer.

Both source objects are authenticated. Their nine operation declarations must
match exactly; the historical commit need not be an ancestor of this branch.
The ordinary source relation separately verifies the finite selection edits.
"""
from __future__ import annotations

import re

from hia.platform.worker_subreaper_consumer_v1 import oracle as historical
from . import source_contract as source

ROOT = source.ROOT
RELATIVE = historical.RELATIVE
NAMES = historical.NAMES
CHECK_CFG = historical.CHECK_CFG
TEMPLATE = "hia/platform/worker_subreaper_shared/rust_reference.rs"


def declarations(raw):
    patterns = {
        "maximum": rb"(?m)^        const MAX_PROC_BYTES: u64 = [^\n]+;\n",
        "installed": rb"(?m)^        static INSTALLED: OnceLock<[^\n]+;\n",
        "identity_type": rb"(?ms)^        #\[derive\([^\n]+\)\]\n        struct Identity \{\n.*?^        \}\n",
    }
    for name in ("read_bounded", "parse_identity", "identity", "open_pidfd", "selected_identity"):
        patterns[name] = rb"(?ms)^        fn " + name.encode() + rb"\([^\n]*\n.*?^        \}\n"
    patterns["install"] = rb"(?ms)^        pub\(super\) fn install\([^\n]*\n.*?^        \}\n"
    selected = {}
    for name in NAMES:
        matches = re.findall(patterns[name], raw)
        source.require(len(matches) == 1, "ambiguous complete default declaration: " + name)
        body = matches[0]
        if name == "open_pidfd":
            prefix = b'        #[cfg(not(all(feature = "worker-pidfd-candidate", worker_pidfd_hia)))]\n'
            source.require(raw.count(prefix + body) == 1, "default pidfd selection changed")
            body = prefix + body
        if name == "parse_identity":
            prefix = (b"        #[cfg(any(\n            test,\n"
                      b'            not(all(feature = "worker-proc-identity-candidate", worker_proc_identity_hia))\n'
                      b"        ))]\n")
            source.require(raw.count(prefix + body) == 1, "default proc selection changed")
            body = prefix + body
        selected[name] = body
    return selected


def fixture_source(root=ROOT):
    root = source.canonical_root(root)
    contract = source.load_contract(root)
    source.git(root, "merge-base", "--is-ancestor", source.BASE, "HEAD")
    raw, oid, mode = source.committed_blob(root, source.BASE, RELATIVE)
    rule = contract["transitions"][RELATIVE]
    source.require(oid == rule["prior_git_blob"] and mode == 0o644
                   and source.identity(raw)["sha256"] == rule["prior_sha256"],
                   "actual current default source differs")
    source.require(source.git(root, "rev-parse", historical.BASE + "^{tree}").decode().strip()
                   == historical.BASE_TREE, "historical comparison tree differs")
    prior, prior_oid, prior_mode = source.committed_blob(root, historical.BASE, RELATIVE)
    source.require(prior_mode == 0o644 and source.identity(prior)["sha256"] == historical.SOURCE_SHA256,
                   "historical default comparison source differs")
    selected = declarations(raw)
    source.require(selected == declarations(prior), "default operation declarations changed")
    template = (root / TEMPLATE).read_bytes()
    source.require(source.identity(template)["sha256"] == historical.TEMPLATE_SHA256,
                   "retained observer template differs")
    driver = template
    for name in NAMES[:7]:
        marker = ("include_original_" + name + "!();").encode()
        source.require(driver.count(marker) == 1, "ambiguous retained observer marker")
        body = selected[name]
        if name == "install":
            body = selected["open_pidfd"] + b"\n" + selected["selected_identity"] + b"\n" + body
        driver = driver.replace(marker, body)
    return driver, {
        "schema": "trnm.worker-subreaper-current-default-oracle.v2",
        "base_commit": source.BASE, "base_tree": contract["baseline"]["tree"],
        "source_path": RELATIVE, "source_git_blob": oid, **source.identity(raw),
        "historical_commit": historical.BASE, "historical_tree": historical.BASE_TREE,
        "historical_source_git_blob": prior_oid,
        "template_sha256": historical.TEMPLATE_SHA256,
        "declarations": {name: source.identity(body) for name, body in selected.items()},
        "source_body": raw, "driver_sha256": source.identity(driver)["sha256"],
        "historical_guard_executed_as_current": False,
        "default_forwarding_helpers_preserved": True,
        "default_declarations_identical_to_historical": True,
    }
