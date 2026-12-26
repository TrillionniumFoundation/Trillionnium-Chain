#!/usr/bin/env python3
"""Exact H5DF native control erasure and local mutation negatives.

This is a diagnostic source control, not a qualification or corpus pin repair.
Only explicitly listed observer additions/private argument plumbing are erased.
All original bytes (including SQL, progress/Host calls, cleanup and deadlines)
must then reproduce the reviewed source. Update only after independent review.
"""
import hashlib
import io
from pathlib import Path
import re
import tokenize
import unittest

ROOT = Path(__file__).resolve().parents[2]
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
CANCEL = "trillionnium/crates/trnm-pon-node/src/store/reorg_cancellation.rs"
LEGACY_TESTS = "trillionnium/crates/trnm-pon-node/src/store/legacy_reorg_observation_tests.rs"
BASE = {
    LEGACY_TESTS: "72f5be79c3c3621152c094daa7c5ebd355dd5775805ffe58919d07521ec22acf",
    STORE: "5918270368c61b420d26910dc5934714e1423f71c686b2d01f8d2e3ccceb990c",
    CANCEL: "17fdbd32d06c4c4613267fc1ca236945cd34329a6796dfdf50f8b0c255fc8eeb",
}

# BASE is the frozen H5DF observer-erased control. The current production
# pre-admission baseline has one independently reviewed Legacy successor-material
# change. Admission instrumentation has a separate current source epoch below.
# These are separate controls: current changes are never frozen executions.
PRE_ADMISSION_CURRENT_BASE = {
    **BASE,
    STORE: "d1ab5e00df2a34f5ad0ad63895190f71b2653ae55590294692ea92fe5c337d5c",
}
# Admission persistence observation is a new current diagnostic source epoch.
# The original observer-erasure function and frozen H5DF source stay unchanged.
# Its explicit source projection supplies no native execution, time, durability,
# security or cost qualification for the new instrumentation.
ADMISSION_REVIEWED_BASE = {
    **PRE_ADMISSION_CURRENT_BASE,
    STORE: "65fdacce30cb487712914084e0f7ce8faaae0a75e7908997a578228e63a98795",
}
# Current exact source advances the reviewed historical admission epoch only
# by a test-only Darwin FIFO portability correction and an ordinary active
# read epoch check before publication. These are separate source identities,
# not erasures of the frozen H5DF control or native qualification.
CURRENT_BASE = {
    **ADMISSION_REVIEWED_BASE,
    STORE: "e451e58a2f6f5675c6ecc3a72e9807eb58eba3f7e924999ba5ec93454054247e",
}
ADMISSION_REVIEWED_STORE_SHA256 = "ca4779e8a552d23bc454d8d153340a25b95fd3e9c85f5de682d1ae40c9d98250"
CURRENT_STORE_SHA256 = "a3fc532afc98ca0e95d3a48da43e261350e1b2f120d7780b252be74e448ce7a4"
CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS = (
    (
        """        fs::rename(marker, retained).unwrap();
        match kind {
            "fifo" => rustix::fs::mknodat(
                File::open(marker.parent().unwrap()).unwrap(),
                marker.file_name().unwrap(),
                rustix::fs::FileType::Fifo,
                rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
                0,
            )
            .unwrap(),
            "directory" => fs::create_dir(marker).unwrap(),
""",
        """        fs::rename(marker, retained).unwrap();
        match kind {
            #[cfg(not(target_vendor = "apple"))]
            "fifo" => rustix::fs::mknodat(
                File::open(marker.parent().unwrap()).unwrap(),
                marker.file_name().unwrap(),
                rustix::fs::FileType::Fifo,
                rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
                0,
            )
            .unwrap(),
            #[cfg(target_vendor = "apple")]
            "fifo" => crate::apple_test_fifo(marker).unwrap(),
            "directory" => fs::create_dir(marker).unwrap(),
""",
    ),
    (
        """        progress()?;
        self.namespace()?;
        let (tip, generation) = self.active()?;
        let slot = self.slot()?;
        let state = self.slot_state_with_progress(slot, progress)?;
""",
        """        progress()?;
        let epoch = self.admission_state_epoch()?;
        self.namespace()?;
        let (tip, generation) = self.active()?;
        let slot = self.slot()?;
        let state = self.slot_state_with_progress(slot, progress)?;
""",
    ),
    (
        """        if let Some(scope) = readback {
            scope.validate_consumed(&self.db)?;
        }
        self.publish_commitment(tip, generation, slot, prepared);
""",
        """        if let Some(scope) = readback {
            scope.validate_consumed(&self.db)?;
        }
        // Head/slot equality can miss row writes restored by a callback or a
        // foreign data commit. Keep the readback owner's integrity refusal above.
        ensure(self.admission_state_epoch()? == epoch, "STALE_VIEW")?;
        self.publish_commitment(tip, generation, slot, prepared);
""",
    ),
)

# Independent complete-byte bindings for the five reviewed corpus additions.
ADMISSION_REVIEWED_SOURCE_SHA256 = {
    'trillionnium/crates/trnm-pon-node/src/ingress/history_admission_attribution_tests.rs':
        'b8db16360275b78da1e17725d1a54053f5f8322d5d6ae6e48babc36f9c2af5d5',
    'trillionnium/crates/trnm-pon-node/src/ingress/history_import/attribution.rs':
        'c48c0453c2c4625cf19b39de25db5406c3ed07bef890bc7a30789d0914b262ae',
    'trillionnium/crates/trnm-pon-node/src/ingress/history_import/attribution/admission.rs':
        '8201abc9fe93c80158fe7aa471d10dc52991b4c75916947752054866585b99de',
    'trillionnium/crates/trnm-pon-node/src/ingress/history_import/attribution/admission/tests.rs':
        '33773578528d8c4e126f7310679cbb26a00ae6d7f0a93b68e7914cee29faac12',
    'trillionnium/crates/trnm-pon-node/src/ingress/history_import/attribution/tests.rs':
        '91c8a9b45eb806a45d6a6723b30e76195c3b5feb82a780d4dd9f6755313e733b',
}

# Preserve the original complete-byte bindings and record only the reviewed
# Linux-only test imports as a new current-source identity.
ADMISSION_TEST_MODULE = 'trillionnium/crates/trnm-pon-node/src/ingress/history_import/attribution/tests.rs'
ADMISSION_CURRENT_SOURCE_SHA256 = {
    **ADMISSION_REVIEWED_SOURCE_SHA256,
    ADMISSION_TEST_MODULE: "ff490689928f4348e8d7d613c6d365b36e2b5d3dc81ee69a2825cbcd1d7d59b9",
}
ADMISSION_TEST_IMPORT_BEFORE = b'use super::super::{begin_cpu, begin_cpu_observed, Control, HistoryImportObserver};\n'
ADMISSION_TEST_IMPORT_AFTER = (
    b'use super::super::HistoryImportObserver;\n'
    b'#[cfg(target_os = "linux")]\n'
    b'use super::super::{begin_cpu, begin_cpu_observed, Control};\n'
)

ADMISSION_OBSERVER_REVIEWED_HUNKS = (
    (
        "",
        """        use crate::ingress::history_import::HistoryAdmissionSubstep;
""",
    ),
    (
        """        let tx = rusqlite::Transaction::new_unchecked(
            &self.db,
            rusqlite::TransactionBehavior::Immediate,
        )?;
""",
        """        let begin_observation = completion_cpu
            .and_then(|cpu| cpu.admission_observation(HistoryAdmissionSubstep::BeginImmediate));
        let tx_result = rusqlite::Transaction::new_unchecked(
            &self.db,
            rusqlite::TransactionBehavior::Immediate,
        );
        if let Some(observation) = begin_observation {
            observation.finish_sql_result(&tx_result);
        }
        let tx = tx_result?;
""",
    ),
    (
        "",
        """        let body_observation = completion_cpu.and_then(|cpu| {
            cpu.admission_observation(HistoryAdmissionSubstep::TransactionBodyReadback)
        });
""",
    ),
    (
        "",
        """        if let Some(observation) = body_observation {
            observation.finish(&transaction_result);
        }
""",
    ),
    (
        """            cpu.native_admission_complete(&complete)?;
""",
        """            let completion_observation =
                cpu.admission_observation(HistoryAdmissionSubstep::NativeCompletion);
            let completion_result = cpu.native_admission_complete(&complete);
            if let Some(observation) = completion_observation {
                observation.finish(&completion_result);
            }
            completion_result?;
""",
    ),
    (
        "",
        """        let persistence_commit_observation = completion_cpu
            .and_then(|cpu| cpu.admission_observation(HistoryAdmissionSubstep::SqliteCommit));
""",
    ),
    (
        "",
        """        if let Some(observation) = persistence_commit_observation {
            observation.finish_sql_result(&commit_result);
        }
""",
    ),
)

LEGACY_SUCCESSOR_BEFORE = """        ensure(
            h.state == output.root && h.receipts == sequence_root("receipts", &output.receipts),
            "ROOT",
        )?;
        if self.state_backend == StateBackend::AuthenticatedV1 {
            // Pure successor tree material is already available from M06. Offer
            // it to the existing bounded historical cache before SQL readback;
            // state_at still reads, canonically encodes and compares ALL actual
            // stored State, then checks the resulting root and account graph.
            // Rollback may leave optional arithmetic, never an admitted fact.
            self.historical_commitment_cache
                .borrow_mut()
                .retain(id, commitment.snapshot.as_ref());
            self.authenticated_arithmetic
                .offer_root_material(&self.settings, commitment.snapshot.as_ref());
        }
"""
LEGACY_SUCCESSOR_AFTER = """        ensure(
            h.state == output.root && h.receipts == sequence_root("receipts", &output.receipts),
            "ROOT",
        )?;
        if self.state_backend == StateBackend::AuthenticatedV1
            || self.legacy_persisted_root_arithmetic().is_some()
        {
            // Pure successor tree material is already available from M06. Offer
            // it to the existing bounded historical cache before SQL readback.
            // Standard Legacy and authenticated state_at still read, canonically
            // encode and compare ALL actual State and check the fresh stored root.
            // The original backend's account/history checks remain unchanged.
            // Rollback may leave optional arithmetic, never an admitted fact.
            self.historical_commitment_cache
                .borrow_mut()
                .retain(id, commitment.snapshot.as_ref());
        }
        if self.state_backend == StateBackend::AuthenticatedV1 {
            self.authenticated_arithmetic
                .offer_root_material(&self.settings, commitment.snapshot.as_ref());
        }
"""

# Shared wording deliberately limits what a repinned map can establish. This is
# a bounded comment contract, not a general natural-language provenance proof.
PROVENANCE_READERS = (
    "scripts/ci/pq_authority_effect_register.py",
    "formal/pon-nakamoto-v1/joint_consensus_qualification.py",
    "scripts/ci/hash_use_contract.py",
    "scripts/w1_lifetime_current_observation.py",
)
PROVENANCE_SCOPE = (
    "Historical revision anchors retain review lineage, not current source identity.",
    "The reviewed map binds current candidate bytes, including uncommitted changes.",
    "It does not establish exact git-show identity at an anchor or a candidate commit.",
    "Source consistency does not authenticate provenance or grant qualification.",
)
STALE_EXACT_REVISION_CLAIMS = (
    "Generated from git show at the exact revision",
    "after comparing all 23 source files to the named Git commit",
    "This literal binds that new reviewed map",
)


def source_provenance_scope(text):
    comments = [token.string.removeprefix("#").strip()
                for token in tokenize.generate_tokens(io.StringIO(text).readline)
                if token.type == tokenize.COMMENT]
    normalized = " ".join(" ".join(comments).split()).casefold()
    return (all(comments.count(line) == 1 for line in PROVENANCE_SCOPE)
            and not any(claim.casefold() in normalized
                        for claim in STALE_EXACT_REVISION_CLAIMS))


def observer_erased_sha256(path, text):
    if path == LEGACY_TESTS:
        text = text.replace("pub(super) fn fork_pair(", "fn fork_pair(")
        text = text.replace("pub(super) fn lifecycle(", "fn lifecycle(")
    text = text.replace("        tail_origin: Option<&native_authenticated::LegacyTailOrigin>,\n", "")
    text = text.replace("self.resume_intent_with_progress(hook, progress, tail_origin)",
                        "self.resume_intent_with_progress(hook, progress)")
    if path == STORE:
        text = text.replace("#[cfg(test)]\nmod legacy_activation_tail_tests;\n", "")
        text = text.replace("""        let tail_origin = self
            .native_legacy_reorg_observation_enabled()
            .then(|| self.authenticated_arithmetic.history.legacy_tail_origin())
            .flatten();
""", "")
        text = text.replace("self.resume_owned_reorg(&mut hook, progress, termination_cpu, tail_origin.as_ref())?;",
                            "self.resume_owned_reorg(&mut hook, progress, termination_cpu)?;")
        text = text.replace("self.resume_intent_with_progress(&mut hook, progress, tail_origin.as_ref())",
                            "self.resume_intent_with_progress(&mut hook, progress)")
        text = text.replace("self.resume_intent_with_progress(hook, &mut || Ok(()), None)",
                            "self.resume_intent_with_progress(hook, &mut || Ok(()))")
        text = text.replace("        let mut tail = tail_origin.map(native_authenticated::LegacyTailOrigin::begin);\n", "")
        text = re.sub(r"(?m)^ +native_authenticated::LegacyTailObservation::advance\(\n +&mut tail,\n +native_authenticated::LegacyTailPhase::[A-Za-z]+,\n +\);\n", "", text)
        text = text.replace("        native_authenticated::LegacyTailObservation::complete(&mut tail);\n", "")
    return hashlib.sha256(text.encode()).hexdigest()


def original(path, text):
    if path == STORE and hashlib.sha256(text.encode()).hexdigest() != CURRENT_STORE_SHA256:
        return False
    return observer_erased_sha256(path, text) == CURRENT_BASE[path]


def current_store_historical_projection(text):
    """Reverse only the reviewed current successor, not arbitrary production edits."""
    if not original(STORE, text):
        return None
    for before, after in CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS:
        if text.count(after) != 1:
            return None
        text = text.replace(after, before, 1)
    if (hashlib.sha256(text.encode()).hexdigest() != ADMISSION_REVIEWED_STORE_SHA256
            or observer_erased_sha256(STORE, text) != ADMISSION_REVIEWED_BASE[STORE]):
        return None
    return text


def current_admission_module_historical_projection(path, raw):
    """Return the exact reviewed previous source bytes, or refuse a mutation."""
    if not current_admission_source(path, raw):
        return None
    if path == ADMISSION_TEST_MODULE:
        if raw.count(ADMISSION_TEST_IMPORT_AFTER) != 1:
            return None
        raw = raw.replace(ADMISSION_TEST_IMPORT_AFTER, ADMISSION_TEST_IMPORT_BEFORE, 1)
    if hashlib.sha256(raw).hexdigest() != ADMISSION_REVIEWED_SOURCE_SHA256[path]:
        return None
    return raw


def legacy_successor_historical_projection(text):
    if text.count(LEGACY_SUCCESSOR_AFTER) != 1:
        return None
    return text.replace(LEGACY_SUCCESSOR_AFTER, LEGACY_SUCCESSOR_BEFORE, 1)


def current_admission_source(path, raw):
    """Bind every reviewed added module's complete bytes, independently of corpus."""
    return (type(raw) is bytes and path in ADMISSION_CURRENT_SOURCE_SHA256
            and hashlib.sha256(raw).hexdigest() == ADMISSION_CURRENT_SOURCE_SHA256[path])


def admission_observer_historical_projection(text):
    """Check a source relationship; transfer no native execution or cost result."""
    text = current_store_historical_projection(text)
    if text is None:
        return None
    for before, after in ADMISSION_OBSERVER_REVIEWED_HUNKS:
        if text.count(after) != 1:
            return None
        text = text.replace(after, before, 1)
    if observer_erased_sha256(STORE, text) != PRE_ADMISSION_CURRENT_BASE[STORE]:
        return None
    return text


def historical_control(path, text):
    if path == STORE:
        text = admission_observer_historical_projection(text)
        if text is None:
            return False
        text = legacy_successor_historical_projection(text)
        if text is None:
            return False
    return observer_erased_sha256(path, text) == BASE[path]


class NativeControlErasure(unittest.TestCase):
    def test_only_observer_plumbing_is_added_to_native_control(self):
        for path in BASE:
            self.assertTrue(original(path, (ROOT / path).read_text()), path)

    def test_original_legacy_assertion_weakening_is_rejected(self):
        text = (ROOT / LEGACY_TESTS).read_text().replace("assert_eq!(", "ignored_assert!(", 1)
        self.assertFalse(original(LEGACY_TESTS, text))

    def test_removed_progress_is_rejected(self):
        text = (ROOT / STORE).read_text().replace("        progress()?;", "", 1)
        self.assertFalse(original(STORE, text))

    def test_changed_sql_is_rejected(self):
        text = (ROOT / STORE).read_text().replace(
            "SELECT ordinal,kind,block FROM steps ORDER BY ordinal",
            "SELECT ordinal,kind,block FROM steps", 1)
        self.assertFalse(original(STORE, text))

    def test_cancellation_cleanup_bypass_is_rejected(self):
        text = (ROOT / CANCEL).read_text().replace(
            "self.finish_or_cancel_reorg(&reservation, outcome, hook)", "outcome", 1)
        self.assertFalse(original(CANCEL, text))

    def test_changed_native_check_order_is_rejected(self):
        text = (ROOT / STORE).read_text().replace(
            "self.continuous_activation_gate(target)?;\n        self.mining_activation_gate(target)?;",
            "self.mining_activation_gate(target)?;\n        self.continuous_activation_gate(target)?;", 1)
        self.assertFalse(original(STORE, text))


class CurrentSourceProvenance(unittest.TestCase):
    def test_current_maps_distinguish_historical_anchor_and_candidate_bytes(self):
        for path in PROVENANCE_READERS:
            with self.subTest(path=path):
                self.assertTrue(source_provenance_scope((ROOT / path).read_text()))

    def test_missing_or_changed_scope_is_refused(self):
        for path in PROVENANCE_READERS:
            text = (ROOT / path).read_text()
            for line in PROVENANCE_SCOPE:
                with self.subTest(path=path, line=line):
                    self.assertFalse(source_provenance_scope(text.replace("# " + line, "")))
                    self.assertFalse(source_provenance_scope(text.replace(
                        "# " + line, "# The current map is exact git-show content at the anchor.")))

    def test_stale_claim_cannot_coexist_with_the_scope_disclaimer(self):
        for path in PROVENANCE_READERS:
            text = (ROOT / path).read_text()
            for claim in STALE_EXACT_REVISION_CLAIMS:
                with self.subTest(path=path, claim=claim):
                    self.assertFalse(source_provenance_scope(text + "\n# " + claim + "\n"))


class ReviewedProductionControl(unittest.TestCase):
    def test_only_store_has_a_new_current_baseline(self):
        self.assertEqual(set(CURRENT_BASE), set(BASE))
        self.assertEqual(
            {path for path in BASE if BASE[path] != CURRENT_BASE[path]}, {STORE})

    def test_exact_reviewed_projection_restores_frozen_controls(self):
        for path in BASE:
            with self.subTest(path=path):
                self.assertTrue(historical_control(path, (ROOT / path).read_text()))
        admission_projected = admission_observer_historical_projection(
            (ROOT / STORE).read_text())
        self.assertIsNotNone(admission_projected)
        projected = legacy_successor_historical_projection(admission_projected)
        self.assertIsNotNone(projected)
        self.assertEqual(observer_erased_sha256(STORE, projected), BASE[STORE])
        self.assertFalse(original(STORE, projected))

    def test_reviewed_hunk_must_occur_exactly_once(self):
        text = (ROOT / STORE).read_text()
        for label, changed in (
            ("missing", text.replace(LEGACY_SUCCESSOR_AFTER, "", 1)),
            ("duplicated", text + LEGACY_SUCCESSOR_AFTER),
        ):
            with self.subTest(mutation=label):
                self.assertIsNone(legacy_successor_historical_projection(changed))
                self.assertFalse(historical_control(STORE, changed))
                self.assertFalse(original(STORE, changed))

    def test_production_guards_and_order_mutations_are_refused(self):
        text = (ROOT / STORE).read_text()
        root_gate = LEGACY_SUCCESSOR_AFTER.split("        if self.state_backend", 1)[0]
        retain = ("            self.historical_commitment_cache\n"
                  "                .borrow_mut()\n"
                  "                .retain(id, commitment.snapshot.as_ref());\n")
        variants = (
            ("widen_legacy_scope", LEGACY_SUCCESSOR_AFTER.replace(
                "|| self.legacy_persisted_root_arithmetic().is_some()", "|| true", 1)),
            ("unguarded_retain", LEGACY_SUCCESSOR_AFTER.replace(retain, "", 1)
             + retain),
            ("offer_material_to_legacy", LEGACY_SUCCESSOR_AFTER.replace(
                "        }\n        if self.state_backend == StateBackend::AuthenticatedV1 {\n",
                "", 1)),
            ("root_check_after_cache", LEGACY_SUCCESSOR_AFTER[len(root_gate):] + root_gate),
        )
        for label, hunk in variants:
            with self.subTest(mutation=label):
                self.assertNotEqual(hunk, LEGACY_SUCCESSOR_AFTER)
                changed = text.replace(LEGACY_SUCCESSOR_AFTER, hunk, 1)
                self.assertNotEqual(changed, text)
                self.assertFalse(historical_control(STORE, changed))
                self.assertFalse(original(STORE, changed))
        changed = text.replace("        progress()?;", "", 1)
        self.assertNotEqual(changed, text)
        self.assertIsNotNone(legacy_successor_historical_projection(changed))
        self.assertFalse(historical_control(STORE, changed))
        self.assertFalse(original(STORE, changed))


class ReviewedAdmissionObservationControl(unittest.TestCase):
    def test_all_added_modules_have_independent_complete_byte_bindings(self):
        self.assertEqual(len(ADMISSION_CURRENT_SOURCE_SHA256), 5)
        for path in ADMISSION_CURRENT_SOURCE_SHA256:
            with self.subTest(path=path):
                self.assertTrue(current_admission_source(path, (ROOT / path).read_bytes()))

    def test_added_module_mutation_or_unknown_bytes_are_refused(self):
        for path in ADMISSION_CURRENT_SOURCE_SHA256:
            raw = (ROOT / path).read_bytes()
            with self.subTest(path=path):
                self.assertFalse(current_admission_source(path, raw + b"\n"))
                self.assertFalse(current_admission_source(path, raw[:-1]))
                self.assertFalse(current_admission_source(path, raw.decode()))
                self.assertFalse(current_admission_source(path, None))
        self.assertFalse(current_admission_source("undeclared.rs", b""))

    def test_exact_projection_preserves_distinct_current_and_historical_sources(self):
        text = (ROOT / STORE).read_text()
        projected = admission_observer_historical_projection(text)
        self.assertIsNotNone(projected)
        self.assertEqual(observer_erased_sha256(STORE, text), CURRENT_BASE[STORE])
        self.assertEqual(observer_erased_sha256(STORE, projected),
                         PRE_ADMISSION_CURRENT_BASE[STORE])
        self.assertNotEqual(CURRENT_BASE[STORE], PRE_ADMISSION_CURRENT_BASE[STORE])
        self.assertNotEqual(PRE_ADMISSION_CURRENT_BASE[STORE], BASE[STORE])
        self.assertFalse(original(STORE, projected))
        self.assertIsNone(admission_observer_historical_projection(projected))

    def test_each_admission_projection_hunk_must_occur_exactly_once(self):
        text = (ROOT / STORE).read_text()
        for index, (_, after) in enumerate(ADMISSION_OBSERVER_REVIEWED_HUNKS):
            self.assertEqual(text.count(after), 1)
            for label, changed in (("missing", text.replace(after, "", 1)),
                                   ("duplicated", text + after)):
                with self.subTest(hunk=index, mutation=label):
                    self.assertNotEqual(changed, text)
                    self.assertIsNone(admission_observer_historical_projection(changed))
                    self.assertFalse(original(STORE, changed))
                    self.assertFalse(historical_control(STORE, changed))

    def test_observation_order_changes_are_refused(self):
        text = (ROOT / STORE).read_text()
        begin = ADMISSION_OBSERVER_REVIEWED_HUNKS[1][1]
        progress = "        progress(ExecutionProgress::BeforePersistence)?;\n"
        body_finish = ADMISSION_OBSERVER_REVIEWED_HUNKS[3][1]
        body_result = "        transaction_result?;\n"
        variants = (
            ("before_original_progress", text.replace(progress + begin,
                                                       begin + progress, 1)),
            ("after_early_return", text.replace(body_finish + body_result,
                                                body_result + body_finish, 1)),
        )
        for label, changed in variants:
            with self.subTest(mutation=label):
                self.assertNotEqual(changed, text)
                self.assertIsNone(admission_observer_historical_projection(changed))
                self.assertFalse(original(STORE, changed))
                self.assertFalse(historical_control(STORE, changed))

    def test_original_sql_progress_completion_and_commit_changes_are_refused(self):
        text = (ROOT / STORE).read_text()
        replacements = (
            ("        progress(ExecutionProgress::BeforePersistence)?;\n", ""),
            ("rusqlite::TransactionBehavior::Immediate",
             "rusqlite::TransactionBehavior::Deferred"),
            ("let completion_result = cpu.native_admission_complete(&complete);",
             "let completion_result = Ok(());"),
            ("let commit_result = tx.commit();", "let commit_result = Ok(());"),
        )
        for before, after in replacements:
            with self.subTest(mutation=before):
                changed = text.replace(before, after, 1)
                self.assertNotEqual(changed, text)
                self.assertIsNone(admission_observer_historical_projection(changed))
                self.assertFalse(original(STORE, changed))
                self.assertFalse(historical_control(STORE, changed))


class ReviewedCurrentMacAndReadEpochControl(unittest.TestCase):
    def test_actual_current_store_reconstructs_exact_reviewed_admission_bytes(self):
        text = (ROOT / STORE).read_text()
        prior = current_store_historical_projection(text)
        self.assertIsNotNone(prior)
        self.assertEqual(hashlib.sha256(prior.encode()).hexdigest(), ADMISSION_REVIEWED_STORE_SHA256)
        self.assertEqual(observer_erased_sha256(STORE, prior), ADMISSION_REVIEWED_BASE[STORE])
        self.assertNotEqual(CURRENT_BASE[STORE], ADMISSION_REVIEWED_BASE[STORE])
        self.assertNotEqual(ADMISSION_REVIEWED_BASE[STORE], PRE_ADMISSION_CURRENT_BASE[STORE])
        self.assertFalse(original(STORE, prior))
        self.assertIsNone(current_store_historical_projection(prior))
        self.assertTrue(historical_control(STORE, text))

    def test_current_store_successor_hunks_are_unique_and_unaltered(self):
        text = (ROOT / STORE).read_text()
        for index, (_, after) in enumerate(CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS):
            self.assertEqual(text.count(after), 1)
            for label, changed in (("missing", text.replace(after, "", 1)),
                                   ("duplicated", text + after)):
                with self.subTest(index=index, mutation=label):
                    self.assertIsNone(current_store_historical_projection(changed))
                    self.assertFalse(original(STORE, changed))
                    self.assertFalse(historical_control(STORE, changed))

    def test_mac_scope_and_readback_epoch_order_changes_are_refused(self):
        text = (ROOT / STORE).read_text()
        fifo = CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS[0][1]
        start = CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS[1][1]
        end = CURRENT_STORE_SUCCESSOR_REVIEWED_HUNKS[2][1]
        epoch = '        let epoch = self.admission_state_epoch()?;\n'
        check = '        ensure(self.admission_state_epoch()? == epoch, "STALE_VIEW")?;\n'
        validate = '        if let Some(scope) = readback {\n            scope.validate_consumed(&self.db)?;\n        }\n'
        publish = '        self.publish_commitment(tip, generation, slot, prepared);\n'
        variants = (
            ("ungated_fifo", fifo, fifo.replace('            #[cfg(target_vendor = "apple")]\n', "", 1)),
            ("late_epoch", start, start.replace(epoch, "", 1).replace('        self.namespace()?;\n',
                                                                           '        self.namespace()?;\n' + epoch, 1)),
            ("removed_epoch_check", end, end.replace(check, "", 1)),
            ("check_before_integrity_refusal", end, end.replace(check, "", 1).replace(validate, check + validate, 1)),
            ("check_after_publish", end, end.replace(check, "", 1).replace(publish, publish + check, 1)),
            ("different_error", end, end.replace('"STALE_VIEW"', '"ROOT"', 1)),
        )
        for label, before, after in variants:
            with self.subTest(mutation=label):
                self.assertNotEqual(before, after)
                self.assertEqual(text.count(before), 1)
                changed = text.replace(before, after, 1)
                self.assertFalse(original(STORE, changed))
                self.assertIsNone(current_store_historical_projection(changed))
                self.assertFalse(historical_control(STORE, changed))

    def test_admission_module_import_projection_preserves_original_complete_bytes(self):
        self.assertEqual(set(ADMISSION_CURRENT_SOURCE_SHA256), set(ADMISSION_REVIEWED_SOURCE_SHA256))
        self.assertEqual({name for name in ADMISSION_CURRENT_SOURCE_SHA256
                          if ADMISSION_CURRENT_SOURCE_SHA256[name] != ADMISSION_REVIEWED_SOURCE_SHA256[name]},
                         {ADMISSION_TEST_MODULE})
        for name in ADMISSION_CURRENT_SOURCE_SHA256:
            raw = (ROOT / name).read_bytes()
            with self.subTest(path=name):
                prior = current_admission_module_historical_projection(name, raw)
                self.assertIsNotNone(prior)
                self.assertEqual(hashlib.sha256(prior).hexdigest(), ADMISSION_REVIEWED_SOURCE_SHA256[name])
        raw = (ROOT / ADMISSION_TEST_MODULE).read_bytes()
        self.assertEqual(raw.count(ADMISSION_TEST_IMPORT_AFTER), 1)
        for variant in (raw.replace(ADMISSION_TEST_IMPORT_AFTER, ADMISSION_TEST_IMPORT_BEFORE, 1),
                        raw + ADMISSION_TEST_IMPORT_AFTER,
                        raw.replace(b'#[cfg(target_os = "linux")]', b'#[cfg(target_os = "macos")]', 1)):
            self.assertNotEqual(raw, variant)
            self.assertFalse(current_admission_source(ADMISSION_TEST_MODULE, variant))
            self.assertIsNone(current_admission_module_historical_projection(ADMISSION_TEST_MODULE, variant))


if __name__ == "__main__":
    unittest.main()
