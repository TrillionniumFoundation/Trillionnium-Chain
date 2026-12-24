"""Current shell caller source identity and strict inverse negative controls."""
import tempfile
from pathlib import Path
import unittest

from hia.tests import worker_audit_shell_projection as projection
from hia.tests import worker_audit_original as current

class WorkerAuditShellProjection(unittest.TestCase):
    def test_current_binding_and_exact_fourteenth_parent(self):
        captured, prior = projection.capture(projection.ROOT)
        self.assertEqual(set(prior), set(projection.ROWS))
        for path, raw in prior.items():
            self.assertEqual(projection.identity(raw), projection.ROWS[path][1])
            self.assertNotEqual(raw, captured[path])
        result = current.original_audit_binding()
        self.assertIs(result["shell_program_projection_applied"], True)
        self.assertIs(result["path_format_projection_applied"], True)
        self.assertEqual(result["retained_file_sha256"], current.ORIGINAL_SHA256)

    def test_old_or_mutated_bytes_never_bind_as_current(self):
        live, prior = projection.capture(projection.ROOT)
        for path in projection.ROWS:
            raw = live[path]
            for negative in (prior[path], raw + b"\n", raw[:-1], bytes([raw[0] ^ 1]) + raw[1:]):
                with self.subTest(path=path, extent=len(negative)), self.assertRaisesRegex(ValueError, "active Worker shell source identity differs"):
                    projection.inverse(path, negative)

    def test_current_capture_rejects_mutated_support_and_aliases(self):
        live, _ = projection.capture(projection.ROOT)
        for target in [*projection.EXTRA, projection.CAPSULE]:
            with tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp)
                for relative, raw in live.items():
                    projection.write(fixture, relative, raw)
                p = fixture / target
                p.write_bytes(p.read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "source differs|capsule identity differs"):
                    projection.capture(fixture)
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp)
            for relative, raw in live.items():
                projection.write(fixture, relative, raw)
            relative = next(iter(projection.ROWS))
            path = fixture / relative
            saved = path.with_suffix(".saved")
            path.rename(saved)
            path.symlink_to(saved)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                projection.capture(fixture)

    def test_unrecognized_projection_never_accepts_input(self):
        with self.assertRaisesRegex(ValueError, "unknown Worker shell projection path"):
            projection.inverse("other.rs", b"")
