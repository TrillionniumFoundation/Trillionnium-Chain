"""Conditional, local research accounting for clustered net-usefulness evidence.

This is not a permission issuer, authenticated sampler, cost meter, reward
engine, consensus primitive, or rollback-resistant remote witness. The caller
must supply valid, prospective cluster identities and enclosing measurement
intervals. In particular, distinct strings are not proof of distinct users.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

SCHEMA = "trnm-conditional-clustered-net-usefulness-v1"
MAX_CLUSTERS = 4096
MAX_MEMBERS = 64
BET = Fraction(1, 2)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def pin(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
            "CLUSTER_DIGEST")
    return value


def fraction(value, *, bound=10**12):
    require(type(value) in (int, Fraction), "CLUSTER_EXACT_RATIONAL_REQUIRED")
    result = Fraction(value)
    require(abs(result.numerator) <= bound and result.denominator <= bound,
            "CLUSTER_RATIONAL_BOUND")
    return result


def pair(value):
    # Hex avoids Python's decimal int/string digit ceiling on long exact
    # products. The finite cluster/rational caps bound their bit lengths.
    return [format(value.numerator, "x"), format(value.denominator, "x")]


def unpair(value):
    return Fraction(int(value[0], 16), int(value[1], 16))


@dataclass(frozen=True)
class Interval:
    lower: Fraction
    upper: Fraction

    def checked(self, ceiling):
        lo, hi = fraction(self.lower), fraction(self.upper)
        require(0 <= lo <= hi <= ceiling, "CLUSTER_INTERVAL_DOMAIN")
        return lo, hi

    def wire(self):
        return [pair(Fraction(self.lower)), pair(Fraction(self.upper))]


@dataclass(frozen=True)
class Measurement:
    """Supplied enclosing bounds; no source/physical authenticity is inferred."""
    member_sha256: str
    parent_loss: Interval
    candidate_loss: Interval
    parent_cost: Interval
    candidate_cost: Interval

    def bounds(self, cost_cap, cost_weight):
        pin(self.member_sha256)
        p_lo, p_hi = self.parent_loss.checked(1)
        c_lo, c_hi = self.candidate_loss.checked(1)
        pc_lo, pc_hi = self.parent_cost.checked(cost_cap)
        cc_lo, cc_hi = self.candidate_cost.checked(cost_cap)
        # Favorable omitted cost cannot increase the conservative lower bound.
        lower = p_lo - c_hi - cost_weight * (cc_hi - pc_lo)
        upper = p_hi - c_lo - cost_weight * (cc_lo - pc_hi)
        return lower, upper

    def wire(self):
        return {"member": self.member_sha256, "parent_loss": self.parent_loss.wire(),
                "candidate_loss": self.candidate_loss.wire(),
                "parent_cost": self.parent_cost.wire(),
                "candidate_cost": self.candidate_cost.wire()}


@dataclass(frozen=True)
class Terms:
    parent_system_sha256: str
    candidate_system_sha256: str
    distribution_and_cluster_rule_sha256: str
    loss_and_complete_cost_rule_sha256: str
    cost_weight: Fraction = Fraction(1)
    cost_cap: Fraction = Fraction(1)
    net_margin: Fraction = Fraction(0)
    minimum_clusters: int = 20
    maximum_clusters: int = MAX_CLUSTERS

    def wire(self):
        for value in (self.parent_system_sha256, self.candidate_system_sha256,
                      self.distribution_and_cluster_rule_sha256,
                      self.loss_and_complete_cost_rule_sha256):
            pin(value)
        rho, cap, margin = (fraction(x) for x in
                            (self.cost_weight, self.cost_cap, self.net_margin))
        require(rho >= 0 and cap > 0 and 0 <= margin < 1 + rho * cap,
                "CLUSTER_TERMS_DOMAIN")
        require(type(self.minimum_clusters) is int and type(self.maximum_clusters) is int
                and 1 <= self.minimum_clusters <= self.maximum_clusters <= MAX_CLUSTERS,
                "CLUSTER_COUNT_DOMAIN")
        return dict(schema=SCHEMA, rational_encoding="signed-hex-ratio", parent=self.parent_system_sha256,
                    candidate=self.candidate_system_sha256,
                    sampling=self.distribution_and_cluster_rule_sha256,
                    loss_and_cost=self.loss_and_complete_cost_rule_sha256,
                    cost_weight=pair(rho), cost_cap=pair(cap), net_margin=pair(margin),
                    minimum_clusters=self.minimum_clusters, maximum_clusters=self.maximum_clusters,
                    bet=pair(BET), aggregation="equal-member-mean-one-step-per-closed-cluster")


class LocalEvidenceLedger:
    """Exact research state with atomic local updates and consumed intents.

    SQLite commit/reopen is tested; hostile same-UID writes, complete-host
    rollback, false sampling assertions and omitted external trials are outside
    this class. There is intentionally no promotion or payment method.
    """
    schema = SCHEMA
    additional_schema = ""

    def __init__(self, path):
        path = Path(path).resolve(strict=True)
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        try:
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA synchronous=FULL")
            require(self.db.execute("SELECT schema FROM budget").fetchone()[0] == self.schema,
                    "CLUSTER_LEDGER_SCHEMA")
        except BaseException:
            self.db.close()
            raise

    @classmethod
    def create(cls, path, alpha_total=Fraction(1, 20)):
        alpha = fraction(alpha_total)
        require(0 < alpha < 1, "CLUSTER_ALPHA_DOMAIN")
        path = Path(path)
        with path.open("xb") as stream:
            stream.flush()
            os.fsync(stream.fileno())
        db = sqlite3.connect(path)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.executescript("""
                CREATE TABLE budget(schema TEXT NOT NULL, alpha TEXT NOT NULL,
                    next_trial INTEGER NOT NULL CHECK(next_trial > 0));
                CREATE TABLE trials(id TEXT PRIMARY KEY, ordinal INTEGER NOT NULL UNIQUE,
                    terms TEXT NOT NULL, alpha TEXT NOT NULL, wealth TEXT NOT NULL,
                    closed INTEGER NOT NULL, first_crossing INTEGER,
                    status TEXT NOT NULL CHECK(status IN ('open','crossed','exhausted')));
                CREATE TABLE clusters(id TEXT PRIMARY KEY, trial TEXT NOT NULL REFERENCES trials(id),
                    ordinal INTEGER NOT NULL, members TEXT NOT NULL,
                    state TEXT NOT NULL CHECK(state IN ('pending','complete')),
                    measurements TEXT, lower_bound TEXT, upper_bound TEXT,
                    UNIQUE(trial, ordinal));
                CREATE TABLE members(id TEXT PRIMARY KEY, cluster TEXT NOT NULL REFERENCES clusters(id));
            """ + cls.additional_schema)
            db.execute("INSERT INTO budget VALUES(?,?,1)", (cls.schema, canonical(pair(alpha))))
            db.commit()
        finally:
            db.close()
        directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return cls(path)

    @contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def close(self):
        self.db.close()

    @contextmanager
    def read_snapshot(self):
        owns_snapshot = not self.db.in_transaction
        if owns_snapshot:
            self.db.execute("BEGIN")
        try:
            yield
            if owns_snapshot:
                self.db.execute("COMMIT")
        except BaseException:
            if owns_snapshot:
                self.db.execute("ROLLBACK")
            raise

    def validate_terms(self, record):
        require(record["schema"] == self.schema, "CLUSTER_TERMS_SCHEMA")

    def initialize_trial(self, trial_id):
        pass  # V1's capital is entirely stored in the original trials table.

    def advance_wealth(self, trial, terms, lower):
        cap, rho, margin = (unpair(terms[key]) for key in ("cost_cap", "cost_weight", "net_margin"))
        factor = 1 + BET * (lower - margin) / (1 + rho * cap + margin)
        require(factor >= 0, "CLUSTER_NEGATIVE_FACTOR")
        return unpair(json.loads(trial["wealth"])) * factor

    def state_observation(self, trial):
        return {}

    def commit_stratum(self, trial, cluster_id, stratum, *, new):
        require(stratum is None, "CLUSTER_STRATUM_UNSUPPORTED")

    def advance_cluster_wealth(self, trial, terms, lower, cluster):
        return self.advance_wealth(trial, terms, lower)

    def reserve(self, terms):
        record = terms.wire()
        self.validate_terms(record)
        encoded = canonical(record)
        trial_id = hashlib.sha256(encoded.encode()).hexdigest()
        with self.transaction():
            prior = self.db.execute("SELECT id FROM trials WHERE id=?", (trial_id,)).fetchone()
            if prior is not None:
                return trial_id  # Reconciliation never grants a new alpha allocation.
            budget = self.db.execute("SELECT * FROM budget").fetchone()
            j = budget["next_trial"]
            require(j <= 1_000_000, "CLUSTER_LIFETIME_CANDIDATE_CAP")
            alpha = unpair(json.loads(budget["alpha"])) / (j * (j + 1))
            self.db.execute("INSERT INTO trials VALUES(?,?,?,?,?,0,NULL,'open')",
                            (trial_id, j, encoded, canonical(pair(alpha)), canonical(pair(Fraction(1)))))
            self.initialize_trial(trial_id)
            self.db.execute("UPDATE budget SET next_trial=?", (j + 1,))
        return trial_id

    def commit_cluster(self, trial_id, cluster_id, member_ids, *, stratum=None):
        """Commit the complete cluster before revealing any member outcomes."""
        pin(trial_id)
        pin(cluster_id)
        require(type(member_ids) is tuple and 1 <= len(member_ids) <= MAX_MEMBERS,
                "CLUSTER_MEMBERS")
        for member in member_ids:
            pin(member)
        require(len(set(member_ids)) == len(member_ids), "CLUSTER_DUPLICATE_MEMBER")
        encoded = canonical(list(member_ids))
        with self.transaction():
            t = self.db.execute("SELECT * FROM trials WHERE id=?", (trial_id,)).fetchone()
            require(t is not None, "CLUSTER_UNKNOWN_TRIAL")
            prior = self.db.execute("SELECT * FROM clusters WHERE id=?", (cluster_id,)).fetchone()
            if prior is not None:
                require(prior["trial"] == trial_id and prior["members"] == encoded,
                        "CLUSTER_COMMIT_CONFLICT")
                self.commit_stratum(t, cluster_id, stratum, new=False)
                return prior["ordinal"]
            require(t["status"] == "open", "CLUSTER_TRIAL_TERMINAL")
            require(self.db.execute("SELECT 1 FROM clusters WHERE trial=? AND state='pending'",
                                    (trial_id,)).fetchone() is None, "CLUSTER_PRIOR_UNRESOLVED")
            terms = json.loads(t["terms"])
            require(t["closed"] < terms["maximum_clusters"], "CLUSTER_LIMIT")
            ordinal = t["closed"] + 1
            self.db.execute("INSERT INTO clusters VALUES(?,?,?,?,'pending',NULL,NULL,NULL)",
                            (cluster_id, trial_id, ordinal, encoded))
            self.commit_stratum(t, cluster_id, stratum, new=True)
            for member in member_ids:
                require(self.db.execute("SELECT 1 FROM members WHERE id=?", (member,)).fetchone() is None,
                        "CLUSTER_EXPOSED_MEMBER")
                self.db.execute("INSERT INTO members VALUES(?,?)", (member, cluster_id))
        return ordinal

    def complete_cluster(self, trial_id, cluster_id, measurements):
        require(type(measurements) is tuple and 1 <= len(measurements) <= MAX_MEMBERS,
                "CLUSTER_MEASUREMENTS")
        # Input is validated before conversion to persisted canonical rationals.
        with self.transaction():
            t = self.db.execute("SELECT * FROM trials WHERE id=?", (pin(trial_id),)).fetchone()
            c = self.db.execute("SELECT * FROM clusters WHERE id=?", (pin(cluster_id),)).fetchone()
            require(t is not None and c is not None and c["trial"] == trial_id,
                    "CLUSTER_UNKNOWN_COMMIT")
            terms = json.loads(t["terms"])
            self.validate_terms(terms)
            cap, rho, margin = (unpair(terms[key]) for key in ("cost_cap", "cost_weight", "net_margin"))
            bounds = [row.bounds(cap, rho) for row in measurements]
            encoded = canonical([row.wire() for row in measurements])
            require([row.member_sha256 for row in measurements] == json.loads(c["members"]),
                    "CLUSTER_COMPLETE_ORDERED_MEMBERS_REQUIRED")
            if c["state"] == "complete":
                require(c["measurements"] == encoded, "CLUSTER_COMPLETION_CONFLICT")
                return self.observation(trial_id)
            require(t["status"] == "open" and c["ordinal"] == t["closed"] + 1,
                    "CLUSTER_COMPLETION_ORDER")
            lower = sum((v[0] for v in bounds), Fraction(0)) / len(bounds)
            upper = sum((v[1] for v in bounds), Fraction(0)) / len(bounds)
            scale = 1 + rho * cap
            require(-scale <= lower <= upper <= scale, "CLUSTER_NET_BOUND")
            # Conservative bound: true cluster net gain is >= lower.
            wealth = self.advance_cluster_wealth(t, terms, lower, c)
            n = t["closed"] + 1
            alpha = unpair(json.loads(t["alpha"]))
            crossed = n >= terms["minimum_clusters"] and wealth >= 1 / alpha
            state = "crossed" if crossed else ("exhausted" if n == terms["maximum_clusters"] else "open")
            self.db.execute("UPDATE clusters SET state='complete',measurements=?,lower_bound=?,upper_bound=? WHERE id=?",
                            (encoded, canonical(pair(lower)), canonical(pair(upper)), cluster_id))
            self.db.execute("UPDATE trials SET wealth=?,closed=?,first_crossing=?,status=? WHERE id=?",
                            (canonical(pair(wealth)), n, n if crossed else None, state, trial_id))
        return self.observation(trial_id)

    def observation(self, trial_id):
        # V2's original trial row and component rows must share one read view.
        # Reuse an enclosing write transaction during idempotent completion.
        with self.read_snapshot():
            t = self.db.execute("SELECT * FROM trials WHERE id=?", (pin(trial_id),)).fetchone()
            require(t is not None, "CLUSTER_UNKNOWN_TRIAL")
            return dict(schema=self.schema + "/observation", rational_encoding="signed-hex-ratio",
                        trial_sha256=trial_id, ordinal=t["ordinal"], alpha=json.loads(t["alpha"]),
                        exact_wealth=json.loads(t["wealth"]), closed_clusters=t["closed"],
                        first_crossing=t["first_crossing"], conditional_status=t["status"],
                        sampling_authenticity_verified=False, complete_cost_authenticity_verified=False,
                        remote_rollback_resistance=False, sybil_independence_verified=False,
                        evaluation_permission_issued=False, useful_work_authorized=False,
                        adoption_authorized=False, settlement_authorized=False,
                        **self.state_observation(t))

    def budget_observation(self):
        row = self.db.execute("SELECT * FROM budget").fetchone()
        alpha = unpair(json.loads(row["alpha"]))
        count = row["next_trial"] - 1
        return {"rational_encoding": "signed-hex-ratio",
                "allocated_candidates": count, "total_alpha": pair(alpha),
                "allocated_alpha": pair(alpha * count / (count + 1))}


# Fresh V2 identities leave every V1 Terms digest and stored trial unchanged.
MIXTURE_SCHEMA = "trnm-conditional-clustered-net-usefulness-v2"
BETTING_PROFILE = "equal-mixture-seven-dyadic-and-predictable-mean-v1"
FIXED_BETS = tuple(Fraction(1, 2**j) for j in range(1, 8))
MIXTURE_ACCOUNTS = len(FIXED_BETS) + 1


def mixture_betting_wire():
    return dict(profile=BETTING_PROFILE,
                fixed_bets=[pair(value) for value in FIXED_BETS],
                weights=[pair(Fraction(1, MIXTURE_ACCOUNTS))] * MIXTURE_ACCOUNTS,
                adaptive="past-score-mean/2-clipped-to-[0,1/2]-dyadic-floor-v1",
                adaptive_denominator="2**bit_length(previous_count+1)",
                aggregation="weighted-sum-never-maximum")


class MixtureTerms(Terms):
    def wire(self):
        result = super().wire()
        result["schema"] = MIXTURE_SCHEMA
        del result["bet"]
        result["betting"] = mixture_betting_wire()
        return result


def predictable_mixture_bet(previous_count, previous_score_sum):
    """Use completed earlier clusters only; dyadic precision grows with count."""
    require(type(previous_count) is int and previous_count >= 0, "MIXTURE_COUNT")
    require(type(previous_score_sum) in (int, Fraction), "MIXTURE_SCORE_SUM")
    total = Fraction(previous_score_sum)
    require(-previous_count <= total <= previous_count, "MIXTURE_SCORE_SUM_BOUND")
    if previous_count == 0:
        return Fraction(0)
    target = max(Fraction(0), min(Fraction(1, 2), total / (2 * previous_count)))
    denominator = 1 << (previous_count + 1).bit_length()
    scaled = target * denominator
    return Fraction(scaled.numerator // scaled.denominator, denominator)


def advance_mixture_capital(capitals, previous_count, previous_score_sum, score):
    """Advance all accounts exactly; no selected maximum or capital restart."""
    require(type(capitals) is tuple and len(capitals) == MIXTURE_ACCOUNTS
            and all(type(value) in (int, Fraction) and value >= 0 for value in capitals),
            "MIXTURE_CAPITALS")
    require(type(score) in (int, Fraction) and -1 <= score <= 1, "MIXTURE_SCORE")
    score = Fraction(score)
    bets = FIXED_BETS + (predictable_mixture_bet(previous_count, previous_score_sum),)
    updated = tuple(Fraction(value) * (1 + bet * score)
                    for value, bet in zip(capitals, bets))
    return (updated, Fraction(previous_score_sum) + score,
            sum(updated, Fraction(0)) / MIXTURE_ACCOUNTS)


class MixtureEvidenceLedger(LocalEvidenceLedger):
    """Persistent V2 strategy under the original cluster/intent transactions.

    This is a separately budgeted experiment, not migration or authority. V1
    and V2 cannot each reuse the same global alpha allocation. Whole-host
    rollback and copied ledgers still require an independent risk owner.
    """
    schema = MIXTURE_SCHEMA
    additional_schema = """
        CREATE TABLE mixture_state(trial TEXT PRIMARY KEY REFERENCES trials(id),
            capitals TEXT NOT NULL, score_sum TEXT NOT NULL,
            updates INTEGER NOT NULL CHECK(updates >= 0));
    """

    def validate_terms(self, record):
        super().validate_terms(record)
        require(record["betting"] == mixture_betting_wire(), "MIXTURE_TERMS_PROFILE")

    def initialize_trial(self, trial_id):
        self.db.execute("INSERT INTO mixture_state VALUES(?,?,?,0)",
                        (trial_id, canonical([pair(Fraction(1)) for _ in range(MIXTURE_ACCOUNTS)]),
                         canonical(pair(Fraction(0)))))

    def retained_state(self, trial):
        state = self.db.execute("SELECT * FROM mixture_state WHERE trial=?", (trial["id"],)).fetchone()
        require(state is not None and state["updates"] == trial["closed"], "MIXTURE_STATE_COUNT")
        capitals = tuple(unpair(value) for value in json.loads(state["capitals"]))
        require(len(capitals) == MIXTURE_ACCOUNTS
                and sum(capitals, Fraction(0)) / MIXTURE_ACCOUNTS == unpair(json.loads(trial["wealth"])),
                "MIXTURE_STATE_WEALTH")
        return state, capitals, unpair(json.loads(state["score_sum"]))

    def advance_wealth(self, trial, terms, lower):
        cap, rho, margin = (unpair(terms[key]) for key in ("cost_cap", "cost_weight", "net_margin"))
        _, capitals, previous_total = self.retained_state(trial)
        updated, total, wealth = advance_mixture_capital(
            capitals, trial["closed"], previous_total, (lower - margin) / (1 + rho * cap + margin))
        self.db.execute("UPDATE mixture_state SET capitals=?,score_sum=?,updates=? WHERE trial=?",
                        (canonical([pair(value) for value in updated]), canonical(pair(total)),
                         trial["closed"] + 1, trial["id"]))
        return wealth

    def state_observation(self, trial):
        state, _, total = self.retained_state(trial)
        return dict(betting_profile=BETTING_PROFILE,
                    exact_component_capitals=json.loads(state["capitals"]),
                    exact_score_sum=json.loads(state["score_sum"]),
                    next_predictable_bet=pair(predictable_mixture_bet(state["updates"], total)))


STRATIFIED_SCHEMA = "trnm-conditional-source-category-net-usefulness-v3"
MAX_STRATUM_AXIS = 8


def checked_strata(strata):
    """A frozen complete Cartesian roster; labels do not authenticate sources."""
    require(type(strata) is tuple and 4 <= len(strata) <= MAX_STRATUM_AXIS**2,
            "STRATUM_ROSTER_BOUND")
    for item in strata:
        require(type(item) is tuple and len(item) == 2, "STRATUM_PAIR")
        for value in item:
            pin(value)
    sources = sorted({item[0] for item in strata})
    categories = sorted({item[1] for item in strata})
    require(2 <= len(sources) <= MAX_STRATUM_AXIS
            and 2 <= len(categories) <= MAX_STRATUM_AXIS, "STRATUM_AXIS_BOUND")
    require(strata == tuple((source, category) for source in sources for category in categories),
            "STRATUM_COMPLETE_CANONICAL_CARTESIAN_ROSTER")
    return strata


@dataclass(frozen=True)
class StratifiedTerms(MixtureTerms):
    """V3 tests every frozen source/category cell against the same parent.

    The complete roster is fixed with the candidate before any observations.
    Minimum clusters applies to each cell; maximum clusters bounds the trial.
    """
    strata: tuple[tuple[str, str], ...] = ()

    def wire(self):
        result = super().wire()
        checked_strata(self.strata)
        require(len(self.strata) * self.minimum_clusters <= self.maximum_clusters,
                "STRATUM_INSUFFICIENT_TOTAL_CAPACITY")
        result.update(schema=STRATIFIED_SCHEMA, strata=[list(item) for item in self.strata],
                      minimum_clusters_scope="each-frozen-source-category",
                      composition="all-strata-intersection-union-no-pooled-substitution",
                      stratum_alpha="same-candidate-alpha-for-conjunction-only")
        return result


class StratifiedEvidenceLedger(LocalEvidenceLedger):
    """Reuse the cluster, exposure and risk transactions for a V3 conjunction.

    Each stratum reuses the exact V2 mixture and is stopped at its first valid
    crossing. The stored trial wealth is the MINIMUM stopped stratum evidence,
    without asserting a common supermartingale. The all-strata claim uses an
    intersection-union test: under
    its union null, a fixed null stratum must cross for the conjunction to pass.
    Individual stratum decisions are not simultaneously calibrated statements.
    A fresh local database still needs separately allocated external risk.
    """
    schema = STRATIFIED_SCHEMA
    additional_schema = """
        CREATE TABLE stratum_state(trial TEXT NOT NULL REFERENCES trials(id),
            source TEXT NOT NULL, category TEXT NOT NULL, capitals TEXT NOT NULL,
            score_sum TEXT NOT NULL, updates INTEGER NOT NULL CHECK(updates >= 0),
            first_crossing INTEGER, PRIMARY KEY(trial, source, category));
        CREATE TABLE cluster_strata(cluster TEXT PRIMARY KEY REFERENCES clusters(id),
            trial TEXT NOT NULL, source TEXT NOT NULL, category TEXT NOT NULL,
            FOREIGN KEY(trial, source, category) REFERENCES stratum_state(trial, source, category));
    """

    def validate_terms(self, record):
        super().validate_terms(record)
        require(record["betting"] == mixture_betting_wire(), "MIXTURE_TERMS_PROFILE")
        checked_strata(tuple(tuple(item) for item in record["strata"]))
        require(record["minimum_clusters_scope"] == "each-frozen-source-category"
                and record["composition"] == "all-strata-intersection-union-no-pooled-substitution"
                and record["stratum_alpha"] == "same-candidate-alpha-for-conjunction-only",
                "STRATUM_TERMS_PROFILE")

    def initialize_trial(self, trial_id):
        terms = json.loads(self.db.execute("SELECT terms FROM trials WHERE id=?", (trial_id,)).fetchone()[0])
        initial = canonical([pair(Fraction(1)) for _ in range(MIXTURE_ACCOUNTS)])
        for source, category in terms["strata"]:
            self.db.execute("INSERT INTO stratum_state VALUES(?,?,?,?,?,0,NULL)",
                            (trial_id, source, category, initial, canonical(pair(Fraction(0)))))

    def commit_stratum(self, trial, cluster_id, stratum, *, new):
        require(type(stratum) is tuple and len(stratum) == 2, "STRATUM_PRECOMMIT_REQUIRED")
        for value in stratum:
            pin(value)
        source, category = stratum
        if not new:
            prior = self.db.execute("SELECT trial,source,category FROM cluster_strata WHERE cluster=?",
                                    (cluster_id,)).fetchone()
            require(prior is not None and tuple(prior) == (trial["id"], source, category),
                    "STRATUM_COMMIT_CONFLICT")
            return
        state = self.db.execute("SELECT first_crossing FROM stratum_state WHERE trial=? AND source=? AND category=?",
                                (trial["id"], source, category)).fetchone()
        require(state is not None, "STRATUM_UNREGISTERED")
        require(state["first_crossing"] is None, "STRATUM_ALREADY_CROSSED")
        self.db.execute("INSERT INTO cluster_strata VALUES(?,?,?,?)",
                        (cluster_id, trial["id"], source, category))

    def states(self, trial, terms):
        rows = self.db.execute("SELECT * FROM stratum_state WHERE trial=? ORDER BY source,category",
                               (trial["id"],)).fetchall()
        require([[row["source"], row["category"]] for row in rows] == terms["strata"],
                "STRATUM_STATE_ROSTER")
        return rows

    def minimum_evidence(self, rows, terms):
        values = []
        for row in rows:
            capitals = tuple(unpair(value) for value in json.loads(row["capitals"]))
            require(len(capitals) == MIXTURE_ACCOUNTS and all(value >= 0 for value in capitals),
                    "STRATUM_STATE_CAPITALS")
            wealth = sum(capitals, Fraction(0)) / MIXTURE_ACCOUNTS
            # An undersampled cell cannot contribute a crossing, even if its
            # few favorable observations already raised its raw capital.
            values.append(wealth if row["updates"] >= terms["minimum_clusters"] else min(wealth, Fraction(1)))
        return min(values)

    def advance_cluster_wealth(self, trial, terms, lower, cluster):
        binding = self.db.execute("SELECT * FROM cluster_strata WHERE cluster=?", (cluster["id"],)).fetchone()
        require(binding is not None and binding["trial"] == trial["id"], "STRATUM_BINDING_MISSING")
        row = self.db.execute("SELECT * FROM stratum_state WHERE trial=? AND source=? AND category=?",
                              (trial["id"], binding["source"], binding["category"])).fetchone()
        require(row is not None and row["first_crossing"] is None, "STRATUM_COMPLETION_TERMINAL")
        capitals = tuple(unpair(value) for value in json.loads(row["capitals"]))
        cap, rho, margin = (unpair(terms[key]) for key in ("cost_cap", "cost_weight", "net_margin"))
        updated, total, wealth = advance_mixture_capital(
            capitals, row["updates"], unpair(json.loads(row["score_sum"])),
            (lower - margin) / (1 + rho * cap + margin))
        count = row["updates"] + 1
        crossed = count >= terms["minimum_clusters"] and wealth >= 1 / unpair(json.loads(trial["alpha"]))
        self.db.execute("UPDATE stratum_state SET capitals=?,score_sum=?,updates=?,first_crossing=? "
                        "WHERE trial=? AND source=? AND category=?",
                        (canonical([pair(value) for value in updated]), canonical(pair(total)), count,
                         count if crossed else None, trial["id"], binding["source"], binding["category"]))
        return self.minimum_evidence(self.states(trial, terms), terms)

    def state_observation(self, trial):
        terms = json.loads(trial["terms"])
        self.validate_terms(terms)
        rows = self.states(trial, terms)
        require(sum(row["updates"] for row in rows) == trial["closed"], "STRATUM_STATE_COUNT")
        require(self.minimum_evidence(rows, terms) == unpair(json.loads(trial["wealth"])),
                "STRATUM_STATE_WEALTH")
        observed = []
        for row in rows:
            capitals = tuple(unpair(value) for value in json.loads(row["capitals"]))
            observed.append(dict(source=row["source"], category=row["category"],
                                 closed_clusters=row["updates"], first_crossing=row["first_crossing"],
                                 exact_wealth=pair(sum(capitals, Fraction(0)) / MIXTURE_ACCOUNTS),
                                 exact_score_sum=json.loads(row["score_sum"]),
                                 conditional_status="crossed" if row["first_crossing"] is not None else "unproved"))
        return dict(betting_profile=BETTING_PROFILE, stratum_results=observed,
                    exact_wealth_semantics="minimum-stopped-stratum-evidence",
                    conditional_claim="all-frozen-source-category-conditional-mean-nulls-rejected",
                    all_strata_crossed=all(row["first_crossing"] is not None for row in rows),
                    simultaneous_individual_stratum_claims=False,
                    source_category_authenticity_verified=False, future_drift_stability_verified=False)
