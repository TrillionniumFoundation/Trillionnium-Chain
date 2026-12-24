"""Strict new actual journal/Worker CLI lock; historical v2 remains unchanged."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_journal_extent_current_v3 as current
from hia.platform.worker_decisions import audit_journal_current_v2 as predecessor

class CurrentJournalExtentAuditSourceLock(unittest.TestCase):
    def test_current_bound_source_and_new_producer_roster(self):
        source=current.current_lock()
        binding=current.strict_binding()
        self.assertEqual(binding["source_count"],len(source["sources"]))
        self.assertIs(binding["audit"]["shell_program_projection_applied"],True)
        self.assertIs(binding["retry"]["shell_program_projection_applied"],True)
        self.assertIs(binding["journal"]["projection_applied"],True)
        self.assertEqual(len(source["frozen_helpers"]),len(current.FROZEN))
        self.assertEqual(len(source["producer_manifests"]),9)
        self.assertEqual(len(source["ordinary_native_symbols"]),43)
        self.assertEqual(sum(len(x["objects"]) for x in source["import_free_objects"]),32)

    def test_mutated_old_helper_and_current_journal_source_refused(self):
        current.current_lock()
        real=current.regular
        targets=(current.FROZEN[0],
                 "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
                 current.NATIVE+"/journal_byte_extent_archive.hex",
                 current.V4+"/journal_record_capacity_archive.hex",
                 current.V4+"/worker_decisions_selfhost.hex")
        for target in targets:
            def altered(path,target=target):
                raw=real(path)
                return raw+b"\n" if Path(path)==current.ROOT/target else raw
            with self.subTest(target=target),patch.object(current,"regular",altered):
                with self.assertRaisesRegex(ValueError,"Current CLI source identity differs"):
                    current.current_lock()

    def test_changed_lock_and_replaced_binding_refused(self):
        real=current.regular
        for target in (current.LOCK,current.BINDING):
            def altered(path,target=target):
                raw=real(path)
                if Path(path)==target:
                    if target==current.BINDING:
                        value=json.loads(raw);value["lock"]["sha256"]="0"*64
                        return json.dumps(value).encode()
                    return raw+b"\n"
                return raw
            with self.subTest(target=target),patch.object(current,"regular",altered):
                with self.assertRaisesRegex(ValueError,"Current CLI source lock identity differs"):
                    current.current_lock()

    def test_prior_lock_cannot_qualify_new_active_source(self):
        with self.assertRaisesRegex(ValueError,"Current CLI source identity differs"):
            predecessor.current_lock()
