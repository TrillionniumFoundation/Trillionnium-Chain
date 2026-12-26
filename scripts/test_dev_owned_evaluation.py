"""Real bounded process controls; no model, funded contract or FinalUse issuer."""
import concurrent.futures
from copy import deepcopy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import dev_owned_evaluation as owned


class OwnedEvaluationTests(unittest.TestCase):
    def setUp(self):
        kept = os.environ.get("TRNM_DEV_OWNED_CONTROL_ROOT")
        if kept:
            self.root = Path(kept) / self._testMethodName
            self.root.mkdir(parents=True, exist_ok=False)
        else:
            self.temp = tempfile.TemporaryDirectory()
            self.addCleanup(self.temp.cleanup)
            self.root = Path(self.temp.name)
        self.python = str(Path(sys.executable).resolve())

    def specification(self, code="print('owned result')", **limits):
        command = [self.python, "-B", "-c", code]
        profile = dict(schema=owned.PROFILE, scope=owned.SCOPE, request_sha256="1" * 64,
            wall_limit_ns=5_000_000_000, cleanup_grace_ms=3000, max_processes=64, max_log_bytes=4096,
            command_sha256=owned.digest(command), cwd=str(self.root), environment={},
            supervisor_environment=dict(owned.SUPERVISOR_ENV), supervisor_isolation_flags=list(owned.SUPERVISOR_FLAGS),
            executable_sha256=owned.sha(Path(self.python).read_bytes()),
            supervisor_executable_sha256=owned.sha(Path(self.python).read_bytes()),
            collector_source_sha256=owned.COLLECTOR_SHA256,
            measurement_source_sha256=owned.sha(Path(owned.__file__).read_bytes()))
        profile.update(limits)
        return command, profile

    def run_owned(self, code="print('owned result')", *, name="out", **limits):
        command, profile = self.specification(code, **limits)
        output = self.root / name
        result = owned.measure_owned(output, command, self.root, profile, owned.digest(profile))
        return output, profile, result

    def save(self, path, value):
        path.write_bytes(owned.canonical(value) + b"\n")

    def test_success_has_actual_terminal_handoff_but_no_funded_or_final_use_right(self):
        output, profile, result = self.run_owned()
        self.assertEqual(result["status"], "COMPLETED")
        self.assertTrue(result["command_success"])
        self.assertTrue(result["collector_wait_domain_reaped"])
        self.assertGreater(result["cpu_ns"], 0)
        for flag in owned.FALSE_FLAGS:
            self.assertIs(result[flag], False)
        self.assertFalse((output / "COST.json").exists())
        self.assertFalse((output / "DELIVERY.json").exists())
        archived = owned.verify_owned_readback(output, owned.digest(profile))
        self.assertFalse(archived["command_success"])
        self.assertFalse(archived["caller_handoff_within_wall_cap"])

    def test_root_early_exit_waits_for_detached_adopted_descendant(self):
        code = ("import os,time,pathlib\npid=os.fork()\n"
                "if pid==0:\n os.setsid();end=time.process_time()+.15\n"
                " while time.process_time()<end: pass\n"
                " pathlib.Path('finished').touch();os._exit(0)\n"
                "else: os._exit(0)\n")
        output, _, result = self.run_owned(code)
        self.assertTrue(result["command_success"])
        self.assertTrue((self.root / "finished").exists())
        report = owned.read_json(output / "collector/result.json")
        self.assertEqual(len(report["wait4_records"]), 2)
        self.assertEqual(report["final_echild"]["errno"], 10)
        self.assertGreater(result["cpu_ns"], 140_000_000)

    def test_explicit_wall_cap_reaps_detached_child_after_root_exits(self):
        code = ("import os,time,pathlib\npid=os.fork()\n"
                "if pid==0:\n os.setsid();pathlib.Path('detached').write_text(str(os.getpid()));time.sleep(5)\n"
                "else: os._exit(0)\n")
        output, profile, result = self.run_owned(code, wall_limit_ns=900_000_000)
        self.assertFalse(result["command_success"])
        self.assertEqual(result["status"], "FAILED")
        self.assertTrue(result["collector_wait_domain_reaped"])
        report = owned.read_json(output / "collector/result.json")
        self.assertEqual(report["root_returncode"], 0)
        self.assertEqual(len(report["wait4_records"]), 2)
        self.assertTrue(any(row["returncode"] < 0 for row in report["wait4_records"]))
        intent = owned.read_json(output / "OPERATOR_INTENT.json")
        self.assertEqual(intent["deadline_monotonic_ns"] - intent["started_monotonic_ns"], profile["wall_limit_ns"])

    def test_failed_root_keeps_original_status_and_confirmed_reaping(self):
        output, _, result = self.run_owned("raise SystemExit(7)")
        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["command_success"])
        self.assertTrue(result["collector_wait_domain_reaped"])
        self.assertEqual(owned.read_json(output / "MEASUREMENT_RESULT.json")["collector_returncode"], 7)

    def test_killed_collector_is_unknown_and_never_inferred_from_empty_processes(self):
        output, _, result = self.run_owned("import os,signal;os.kill(os.getppid(),signal.SIGKILL);os._exit(0)")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertFalse(result["command_success"])
        self.assertFalse(result["collector_wait_domain_reaped"])
        report = owned.read_json(output / "MEASUREMENT_RESULT.json")
        self.assertEqual(report["collector_returncode"], -signal.SIGKILL)
        self.assertIsNone(report["collector_result_sha256"])

    def test_distinct_concurrent_collectors_preserve_sibling_wait_and_cpu_ownership(self):
        sibling = subprocess.Popen([self.python, "-B", "-c", "import time;time.sleep(.4);raise SystemExit(19)"])
        self.addCleanup(lambda: sibling.wait(timeout=5))
        busy = "import time;end=time.process_time()+.45\nwhile time.process_time()<end: pass\n"
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(self.run_owned, "import time;time.sleep(.45)", name="idle")
            two = pool.submit(self.run_owned, busy, name="busy")
            idle, used = one.result(timeout=10), two.result(timeout=10)
        self.assertTrue(idle[2]["command_success"] and used[2]["command_success"])
        self.assertGreater(used[2]["cpu_ns"] - idle[2]["cpu_ns"], 250_000_000)
        self.assertEqual(sibling.wait(timeout=5), 19)
        self.assertNotEqual(owned.read_json(idle[0] / "MEASUREMENT_RESULT.json")["collector_pid"],
                            owned.read_json(used[0] / "MEASUREMENT_RESULT.json")["collector_pid"])

    def test_cancellation_preserves_original_exception_and_never_completes(self):
        original = owned._wait
        calls = []
        def interrupt(child, pidfd, deadline, grace_ns, *, cancelled=False):
            calls.append(child.pid)
            if len(calls) == 1:
                raise KeyboardInterrupt("engineering cancellation")
            return original(child, pidfd, deadline, grace_ns, cancelled=cancelled)
        with patch.object(owned, "_wait", side_effect=interrupt):
            with self.assertRaisesRegex(KeyboardInterrupt, "engineering cancellation"):
                self.run_owned("import time;time.sleep(5)")
        self.assertEqual(calls[0], calls[1])
        result = owned.read_json(self.root / "out/MEASUREMENT_RESULT.json")
        self.assertNotEqual(result["status"], "COMPLETED")
        self.assertEqual(result["error_type"], "KeyboardInterrupt")
        with self.assertRaises(ChildProcessError):
            os.waitpid(calls[0], os.WNOHANG)

    def test_missing_profile_limits_types_and_unknown_fields_refuse_before_launch(self):
        command, profile = self.specification()
        changes = [("wall_limit_ns", None), ("wall_limit_ns", True), ("wall_limit_ns", 0),
                   ("wall_limit_ns", 1.5), ("cleanup_grace_ms", 99), ("max_processes", 3),
                   ("max_log_bytes", 1023), ("environment", {"LD_PRELOAD": "untrusted"}),
                   ("supervisor_environment", {**owned.SUPERVISOR_ENV, "PYTHONPATH": "untrusted"}),
                   ("supervisor_isolation_flags", ["-B"]), ("schema", "trnm-development-owned-evaluation-profile-v1")]
        with patch.object(owned.subprocess, "Popen") as child:
            for key, value in changes:
                modified = dict(profile, **{key: value})
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    owned.measure_owned(self.root / "out", command, self.root, modified, owned.digest(modified))
            for modified in ({}, {**profile, "funded_contract_bound": True}):
                with self.assertRaises(ValueError):
                    owned.measure_owned(self.root / "out", command, self.root, modified, owned.digest(modified))
            child.assert_not_called()
        self.assertFalse((self.root / "out").exists())

    def test_profile_request_command_and_source_pins_are_independently_frozen(self):
        command, profile = self.specification()
        with patch.object(owned.subprocess, "Popen") as child:
            for key in ("request_sha256", "command_sha256", "executable_sha256", "supervisor_executable_sha256",
                        "collector_source_sha256", "measurement_source_sha256"):
                modified = dict(profile, **{key: "2" * 64})
                with self.subTest(key=key), self.assertRaises(ValueError):
                    owned.measure_owned(self.root / "out", command, self.root, modified, owned.digest(profile))
            for key in ("executable_sha256", "supervisor_executable_sha256", "collector_source_sha256",
                        "measurement_source_sha256"):
                modified = dict(profile, **{key: "2" * 64})
                with self.subTest(rehashed_key=key), self.assertRaises(ValueError):
                    owned.measure_owned(self.root / "out", command, self.root, modified, owned.digest(modified))
            child.assert_not_called()

    def test_one_nanosecond_profile_expires_without_rebasing_or_dispatch(self):
        command, profile = self.specification(wall_limit_ns=1)
        with patch.object(owned.subprocess, "Popen") as child:
            with self.assertRaisesRegex(ValueError, "expired before launch"):
                owned.measure_owned(self.root / "out", command, self.root, profile, owned.digest(profile))
            child.assert_not_called()
        self.assertFalse((self.root / "out").exists())

    def test_repeated_output_cannot_overwrite_or_redispatch(self):
        output, profile, _ = self.run_owned()
        original = (output / "MEASUREMENT_RESULT.json").read_bytes()
        command, _ = self.specification()
        with patch.object(owned.subprocess, "Popen") as child:
            with self.assertRaises(FileExistsError):
                owned.measure_owned(output, command, self.root, profile, owned.digest(profile))
            child.assert_not_called()
        self.assertEqual((output / "MEASUREMENT_RESULT.json").read_bytes(), original)

    def test_caller_status_clock_and_boot_cannot_be_omitted_or_substituted(self):
        output, profile, _ = self.run_owned()
        intent = owned.read_json(output / "OPERATOR_INTENT.json")
        terminal = owned.read_json(output / "MEASUREMENT_RESULT.json")
        for code, boot, completed in ((7, intent["boot_id"], time.monotonic_ns()),
                (0, "different-boot", time.monotonic_ns()), (0, intent["boot_id"], intent["deadline_monotonic_ns"]),
                (0, intent["boot_id"], terminal["caller_completed_monotonic_ns"] - 1)):
            checked = owned.verify_owned_readback(output, owned.digest(profile), observed_returncode=code,
                observed_boot_id=boot, observed_completed_monotonic_ns=completed)
            self.assertFalse(checked["command_success"])
        with self.assertRaises(ValueError):
            owned.verify_owned_readback(output, owned.digest(profile), observed_returncode=True,
                observed_boot_id=intent["boot_id"], observed_completed_monotonic_ns=time.monotonic_ns())

    def test_unknown_fields_cost_relabel_and_authority_upgrades_are_refused(self):
        output, profile, _ = self.run_owned()
        path = output / "MEASUREMENT_RESULT.json"
        original = owned.read_json(path)
        for key, value in (("payment_authorized", True), ("cpu_scope", "full physical cost"),
                           ("cpu_ns", True), ("collector_returncode", False), ("extra_success", True)):
            self.save(path, {**original, key: value})
            with self.subTest(key=key), self.assertRaises(ValueError):
                owned.verify_owned_readback(output, owned.digest(profile))

    def test_rehashed_collector_deadline_cannot_replace_original_operator_cap(self):
        output, profile, _ = self.run_owned()
        path = output / "collector/intent.json"
        intent = owned.read_json(path)
        intent["original_deadline_monotonic_ns"] += 1_000_000_000
        self.save(path, intent)
        result_path = output / "collector/result.json"
        result = owned.read_json(result_path)
        result["original_deadline_monotonic_ns"] = intent["original_deadline_monotonic_ns"]
        result["intent"] = {"bytes": len(path.read_bytes()), "sha256": owned.sha(path.read_bytes())}
        self.save(result_path, result)
        outer_path = output / "MEASUREMENT_RESULT.json"
        outer = owned.read_json(outer_path)
        outer["collector_result_sha256"] = owned.sha(result_path.read_bytes())
        self.save(outer_path, outer)
        with self.assertRaisesRegex(ValueError, "frozen operator intent"):
            owned.verify_owned_readback(output, owned.digest(profile))

    def test_actual_collector_identity_cannot_be_replaced_by_another_pid(self):
        output, profile, _ = self.run_owned()
        path = output / "MEASUREMENT_RESULT.json"
        original = owned.read_json(path)
        for field in ("pid", "start_ticks"):
            value = {**original, "collector_identity": dict(original["collector_identity"])}
            value["collector_identity"][field] += 1
            self.save(path, value)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "actual collector identity"):
                owned.verify_owned_readback(output, owned.digest(profile))
        self.save(path, {**original, "collector_pid": original["collector_pid"] + 1})
        with self.assertRaisesRegex(ValueError, "actual collector identity"):
            owned.verify_owned_readback(output, owned.digest(profile))

    def test_readback_crossing_original_wall_cap_cannot_publish_success(self):
        reader = owned.verify_owned_readback
        def slow_reader(output, expected, **observed):
            checked = reader(output, expected, **observed)
            deadline = owned.read_json(output / "OPERATOR_INTENT.json")["deadline_monotonic_ns"]
            time.sleep(max(0, deadline - time.monotonic_ns()) / 1e9 + .03)
            return checked
        with patch.object(owned, "verify_owned_readback", side_effect=slow_reader):
            output, _, checked = self.run_owned(wall_limit_ns=900_000_000)
        self.assertFalse(checked["command_success"])
        self.assertFalse(checked["caller_handoff_within_wall_cap"])
        self.assertTrue((output / "LATE_HANDOFF.json").exists())

    def test_late_publication_marker_refuses_handoff_without_altering_old_record(self):
        output, profile, _ = self.run_owned()
        intent = owned.read_json(output / "OPERATOR_INTENT.json")
        (output / "LATE_HANDOFF.json").write_bytes(b"late operator publication")
        result = owned.verify_owned_readback(output, owned.digest(profile), observed_returncode=0,
            observed_boot_id=intent["boot_id"], observed_completed_monotonic_ns=time.monotonic_ns())
        self.assertFalse(result["command_success"])

    def test_failed_launch_preserves_unknown_cost_and_original_error(self):
        with patch.object(owned.subprocess, "Popen", side_effect=OSError("engineering launch failure")):
            with self.assertRaisesRegex(OSError, "engineering launch failure"):
                self.run_owned()
        result = owned.read_json(self.root / "out/MEASUREMENT_RESULT.json")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["collector_returncode"])
        self.assertIsNone(result["cpu_ns"])

    def test_profile_decoder_rejects_duplicate_keys_and_nonfinite_values(self):
        for raw in (b'{"scope":1,"scope":2}', b'{"wall_limit_ns":NaN}', b'{"wall_limit_ns":Infinity}'):
            with self.assertRaises(ValueError):
                owned.decode(raw)

    def test_supervisor_refuses_ambient_python_sitecustomize(self):
        ambient, marker = self.root / "ambient", self.root / "ambient-executed"
        ambient.mkdir()
        (ambient / "sitecustomize.py").write_text(f"from pathlib import Path\nPath({str(marker)!r}).write_text('ambient code')\n")
        with patch.dict(os.environ, {"PYTHONPATH": str(ambient)}):
            _, _, result = self.run_owned()
        self.assertTrue(result["command_success"])
        self.assertFalse(marker.exists(), "ambient sitecustomize ran before the pinned collector")

    def test_missing_post_launch_identity_reaps_owned_pid_but_keeps_unknown(self):
        factory, launch = owned._collector, owned.subprocess.Popen
        children = []
        def collector_without_child_identity(raw):
            module = factory(raw)
            identity = module.process_identity
            def observed(pid, boot):
                if pid != os.getpid():
                    raise PermissionError("engineering post-launch identity refusal")
                return identity(pid, boot)
            module.process_identity = observed
            return module
        def launched(*args, **kwargs):
            child = launch(*args, **kwargs)
            children.append(child)
            self.addCleanup(lambda: child.wait(timeout=8))
            return child
        with patch.object(owned, "_collector", side_effect=collector_without_child_identity), \
                patch.object(owned.subprocess, "Popen", side_effect=launched):
            with self.assertRaisesRegex(PermissionError, "post-launch identity refusal"):
                self.run_owned("import time;time.sleep(.1)")
        with self.assertRaises(ChildProcessError):
            os.waitpid(children[0].pid, os.WNOHANG)
        result = owned.read_json(self.root / "out/MEASUREMENT_RESULT.json")
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["collector_identity"])
        self.assertFalse(result["collector_wait_domain_reaped"])
        self.assertGreater(result["cpu_ns"], 0)
        intent = owned.read_json(self.root / "out/OPERATOR_INTENT.json")
        checked = owned.verify_owned_readback(self.root / "out", intent["profile_sha256"])
        self.assertEqual(checked["status"], "UNKNOWN")
        self.assertFalse(checked["command_success"])

    def raw_specification(self):
        return dict(schema=owned.RAW_PROFILE, caller_wait4_abi=owned.raw_wait4_module().runtime_abi(),
                    caller_wait4_source_sha256=owned.RAW_WAIT4_SHA256)

    def test_raw_epoch_uses_real_libc_wait_and_includes_waited_grandchild(self):
        code = ("import os,time\npid=os.fork()\n"
                "if pid==0:\n end=time.process_time_ns()+150_000_000\n"
                " while time.process_time_ns()<end: pass\n"
                " os._exit(0)\n"
                "else: os.waitpid(pid,0)\n")
        # This forbids the obsolete floating Python API only in this caller.
        # The standalone collector and actual libc wait4 are still real.
        with patch.object(os, "wait4", side_effect=AssertionError("float rusage path used")):
            output, profile, result = self.run_owned(code, **self.raw_specification())
        self.assertTrue(result["command_success"])
        self.assertEqual(result["schema"], owned.RAW_RESULT + "/readback")
        measurement = owned.read_json(output / "MEASUREMENT_RESULT.json")
        observation = measurement["caller_wait4"]
        self.assertEqual(len(observation["rusage_wire_hex"]), 288)
        self.assertEqual(owned.raw_wait4_module().cpu_ns(observation), result["cpu_ns"])
        self.assertEqual(observation["requested_pid"], measurement["collector_pid"])
        self.assertEqual(observation["returned_pid"], measurement["collector_pid"])
        self.assertEqual(observation["abi"], profile["caller_wait4_abi"])
        self.assertEqual(result["cpu_ns"] % 1000, 0)
        self.assertGreaterEqual(result["cpu_ns"], 150_000_000)
        self.assertEqual(len(owned.read_json(output / "collector/result.json")["wait4_records"]), 1)
        for flag in owned.FALSE_FLAGS:
            self.assertIs(result[flag], False)

    def test_raw_epoch_adopts_detached_unreaped_cpu_once(self):
        code = ("import os,time,pathlib\npid=os.fork()\n"
                "if pid==0:\n os.setsid();end=time.process_time_ns()+150_000_000\n"
                " while time.process_time_ns()<end: pass\n"
                " pathlib.Path('raw-finished').touch();os._exit(0)\n"
                "else: os._exit(0)\n")
        output, _, result = self.run_owned(code, **self.raw_specification())
        self.assertTrue(result["command_success"])
        self.assertTrue((self.root / "raw-finished").exists())
        collector = owned.read_json(output / "collector/result.json")
        self.assertEqual(len(collector["wait4_records"]), 2)
        self.assertEqual(collector["final_echild"]["errno"], 10)
        self.assertGreaterEqual(result["cpu_ns"], 150_000_000)
        raw = owned.read_json(output / "MEASUREMENT_RESULT.json")["caller_wait4"]
        self.assertEqual(result["cpu_ns"], owned.raw_wait4_module().cpu_ns(raw))

    def test_raw_changed_counter_wire_or_abi_cannot_be_rehashed_into_a_valid_measurement(self):
        output, profile, _ = self.run_owned(**self.raw_specification())
        path = output / "MEASUREMENT_RESULT.json"
        original = owned.read_json(path)
        changes = (
            lambda r: r.__setitem__("cpu_ns", r["cpu_ns"] + 1000),
            lambda r: r["caller_wait4"]["user"].__setitem__("microseconds",
                (r["caller_wait4"]["user"]["microseconds"] + 1) % 1_000_000),
            lambda r: r["caller_wait4"].__setitem__("rusage_wire_hex", "00"),
            lambda r: r["caller_wait4"]["abi"].__setitem__("glibc_version", "99.99"),
        )
        for change in changes:
            altered = deepcopy(original)
            change(altered)
            self.save(path, altered)
            with self.assertRaises(ValueError):
                owned.verify_owned_readback(output, owned.digest(profile))
        self.save(path, original)
        self.assertEqual(owned.verify_owned_readback(output, owned.digest(profile))["status"], "COMPLETED")

    def test_raw_failed_exit_retains_real_integer_usage_without_success(self):
        output, profile, result = self.run_owned("raise SystemExit(7)", **self.raw_specification())
        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["command_success"])
        self.assertTrue(result["collector_wait_domain_reaped"])
        measurement = owned.read_json(output / "MEASUREMENT_RESULT.json")
        self.assertEqual(os.waitstatus_to_exitcode(measurement["caller_wait4"]["status"]), 7)
        self.assertEqual(owned.raw_wait4_module().cpu_ns(measurement["caller_wait4"]), result["cpu_ns"])
        self.assertEqual(owned.verify_owned_readback(output, owned.digest(profile))["status"], "FAILED")

    def test_raw_wrong_abi_refuses_before_any_owned_dispatch(self):
        options = self.raw_specification()
        options["caller_wait4_abi"]["layout"]["timeval_offsets"]["tv_usec"] = 4
        with self.assertRaisesRegex(ValueError, "layout differs"):
            self.run_owned(**options)
        self.assertFalse((self.root / "out").exists())

    def test_raw_measurement_cannot_be_downgraded_to_the_legacy_epoch(self):
        output, profile, _ = self.run_owned(**self.raw_specification())
        path = output / "MEASUREMENT_RESULT.json"
        changed = owned.read_json(path)
        changed["schema"] = owned.RESULT
        del changed["caller_wait4"]
        self.save(path, changed)
        with self.assertRaises(ValueError):
            owned.verify_owned_readback(output, owned.digest(profile))


if __name__ == "__main__":
    unittest.main()
