"""Strict active-fourteen source binding and preserved original audit format."""
import ast
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from hia.tests import worker_audit_original as reference
from hia.tests import worker_audit_verified_thirteenth_parent as history
from hia.platform.worker_decisions import static_build, qualify


class AuditPathFormatRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = (
            reference.AUDIT, reference.JSONL_LIB,
            reference.PATH_FORMAT_BOUNDARY, reference.PATH_FORMAT_NATIVE,
            reference.QUERY_OFFSETS_BOUNDARY, reference.QUERY_OFFSETS_NATIVE,
            reference.LOOKUP_BOUNDARY, reference.LOOKUP_NATIVE,
            reference.INDEX_VALIDATION_BOUNDARY, reference.INDEX_VALIDATION_NATIVE,
            reference.QUERY_BOUNDARY, reference.PROVENANCE_BOUNDARY,
            reference.PROVENANCE_NATIVE, *(row[0] for row in reference.QUERY_NATIVE_SOURCES),
        )
        cls.files = {rel: (reference.ROOT / rel).read_bytes() for rel in paths}
        cls.active = cls.files[reference.AUDIT]
        cls.parent = reference.recover_path_format_parent(cls.active)
        cls.parent_lib = reference.recover_path_format_lib_parent(cls.files[reference.JSONL_LIB])

    def install(self, root, replacements=None):
        for rel, raw in {**self.files, **(replacements or {})}.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)

    def test_exact_fourteenth_parent_and_original_are_independently_bound(self):
        binding = reference.original_audit_binding()
        self.assertEqual((len(self.parent), sha256(self.parent).hexdigest()),
                         (154511, reference.QUERY_OFFSETS_ACTIVE_SHA256))
        self.assertEqual((len(self.parent_lib), sha256(self.parent_lib).hexdigest()),
                         (5511, reference.QUERY_OFFSETS_LIB_ACTIVE_SHA256))
        original = reference.read_original_audit()
        self.assertEqual((len(original), sha256(original).hexdigest()),
                         (21031, reference.ORIGINAL_SHA256))
        self.assertEqual(reference.recover_original_audit(self.parent), original)
        self.assertIs(binding["path_format_projection_applied"], True)
        self.assertEqual(binding["active_file_sha256"], reference.PATH_FORMAT_ACTIVE_SHA256)
        self.assertEqual(binding["query_offsets_selected_source"], "verified_path_format_parent")
        self.assertEqual(binding["query_offsets_lib_file_bytes"], 5511)

    def test_historical_files_and_extra_bytes_never_bind_as_current(self):
        original = reference.recover_original_audit(self.parent)
        for raw in (self.parent, original, b"\n" + self.active,
                    self.active + b"\n", self.active[:-1]):
            with self.assertRaises(ValueError):
                reference.recover_path_format_parent(raw)
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.install(root, {reference.AUDIT: raw})
                with self.assertRaises(ValueError):
                    reference.original_audit_binding(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.install(root, {reference.JSONL_LIB: self.parent_lib})
            with self.assertRaisesRegex(ValueError, "path format lib identity"):
                reference.original_audit_binding(root)

    def test_selected_default_and_retained_bodies_cannot_drift(self):
        start, end = reference.path_format_selected_region(self.active)
        region = self.active[start:end]
        for before, after in (
            (b"#[cfg(not(worker_decisions_hia))]", b"#[cfg(worker_decisions_hia)]"),
            (b"path.as_os_str().as_bytes()", b"b\"ignored.md\""),
            (b'.expect("native audit path format contract")', b".unwrap_or(false)"),
            (b'ext.eq_ignore_ascii_case("md")', b'ext.eq_ignore_ascii_case("txt")'),
            (b"AuditExportFormat::Markdown", b"AuditExportFormat::Jsonl"),
        ):
            self.assertIn(before, region)
            changed = self.active[:start] + region.replace(before, after, 1) + self.active[end:]
            with self.assertRaisesRegex(ValueError, "path format region"):
                reference.recover_path_format_parent(changed)

    def test_unrelated_existing_code_and_selected_test_tail_are_immutable(self):
        for before, after in (
            (b'pub(crate) fn audit_export_index_path(', b'pub(crate) fn changed_index_path('),
            (b"selected_audit_path_format_preserves_raw_unix_extension_semantics",
             b"renamed_audit_path_format_test"),
            (b"1_048_577", b"1_048_576"),
        ):
            self.assertIn(before, self.active)
            with self.assertRaises(ValueError):
                reference.recover_path_format_parent(self.active.replace(before, after, 1))
        retained = reference.converter_block(
            self.active, reference.PATH_FORMAT_RETAINED_DECLARATION)
        original = retained.replace(reference.PATH_FORMAT_RETAINED_DECLARATION,
                                    reference.PATH_FORMAT_DECLARATION, 1)
        self.assertEqual(original, reference.converter_block(self.parent,
                                                             reference.PATH_FORMAT_DECLARATION))

    def test_native_boundary_source_and_module_declaration_fail_closed(self):
        for relative in (reference.PATH_FORMAT_BOUNDARY, reference.PATH_FORMAT_NATIVE):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.install(root, {relative: self.files[relative] + b"\n"})
                with self.assertRaisesRegex(ValueError, "path format .*source identity"):
                    reference.original_audit_binding(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.install(root)
            path = root / reference.PATH_FORMAT_NATIVE
            original = path.with_suffix(".saved")
            path.rename(original)
            path.symlink_to(original)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                reference.original_audit_binding(root)
        lib = self.files[reference.JSONL_LIB]
        changed = lib.replace(reference.PATH_FORMAT_LIB_ADDITION, b"", 1)
        self.assertEqual(changed, self.parent_lib)
        with self.assertRaisesRegex(ValueError, "path format lib identity"):
            reference.recover_path_format_lib_parent(changed)

    def test_selfhost_u32_abi_and_borrowed_path_have_no_fallback(self):
        boundary = self.files[reference.PATH_FORMAT_BOUNDARY]
        self.assertIn(b") -> u32;", boundary)
        self.assertNotIn(b") -> u64;", boundary)
        self.assertNotIn(b"verdict >> 32", boundary)
        self.assertIn(b"match verdict {", boundary)
        self.assertIn(b"_ => Err(InvalidNativeFormat)", boundary)
        self.assertIn(b"path.as_ptr()", boundary)
        self.assertIn(b"path.len()", boundary)
        self.assertIn(b"output != [0xa5; 7]", boundary)
        self.assertIn(b"scratch != [0x7d; 17]", boundary)
        for forbidden in (b".extension(", b"to_str(", b"eq_ignore_ascii_case", b"unwrap_or",
                          b"65536", b"1048576", b"100000", b"to_vec(", b"Vec::"):
            self.assertNotIn(forbidden, boundary)

    def test_prior_91_guard_bodies_and_capsules_keep_original_identities(self):
        captured = history.historical_sources()
        self.assertEqual(history.CAPSULE_BYTES, 85574)
        self.assertEqual(sum(row[-1] for row in history.PARENT_TESTS.values()), 91)
        for kind, (name, size, digest, count) in history.PARENT_TESTS.items():
            raw = captured[kind]
            self.assertEqual((len(raw), sha256(raw).hexdigest()), (size, digest))
            methods = [node.name for node in ast.walk(ast.parse(raw))
                       if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
            self.assertEqual(len(methods), count)
            current = (Path(history.__file__).with_name(name)).read_bytes()
            current_hook, parent_hook = history.HOOKS[kind]
            self.assertEqual(current.replace(current_hook, parent_hook, 1), raw)

    def test_archive_extends_the_previous_29_entries_and_preserves_export_order(self):
        self.assertEqual(len(static_build.ENTRIES), 30)
        self.assertEqual(sha256(repr(static_build.ENTRIES[:-1]).encode()).hexdigest(),
                         "2f0d8bcadb8f35a03f2875d590a9a5944732968063d9f9c21328864e51c2d753")
        self.assertEqual(static_build.ENTRIES[-1],
                         ("audit_path_format", reference.PATH_FORMAT_NATIVE,
                          "trnm_worker_audit_path_format_hia_v1"))
        self.assertIn("trnm_worker_audit_path_format_hia_v1",
                      static_build.required_symbols("ordinary"))
        self.assertIn("trnm_worker_audit_path_format_hia_v1",
                      static_build.required_symbols("unit-test"))
        handler = reference.converter_block(self.active, b"pub(crate) fn handle_export_audit(")
        before = reference.converter_block(self.parent, b"pub(crate) fn handle_export_audit(")
        self.assertEqual(handler, before)
        added = {name for name in qualify.ADDED_TESTS if "native_audit_path_format_tests" in name}
        self.assertEqual(len(added), 3)


def load_tests(loader, standard_tests, pattern):
    """Use the verified fourteenth parent for the exact 8 retained guards."""
    from hia.tests.worker_audit_verified_fourteenth_parent import verified_fourteenth_suite
    return verified_fourteenth_suite(loader, Path(__file__), kind="path_format")
