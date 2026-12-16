"""Actual public GCC13 observer fixture; full machine/relocation rejection."""
import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from hia.platform.generation_sqlite_owner_v7 import observer_readback as frozen
from hia.platform.generation_sqlite_fenced_prepare_v21 import observer_readback as reviewed

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / 'hia/tests/fixtures/generation_fenced_prepare_v21/gcc13_observer.elf.hex'
OBJECT_SHA = '8053cad5d4df89bf54b6ca2340dbdbbbc1400aa856e8897053e5e00213aa905f'
SYMBOLS = {'defined': {frozen.ENTRY}, 'undefined': frozen.BASE_IMPORTS | {frozen.GUARD}}


class ReviewedObserver(unittest.TestCase):
    def fixture(self):
        raw = bytes.fromhex(FIXTURE.read_text())
        self.assertEqual(hashlib.sha256(raw).hexdigest(), OBJECT_SHA)
        return raw

    def test_public_machine_profile_retains_both_canaries(self):
        raw = self.fixture()
        with self.assertRaisesRegex(ValueError, 'not been reviewed'):
            frozen.check_observer_object(raw, SYMBOLS)
        result = reviewed.check_observer_object(raw, SYMBOLS)
        self.assertEqual(result['compiler_profile']['name'], 'gcc13-linux-x86_64-fs28-two-functions-v1')
        self.assertEqual(result['text_sha256'], reviewed.GCC13_TEXT_SHA256)
        self.assertEqual([r['failure_call_offset'] for r in result['compiler_profile']['functions']], [0x74, 0x250])
        self.assertTrue(result['compiler_profile']['stack_guard_import'])
        self.assertFalse(result['original_observer_source_changed'])

    def test_every_machine_byte_and_each_option_are_bound(self):
        raw = self.fixture()
        obj, section, _, _, text, _, _ = frozen.layout(raw)
        start = obj.sections[section][4]
        for offset in range(len(text)):
            changed = bytearray(raw); changed[start + offset] ^= 1
            with self.subTest(machine_byte=offset), self.assertRaises(ValueError):
                reviewed.check_observer_object(bytes(changed), SYMBOLS)
        for option in frozen.OPTIONS:
            changed = bytearray(raw); changed[raw.index(option)] ^= 1
            with self.subTest(option=option), self.assertRaises(ValueError):
                reviewed.check_observer_object(bytes(changed), SYMBOLS)

    def test_each_canary_failure_relocation_is_bound(self):
        raw = self.fixture()
        obj, section, _, _, _, _, _ = frozen.layout(raw)
        changed_count = 0
        for reloc in obj.sections:
            if reloc[1] != 4 or reloc[7] != section:
                continue
            table = obj.tables[reloc[6]]
            replacement = next(index for index, symbol in enumerate(table) if symbol[0] == '_exit')
            for position in range(reloc[4], reloc[4] + reloc[5], 24):
                at, info, addend = struct.unpack_from('<QQq', raw, position)
                if table[info >> 32][0] != frozen.GUARD:
                    continue
                changed = bytearray(raw)
                struct.pack_into('<QQq', changed, position, at, (replacement << 32) | 4, addend)
                with self.subTest(canary_relocation=at), self.assertRaises(ValueError):
                    reviewed.check_observer_object(bytes(changed), SYMBOLS)
                changed_count += 1
        self.assertEqual(changed_count, 2)

    def test_real_linked_text_and_foreign_call_targets(self):
        raw = self.fixture()
        with tempfile.TemporaryDirectory(prefix='trnm-v21-gcc13-observer-') as value:
            path = Path(value); source = path / 'observer.o'; library = path / 'observer.so'
            source.write_bytes(raw)
            subprocess.run(['/usr/bin/cc', '-shared', '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax',
                            str(source), '-o', str(library)], check=True, capture_output=True, timeout=30)
            image = library.read_bytes()
            result = reviewed.check_observer(image, raw)
            self.assertEqual(result['text_bytes'], 597)
            self.assertTrue(result['complete_text_equal_after_exact_relocations'])
            self.assertEqual([r['target'] for r in result['calls']].count(frozen.GUARD), 2)
            linked = frozen.Image(image, 3)
            _, address, _, _ = linked.function(frozen.ENTRY)
            for offset in (0, 27, 45, 165, 179, 464):
                position = next(row[4] + address + offset - row[3] for row in linked.sections
                                if row[1] == 1 and row[3] <= address + offset < row[3] + row[5])
                changed = bytearray(image); changed[position] ^= 1
                with self.subTest(linked_byte=offset), self.assertRaises(ValueError):
                    reviewed.check_observer(bytes(changed), raw)


if __name__ == '__main__':
    unittest.main()
