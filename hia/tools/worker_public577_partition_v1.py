"""Preserve original partition assignments while retaining current test identities."""
from __future__ import annotations

from pathlib import Path

from hia.tools import component_partition as original
from hia.tools import worker_proc_children_public577_route_v1 as children

SELF = "hia/tools/worker_public577_partition_v1.py"
LOADED = Path(__file__).read_bytes()
SCHEMA = "trnm.hia.worker-public577-partition.v1"
GROUP = "general-worker"


def require(value, message):
    if not value:
        raise ValueError(message)


def descriptor(identifiers, group, plan):
    """Use the immutable original grouping rule on its exact sixteen old names."""
    require(group == GROUP, "This current execution namespace owns only the Worker shard")
    require(type(identifiers) is list and identifiers
            and all(type(name) is str for name in identifiers)
            and len(identifiers) == len(set(identifiers)),
            "Complete unique current component identities are required")
    require(len(children.ALIASES) == len(children.CURRENT) == len(children.HISTORICAL) == 16,
            "The original sixteen-method partition domain differs")
    current = set(identifiers)
    require({name for name in current if name.startswith(children.PREFIXES)} == children.CURRENT,
            "Exactly the sixteen current children identities are required")
    projected = [children.ALIASES.get(name, name) for name in identifiers]
    require(len(projected) == len(set(projected)), "A current name aliases another partition input")
    inverse = dict(zip(projected, identifiers))
    basis = original.descriptor(projected, group, plan)
    require(set(basis) == {"schema", "group", "groups", "discovered_tests", "discovered_sha256",
                           "selected_tests", "selected_sha256"},
            "The complete original partition descriptor fields differ")
    require(basis["group"] == GROUP and basis["groups"] == list(original.groups_for(plan))
            and basis["discovered_tests"] == sorted(projected)
            and basis["discovered_sha256"] == original.object_hash(basis["discovered_tests"])
            and basis["selected_sha256"] == original.object_hash(basis["selected_tests"]),
            "The complete original partition basis differs")
    selected = sorted(inverse[name] for name in basis["selected_tests"])
    discovered = sorted(inverse[name] for name in basis["discovered_tests"])
    require(discovered == sorted(identifiers) and children.CURRENT <= set(selected),
            "The current partition omitted an original children method")
    require(all(original.group_for(children.ALIASES.get(name, name), plan) == GROUP
                for name in selected), "A selected method escaped its original Worker partition")
    return {"schema": SCHEMA, "group": GROUP, "groups": list(basis["groups"]),
            "discovered_tests": discovered, "discovered_sha256": original.object_hash(discovered),
            "selected_tests": selected, "selected_sha256": original.object_hash(selected),
            "original_partition_basis": basis,
            "current_to_original_partition_ids": dict(sorted(children.ALIASES.items())),
            "historical_partition_basis_qualifies_current_execution": False}


def select_suite(suite, group, plan):
    """Select actual current cases through the original guarded-suite operation."""
    cases = list(original.flatten(suite))
    identifiers = [children.real_identifier(case) for case in cases]
    partition = descriptor(identifiers, group, plan)
    selected = set(partition["selected_tests"])
    ordered = [name for name in identifiers if name in selected]
    chosen = original.select_cases(suite, ordered)
    require([children.real_identifier(case) for case in original.flatten(chosen)] == ordered,
            "The current Worker selection changed a real test identity or lifecycle")
    return chosen, partition
