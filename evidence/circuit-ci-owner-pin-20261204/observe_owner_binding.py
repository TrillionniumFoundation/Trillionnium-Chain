#!/usr/bin/env python3
"""Observe the reviewed source-owner binding only; never run the full metadata roster."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ci"))
import run_pq_corpus_partitioned_controls_v3 as runner
import run_pq_fixture_tmpfs_v1 as fixture

raw = (ROOT / runner.PROCESS_OWNER).read_bytes()
actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
assert actual == runner.PROCESS_OWNER_BLOB == "5450411ae53b83d17de213a06f4b2412ed2d900c"
verified = fixture.read_runner_source()
assert hashlib.sha256(verified).hexdigest() == fixture.RUNNER_SHA256
owner = runner.pinned_module(runner.PROCESS_OWNER, "_reviewed_owner_binding_observation",
                             blob=runner.PROCESS_OWNER_BLOB)
result = owner.run_bounded(
    [sys.executable, "-c", "import os,sys;os.write(1,b'OUT');os.write(2,b'ERR');sys.exit(7)"],
    b"", timeout=2, stdout_limit=64, stderr_limit=64)
assert (result.returncode, result.stdout, result.stderr) == (7, b"OUT", b"ERR")
try:
    runner.pinned_module(runner.PROCESS_OWNER, "_unreviewed_owner_must_not_load",
                         blob="b8579d1ea76e8c84214570f3f08d84595bfc77b6")
except runner.current.CurrentCorpusError as error:
    assert str(error) == "original source owner changed: " + runner.PROCESS_OWNER
else:
    raise AssertionError("an unreviewed source-owner pin was accepted")
assert "_unreviewed_owner_must_not_load" not in sys.modules
print(json.dumps(dict(
    status="PASS_BINDING_ONLY", process_owner_blob=actual,
    exact_current_owner_loaded=True, exact_child_bytes_and_exit_observed=True,
    mismatched_owner_pin_refused=True, tmpfs_runner_exact_bytes_pinned=True,
    partitioned_runner_sha256=fixture.RUNNER_SHA256,
    full_named_roster_executed=False, source_qualification_transferred=False,
    production_activation=False, qualification="HOLD"), sort_keys=True))
