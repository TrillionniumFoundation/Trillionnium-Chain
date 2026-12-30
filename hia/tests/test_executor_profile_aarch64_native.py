"""Actual archive, source-ownership, output-path and typed-bridge controls."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from hia.platform.executor_profile_aarch64_v1 import build as b


class ExecutorProfileAarch64NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = Path(os.environ["TRNM_EXECUTOR_PROFILE_ARCHIVE"])
        cls.raw = b.read_file(cls.archive)
        report_path=Path(os.environ["TRNM_EXECUTOR_ARM_PROFILE_BUILD_REPORT"])
        report_raw=b.read_file(report_path)
        b.require(b.identity(report_raw)["sha256"]==os.environ["TRNM_EXECUTOR_ARM_PROFILE_BUILD_REPORT_SHA256"],"actual complete build report pin")
        report=json.loads(report_raw)
        b.require(report["status"]=="EMITTED_AND_VALIDATED_ARM_PROFILE_ACTUAL_SLICES_NOT_EXECUTED","actual emitted ARM build")
        cls.expected=report["native"]
        b.inspect_archive(cls.raw,cls.expected)

    def test_actual_archive_and_complete_text(self):
        value = b.inspect_archive(self.raw,self.expected)
        self.assertEqual(value["symbol"], b.SYMBOL)
        self.assertEqual(value["undefined_imports"], ["abort","memset"])
        self.assertGreater(value["relocations"], 0)
        self.assertEqual(value["core_functions"],48)
        self.assertGreater(value["text"]["bytes"], 0)

    def test_archive_mutations_reject(self):
        for at in (0, 7, 8, 63, len(self.raw) // 2, len(self.raw) - 1):
            raw = bytearray(self.raw)
            raw[at] ^= 1
            with self.subTest(offset=at), self.assertRaisesRegex(ValueError, "archive identity"):
                b.inspect_archive(bytes(raw),self.expected)
        for raw in (self.raw[:-1], self.raw + b"\n", b""):
            with self.assertRaisesRegex(ValueError, "archive identity"):
                b.inspect_archive(raw,self.expected)

    def test_canonical_external_output_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="trnm-profile-paths-") as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            link = root / "alias"
            link.symlink_to(real, target_is_directory=True)
            file = root / "existing"
            file.write_bytes(b"keep")
            good = root / "fresh"
            self.assertEqual(b.fresh_output(good), good)
            bad = (root, file, link, link / "new", real / ".." / "new",
                   b.ROOT / "new-native-output")
            for path in bad:
                with self.subTest(path=str(path)), self.assertRaisesRegex(ValueError, "fresh canonical"):
                    b.fresh_output(path)
            self.assertFalse(good.exists())
            self.assertEqual(file.read_bytes(), b"keep")
            self.assertEqual(list(real.iterdir()), [])

    def test_source_link_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="trnm-profile-files-") as directory:
            root = Path(directory)
            original = root / "source"
            original.write_bytes(b"source")
            self.assertEqual(b.read_file(original), b"source")
            alias = root / "alias"
            alias.symlink_to(original)
            with self.assertRaisesRegex(ValueError, "noncanonical"):
                b.read_file(alias)
            hard = root / "hard"
            os.link(original, hard)
            for path in (original, hard):
                with self.assertRaisesRegex(ValueError, "one bounded regular"):
                    b.read_file(path)

    def test_wrong_compiler_refuses_before_output(self):
        with tempfile.TemporaryDirectory(prefix="trnm-profile-compiler-") as directory:
            root = Path(directory)
            compiler = root / "compiler"
            compiler.write_bytes(b"unqualified")
            output = root / "output"
            with self.assertRaisesRegex(ValueError, "compiler identity"):
                b.build(output, compiler)
            self.assertFalse(output.exists())

    def test_retained_functions_have_only_declared_changes(self):
        old = b.read_file(b.ROOT / "hia/src/bench/profile.hepta").decode()
        new = b.read_file(b.ROOT / b.SOURCE).decode()
        def functions(source):
            return {part.split("(", 1)[0][3:]: part for part in re.split(r"(?=^fn )", source, flags=re.M)
                    if part.startswith("fn ")}
        prior, current = functions(old), functions(new)
        self.assertEqual(set(current), {"f0", "bprof_value", "bprof_attributed",
                                        "bprof_entropy", "eprof_signed_add", "eprof_entropy_term",
                                        "eprof_shift_hi", "eprof_shift_lo", "eprof_pack128",
                                        "eprof_fma", "eprof_ln_invc", "eprof_ln_logc", "eprof_ln"})
        for name, count in (("bprof_value", 1), ("bprof_attributed", 2)):
            self.assertEqual(prior[name].count("int.add.checked"), count)
            self.assertEqual(current[name], prior[name].replace("int.add.checked", "int.add.wrap"))
        self.assertEqual(prior["bprof_entropy"].count('{"function":"fp64_add"}'), 3)
        self.assertEqual(current["bprof_entropy"], prior["bprof_entropy"].replace(
            '{"function":"fp64_add"}', '{"function":"eprof_signed_add"}').replace(
            '{"function":"bprof_entropy_term"}', '{"function":"eprof_entropy_term"}'))
        term = prior["bprof_entropy_term"].replace(
            "fn bprof_entropy_term(", "fn eprof_entropy_term(")
        self.assertEqual(term.count('{"function":"bench_ln"}'), 1)
        term = re.sub(r'call\([^,]+,([^)]+)\) \{"function":"bench_ln"\}',
                      r'call(\1) {"function":"eprof_ln"}', term)
        self.assertEqual(current["eprof_entropy_term"], term)
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(), b.SOURCE_PINS["hia/src/bench/profile.hepta"])

    def test_explicit_imports_preserve_original_entry(self):
        value = json.loads(b.read_file(b.ROOT / "hia/components.json"))
        current = value["includes"]["src/executor/profile.hepta"]
        self.assertEqual(current[0], {"source": "src/bench/profile.hepta",
            "functions": ["bprof_sat", "bprof_lead", "bprof_dominant", "bprof_entropy_term"]})
        self.assertEqual(current[1:], value["includes"]["src/bench/profile.hepta"])

    def test_real_typed_bridge(self):
        output = Path(os.environ["TRNM_EXECUTOR_PROFILE_CONTROL_OUTPUT"])
        output.mkdir()
        source = output / "typed.rs"
        bridge = json.dumps(str(b.ROOT / b.PREFIX / "bridge.rs"))
        original_path=Path(os.environ["TRNM_EXECUTOR_ARM_PROFILE_TYPED_ORIGINAL"])
        original_raw=b.read_file(original_path)
        self.assertEqual(b.identity(original_raw)["sha256"],os.environ["TRNM_EXECUTOR_ARM_PROFILE_TYPED_ORIGINAL_SHA256"])
        original=json.loads(original_raw)
        self.assertIn(original["machine"],("aarch64","arm64"))
        self.assertEqual(original["schema"],"trnm.profile.arm-original-typed-observations.v1")
        self.assertEqual(len(original["values"]),4)
        typed=TYPED.replace("BRIDGE_PATH",bridge)
        for index,value in enumerate(original["values"]):
            self.assertIs(type(value),int);self.assertTrue(0<=value<1<<64)
            typed=typed.replace("ACTUAL_ARM_ORIGINAL_"+str(index),hex(value))
        source.write_text(typed)
        binary = output / "typed-tests"
        argv = [os.environ["RUSTC"], "--edition=2021", "--test", "-Dwarnings",
            "-C", "opt-level=2", "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack",
            str(source), "-L", "native=" + str(self.archive.parent),
            "-l", "static=trnm_executor_profile_aarch64_v1", "-o", str(binary)]
        built = subprocess.run(argv, capture_output=True, timeout=120)
        (output / "compile.stdout.raw").write_bytes(built.stdout)
        (output / "compile.stderr.raw").write_bytes(built.stderr)
        self.assertEqual(built.returncode, 0, built.stderr.decode(errors="replace"))
        run = subprocess.run([str(binary), "--test-threads=1"], capture_output=True, timeout=120)
        (output / "tests.stdout.raw").write_bytes(run.stdout)
        (output / "tests.stderr.raw").write_bytes(run.stderr)
        self.assertEqual(run.returncode, 0, run.stderr.decode(errors="replace"))
        self.assertIn(b"3 passed; 0 failed; 0 ignored", run.stdout)
        image=b.elf_binding.bind_profile(b.archive_member(self.raw),binary,b.SYMBOL)
        (output / "report.json").write_bytes(b.encoded({"argv": argv, "tests": 3,
            "complete_relocated_native_image": image, "actual_elf": b.identity(b.read_file(binary)),
            "actual_native_archive": self.expected["archive"]}))


TYPED = r'''
#[path = BRIDGE_PATH]
mod bridge;
use bridge::{Error, OverflowPolicy as P};
#[test]
fn all_fifty_zero_values_are_native() {
    for metric in 0..50 {
        assert_eq!(bridge::value(metric, P::Checked, &[0; 17]), Ok(0));
    }
}
#[test]
fn checked_and_wrapping_are_metric_local() {
    let mut words = [0; 17];
    words[0] = u64::MAX;
    words[10] = 1;
    assert_eq!(bridge::value(14, P::Checked, &words), Err(Error::Native(bridge::OVERFLOW)));
    assert_eq!(bridge::value(14, P::Wrapping, &words), Ok(0));
    assert_eq!(bridge::value(0, P::Checked, &words), Ok(0));
    assert_eq!(bridge::value(8, P::Checked, &words), Ok(u64::MAX));
    words[12] = u64::MAX;
    words[14] = 1;
    assert_eq!(bridge::value(38, P::Checked, &words), Err(Error::Native(bridge::OVERFLOW)));
    assert_eq!(bridge::value(38, P::Wrapping, &words), Ok(0));
    assert_eq!(bridge::value(32, P::Checked, &words), Ok(1));
    // Actual ARM original release observations supplied by this run: wrapping stage totals make a
    // share greater than one, so the corresponding entropy is negative.
    for (stages, expected) in [
        ([u64::MAX, 3, 1], ACTUAL_ARM_ORIGINAL_0),
        ([u64::MAX, u64::MAX, 4], ACTUAL_ARM_ORIGINAL_1),
        ([1, u64::MAX, 3], ACTUAL_ARM_ORIGINAL_2),
        ([0x633db7805e7b0042, 0x0b3ec0778c0e0c34, 0xbe2e5d8161a9cd09],
         ACTUAL_ARM_ORIGINAL_3),
    ] {
        let mut profile = [0; 17];
        profile[12] = stages[0];
        profile[14] = stages[1];
        profile[16] = stages[2];
        assert_eq!(bridge::value(49, P::Wrapping, &profile), Ok(expected));
        assert_eq!(bridge::value(49, P::Checked, &profile),
                   Err(Error::Native(bridge::OVERFLOW)));
    }
}
#[test]
fn invalid_metric_returns_native_error() {
    assert_eq!(bridge::value(50, P::Checked, &[0; 17]), Err(Error::Native(4)));
}
'''


if __name__ == "__main__":
    unittest.main()
