"""No workflow, generic PASS marker, or synthetic evidence may substitute for actual M15."""
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.release_pq_shadow import build as shadow
from hia.tools import qualify_release_pq_ci as q


class ReleasePqHostedEvidence(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        h, t = subprocess.check_output(
            ["git", "show", "-s", "--format=%H %T"], cwd=q.ROOT, text=True).split()
        self.tip, self.tree = h, t
        self.enterContext(patch.dict(os.environ, {
            "TRNM_EXPECTED_SOURCE_SHA": h, "GITHUB_RUN_ID": "4201", "GITHUB_RUN_ATTEMPT": "2",
            "HIA_NATIVE_COMPILER_SHA256": q.PIN,
        }))
        self.probe = {"schema": "trnm-ci-source-v1", "kind": "head", "candidate": h,
                      "tested_commit": h, "tested_tree": t, "tracked_worktree_verified": True,
                      "tests_executed_by_identity_check": False, "tracked_bytes": 1, "tracked_entries": 1}

    def source(self):
        q.save(self.root / "source-before.json", self.probe)
        q.save(self.root / "source-after.json", self.probe)

    def test_bridge_surface_does_not_depend_on_builtin_memcmp(self):
        expected = {"trnm_release_shadow_" + phase for phase in shadow.UNITS}
        tools = {name: Path("/usr/bin", name).resolve(strict=True)
                 for name in ("cc", "ld", "objcopy")}
        hashes = {name: shadow.sha(path.read_bytes()) for name, path in tools.items()}
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
        variants = ((), ("-fno-builtin-memcmp",),
                    ("-D_FORTIFY_SOURCE=2",), ("-D_FORTIFY_SOURCE=3",),
                    ("-D_FORTIFY_SOURCE=3", "-fno-builtin-memcmp"))
        for extra in variants:
            with self.subTest(extra=extra):
                obj = self.root / "bridge.o"
                subprocess.run([tools["cc"], "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                                "-fPIC", "-fvisibility=hidden", "-fno-strict-aliasing",
                                "-fno-ident", *extra, "-c", shadow.HERE / "bridge.c", "-o", obj],
                               check=True, capture_output=True, env=env, timeout=30)
                raw = subprocess.check_output(["/usr/bin/nm", "-P", "-g", obj], text=True,
                                              env=env, timeout=30)
                owner = {"defined": set(), "undefined": set()}
                for symbol, kind, *_ in map(str.split, raw.splitlines()):
                    owner["undefined" if kind == "U" else "defined"].add(symbol)
                digest = shadow.sha(obj.read_bytes())
                shadow.require_bridge_symbols(owner, expected, digest, hashes)

                missing = "trnm_release_shadow_state"
                malformed = {"defined": set(), "undefined": (owner["undefined"] - {missing}) |
                             {"memcmp", "/private/file with spaces"}}
                with self.assertRaisesRegex(ValueError, "Bridge does not bind the exact private phases") as e:
                    shadow.require_bridge_symbols(malformed, expected, digest, hashes)
                message = str(e.exception)
                self.assertLess(len(message), 3072)
                self.assertNotIn("/private/", message)
                details = json.loads(message.split(": ", 1)[1])
                self.assertEqual(details["missing_exports"]["first"], [shadow.ENTRY])
                self.assertEqual(details["missing_phases"]["first"], [missing])
                self.assertEqual(details["unexpected_imports"]["first"], ["<noncanonical>", "memcmp"])
                self.assertEqual(details["bridge_object_sha256"], digest)
                self.assertEqual(details["platform_tools"], hashes)

    def test_scope_and_attempt_are_strict(self):
        self.source()
        changed = {**self.probe, "tracked_worktree_verified": 1}
        q.save(self.root / "source-before.json", changed)
        with self.assertRaisesRegex(ValueError, "full source identity"):
            q.source(self.root / "source-before.json", q.lineage())
        with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "02"}):
            with self.assertRaisesRegex(ValueError, "run/attempt"):
                q.lineage()

    def test_only_real_qualifier_is_invoked_generic_stdout_never_passes(self):
        self.source()
        fake = subprocess.CompletedProcess([], 0, b'{"status":"PASS"}\n', b"")
        with (patch.object(q.subprocess, "check_output", return_value=f"{self.tip} {self.tree}".encode()),
              patch.object(q.subprocess, "run", return_value=fake) as processes):
            with self.assertRaisesRegex(ValueError, "actual Release PQ qualifier"):
                q.run(self.root / "work", self.root)
        self.assertEqual([c.args[0][4] for c in processes.call_args_list],
                         [q.script(stage) for stage in q.STAGES])
        for stage in q.STAGES:
            record = q.obj(self.root / stage / "process.json")
            self.assertEqual(record["returncode"], 0)
            self.assertEqual(record["missing"], list(q.stage_files(stage)))
        with self.assertRaisesRegex(ValueError, "execution failed"):
            q.validate_stage(self.root / "callback", "callback", q.lineage(), self.tree, "a" * 64)
        self.assertFalse((self.root / "readback.json").exists())

    def test_later_source_disagreement_refuses_before_fixture_status(self):
        self.source()
        q.save(self.root / "source-after.json", {**self.probe, "tested_tree": "1" * 40})
        with self.assertRaisesRegex(ValueError, "source changed"):
            q.validate(self.root)

    def test_generic_readback_fixture_and_bad_roster_refuse(self):
        self.source()
        q.save(self.root / "bootstrap.json", {"status": "PASS", "compiler_sha256": q.PIN,
                                            "raw_bootstrap_sha256": "a" * 64})
        q.save(self.root / "readback.json", {"status": "PASS", "head": self.tip})
        with self.assertRaisesRegex(ValueError, "unlinked regular evidence"):
            q.validate(self.root)
        with self.assertRaisesRegex(ValueError, "incomplete actual case"):
            q.roster([{"case": "valid", "status": 0}], "case", "status", q.CASES["quorum"], ())
        with self.assertRaisesRegex(ValueError, "identity or status"):
            q.roster([{"case": "valid", "status": False}], "case", "status", (("valid", 0),), ())

    def test_callback_checkpoint_is_exact_and_absent_on_refusal(self):
        record = {"original": "1" * 64, "native": "1" * 64, "borrowed_snapshot_sha256": "2" * 64}
        self.assertEqual(q.callback_transition({"transition_checkpoint": record}, 0), record)
        self.assertIsNone(q.callback_transition({"transition_checkpoint": None}, 203))
        with self.assertRaisesRegex(ValueError, "missing callback checkpoint"):
            q.callback_transition({}, 0)
        with self.assertRaisesRegex(ValueError, "on refusal"):
            q.callback_transition({"transition_checkpoint": record}, 205)
        for broken in ({**record, "native": "3" * 64}, {**record, "borrowed_snapshot_sha256": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "differs from the Rust owner"):
                q.callback_transition({"transition_checkpoint": broken}, 0)

    def test_no_extra_linked_export_or_unsealed_phase(self):
        phases = q.CALLBACK_PHASES - {"strict"}
        digest = "a" * 64
        sources = {name: digest for name in phases}
        made = {"schema": "trnm.hia.release-shadow-linked.v1", "scope": "qualification-only",
                "backend": "selfhost", "bridge_language": "C", "production_authority": False,
                "pure_hia_owner": False, "externally_reusable_token": False,
                "exports": [q.LINKED_EXPORT], "artifact_sha256": digest, "bridge_object_sha256": digest,
                "dynamic": {"machine": 62, "kind": "ET_DYN", "dynamic_exports": [q.LINKED_EXPORT]},
                "platform_tools": {name: digest for name in ("cc", "ld", "objcopy")},
                "bridge_inputs": {name: digest for name in ("bridge.c", "exports.map")},
                "units": {name: {"symbol": "trnm_release_shadow_" + name, "fallback_used": False,
                                 "source_sha256": digest, "raw_sha256": digest, "linked_sha256": digest,
                                 "text_sha256": digest, "compiler_wire_sha256": digest,
                                 "local_scalar_exports": []}
                          for name in phases}}
        q.linked_callback_receipt(made, "selfhost", digest, sources)
        for key, value in (("externally_reusable_token", True), ("pure_hia_owner", True),
                           ("exports", [q.LINKED_EXPORT, "unverified_quorum"])):
            with self.assertRaisesRegex(ValueError, "linked callback image"):
                q.linked_callback_receipt({**made, key: value}, "selfhost", digest, sources)
        made["units"]["quorum"]["source_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "linked callback phase binding"):
            q.linked_callback_receipt(made, "selfhost", digest, sources)

    def test_join_requires_real_held_claim_eof_and_no_refusal_publication(self):
        value = "1" * 64
        header = {"held_raw_bytes": 8193, "held_encoded_charge": 8330,
                  "held_origin_claim_sha256": value, "held_raw_sha256": "2" * 64,
                  "v0_signs_strong_content_claim": False}
        rows = [{"label": label, "stage": phase, "status": code, "consumed": 8193,
                 "actual_requested": [8192, 1, 1], "linked_terminal": terminal,
                 "held_claim_sha256": None if phase == "artifact" else value,
                 "linked_checkpoint": value if code == 0 else None,
                 "published": code == 0} for label, phase, code, terminal in q.HELD_JOIN]
        q.held_join_receipt(header, {"held_and_signed": rows}, value)
        with self.assertRaisesRegex(ValueError, "held join origin"):
            q.held_join_receipt({**header, "v0_signs_strong_content_claim": True}, {"held_and_signed": rows}, value)
        rows[1]["published"] = True
        with self.assertRaisesRegex(ValueError, "held join stages"):
            q.held_join_receipt(header, {"held_and_signed": rows}, value)
        rows[1]["published"] = False
        rows[0]["actual_requested"].pop()
        with self.assertRaisesRegex(ValueError, "held join stages"):
            q.held_join_receipt(header, {"held_and_signed": rows}, value)

    def test_link_and_size_fail_closed(self):
        outside = self.root / "tiny.json"
        outside.write_bytes(b"{}")
        alias = self.root / "alias.json"
        alias.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "unlinked"):
            q.obj(alias)
        oversized = self.root / "big"
        with oversized.open("wb") as file:
            file.truncate(q.MAX_LEAF + 1)
        with self.assertRaisesRegex(ValueError, "extent exceeded"):
            q.read(oversized)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            q.exact_json(b'{"status":"FAIL","status":"PASS"}')


    def held_owner_fixture(self):
        # Real retained process bytes; these controls are not a new native run.
        import lzma
        raw = lzma.decompress((q.ROOT / "scripts/ci/fixtures/release-held-owner-readback-v1.json.xz").read_bytes())
        fixture = q.exact_json(raw)
        self.assertEqual(fixture["schema"], "trnm.release-held-owner.reader-control.v1")
        self.assertIs(fixture["new_native_execution_by_reader_tests"], False)
        return fixture["consumption"], fixture["callback_report"]

    def test_complete_real_owner_process_bytes_and_atomic_refusals(self):
        from copy import deepcopy
        value, report = self.held_owner_fixture()
        artifact = value["native_artifact_sha256"]
        q.held_owner_consumption(value, artifact, report)
        controls = [
            ("missing call", lambda v: v["rows"].pop()),
            ("Boolean call count", lambda v: v.update(actual_calls=True)),
            ("wrong image", lambda v: v.update(native_artifact_sha256="f" * 64)),
            ("production authority", lambda v: v.update(production_authority=True)),
            ("V0 claim scope", lambda v: v.update(v0_signatures_bind_cch1=True)),
            ("refusal publication", lambda v: v["rows"][1].update(published=True)),
            ("physical offset", lambda v: v["rows"][0].update(shared_fd_offset=0)),
            ("Boolean read", lambda v: v["rows"][0].update(last_actual_request=True)),
            ("wrong checkpoint", lambda v: v["rows"][0].update(current_checkpoint="f" * 64)),
            ("wrong process", lambda v: v["rows"][0].update(process_exit=False)),
        ]
        for label, mutate in controls:
            with self.subTest(label=label):
                malformed = deepcopy(value)
                mutate(malformed)
                with self.assertRaises(ValueError):
                    q.held_owner_consumption(malformed, artifact, report)
        for row_index, offset in ((0, 24), (0, 488), (0, 453), (1, 240), (3, 456)):
            with self.subTest(row=row_index, offset=offset):
                malformed = deepcopy(value)
                row = malformed["rows"][row_index]
                raw = bytearray.fromhex(row["output_hex"])
                raw[offset] ^= 1
                row.update(output_hex=raw.hex(), result_sha256=q.sha(raw))
                with self.assertRaises(ValueError):
                    q.held_owner_consumption(malformed, artifact, report)

    def test_rehashed_private_input_must_still_match_the_original_signed_fixture(self):
        from copy import deepcopy
        import struct
        value, report = self.held_owner_fixture()
        artifact = value["native_artifact_sha256"]
        wire = bytes.fromhex(value["rows"][0]["input_hex"])
        root_size, bundle_size = struct.unpack_from("<QQ", wire, 8)
        for offset in (450 + root_size + 200, 450 + root_size + bundle_size + 155 + 2 + 34):
            with self.subTest(offset=offset):
                malformed = deepcopy(value)
                row = malformed["rows"][0]
                raw = bytearray.fromhex(row["input_hex"])
                raw[offset] ^= 1
                row.update(input_hex=raw.hex(), wire_sha256=q.sha(raw))
                with self.assertRaisesRegex(ValueError, "genuine original signed fixture"):
                    q.held_owner_consumption(malformed, artifact, report)
        malformed = deepcopy(value)
        row = malformed["rows"][2]
        raw = bytearray.fromhex(row["input_hex"])
        raw[449] ^= 1
        row.update(input_hex=raw.hex(), wire_sha256=q.sha(raw))
        with self.assertRaisesRegex(ValueError, "expected-claim refusal"):
            q.held_owner_consumption(malformed, artifact, report)


    def test_root_and_initial_checkpoint_remain_bound_after_all_receipt_hashes_change(self):
        from copy import deepcopy
        value, report = self.held_owner_fixture()
        artifact = value["native_artifact_sha256"]
        malformed = deepcopy(value)
        root = bytearray.fromhex(malformed["initial_owner"]["root_hex"])
        root[-1] ^= 1
        malformed["initial_owner"]["root_hex"] = root.hex()
        for row in malformed["rows"]:
            wire = bytearray.fromhex(row["input_hex"])
            wire[450:450 + len(root)] = root
            row.update(input_hex=wire.hex(), wire_sha256=q.sha(wire))
        with self.assertRaisesRegex(ValueError, "original initial-root fixture"):
            q.held_owner_consumption(malformed, artifact, report)
        malformed = deepcopy(value)
        initial = bytes([0x7c]) * 32
        malformed["initial_owner"]["initial_checkpoint"] = initial.hex()
        for row in malformed["rows"]:
            raw = bytearray.fromhex(row["output_hex"])
            raw[96:128] = initial
            row["initial_checkpoint"] = initial.hex()
            if row["category"]:
                raw[128:160] = initial
                row["current_checkpoint"] = initial.hex()
            row.update(output_hex=raw.hex(), result_sha256=q.sha(raw))
        with self.assertRaisesRegex(ValueError, "initial checkpoint differs"):
            q.held_owner_consumption(malformed, artifact, report)

    def test_workflow_has_a_separate_read_only_bounded_owner_and_real_commands(self):
        workflow = (q.ROOT / ".github/workflows/hia-native-migration.yml").read_text()
        job = workflow.split("\n  native-release-pq:\n", 1)[1].split("\n  native-components-readback:", 1)[0]
        self.assertRegex(workflow, r"permissions:\n  contents: read\n")
        self.assertNotRegex(job, r"(?m)^\s*(?:continue-on-error|permissions|strategy):")
        self.assertIn("timeout-minutes: 20", job)
        self.assertIn("ref: ${{ env.TRNM_EXPECTED_SOURCE_SHA }}", job)
        self.assertIn("ref: f33d8da316de8fdf27b504371f1a5310997ff548", job)
        self.assertEqual(job.count("persist-credentials: false"), 2)
        self.assertIn("rustup toolchain install 1.95.0 --profile minimal", job)
        self.assertIn("cargo fetch --locked", job)
        for mode in ("bootstrap", "run", "verify"):
            self.assertIn(f"python3 -I -S -B hia/tools/qualify_release_pq_ci.py {mode}", job)
        self.assertIn("source-before.json", job)
        self.assertIn("source-after.json", job)
        self.assertIn("path: ${{ runner.temp }}/hia-release-pq-artifact/", job)
        self.assertNotIn("hia-release-pq-work/", job)
        self.assertIn("test_release_pq_hosted_evidence.py", job)
        self.assertIn("if: always()", job)
        self.assertTrue(re.search(r"run_id.*run_attempt", job))

        name = "      - name: Compare the complete initial-root and held-file owner with original Release authority\n"
        self.assertEqual(job.count(name), 1)
        begin = job.index(name)
        end = job.index("      - name:", begin + len(name))
        step = job[begin:end]
        self.assertLess(job.index("qualify_release_pq_ci.py run"), begin)
        self.assertLess(end, job.index("qualify_release_pq_ci.py verify"))
        self.assertIn('          CARGO_BUILD_JOBS: "1"\n', step)
        self.assertIn('          CARGO_INCREMENTAL: "0"\n', step)
        self.assertIn('          TRNM_HIA_RELEASE_HELD_EVIDENCE: ${{ runner.temp }}/hia-release-held-owner\n', step)
        self.assertIn('          export PATH="$HIA_RELEASE_RUST_BIN:/usr/bin:/bin"\n', step)
        self.assertIn("python3 -B -m unittest -v hia.tests.test_release_held_owner", step)
        for weakening in ("        if:", "continue-on-error:", "|| true", "CARGO_PROFILE_", "--skip"):
            self.assertNotIn(weakening, step)
        artifact = job[job.index("      - name: Retain complete held-file owner observations after success or failure\n"):]
        self.assertIn("        if: always()\n", artifact)
        self.assertIn("          if-no-files-found: error\n", artifact)
        for path in ("hia-release-held-owner/", "hia-release-pq-artifact/source-before.json",
                     "hia-release-pq-artifact/source-after.json", "hia-release-pq-bootstrap/bootstrap.json"):
            self.assertIn("${{ runner.temp }}/" + path, artifact)
        self.assertNotIn("!${{ runner.temp }}/hia-release-held-owner/", artifact)



if __name__ == "__main__":
    unittest.main()
