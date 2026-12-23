import ast
import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
COMMON = ROOT / "hia/platform/node_init_io_v1/qualification_common.py"
_OLD_CENSUS_TAIL = "    pending = list(names)\n    inspected = set()\n    while pending:\n        name = pending.pop()\n        if name in inspected or not name.endswith(\".rs\"):\n            continue\n        inspected.add(name)\n        path = source_path(root, name)\n        text = path.read_text()\n        for literal in re.findall(r'include_(?:str|bytes)!\\s*\\(\\s*\"([^\"]+)\"', text):\n            included = (path.parent / literal).resolve()\n            require(included.is_relative_to(root), \"Rust include leaves checkout\")\n            relative = included.relative_to(root).as_posix()\n            if relative not in names:\n                names.add(relative)\n                pending.append(relative)\n    return tuple(sorted(names))\n"
_NEW_CENSUS_TAIL = "    names = _rust_include_closure(root, names, (p.parent for p in package_manifests(root)))\n    return tuple(sorted(names))\n"
HELPERS = (
    "_rust_include_literal", "_rust_include_tokens", "_rust_include_argument", "_rust_include_closure",
    "regular", "source_path",
)
def require(ok, diagnostic):
    if not ok:
        raise ValueError(diagnostic)
source = COMMON.read_bytes()
tree = ast.parse(source)
selected = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in HELPERS]
if len(selected) != len(HELPERS):
    raise ValueError("complete actual include helper declarations are required")
namespace = {"Path": Path, "re": re, "stat": stat, "require": require}
exec(compile(ast.Module(body=selected, type_ignores=[]), str(COMMON), "exec"), namespace)
closure = namespace["_rust_include_closure"]


class RustIncludeClosureTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.pkg = self.root / "pkg"
        self.put("pkg/Cargo.toml", '[package]\nname="fixture"\nversion="0.1.0"\n')
    def put(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value.encode() if isinstance(value, str) else value)
        return path
    def walk(self, text, *, packages=None, trace=None):
        self.put("pkg/src/lib.rs", text)
        return closure(self.root, {"pkg/src/lib.rs"}, packages or [self.pkg], trace=trace)

    def test_transitive_code_include_adds_concat_manifest_data(self):
        self.put("pkg/src/part.inc",
                 'include_bytes!(concat!(env!("CARGO_MANIFEST_DIR"), "/payload.bin"));')
        self.put("pkg/payload.bin", b"\0\xff")
        trace = []
        found = self.walk('include!("part.inc");', trace=trace)
        self.assertEqual(found, {"pkg/src/lib.rs", "pkg/src/part.inc", "pkg/payload.bin"})
        self.assertEqual([r["kind"] for r in trace], ["include", "include_bytes"])

    def test_bytes_and_text_rust_named_data_never_recurse(self):
        self.put("pkg/src/blob.rs", b'\xffinclude!("../../../forbidden.rs");')
        self.put("pkg/src/text.rs", 'include!(UNKNOWN); this is opaque data')
        found = self.walk('include_bytes!("blob.rs"); include_str!("text.rs");')
        self.assertEqual(found, {"pkg/src/lib.rs", "pkg/src/blob.rs", "pkg/src/text.rs"})

    def test_included_code_keeps_original_crate_environment(self):
        self.put("shared/Cargo.toml", '[package]\nname="not_the_compiling_crate"\nversion="0.1.0"\n')
        self.put("shared/part.rs",
                 'include_bytes!(concat!(env!("CARGO_MANIFEST_DIR"), "/right.dat"));')
        self.put("pkg/right.dat", b"right")
        self.put("shared/right.dat", b"wrong")
        found = self.walk('include!("../../shared/part.rs");', packages=[self.pkg, self.root / "shared"])
        self.assertEqual(found, {"pkg/src/lib.rs", "shared/part.rs", "pkg/right.dat"})

    def test_comments_literals_and_nested_comments_do_not_create_edges(self):
        text = '''
// include!("comment.rs");
/* outer /* include_bytes!("nested.dat"); */ include!("outer.rs"); */
const S: &str = r##"include!("raw.rs");"##;
const B: &[u8] = br#"include_bytes!("byte.dat");"#;
const C: char = '"';
const Q: &str = "include!(\\"quoted.rs\\");";
include_bytes!("real.dat");
'''
        self.put("pkg/src/real.dat", b"real")
        self.assertEqual(self.walk(text), {"pkg/src/lib.rs", "pkg/src/real.dat"})

    def test_nested_concat_raw_string_and_rust_escapes(self):
        self.put("pkg/assets/data.bin", b"payload")
        text = r'include_bytes!(concat!(env!("CARGO_MANIFEST_DIR"), concat!("/\u{61}ssets/", r#"data.bin"#)),);'
        self.assertEqual(self.walk(text), {"pkg/src/lib.rs", "pkg/assets/data.bin"})
        self.assertEqual(namespace["_rust_include_literal"]("string", r"\x64ata.bin"), "data.bin")

    def test_escaping_symlink_and_hardlink_inputs_are_refused(self):
        with self.assertRaisesRegex(ValueError, "leaves checkout"):
            self.walk('include_bytes!("../../../outside.dat");')
        self.put("pkg/src/target.dat", b"data")
        (self.root / "pkg/src/link.dat").symlink_to("target.dat")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.walk('include_bytes!("link.dat");')
        os.link(self.root / "pkg/src/target.dat", self.root / "pkg/src/hard.dat")
        with self.assertRaisesRegex(ValueError, "linked source"):
            self.walk('include_bytes!("hard.dat");')

    def test_unknown_expressions_and_unbound_environments_are_refused(self):
        for text, diagnostic in (
            ('include_bytes!(UNKNOWN);', "unsupported Rust include path expression"),
            ('include!(concat!(env!("OUT_DIR"), "/generated.rs"));', "unsupported Rust include environment"),
            (r'include_bytes!("bad\0path");', "contains NUL"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, diagnostic):
                self.walk(text)
        self.put("loose.rs", 'include_bytes!(concat!(env!("CARGO_MANIFEST_DIR"), "/data"));')
        with self.assertRaisesRegex(ValueError, "unsupported Rust include environment"):
            closure(self.root, {"loose.rs"}, [])

    def test_missing_data_is_bound_but_missing_code_fails(self):
        self.assertEqual(self.walk('include_bytes!("not-present.dat");'),
                         {"pkg/src/lib.rs", "pkg/src/not-present.dat"})
        with self.assertRaises(FileNotFoundError):
            self.walk('include!("not-present.rs");')

    def test_code_cycle_has_finite_metadata_walk(self):
        self.put("pkg/src/part.rs", 'include!("lib.rs");')
        trace = []
        self.assertEqual(self.walk('include!("part.rs");', trace=trace),
                         {"pkg/src/lib.rs", "pkg/src/part.rs"})
        self.assertEqual(len(trace), 2)

    def test_exact_inverse_retains_all_other_common_gates(self):
        start = source.index(b"def _rust_include_literal(")
        end = source.index(b"def source_census(", start)
        helpers = source[start:end]
        declarations = ast.parse(helpers)
        self.assertEqual([n.name for n in declarations.body if isinstance(n, ast.FunctionDef)],
                         list(HELPERS[:4]))
        restored = source[:start] + source[end:]
        self.assertEqual(restored.count(_NEW_CENSUS_TAIL.encode()), 1)
        restored = restored.replace(_NEW_CENSUS_TAIL.encode(), _OLD_CENSUS_TAIL.encode(), 1)
        self.assertEqual(len(restored), 27218)
        self.assertEqual(hashlib.sha256(restored).hexdigest(),
                         "6e6c8d95f729f9bbd6dc13d212b0b1343a3ea8dd597d6d54d216947bb1f9ecb7")
        census = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "source_census")
        calls = [n for n in ast.walk(census) if isinstance(n, ast.Call)
                 and isinstance(n.func, ast.Name) and n.func.id == "_rust_include_closure"]
        self.assertEqual(len(calls), 1)
        cleanup = ROOT / "hia/platform/node_init_cleanup_v1/qualification_common.py"
        if cleanup.exists():
            cleanup_text = cleanup.read_text()
            cleanup_tree = ast.parse(cleanup_text)
            actual = {n.name: ast.get_source_segment(cleanup_text, n) for n in cleanup_tree.body
                      if isinstance(n, ast.FunctionDef)}
            reference = {n.name: ast.get_source_segment(source.decode(), n) for n in tree.body
                         if isinstance(n, ast.FunctionDef)}
            for name in HELPERS:
                self.assertEqual(actual.get(name), reference[name], name)
            cleanup_census = next(n for n in cleanup_tree.body
                                  if isinstance(n, ast.FunctionDef) and n.name == "source_census")
            cleanup_calls = [n for n in ast.walk(cleanup_census) if isinstance(n, ast.Call)
                             and isinstance(n.func, ast.Name) and n.func.id == "_rust_include_closure"]
            self.assertEqual(len(cleanup_calls), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
