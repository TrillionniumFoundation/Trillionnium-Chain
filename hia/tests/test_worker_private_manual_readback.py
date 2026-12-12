"""Pure v2 evidence-contract controls; no owner execution or native qualification."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_manual_append.case_roster import policy_cases, consumer_codes
from hia.platform.worker_private_manual_append import readback


class WorkerPrivateManualReadbackTests(unittest.TestCase):
    def header(self):
        # A header-only unit value is never submitted to the full evidence reader.
        return {**readback.QUALIFICATION_FIELDS, "runtime_euid": 1000,
                "source_inputs": {}, "source_after": {}, "native": {}, "original": {},
                "ordinary": [], "faults": [], "capacity": [], "named_inode": [],
                "shared_mutex": {}, "consumers": {}}

    def policy_document(self):
        artifact = {"bytes": 16, "sha256": "0" * 64}
        rows = []
        for specification in policy_cases():
            rows.append({**specification, "value": specification["expected"],
                "all_arguments_unchanged": True,
                "observation": {"status": "returned", "returncode": 0, "abi_status": 0,
                    "arguments": [specification["line"], b"unchanged-output-canary".hex(),
                                  specification["state"]],
                    "stderr": "", "timeout_seconds": 60, "artifact_sha256": artifact["sha256"]}})
        # These are field-validator unit values, not actual build or execution receipts.
        return {"schema": readback.POLICY_SCHEMA, "status": "PASS", "cases": rows,
                "build": artifact, "core": artifact, "artifact": artifact,
                "actual_native_hia_executed": True,
                "original_transaction_compared_by_this_unit": False}, artifact

    def test_fresh_namespaces_and_literal_header(self):
        self.assertEqual(readback.QUALIFICATION_SCHEMA, "trnm.worker-private-manual-qualification.v2")
        self.assertEqual(readback.BUILD_SCHEMA, "trnm.worker-private-manual-append-build.v2")
        self.assertEqual(readback.READBACK_SCHEMA, "trnm.worker-private-manual-readback.v1")
        readback.qualification_header(self.header())

    def test_old_or_missing_schema_and_nonpass_header_refused(self):
        for field, value in (("schema", "trnm.worker-private-manual-qualification.v1"),
                             ("schema", None), ("status", "UNKNOWN"), ("status", True)):
            with self.subTest(field=field, value=value):
                row = self.header()
                row[field] = value
                with self.assertRaises(ValueError):
                    readback.qualification_header(row)
        row = self.header()
        del row["schema"]
        with self.assertRaises(ValueError):
            readback.qualification_header(row)

    def test_all_scope_constants_are_typed_and_required(self):
        for field, expected in readback.QUALIFICATION_FIELDS.items():
            if field in ("schema", "status"):
                continue
            wrong = 0 if expected is False or expected is True or expected is None else False
            with self.subTest(field=field):
                row = self.header()
                row[field] = wrong
                with self.assertRaises(ValueError):
                    readback.qualification_header(row)
                row = self.header()
                del row[field]
                with self.assertRaises(ValueError):
                    readback.qualification_header(row)
        for euid in (False, -1, 1.0):
            row = self.header()
            row["runtime_euid"] = euid
            with self.assertRaises(ValueError):
                readback.qualification_header(row)

    def test_integer_success_and_literal_timeout_for_each_observer_shape(self):
        row = {"exit_code": 0, "timeout_seconds": 60, "timed_out": False, "seconds": 0.0}
        readback.success(row, 60)
        for field, value in (("exit_code", False), ("exit_code", 0.0),
                             ("timed_out", 0), ("timed_out", None), ("timeout_seconds", 60.0)):
            changed = {**row, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                readback.success(changed, 60)
        shared = {"exit_code": 0, "timeout_seconds": 60, "seconds": 0.0, "failure": None}
        readback.success(shared, 60, timed_out=False)
        with self.assertRaises(ValueError):
            readback.success({**shared, "exit_code": False}, 60, timed_out=False)

    def test_preserved_single_policy_and_consumer_rosters(self):
        rows = policy_cases()
        self.assertEqual(len(rows), 33)
        self.assertEqual(hashlib.sha256(readback.encoded(rows)).hexdigest(),
                         "825cdc3e65dd92928fab49a3a012946836b0f077bc8e57d47b2d82e002cd7e3c")
        self.assertEqual(len({row["name"] for row in rows}), 33)
        self.assertEqual(len(consumer_codes()), 13)
        self.assertTrue(all(type(row["expected"]) is int and len(bytes.fromhex(row["state"])) == 96
                            for row in rows))

    def test_policy_field_contract_accepts_complete_unit_value(self):
        row, artifact = self.policy_document()
        readback.policy(row, artifact, artifact, artifact)

    def test_policy_order_and_complete_decoded_call_contract(self):
        good, artifact = self.policy_document()
        variants = []
        row = deepcopy(good)
        row["cases"] = row["cases"][:-1]
        variants.append(row)
        row = deepcopy(good)
        row["cases"] = list(reversed(row["cases"]))
        variants.append(row)
        for field, value in (("returncode", False), ("abi_status", False),
                             ("timeout_seconds", 60.0), ("artifact_sha256", "1" * 64)):
            row = deepcopy(good)
            row["cases"][0]["observation"][field] = value
            variants.append(row)
        row = deepcopy(good)
        row["cases"][0]["observation"]["arguments"][1] = ""
        variants.append(row)
        row = deepcopy(good)
        del row["cases"][0]["observation"]
        variants.append(row)
        for index, row in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                readback.policy(row, artifact, artifact, artifact)

    def test_typed_nested_receipt_equality(self):
        readback.same({"receipt": {"exit_code": 0, "timed_out": False}},
                      {"receipt": {"exit_code": 0, "timed_out": False}}, "unit")
        with self.assertRaises(ValueError):
            readback.same({"receipt": {"exit_code": False, "timed_out": False}},
                          {"receipt": {"exit_code": 0, "timed_out": False}}, "unit")
        readback.same(b"source", b"source", "raw unit")
        with self.assertRaises(ValueError):
            readback.same(b"source", b"different", "raw unit")

    def test_json_uniqueness_finiteness_and_current_source_members(self):
        with tempfile.TemporaryDirectory(prefix="private-readback-field-") as temporary:
            path = Path(temporary) / "unit.json"
            path.write_text(json.dumps({"status": "PASS"}))
            self.assertEqual(readback.document(path), {"status": "PASS"})
            for raw in ('{"status":"PASS","status":"UNKNOWN"}', '{"seconds":NaN}'):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    readback.document(path)
            actual = Path(temporary) / "unit.bin"
            actual.write_bytes(b"ordinary-owned-unit")
            link = Path(temporary) / "unit-library-link"
            link.symlink_to(actual)
            with self.assertRaises(ValueError):
                readback.identity(link)
            self.assertEqual(readback.external_identity(link), readback.identity(actual))
        for name in ("../outside", "/absolute", "./component", "."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                readback.relative(Path("/unit"), name)


    def test_complete_six_client_compile_roster(self):
        rows = readback.client_specifications()
        self.assertEqual([row["name"] for row in rows],
                         ["caller", "thread-client", "c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"])
        self.assertEqual([row["source"] for row in rows],
                         ["qualification/caller.c", "qualification/thread_client.c"]
                         + ["qualification/reuse_client.c"] * 4)
        self.assertEqual([row["threads"] for row in rows], [False, True, False, False, False, False])
        self.assertEqual([row["language"] for row in rows], ["c", "c", "c", "c", "c++", "c++"])
        self.assertEqual([row["optimization"] for row in rows], ["O2", "O2", "O0", "O2", "O0", "O2"])

    def test_new_client_compile_receipt_field_controls(self):
        item = {"bytes": 16, "sha256": "0" * 64}
        empty = {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
        good = {"schema": readback.CLIENT_BUILD_SCHEMA, "status": "PASS",
                "argv": ["/unit/compiler"], "exit_code": 0, "timed_out": False,
                "timeout_seconds": 60, "stdout": empty, "stderr": empty, "artifact": item,
                "inputs": {name: item for name in ("/unit/compiler", "/unit/caller.c",
                           "/unit/caller_common.h", "/unit/owner.h")},
                "transitive_toolchain_hermetic": False}
        # Only the pure new receipt header is checked; no compiler or full reader runs.
        readback.client_header(good)
        variants = []
        for field, value in (("schema", None), ("status", "FAIL"), ("exit_code", False),
                             ("timed_out", 0), ("timeout_seconds", 60.0),
                             ("artifact", None), ("argv", []), ("transitive_toolchain_hermetic", True)):
            variants.append({**good, field: value})
        variants.append({**good, "artifact": {**item, "bytes": False}})
        variants.append({**good, "artifact": {**item, "sha256": "A" * 64}})
        variants.append({**good, "stdout": {**empty, "bytes": 1}})
        variants.append({**good, "inputs": {"/unit/compiler": item}})
        for index, row in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(ValueError):
                readback.client_header(row)


if __name__ == "__main__":
    unittest.main()
