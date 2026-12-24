"""Finite tests of actual linked ELF bytes; no Rust or native mutation execution."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports


class GenerationOptimizedNativeMutationV31Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix='trnm-v31-elf-exports-')
        cls.addClassCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        source, image = directory / 'exports.S', directory / 'exports.so'
        source.write_text('''
.text
.globl alpha
.type alpha, @function
alpha:
    ret
.size alpha, .-alpha
.globl beta
.type beta, @function
beta:
    jmp imported_function@PLT
.size beta, .-beta
.globl untyped
untyped:
    ret
.globl zero_sized
.type zero_sized, @function
zero_sized:
    ret
.weak weak_function
.type weak_function, @function
weak_function:
    ret
.size weak_function, .-weak_function
.globl protected_function
.protected protected_function
.type protected_function, @function
protected_function:
    ret
.size protected_function, .-protected_function
.globl hidden_function
.hidden hidden_function
.type hidden_function, @function
hidden_function:
    ret
.size hidden_function, .-hidden_function
.section .note.GNU-stack,"",@progbits
''', encoding='ascii')
        subprocess.run(['/usr/bin/cc', '-shared', '-nostdlib', '-Wl,--build-id=none',
                        '-Wl,-z,noexecstack', str(source), '-o', str(image)],
                       check=True, capture_output=True, timeout=30)
        cls.raw = image.read_bytes()
        cls.expected = ('alpha', 'beta', 'untyped', 'zero_sized',
                        'weak_function', 'protected_function')
        cls.header = struct.unpack_from('<16sHHIQQQIHHHHHH', cls.raw)
        cls.sections = [struct.unpack_from('<IIQQQQIIQQ', cls.raw, cls.header[6] + 64 * index)
                        for index in range(cls.header[12])]
        cls.dynamic_index = next(index for index, section in enumerate(cls.sections)
                                 if section[1] == 11)
        cls.dynamic = cls.sections[cls.dynamic_index]
        cls.static_index = next(index for index, section in enumerate(cls.sections)
                                if section[1] == 2)
        strings = cls.sections[cls.dynamic[6]]
        cls.strings_at, cls.strings_size = strings[4], strings[5]
        names = cls.raw[cls.strings_at:cls.strings_at + cls.strings_size]
        cls.symbols = {}
        for offset in range(cls.dynamic[4], cls.dynamic[4] + cls.dynamic[5], 24):
            entry = struct.unpack_from('<IBBHQQ', cls.raw, offset)
            name = names[entry[0]:names.index(b'\0', entry[0])].decode('ascii')
            cls.symbols[name] = (offset, entry)
        static = cls.sections[cls.static_index]
        strings = cls.sections[static[6]]
        names = cls.raw[strings[4]:strings[4] + strings[5]]
        cls.static_symbols = {}
        for offset in range(static[4], static[4] + static[5], 24):
            entry = struct.unpack_from('<IBBHQQ', cls.raw, offset)
            name = names[entry[0]:names.index(b'\0', entry[0])].decode('ascii')
            cls.static_symbols[name] = (offset, entry)

    def changed_symbol(self, name, field, value):
        raw = bytearray(self.raw)
        offset, original = self.symbols[name]
        entry = list(original)
        entry[field] = value
        struct.pack_into('<IBBHQQ', raw, offset, *entry)
        return raw

    def test_actual_linked_roster_ignores_imports_and_retains_legal_assembly_metadata(self):
        self.assertEqual(public_exports(self.raw, self.expected), sorted(self.expected))
        self.assertEqual(self.symbols['imported_function'][1][3], 0)
        self.assertEqual(self.symbols['untyped'][1][1] & 15, 0)
        self.assertEqual(self.symbols['untyped'][1][5], 0)
        self.assertEqual(self.symbols['zero_sized'][1][1] & 15, 2)
        self.assertEqual(self.symbols['zero_sized'][1][5], 0)
        self.assertEqual(self.symbols['weak_function'][1][1] >> 4, 2)
        self.assertEqual(self.symbols['protected_function'][1][2] & 3, 3)

    def test_defined_symbol_removed_from_actual_dynsym_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'missing='):
            public_exports(self.changed_symbol('alpha', 3, 0), self.expected)

    def test_actual_extra_public_symbol_is_rejected(self):
        raw = bytearray(self.raw)
        imported_offset = self.symbols['imported_function'][0]
        imported_name = self.symbols['imported_function'][1][0]
        alpha = list(self.symbols['alpha'][1])
        alpha[0] = imported_name
        struct.pack_into('<IBBHQQ', raw, imported_offset, *alpha)
        with self.assertRaisesRegex(ValueError, 'extra=.*imported_function'):
            public_exports(raw, self.expected)

    def test_actual_duplicate_public_symbol_cannot_be_hidden_by_set_comparison(self):
        raw = self.changed_symbol('beta', 0, self.symbols['alpha'][1][0])
        with self.assertRaisesRegex(ValueError, 'duplicate public dynamic symbol'):
            public_exports(raw, self.expected)

    def test_notype_dynamic_entry_keeps_its_actual_static_function_address(self):
        raw = self.changed_symbol('alpha', 1, 16)
        self.assertEqual(public_exports(raw, self.expected), sorted(self.expected))
        beta_address = self.symbols['beta'][1][4]
        self.assertNotEqual(beta_address, self.symbols['alpha'][1][4])
        struct.pack_into('<Q', raw, self.symbols['alpha'][0] + 8, beta_address)
        with self.assertRaisesRegex(ValueError, 'Dynamic and static public function'):
            public_exports(raw, self.expected)

    def test_dynamic_function_section_and_size_must_match_static_definition(self):
        raw = self.changed_symbol('alpha', 5, 0)
        with self.assertRaisesRegex(ValueError, 'Dynamic and static public function'):
            public_exports(raw, self.expected)
        other_index, other_section = next((index, section) for index, section in enumerate(self.sections)
                                         if section[1] == 1 and section[2] & 6 == 6
                                         and index != self.symbols['alpha'][1][3])
        raw = self.changed_symbol('alpha', 3, other_index)
        struct.pack_into('<Q', raw, self.symbols['alpha'][0] + 8, other_section[3])
        with self.assertRaisesRegex(ValueError, 'Dynamic and static public function'):
            public_exports(raw, self.expected)

    def test_missing_or_duplicate_static_definition_is_rejected(self):
        for name, replacement in (('alpha', 0), ('beta', self.static_symbols['alpha'][1][0])):
            raw = bytearray(self.raw)
            struct.pack_into('<I', raw, self.static_symbols[name][0], replacement)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'same-name static public definition'):
                public_exports(raw, self.expected)

    def test_missing_unstripped_static_symbol_table_is_rejected(self):
        raw = bytearray(self.raw)
        struct.pack_into('<I', raw, self.header[6] + 64 * self.static_index + 4, 0)
        with self.assertRaisesRegex(ValueError, 'one actual ELF static symbol table'):
            public_exports(raw, self.expected)

    def test_hidden_or_local_expected_export_is_rejected(self):
        for field, value in ((2, 2), (2, 1), (1, 2)):
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, 'missing='):
                public_exports(self.changed_symbol('alpha', field, value), self.expected)

    def test_data_or_out_of_range_function_is_rejected(self):
        alpha = self.symbols['alpha'][1]
        section = self.sections[alpha[3]]
        changes = ((1, 17), (3, len(self.sections)),
                   (4, section[3] + section[5]), (5, section[5] + 1))
        for field, value in changes:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                public_exports(self.changed_symbol('alpha', field, value), self.expected)

    def test_malformed_dynamic_string_or_symbol_table_is_rejected(self):
        changes = ((24, '<I', 1), (56, '<Q', 16), (32, '<Q', self.dynamic[5] - 1),
                   (40, '<I', len(self.sections)), (4, '<I', 2))
        for field_offset, format_, value in changes:
            raw = bytearray(self.raw)
            if field_offset == 24:
                raw[self.strings_at + self.strings_size - 1] = 65
            else:
                struct.pack_into(format_, raw,
                                 self.header[6] + 64 * self.dynamic_index + field_offset, value)
            with self.subTest(field_offset=field_offset), self.assertRaises(ValueError):
                public_exports(raw, self.expected)
        with self.assertRaisesRegex(ValueError, 'name is outside'):
            public_exports(self.changed_symbol('alpha', 0, self.strings_size), self.expected)

    def test_duplicate_expected_contract_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Expected public export names repeat'):
            public_exports(self.raw, (*self.expected, 'alpha'))

    def test_non_elf_or_truncated_image_is_rejected(self):
        for raw in (b'', b'not an ELF', self.raw[:63], self.raw[:self.header[6]]):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                public_exports(raw, self.expected)


if __name__ == '__main__':
    unittest.main()
