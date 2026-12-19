"""One real linked call; both native phases private, no Rust production hook."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.platform.release_finality_shadow.build import ENTRY, LinkedShadow
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import frame
from hia.tests.test_release_finality_vote_transcript import FIXTURE


class FinalityCPlatformProfileTests(unittest.TestCase):
    def test_every_pinned_elf_check_is_preserved_with_only_two_guard_imports(self):
        import ast
        import copy
        from hia.tools.toolchain import pinned_toolchain
        pinned_toolchain()
        from hepta import elf_shared_abi as pinned
        from hia.platform.release_finality_shadow import c_platform_elf_profile as profile

        original = Path(pinned.__file__).read_bytes()
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "f9afbaa95a3aa5a9163546da42b601d3ac98648d8da68e6122008e381177ed02")
        reference = ast.parse(original)
        actual = ast.parse(Path(profile.__file__).read_bytes())
        # Module documentation identifies the distinct C platform profile.
        for tree in (reference, actual):
            self.assertIsInstance(tree.body[0], ast.Expr)
            self.assertIsInstance(tree.body[0].value.value, str)
            tree.body.pop(0)
        def imports(tree):
            matches = [node for node in tree.body if isinstance(node, ast.Assign)
                       and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                       and node.targets[0].id == "_ALLOWED_UNDEFINED"]
            self.assertEqual(len(matches), 1)
            return matches[0]
        old, new = imports(reference), imports(actual)
        self.assertEqual(ast.literal_eval(new.value.args[0]),
                         ast.literal_eval(old.value.args[0]) | {"__memcpy_chk", "__stack_chk_fail"})
        actual.body[actual.body.index(new)] = copy.deepcopy(old)
        self.assertEqual(ast.dump(actual, include_attributes=False),
                         ast.dump(reference, include_attributes=False))
        self.assertEqual(profile._ALLOWED_UNDEFINED - pinned._ALLOWED_UNDEFINED,
                         {"__memcpy_chk", "__stack_chk_fail"})

    def _fixture(self, root, source):
        import os
        root = Path(root)
        code, obj, library = root / "fixture.c", root / "fixture.o", root / "fixture.so"
        code.write_text(source)
        exports = root / "exports.map"
        exports.write_text("{ global: f0; local: *; };\n")
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
        subprocess.run(["/usr/bin/cc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fPIC", "-fvisibility=hidden", "-fno-ident",
                        "-U_FORTIFY_SOURCE", "-D_FORTIFY_SOURCE=3", "-fstack-protector-strong",
                        "-c", code, "-o", obj], env=env, check=True, capture_output=True, timeout=20)
        subprocess.run(["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs",
                        "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                        "--hash-style=both", "--version-script=" + str(exports), obj, "-lc",
                        "-o", library], env=env, check=True, capture_output=True, timeout=20)
        self.assertTrue(os.stat(library).st_size)
        return library, env

    def test_actual_checked_copy_and_stack_guard_preserve_ordinary_bytes(self):
        from hia.tools.toolchain import pinned_toolchain
        pinned_toolchain()
        from hepta import elf_shared_abi as pinned
        from hia.platform.release_finality_shadow import c_platform_elf_profile as profile
        source = r'''
#include <stddef.h>
#include <stdint.h>
extern void *checked_copy(void *, const void *, size_t, size_t) __asm__("__memcpy_chk");
__attribute__((visibility("default")))
uint64_t f0(const unsigned char *input, uint64_t size, unsigned char *output, uint64_t capacity) {
    if (!input || !output || size > 32 || capacity < size) return UINT64_MAX;
    unsigned char owned[32];
    checked_copy(owned, input, (size_t)size, sizeof owned);
    checked_copy(output, owned, (size_t)size, (size_t)capacity);
    return size;
}
'''
        with tempfile.TemporaryDirectory(prefix="trnm-finality-checked-copy-") as tmp:
            root = Path(tmp)
            library, env = self._fixture(root, source)
            dynamic = profile.inspect_owned_shared_elf(library.read_bytes(), ("f0",))
            self.assertLessEqual({"__memcpy_chk", "__stack_chk_fail"},
                                 set(dynamic["unresolved_imports"]))
            self.assertEqual(dynamic["dynamic_exports"], ["f0"])
            with self.assertRaisesRegex(pinned.ELFSharedABIRejected, "unreviewed external import"):
                pinned.inspect_owned_shared_elf(library.read_bytes(), ("f0",))
            client = root / "client.c"
            client.write_text(r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
extern uint64_t f0(const unsigned char *, uint64_t, unsigned char *, uint64_t);
int main(void) {
    unsigned char input[32], output[40];
    for (unsigned i=0; i<32; ++i) input[i]=(unsigned char)(i+1);
    for (unsigned n=0; n<=32; ++n) {
        memset(output, 165, sizeof output);
        if (f0(input,n,output,sizeof output)!=n || memcmp(input,output,n)) return 10;
        for (unsigned i=n; i<sizeof output; ++i) if (output[i]!=165) return 11;
    }
    puts("33 ordinary checked-copy cases passed");
    return 0;
}
''')
            executable = root / "client"
            subprocess.run(["/usr/bin/cc", "-std=c17", "-O2", "-Wall", "-Wextra", "-Werror",
                            client, "-L" + str(root), "-l:fixture.so", "-Wl,-rpath," + str(root),
                            "-o", executable], env=env, check=True, capture_output=True, timeout=20)
            result = subprocess.run([executable], env=env, check=True, capture_output=True, timeout=10)
            self.assertEqual(result.stdout, b"33 ordinary checked-copy cases passed\n")
            self.assertEqual(result.stderr, b"")

    def test_an_unreviewed_actual_libc_import_is_still_refused(self):
        from hia.platform.release_finality_shadow import c_platform_elf_profile as profile
        source = r'''
#include <stdio.h>
__attribute__((visibility("default"))) int f0(void) { return puts("ordinary fixture"); }
'''
        with tempfile.TemporaryDirectory(prefix="trnm-finality-import-refusal-") as tmp:
            library, _ = self._fixture(tmp, source)
            with self.assertRaisesRegex(profile.ELFSharedABIRejected, "unreviewed external import: puts"):
                profile.inspect_owned_shared_elf(library.read_bytes(), ("f0",))


class ReleaseFinalityLinkedShadowTests(unittest.TestCase):
    def test_linked_native_stages_match_locked_node(self):
        bundle, committee, context = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        changed = json.loads(bundle)
        sig = bytearray.fromhex(changed["commit"]["votes"][-1]["signature"])
        sig[-1] ^= 128
        changed["commit"]["votes"][-1]["signature"] = sig.hex()
        triples = [
            (bundle, committee, context),
            (canonical(changed), committee, context),
            (bundle, committee, canonical({**json.loads(context), "parent": "ff"*32})),
            (bundle, b" "+committee, context),
            (bundle+b"\n", committee, context),
        ]
        expected = []
        with tempfile.TemporaryDirectory(prefix="trnm-linked-finality-oracle-") as tmp:
            root = Path(tmp)
            probe, env, original = build_public_probe(root)
            paths = [root / f"arg-{i}.json" for i in range(3)]
            for triple in triples:
                for path, value in zip(paths, triple):
                    path.write_bytes(value)
                got = subprocess.run([str(probe), *map(str, paths)], env=env,
                                     timeout=30, capture_output=True, check=False)
                self.assertEqual(got.returncode, 0 if len(expected) == 0 else 21)
                expected.append(got.stdout)
        self.assertEqual(len(expected[0]), 402)
        self.assertEqual(expected[1:], [b""]*4)

        sample = frame(*triples[0])
        guard = b"G"*410
        queries = [([frame(*triple), guard], accepted) for triple, accepted in zip(triples, expected)]
        queries += [([sample, guard[:401]], b""), ([sample[:-1], guard], b""),
                    ([b"RLF2P001"+sample[8:], guard], b""),
                    ([sample, guard], expected[0])]
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), LinkedShadow(backend) as linked:
                self.assertEqual(linked.receipt["exports"], [ENTRY])
                self.assertFalse(linked.receipt["production_authority"])
                names = {data["symbol"] for data in linked.receipt["units"].values()}
                self.assertEqual(len(names), 2)
                self.assertLessEqual(names, set(linked.receipt["bridge_symbols"]["undefined"]))
                self.assertTrue(names.isdisjoint(linked.receipt["dynamic"]["unresolved_imports"]))
                emitted = linked.call_many([(ENTRY, p) for p, _ in queries])
                for (args, accepted), call in zip(queries, emitted, strict=True):
                    call.require_returned()
                    self.assertEqual(call.arguments[0], args[0])
                    self.assertEqual(call.value == 0, bool(accepted))
                    self.assertEqual(call.arguments[1], accepted+args[1][len(accepted):])
                print(json.dumps({"backend": backend, "elf_sha256": linked.artifact_sha256,
                                  "facts_sha256": hashlib.sha256(expected[0]).hexdigest(),
                                  "original_node_sha256": original, "denied": 7,
                                  "dynamic": linked.receipt["dynamic"]}, sort_keys=True), flush=True)
