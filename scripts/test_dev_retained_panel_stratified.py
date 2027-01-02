"""V3 controller admission and local persistence; no native utility study."""
from contextlib import closing
from fractions import Fraction
import copy
import hashlib
import itertools
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import dev_retained_panel_ledger as join
from dev_clustered_usefulness import (
    Interval, Measurement, MIXTURE_SCHEMA, MixtureEvidenceLedger, MixtureTerms,
    STRATIFIED_SCHEMA, StratifiedEvidenceLedger, StratifiedTerms, pair,
)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


STRATA = tuple(itertools.product(sorted(map(digest, ("source-a", "source-b"))),
                                 sorted(map(digest, ("category-a", "category-b")))))


def allocation(root):
    return dict(schema=join.STRATIFIED_ALLOCATION_SCHEMA,
                declared_owner_scope_sha256=digest("synthetic local declared owner"),
                allocation_id_sha256=digest(str(root) + "/separately declared v3 allocation"),
                alpha=pair(Fraction(1, 40)), backend=STRATIFIED_SCHEMA, namespace=str(root))


def terms(candidate="candidate"):
    return StratifiedTerms(digest("parent"), digest(candidate), digest("sampling"),
                           digest("costs"), cost_weight=0, minimum_clusters=1,
                           maximum_clusters=8, strata=STRATA)


def spec(roots):
    return dict(cost_cap=pair(1), cost_weight=pair(1), net_margin=pair(0),
                minimum_clusters=1, maximum_clusters=8,
                sampling_rule_sha256=digest("frozen sampling"),
                complete_cost_rule_sha256=digest("declared complete cost rule"),
                members=[dict(root=str(root), external_complete_cost_bounds=None)
                         for root in roots])


class StratifiedNamespaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.namespace = self.root / "v3"
        self.allocation = allocation(self.namespace)

    def tearDown(self):
        self.temp.cleanup()

    def create(self):
        return join.create_stratified_namespace(self.namespace, self.allocation)

    @staticmethod
    def manifest(binding, profile=join.STRATIFIED_PROFILE):
        return dict(profile=profile, ledger=binding["ledger"], risk_namespace=binding)

    def test_original_v3_backend_reopens_same_consumed_candidate_risk(self):
        binding = self.create()
        ledger = join.open_join_ledger(self.manifest(binding))
        self.assertIsInstance(ledger, StratifiedEvidenceLedger)
        try:
            first = ledger.reserve(terms())
            self.assertEqual(ledger.observation(first)["alpha"], pair(Fraction(1, 80)))
            member, cluster = digest("member"), digest("cluster")
            ledger.commit_cluster(first, cluster, (member,), stratum=STRATA[2])
            row = Measurement(member, Interval(1, 1), Interval(0, 0), Interval(0, 0), Interval(0, 0))
            observed = ledger.complete_cluster(first, cluster, (row,))
        finally:
            ledger.close()
        self.assertEqual(join.stratified_namespace(self.namespace), binding)
        ledger = join.open_join_ledger(self.manifest(binding))
        try:
            self.assertEqual(ledger.reserve(terms()), first)
            self.assertEqual(ledger.observation(first), observed)
            self.assertEqual(ledger.complete_cluster(first, cluster, (row,)), observed)
            counts = {(r["source"], r["category"]): r["closed_clusters"]
                      for r in observed["stratum_results"]}
            self.assertEqual(counts, {item: int(item == STRATA[2]) for item in STRATA})
            second = ledger.reserve(terms("successor"))
            self.assertEqual(ledger.observation(second)["alpha"], pair(Fraction(1, 240)))
            self.assertEqual(ledger.budget_observation()["allocated_candidates"], 2)
        finally:
            ledger.close()
        self.assertFalse(binding["allocation_authenticity_verified"])
        self.assertFalse(binding["global_risk_owner_verified"])

    def test_v2_allocation_and_wrong_backend_refuse_before_namespace_creation(self):
        v2 = dict(schema=join.ALLOCATION_SCHEMA,
                  declared_owner_scope_sha256=digest("owner"),
                  allocation_id_sha256=digest("original v2 allocation"),
                  alpha=pair(Fraction(1, 40)))
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ALLOCATION_FIELDS"):
            join.create_stratified_namespace(self.namespace, v2)
        wrong = dict(self.allocation, backend=MIXTURE_SCHEMA)
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ALLOCATION_BINDING"):
            join.create_stratified_namespace(self.namespace, wrong)
        self.assertFalse(self.namespace.exists())
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_ALLOCATION_FIELDS"):
            join.create_mixture_namespace(self.root / "v2", self.allocation)

    def test_unchanged_allocation_cannot_be_reused_at_another_local_namespace(self):
        binding = self.create()
        other = self.root / "other"
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ALLOCATION_BINDING"):
            join.create_stratified_namespace(other, self.allocation)
        self.assertFalse(other.exists())
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual(join.stratified_namespace(self.namespace), binding)

    def test_copied_root_and_wrong_manifest_ledger_cannot_claim_original_binding(self):
        binding = self.create()
        copied = self.root / "copied"
        shutil.copytree(self.namespace, copied)
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_NAMESPACE_BINDING"):
            join.stratified_namespace(copied)
        manifest = self.manifest(binding)
        manifest["ledger"] = str(copied / "ledger.sqlite3")
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_MANIFEST_BINDING"):
            join.open_join_ledger(manifest)

    def test_v2_namespace_and_v2_database_are_not_migrated_into_v3(self):
        binding = self.create()
        v2_root = self.root / "v2"
        v2_binding = join.create_mixture_namespace(v2_root, dict(
            schema=join.ALLOCATION_SCHEMA, declared_owner_scope_sha256=digest("v2 owner"),
            allocation_id_sha256=digest("separate v2 budget"), alpha=pair(Fraction(1, 40))))
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_NAMESPACE_BINDING"):
            join.open_join_ledger(self.manifest(v2_binding))
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_NAMESPACE_BINDING"):
            join.open_join_ledger(self.manifest(binding, join.MIXTURE_PROFILE))
        original = Path(v2_binding["ledger"]).read_bytes()
        shutil.copyfile(v2_binding["ledger"], binding["ledger"])
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            join.stratified_namespace(self.namespace)
        self.assertEqual(Path(v2_binding["ledger"]).read_bytes(), original)
        ledger = MixtureEvidenceLedger(Path(v2_binding["ledger"]))
        try:
            trial = ledger.reserve(MixtureTerms(digest("p"), digest("c"), digest("s"), digest("l")))
            self.assertEqual(ledger.observation(trial)["alpha"], pair(Fraction(1, 80)))
        finally:
            ledger.close()

    def test_incomplete_creation_stays_consumed_and_has_no_repair_path(self):
        original = join.save
        def fail_ready(path, value):
            if path.name == "READY.json":
                raise OSError("injected ready persistence failure")
            original(path, value)
        with patch.object(join, "save", side_effect=fail_ready):
            with self.assertRaisesRegex(OSError, "injected"):
                self.create()
        self.assertTrue((self.namespace / "ledger.sqlite3").is_file())
        with self.assertRaises(FileNotFoundError):
            join.stratified_namespace(self.namespace)
        with self.assertRaises(FileExistsError):
            self.create()

    def test_changed_alpha_cannot_match_retained_allocation(self):
        binding = self.create()
        with closing(sqlite3.connect(binding["ledger"])) as db, db:
            db.execute("UPDATE budget SET alpha=?", (join.canonical(pair(Fraction(1, 20))),))
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_LEDGER_ALPHA"):
            join.stratified_namespace(self.namespace)


class StratifiedEnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.namespace = self.root / "v3"
        self.binding = join.create_stratified_namespace(self.namespace, allocation(self.namespace))
        self.spec = spec([self.root / "panel-a", self.root / "panel-b"])
        self.ids = (digest("original panel commitment a"), digest("original panel commitment b"))
        self.plan = join.make_stratified_enrollment(
            self.spec, self.binding["namespace_sha256"], STRATA, STRATA[0], self.ids)
        self.binary = self.root / "never-executed-hash-fixture"
        self.binary.write_bytes(b"\x7fELFv3-input-admission-only")
        self.binary_pin = join.file_digest(self.binary)

    def tearDown(self):
        self.temp.cleanup()

    def check(self, value, *, spec_value=None, namespace_sha=None):
        raw = join.wire(value)
        return join.checked_stratified_enrollment(
            raw, join.digest(raw), self.spec if spec_value is None else spec_value,
            self.binding["namespace_sha256"] if namespace_sha is None else namespace_sha)

    def enroll(self, raw, pin, run, **extra):
        return join.enroll(Path(self.binding["ledger"]), run, self.binary, self.binary_pin,
                           self.spec, stratified_root=self.namespace,
                           stratified_raw=raw, stratified_sha256=pin, **extra)

    def test_complete_roster_ordered_commitments_and_spec_are_frozen(self):
        self.assertEqual(self.check(self.plan), self.plan)
        self.assertEqual(self.plan["strata"], [list(item) for item in STRATA])
        self.assertEqual([row["member_sha256"] for row in self.plan["members"]], list(self.ids))
        changed = copy.deepcopy(self.plan)
        changed["members"].reverse()
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_CHANGED"):
            self.check(changed)
        changed_spec = copy.deepcopy(self.spec)
        changed_spec["complete_cost_rule_sha256"] = digest("changed cost rule")
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_CHANGED"):
            self.check(self.plan, spec_value=changed_spec)
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_CHANGED"):
            self.check(self.plan, namespace_sha=digest("another namespace"))

    def test_incomplete_reordered_or_duplicate_rosters_and_wrong_cell_refuse(self):
        for roster in (STRATA[:-1], tuple(reversed(STRATA)), STRATA + (STRATA[0],)):
            changed = copy.deepcopy(self.plan)
            changed["strata"] = [list(item) for item in roster]
            with self.subTest(roster=roster):
                with self.assertRaisesRegex(ValueError, "STRATUM_"):
                    self.check(changed)
        changed = copy.deepcopy(self.plan)
        changed["stratum"] = [digest("unregistered source"), STRATA[0][1]]
        raw = join.wire(changed)
        with patch.object(join, "file_digest") as image, patch.object(join, "command") as command, \
             patch.object(join, "describe") as describe:
            with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_STRATUM"):
                self.enroll(raw, join.digest(raw), self.root / "not-created")
        image.assert_not_called()
        command.assert_not_called()
        describe.assert_not_called()
        self.assertFalse((self.root / "not-created").exists())

    def test_every_member_matches_before_first_native_status_or_risk_reservation(self):
        descriptors = [dict(root=row["root"], member_sha256=member)
                       for row, member in zip(self.spec["members"], self.ids)]
        descriptors[1]["member_sha256"] = digest("changed second panel")
        raw = join.wire(self.plan)
        with patch.object(join, "describe", side_effect=descriptors), \
             patch.object(join, "command") as command:
            with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_MEMBER_CHANGED"):
                self.enroll(raw, join.digest(raw), self.root / "refused-run")
        command.assert_not_called()
        ledger = StratifiedEvidenceLedger(Path(self.binding["ledger"]))
        try:
            self.assertEqual(ledger.budget_observation()["allocated_candidates"], 0)
        finally:
            ledger.close()
        self.assertFalse((self.root / "refused-run" / "MANIFEST.json").exists())

    def test_duplicate_members_or_roots_and_insufficient_capacity_refuse(self):
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_DUPLICATE_MEMBER"):
            join.make_stratified_enrollment(self.spec, self.binding["namespace_sha256"],
                                           STRATA, STRATA[0], (self.ids[0], self.ids[0]))
        changed = copy.deepcopy(self.spec)
        changed["members"][1]["root"] = changed["members"][0]["root"]
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_DUPLICATE_MEMBER"):
            join.make_stratified_enrollment(changed, self.binding["namespace_sha256"],
                                           STRATA, STRATA[0], self.ids)
        changed = dict(self.spec, maximum_clusters=3)
        with self.assertRaisesRegex(ValueError, "STRATUM_INSUFFICIENT_TOTAL_CAPACITY"):
            join.make_stratified_enrollment(changed, self.binding["namespace_sha256"],
                                           STRATA, STRATA[0], self.ids)

    def test_independent_pin_canonical_bytes_and_false_authority_flags_are_required(self):
        raw = join.wire(self.plan)
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_PIN"):
            join.checked_stratified_enrollment(raw, digest("wrong pin"), self.spec,
                                              self.binding["namespace_sha256"])
        spaced = raw + b"\n"
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_CANONICAL"):
            join.checked_stratified_enrollment(spaced, join.digest(spaced), self.spec,
                                              self.binding["namespace_sha256"])
        changed = dict(self.plan, global_risk_owner_verified=True)
        with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_ENROLLMENT_CHANGED"):
            self.check(changed)
        for key in ("global_risk_owner_verified", "source_category_authenticity_verified",
                    "global_provenance_exposure_guard", "evaluation_permission_issued",
                    "useful_work_authorized", "settlement_authorized"):
            self.assertIs(self.plan[key], False)

    def test_missing_plan_or_mixed_backend_refuses_before_binary_or_command(self):
        raw = join.wire(self.plan)
        with patch.object(join, "file_digest") as image, patch.object(join, "command") as command:
            with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_PIN_REQUIRED"):
                self.enroll(None, None, self.root / "no-plan")
            with self.assertRaisesRegex(ValueError, "JOIN_RISK_BACKEND_CONFLICT"):
                self.enroll(raw, join.digest(raw), self.root / "mixed", mixture_root=self.namespace)
        image.assert_not_called()
        command.assert_not_called()



class StratifiedColdBindingTests(unittest.TestCase):
    """Real local manifest/SQLite state; intentionally no native execution."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.namespace = self.root / "v3"
        self.binding = join.create_stratified_namespace(self.namespace, allocation(self.namespace))
        self.run = self.root / "run"
        self.run.mkdir(mode=0o700)
        join.save(self.run / "LOCK", {})
        self.commitment = dict(profile="trnm-hepta-head-retained-panel-owner-v1",
                               owner_id=[1] * 32, context_sha256=[2] * 32,
                               hidden_labels_commitment=[3] * 32)
        self.member = join.commitment_id(self.commitment)
        self.spec = spec([self.root / "unexecuted-panel"])
        self.plan = join.make_stratified_enrollment(
            self.spec, self.binding["namespace_sha256"], STRATA, STRATA[1], (self.member,))
        self.term_object = StratifiedTerms(
            digest("parent"), digest("candidate"), self.spec["sampling_rule_sha256"],
            join.identity(dict(profile=join.STRATIFIED_PROFILE, loss=join.LOSS_RULE,
                               allocation=join.COST_RULE, unit="cpu_seconds",
                               external_rule=self.spec["complete_cost_rule_sha256"])),
            cost_weight=1, cost_cap=1, net_margin=0, minimum_clusters=1,
            maximum_clusters=8, strata=STRATA)
        self.terms = self.term_object.wire()
        self.trial = join.identity(self.terms)
        self.manifest = dict(
            profile=join.STRATIFIED_PROFILE, ledger=self.binding["ledger"],
            run_root=str(self.run), binary="/never-executed", binary_sha256=digest("unused"),
            source_sha256=join.source_pins(), terms=self.terms, trial_sha256=self.trial,
            risk_namespace=self.binding, stratified_enrollment=self.plan,
            stratified_enrollment_sha256=join.identity(self.plan),
            members=[dict(root=self.spec["members"][0]["root"], commitment=self.commitment,
                          member_sha256=self.member, external_complete_cost_bounds=None)])
        self.cluster = join.identity(dict(profile=join.STRATIFIED_PROFILE + "/cluster",
            manifest_sha256=join.identity(self.manifest), ordered_members=(self.member,)))
        join.save(self.run / "MANIFEST.json", self.manifest)
        ledger = StratifiedEvidenceLedger(Path(self.binding["ledger"]))
        try:
            self.assertEqual(ledger.reserve(self.term_object), self.trial)
            ordinal = ledger.commit_cluster(self.trial, self.cluster, (self.member,), stratum=STRATA[1])
        finally:
            ledger.close()
        self.enrolled = dict(trial_sha256=self.trial, cluster_sha256=self.cluster,
                             ordinal=ordinal, manifest_sha256=join.identity(self.manifest))
        join.save(self.run / "ENROLLED.json", self.enrolled)

    def tearDown(self):
        self.temp.cleanup()

    def test_original_stratum_and_pending_intent_survive_cold_reopen(self):
        for _ in range(2):
            opened = join.NativePanelJoin(self.run)
            try:
                current = opened.status()
                self.assertEqual(current["declared_stratum"], list(STRATA[1]))
                self.assertEqual(current["cluster_state"], "pending")
                self.assertEqual(current["ledger"]["closed_clusters"], 0)
                self.assertEqual(current["budget"]["allocated_candidates"], 1)
                self.assertFalse(current["run_intent_present"])
                self.assertFalse(current["global_risk_owner_verified"])
            finally:
                opened.close()

    def test_changed_original_ledger_stratum_refuses_before_dispatch(self):
        with closing(sqlite3.connect(self.binding["ledger"])) as db, db:
            db.execute("UPDATE cluster_strata SET source=?,category=? WHERE cluster=?",
                       (*STRATA[2], self.cluster))
        opened = join.NativePanelJoin(self.run)
        try:
            with patch.object(join, "command") as command:
                with self.assertRaisesRegex(ValueError, "JOIN_STRATIFIED_LEDGER_BINDING"):
                    opened.execute()
            command.assert_not_called()
            self.assertFalse((self.run / "RUN_STARTED.json").exists())
            self.assertEqual(opened.ledger.budget_observation()["allocated_candidates"], 1)
        finally:
            opened.close()

    def test_changed_enrolled_marker_cannot_relabel_original_cluster(self):
        marker = self.run / "ENROLLED.json"
        marker.write_bytes(join.wire(dict(self.enrolled, ordinal=self.enrolled["ordinal"] + 1)))
        opened = join.NativePanelJoin(self.run)
        try:
            with patch.object(join, "command") as command:
                with self.assertRaisesRegex(ValueError, "JOIN_ENROLLMENT_MARKER"):
                    opened.execute()
            command.assert_not_called()
            self.assertFalse((self.run / "RUN_STARTED.json").exists())
            self.assertEqual(opened.ledger.observation(self.trial)["closed_clusters"], 0)
        finally:
            opened.close()

    def test_changed_manifest_cell_cannot_backfill_a_new_committed_cluster(self):
        changed = copy.deepcopy(self.manifest)
        changed["stratified_enrollment"]["stratum"] = list(STRATA[2])
        changed["stratified_enrollment_sha256"] = join.identity(changed["stratified_enrollment"])
        (self.run / "MANIFEST.json").write_bytes(join.wire(changed))
        opened = join.NativePanelJoin(self.run)
        try:
            with patch.object(join, "command") as command:
                with self.assertRaisesRegex(ValueError, "JOIN_NO_COMMITTED_MEMBERSHIP"):
                    opened.execute()
            command.assert_not_called()
            self.assertFalse((self.run / "RUN_STARTED.json").exists())
            self.assertEqual(opened.ledger.observation(self.trial)["closed_clusters"], 0)
            self.assertEqual(opened.ledger.budget_observation()["allocated_candidates"], 1)
        finally:
            opened.close()


class RejectedLedgerResourceTests(unittest.TestCase):
    def test_rejected_backend_closes_original_sqlite_connection(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v2.sqlite3"
            MixtureEvidenceLedger.create(path).close()
            actual_connect = sqlite3.connect
            connections = []
            def connect(*args, **kwargs):
                connection = actual_connect(*args, **kwargs)
                connections.append(connection)
                return connection
            with patch("dev_clustered_usefulness.sqlite3.connect", side_effect=connect):
                with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
                    StratifiedEvidenceLedger(path)
            self.assertEqual(len(connections), 1)
            with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
                connections[0].execute("SELECT schema FROM budget")


if __name__ == "__main__":
    unittest.main()
