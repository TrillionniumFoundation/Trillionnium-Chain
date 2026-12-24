"""Strict new actual journal/Worker CLI lock; historical v3 remains unchanged."""
from pathlib import Path
import json
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_journal_records_current_v4 as current
from hia.platform.worker_decisions import audit_journal_extent_current_v3 as predecessor

class CurrentJournalRecordsAuditSourceLock(unittest.TestCase):
    def test_current_bound_source_and_new_producer_roster(self):
        source=current.current_lock()
        binding=current.strict_binding()
        self.assertEqual(binding["source_count"],len(source["sources"]))
        self.assertIs(binding["audit"]["shell_program_projection_applied"],True)
        self.assertIs(binding["retry"]["shell_program_projection_applied"],True)
        self.assertIs(binding["journal"]["projection_applied"],True)
        self.assertEqual(len(source["frozen_helpers"]),len(current.FROZEN))
        self.assertEqual(len(source["producer_manifests"]),11)
        self.assertEqual(len(source["ordinary_native_symbols"]),44)
        self.assertEqual(sum(len(x["objects"]) for x in source["import_free_objects"]),33)
        independent=source["independent_profile"]
        self.assertEqual(independent["ordinary_native_symbols"],[current.INDEPENDENT_SYMBOL])
        self.assertFalse(independent["all_profile_linked"])
        self.assertEqual(independent["mode"],current.INDEPENDENT_MODE)
        self.assertEqual(sum(len(x["objects"]) for x in independent["import_free_objects"]),1)


    def test_mutated_old_helper_and_current_journal_source_refused(self):
        current.current_lock()
        real=current.regular
        targets=(current.FROZEN[0],
                 "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs",
                 current.NATIVE+"/journal_append_line_break_archive.hex",
                 current.NATIVE+"/journal_blank_record_archive.hex",
                 current.V5+"/journal_byte_extent_archive.hex",
                 current.V5+"/journal_record_capacity_archive.hex",
                 current.V5+"/worker_decisions_selfhost.hex")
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


    def test_generic_line_break_cannot_be_relabelled_all_profile_linked(self):
        real=current.regular
        source=current.current_lock()
        source["independent_profile"]["all_profile_linked"]=True
        raw=(json.dumps(source,sort_keys=True,indent=2)+"\n").encode()
        original=json.loads(real(current.BINDING))
        original["lock"]=current.identity(raw)
        binding=(json.dumps(original,sort_keys=True,indent=2)+"\n").encode()
        def altered(path):
            path=Path(path)
            if path==current.LOCK:return raw
            if path==current.BINDING:return binding
            return real(path)
        with patch.object(current,"regular",altered):
            with self.assertRaisesRegex(ValueError,"linked profile scope differs"):
                current.current_lock()
