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
    def __init__(self, path):
        path = Path(path).resolve(strict=True)
        self.db = sqlite3.connect(path, isolation_level=None, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA synchronous=FULL")
        require(self.db.execute("SELECT schema FROM budget").fetchone()[0] == SCHEMA,
                "CLUSTER_LEDGER_SCHEMA")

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
            """)
            db.execute("INSERT INTO budget VALUES(?,?,1)", (SCHEMA, canonical(pair(alpha))))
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

    def reserve(self, terms):
        encoded = canonical(terms.wire())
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
            self.db.execute("UPDATE budget SET next_trial=?", (j + 1,))
        return trial_id

    def commit_cluster(self, trial_id, cluster_id, member_ids):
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
                return prior["ordinal"]
            require(t["status"] == "open", "CLUSTER_TRIAL_TERMINAL")
            require(self.db.execute("SELECT 1 FROM clusters WHERE trial=? AND state='pending'",
                                    (trial_id,)).fetchone() is None, "CLUSTER_PRIOR_UNRESOLVED")
            terms = json.loads(t["terms"])
            require(t["closed"] < terms["maximum_clusters"], "CLUSTER_LIMIT")
            ordinal = t["closed"] + 1
            self.db.execute("INSERT INTO clusters VALUES(?,?,?,?,'pending',NULL,NULL,NULL)",
                            (cluster_id, trial_id, ordinal, encoded))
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
            factor = 1 + BET * (lower - margin) / (scale + margin)
            require(factor >= 0, "CLUSTER_NEGATIVE_FACTOR")
            wealth = unpair(json.loads(t["wealth"])) * factor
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
        t = self.db.execute("SELECT * FROM trials WHERE id=?", (pin(trial_id),)).fetchone()
        require(t is not None, "CLUSTER_UNKNOWN_TRIAL")
        return dict(schema=SCHEMA + "/observation", rational_encoding="signed-hex-ratio",
                    trial_sha256=trial_id, ordinal=t["ordinal"], alpha=json.loads(t["alpha"]),
                    exact_wealth=json.loads(t["wealth"]), closed_clusters=t["closed"],
                    first_crossing=t["first_crossing"], conditional_status=t["status"],
                    sampling_authenticity_verified=False, complete_cost_authenticity_verified=False,
                    remote_rollback_resistance=False, sybil_independence_verified=False,
                    evaluation_permission_issued=False, useful_work_authorized=False,
                    adoption_authorized=False, settlement_authorized=False)

    def budget_observation(self):
        row = self.db.execute("SELECT * FROM budget").fetchone()
        alpha = unpair(json.loads(row["alpha"]))
        count = row["next_trial"] - 1
        return {"rational_encoding": "signed-hex-ratio",
                "allocated_candidates": count, "total_alpha": pair(alpha),
                "allocated_alpha": pair(alpha * count / (count + 1))}
