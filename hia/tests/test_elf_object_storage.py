"""Reference-storage portability while complete native-object pins stay exact."""
from pathlib import Path
import json
import struct
import tempfile
import unittest
from hia.platform.elf_object_storage import (
    ELF_HEADER, SECTION_HEADER, canonicalize, layout, verify_retained,
)
from hia.platform.worker_journal_write import contract as writer_contract
from hia.platform.worker_journal_write.authoring import generate_emitter as writer
from hia.platform.worker_journal_next_task import contract as task_contract
from hia.platform.worker_journal_next_task.authoring import generate_emitter as task

def add_storage_padding(raw):
    header, rows = layout(raw)
    selected = next(row for row in rows[1:] if row[1] != 8 and row[5] and row[8] == 4096)
    at = selected[4]
    padding = (-at) % 4096 or 4096
    result = bytearray(raw[:at]+bytes(padding)+raw[at:])
    header[6] += padding
    ELF_HEADER.pack_into(result, 0, *header)
    for number, row in enumerate(rows):
        if number and row[4] >= at:
            row[4] += padding
        SECTION_HEADER.pack_into(result, header[6]+64*number, *row)
    return bytes(result), at

class ElfObjectStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.objects = ((writer, writer_contract, writer.reference()),
                       (task, task_contract, task.reference()))

    def test_current_reference_and_hia_emitter_pins(self):
        for module, contract, raw in self.objects:
            with self.subTest(module=module.__name__):
                contract.inspect_object(raw)
                self.assertEqual((module.HERE / "emitter.hepta").read_bytes(), module.generate())
                self.assertEqual(canonicalize(raw), raw)

    def test_retained_real_assembler_and_every_section_semantic(self):
        with tempfile.TemporaryDirectory() as temporary:
            for index, (module, contract, expected) in enumerate(self.objects):
                retained = Path(temporary) / str(index)
                self.assertEqual(module.reference(retained), expected)
                self.assertEqual(verify_retained(retained), expected)
                raw = (retained / "assembled.o").read_bytes()
                left, left_rows = layout(raw)
                right, right_rows = layout(expected)
                self.assertEqual(left[:6]+left[7:], right[:6]+right[7:])
                self.assertEqual(len(left_rows), len(right_rows))
                for old, new in zip(left_rows, right_rows):
                    self.assertEqual(old[:4]+old[5:], new[:4]+new[5:])
                    if old[1] != 8:
                        self.assertEqual(raw[old[4]:old[4]+old[5]],
                                         expected[new[4]:new[4]+new[5]])
                contract.inspect_object(verify_retained(retained))

    def test_zero_file_padding_does_not_change_address_alignment(self):
        for _, contract, raw in self.objects:
            padded, _ = add_storage_padding(raw)
            self.assertGreater(len(padded), len(raw))
            self.assertEqual(canonicalize(padded), raw)
            contract.inspect_object(canonicalize(padded))

    def test_nonzero_unowned_padding_and_trailing_bytes_are_refused(self):
        raw = self.objects[0][2]
        padded, offset = add_storage_padding(raw)
        changed = bytearray(padded)
        changed[offset] = 0x7f
        with self.assertRaisesRegex(ValueError, "nonzero bytes outside"):
            canonicalize(changed)
        with self.assertRaisesRegex(ValueError, "section table extent"):
            canonicalize(raw+b"\0")

    def test_no_payload_symbol_or_relocation_change_can_pass_original_pin(self):
        for _, contract, raw in self.objects:
            header, rows = layout(raw)
            strings = rows[header[13]]
            names = raw[strings[4]:strings[4]+strings[5]]
            for row in rows:
                name = names[row[0]:].split(b"\0",1)[0].decode()
                if name not in {".text", ".rodata", ".symtab", ".rela.text"} or not row[5]:
                    continue
                changed = bytearray(raw)
                changed[row[4]] ^= 1
                with self.subTest(section=name, contract=contract.__name__):
                    normalized = canonicalize(changed)
                    self.assertNotEqual(normalized, raw)
                    with self.assertRaises(ValueError):
                        contract.inspect_object(normalized)

    def test_section_flags_alignment_and_file_overlaps_remain_checked(self):
        for _, contract, raw in self.objects:
            header, rows = layout(raw)
            for field in (2, 8):
                changed = bytearray(raw)
                row = list(rows[1])
                row[field] = row[field] ^ 1 if field == 2 else row[field]*2
                SECTION_HEADER.pack_into(changed, header[6]+64, *row)
                normalized = canonicalize(changed)
                with self.assertRaises(ValueError):
                    contract.inspect_object(normalized)
            changed = bytearray(raw)
            row = list(rows[1]); row[4] = 32
            SECTION_HEADER.pack_into(changed, header[6]+64, *row)
            with self.assertRaises(ValueError):
                canonicalize(changed)

    def test_retained_receipt_changes_are_refused_without_native_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            retained = Path(temporary) / "capture"
            raw = self.objects[0][2]
            canonicalize(raw, retained=retained)
            receipt = json.loads((retained / "receipt.json").read_text())
            self.assertFalse(receipt["emitted_object_pin_checked"])
            self.assertFalse(receipt["instruction_semantics_checked"])
            receipt["output"]["sha256"] = "0"*64
            (retained / "receipt.json").write_text(json.dumps(receipt))
            with self.assertRaises(ValueError):
                verify_retained(retained)

if __name__ == "__main__":
    unittest.main()
