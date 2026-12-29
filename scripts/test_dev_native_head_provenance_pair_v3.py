"""V3 input controls and opt-in actual Linux four-arm model execution.

Boundary interception always raises; it never constructs native success.
Native tests require the original ELF/build pins, otherwise report a skip.
"""
from copy import deepcopy
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

import dev_native_head_evaluation as native
import dev_native_head_provenance_pair_v3 as composed
from test_dev_native_head_evaluation import fixture, protocol_build


def inputs(root, admission, build_raw=None):
    if build_raw is None:
        build_raw = composed.encoded(protocol_build(admission))
        admission["native_build_manifest_sha256"] = native.sha(build_raw)
    raw = composed.encoded(admission)
    profile_raw = composed.encoded(composed.plan(raw, native.sha(raw)))
    for name, value in (("admission.json", raw), ("build.json", build_raw), ("profile.json", profile_raw)):
        native.write_raw_new(root / name, value)
    return native.sha(raw), native.sha(profile_raw)


def execute(root, pins):
    return composed.execute(root / "admission.json", root / "build.json", root / "profile.json",
                            root / "run", *pins)


class ProvenancePairInputTests(unittest.TestCase):
    def test_profile_pins_both_readers_and_all_collector_sources(self):
        admission = fixture()
        raw = composed.encoded(admission)
        result = composed.plan(raw, native.sha(raw))
        self.assertEqual(result["schema"], composed.PROFILE)
        self.assertEqual(result["provenance_profile"]["schema"], composed.provenance.PROFILE)
        self.assertEqual(result["pair_plan"]["schema"], composed.pair.PLAN)
        self.assertEqual(set(result["reader_source_sha256"]),
                         {composed.ENTRYPOINT, *composed.BASELINE_SOURCES})
        self.assertEqual(result["pair_plan"]["counterfactual_head_digest"], admission["parent"]["head_digest"])
        for key in composed.FALSE_FLAGS:
            self.assertIs(result[key], False)

    def test_aliases_are_rejected_before_native_dispatch(self):
        for split in ("evaluation_rows", "next_use_rows"):
            admission = fixture()
            alias = deepcopy(admission[split][0])
            alias.update(task_id="v3:alias", cluster_id="v3:alias-cluster")
            admission[split].append(alias)
            raw = composed.encoded(admission)
            with self.subTest(split=split), patch.object(native, "measure_arm") as dispatch:
                with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
                    composed.plan(raw, native.sha(raw))
                dispatch.assert_not_called()

    def test_cross_partition_outcome_link_is_rejected(self):
        admission = fixture()
        admission["evaluation_rows"][1]["outcome_receipt_sha256"] = \
            admission["evaluation_rows"][0]["outcome_receipt_sha256"]
        raw = composed.encoded(admission)
        with self.assertRaises(ValueError):
            composed.plan(raw, native.sha(raw))

    def test_rehashed_profile_cannot_change_members_head_order_or_authority(self):
        raw = composed.encoded(fixture())
        original = composed.plan(raw, native.sha(raw))
        for mutate in (
            lambda p: p["provenance_profile"]["component_plan"]["components"].pop(),
            lambda p: p["pair_plan"].update(counterfactual_head_digest="a" * 64),
            lambda p: p["pair_plan"].update(net_usefulness_established=True),
            lambda p: p.update(production_activation=True),
            lambda p: p.update(execution_order="parent-next-use-first"),
        ):
            changed = deepcopy(original)
            mutate(changed)
            encoded = composed.encoded(changed)
            with self.assertRaisesRegex(ValueError, "V3 frozen input profile differs"):
                composed.validate_profile(raw, native.sha(raw), encoded, native.sha(encoded))

    def test_build_mismatch_refuses_before_creating_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pins = inputs(root, fixture())
            (root / "build.json").write_bytes(b"{}\n")
            with patch.object(composed.provenance, "execute") as dispatch:
                with self.assertRaisesRegex(ValueError, "build manifest bytes differ"):
                    execute(root, pins)
                dispatch.assert_not_called()
            self.assertFalse((root / "run").exists())

    def test_captured_paths_survive_caller_change_and_failure_never_redispatches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pins = inputs(root, fixture())
            original = (root / "admission.json").read_bytes()
            calls = []

            def intercepted(admission, build, profile, output, *inner_pins):
                calls.append(output)
                (root / "admission.json").write_bytes(b"changed caller path\n")
                self.assertEqual(admission.read_bytes(), original)
                for path in (admission, build, profile):
                    self.assertEqual(path.parent, root / "run")
                    self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
                raise RuntimeError("explicit boundary failure; no native success constructed")

            with patch.object(composed.provenance, "execute", side_effect=intercepted):
                with self.assertRaisesRegex(RuntimeError, "explicit boundary failure"):
                    execute(root, pins)
            self.assertEqual(len(calls), 1)
            failure = native.owned.read_json(root / "run" / composed.FAILURE)
            self.assertEqual(failure["status"], "FAILED_OR_UNKNOWN_NOT_NOUPDATE")
            self.assertFalse((root / "run" / composed.FINISH).exists())
            self.assertFalse((root / "run/parent-next-use").exists())
            (root / "admission.json").write_bytes(original)
            with patch.object(composed.provenance, "execute") as dispatch:
                with self.assertRaises(FileExistsError):
                    execute(root, pins)
                dispatch.assert_not_called()

    def test_existing_or_redirected_output_never_dispatches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pins = inputs(root, fixture())
            (root / "run").mkdir()
            with patch.object(composed.provenance, "execute") as dispatch:
                with self.assertRaises(FileExistsError):
                    execute(root, pins)
                dispatch.assert_not_called()
            (root / "redirect").symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "unredirected V3 output parent"):
                composed.execute(root / "admission.json", root / "build.json", root / "profile.json",
                                 root / "redirect/new-run", *pins)


class ActualNativeProvenancePairTests(unittest.TestCase):
    def setUp(self):
        kept = os.environ.get("TRNM_NATIVE_PROVENANCE_PAIR_ARTIFACTS")
        if kept:
            self.root = Path(kept) / self._testMethodName
            self.root.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name)

    def real_admission(self):
        executable = os.environ.get("TRNM_NATIVE_HEAD_EVAL")
        manifest = os.environ.get("TRNM_NATIVE_HEAD_BUILD_MANIFEST")
        chain_commit = os.environ.get("TRNM_NATIVE_HEAD_CHAIN_COMMIT")
        chain_tree = os.environ.get("TRNM_NATIVE_HEAD_CHAIN_TREE")
        if not all((executable, manifest, chain_commit, chain_tree)):
            self.skipTest("actual ELF, original build manifest and frozen Chain source pair are required")
        admission = fixture()
        build_raw = native.owned.read_bytes(manifest)
        admission["source_pair"]["hepta"] = native.owned.decode(build_raw)["git_anchor"]
        admission["source_pair"]["chain"] = dict(commit=chain_commit, tree=chain_tree)
        admission["native_executable"] = str(Path(executable).resolve())
        admission["native_executable_sha256"] = native.sha(
            native.owned.read_bytes(executable, 512 * 1024 * 1024))
        admission["native_build_manifest_sha256"] = native.sha(build_raw)
        native.validate_build(build_raw, admission)
        return admission, build_raw

    def run_case(self, admission, build_raw):
        pins = inputs(self.root, admission, build_raw)
        result = execute(self.root, pins)
        self.assertEqual(composed.review(self.root / "run", *pins), result)
        self.assertEqual(len(result["collector_identities"]), 4)
        for key in composed.FALSE_FLAGS:
            self.assertIs(result[key], False)
        return result, pins

    def test_actual_selection_four_cold_arms_and_immutable_readback(self):
        admission, build = self.real_admission()
        result, pins = self.run_case(admission, build)
        self.assertEqual(result["original_decision"], "Selection")
        self.assertEqual(result["selected_head_digest"], admission["candidate"]["head_digest"])
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=1, denominator=1))
        costs = result["batch_costs"]
        for kind in ("cpu_ns", "wall_ns"):
            self.assertGreater(costs["parent_next_use"][kind], 0)
            self.assertEqual(costs["four_arm_total"][kind],
                             costs["original_three_arm_total"][kind] + costs["parent_next_use"][kind])
        root = self.root / "run"
        saved_completion = (root / composed.FINISH).read_bytes()
        for relative, mutate in (
            ("parent-next-use/requests/parent_next_use.json", lambda x: x.update(head=admission["candidate"])),
            ("parent-next-use/attempts/parent_next_use.json", lambda x: x["cost"].update(cpu_ns=0)),
            ("V2_PROFILE.json", lambda x: x.update(provenance_authenticated=True)),
            ("DISPATCH_GUARD.json", lambda x: x.update(may_dispatch_again=True)),
        ):
            path = root / relative
            before = path.read_bytes()
            changed = native.owned.decode(before)
            mutate(changed)
            path.write_bytes(composed.encoded(changed))
            forged = deepcopy(result)
            forged["artifacts"] = native.inventory(root, excluded=(composed.FINISH,))
            (root / composed.FINISH).write_bytes(composed.encoded(forged))
            try:
                with self.subTest(relative=relative), self.assertRaises(ValueError):
                    composed.review(root, *pins)
            finally:
                path.write_bytes(before)
                (root / composed.FINISH).write_bytes(saved_completion)
        self.assertEqual(composed.review(root, *pins), result)

        # Preserve every original process record, but move the nested archive.
        # A new outer location cannot adopt that old three-arm dispatch.
        moved = self.root / "relocated-outer"
        moved.mkdir(mode=0o700)
        for path in root.iterdir():
            if path.is_file() and path.name != composed.FINISH:
                shutil.copy2(path, moved / path.name)
        shutil.copytree(root / "guard-sources", moved / "guard-sources")
        shutil.copytree(root / "provenance-v2", moved / "provenance-v2")
        with self.assertRaisesRegex(ValueError, "V3 original archive location differs"):
            composed._review(moved, *pins, completed=False)

    def test_actual_noupdate_has_zero_parent_paired_gain(self):
        admission, build = self.real_admission()
        admission["candidate"]["weights_q24"] = list(admission["parent"]["weights_q24"])
        admission["candidate"]["bias_q24"] = list(admission["parent"]["bias_q24"])
        admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
        result, _ = self.run_case(admission, build)
        self.assertEqual(result["original_decision"], "NoUpdate")
        self.assertEqual(result["selected_head_digest"], result["parent_head_digest"])
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=0, denominator=1))

    def test_actual_later_regression_keeps_original_selection(self):
        admission, build = self.real_admission()
        admission["next_use_rows"][0]["expected_action_id"] = "read"
        result, _ = self.run_case(admission, build)
        self.assertEqual(result["original_decision"], "Selection")
        self.assertEqual(result["selected_head_digest"], admission["candidate"]["head_digest"])
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=-1, denominator=1))

    def test_real_failed_child_preserves_nested_failure_and_no_parent_later(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("real collector failure control requires Linux wait4 and /proc")
        admission = fixture()
        admission["native_executable"] = str(Path(shutil.which("false")).resolve())
        admission["native_executable_sha256"] = native.sha(native.owned.read_bytes(admission["native_executable"]))
        pins = inputs(self.root, admission)
        with self.assertRaisesRegex(ValueError, "native child failed"):
            execute(self.root, pins)
        root = self.root / "run"
        self.assertTrue((root / composed.FAILURE).is_file())
        self.assertTrue((root / "provenance-v2" / composed.provenance.FAILURE).is_file())
        self.assertTrue((root / "provenance-v2/native-v1/EXECUTION_FAILURE.json").is_file())
        self.assertFalse((root / composed.FINISH).exists())
        self.assertFalse((root / "parent-next-use").exists())
        with self.assertRaises(FileExistsError):
            execute(self.root, pins)
        with self.assertRaisesRegex(ValueError, "failed V3 execution"):
            composed.review(root, *pins)


if __name__ == "__main__":
    unittest.main()
