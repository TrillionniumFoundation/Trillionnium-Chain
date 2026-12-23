"""Keep actual frozen native inputs separate from current inverse originals.

The seven same paths have two explicitly named source roles. Both exact maps
must agree with independently admitted inputs; neither map substitutes for the
other. The unchanged V9 renderer still emits the unique current SOURCES list.
"""
from __future__ import annotations

import copy
import json
import re

from . import source_bridge as bridge

SCHEMA = "trnm.worker-current-v49-original-source-roles.v14"
PACKAGE_SCHEMA = "trnm.worker-current-v49-package.v14"
FROZEN_PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-package.v9"
FROZEN_FIELD = "frozen_original_sources_v9"
CURRENT_FIELD = "current_reference_original_sources_v14"
FROZEN_CONSTANT = "FROZEN_ORIGINAL_SOURCES_V9"


def require(condition, message):
    if not condition:
        raise ValueError("V14 original source roles: " + message)


def expected_sources():
    pins = bridge.document("source_migration.json")
    names = pins["originals"]
    require(type(names) is list and all(type(name) is str for name in names)
            and len(names) == len(set(names)) == 7
            and set(names) == set(bridge.transform.ORIGINALS),
            "the retained seven-original roster changed")
    names = sorted(names)
    return names, {role: {name: pins["worker_types_sources"][role][name] for name in names}
                   for role in ("donor", "current")}


def select_sources(table, names):
    require(type(table) is dict and all(name in table for name in names),
            "a complete original source role is missing")
    result = {}
    for name in names:
        row = table[name]
        require(type(row) is dict and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and 0 <= row["bytes"] <= 64 * 1024 * 1024
                and type(row["sha256"]) is str
                and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                "an original source identity is malformed: " + name)
        result[name] = dict(row)
    return result


def require_contexts(donor, producer):
    require(type(donor) is dict and type(producer) is dict
            and donor.get("head") == bridge.document("source_migration.json")["heads"]["donor"]
            and type(producer.get("head")) is str
            and re.fullmatch(r"[0-9a-f]{40}", producer["head"]) is not None
            and producer["head"] != donor["head"],
            "frozen donor and current producer Git contexts are not distinct admitted roles")


def admit(admission, frozen):
    """Consume the actual donor package and two independently captured sources."""
    names, wanted = expected_sources()
    donor = admission["donor_snapshot"]
    current = admission["current_snapshot"]
    require_contexts(donor["context"], admission["actual_context"])
    require(frozen.get("schema") == FROZEN_PACKAGE_SCHEMA
            and bridge.same(admission["donor_context"], donor["context"])
            and bridge.same(frozen["frozen_private_admission"], admission["frozen_private_admission"]),
            "fresh frozen package has another independently admitted donor context")
    historical = select_sources(frozen["sources"], names)
    producer = select_sources(current["sources"], names)
    require(bridge.same(historical, wanted["donor"])
            and bridge.same(historical, select_sources(donor["sources"], names)),
            "fresh frozen originals differ from their actual donor")
    require(bridge.same(producer, wanted["current"])
            and bridge.same(admission["actual_context"], current["context"]),
            "current originals differ from their actual producer")
    return {"schema": SCHEMA, FROZEN_FIELD: historical, CURRENT_FIELD: producer,
            "donor": copy.deepcopy(donor["context"]),
            "producer": copy.deepcopy(admission["actual_context"]),
            "roles_interchangeable": False}


def validate(manifest):
    """Require both maps and their existing package contexts without an OR path."""
    names, wanted = expected_sources()
    require(type(manifest) is dict and manifest.get("schema") == PACKAGE_SCHEMA,
            "the package does not belong to the V14 domain")
    roles = manifest.get("original_source_roles")
    require(type(roles) is dict and set(roles) == {
        "schema", FROZEN_FIELD, CURRENT_FIELD, "donor", "producer", "roles_interchangeable"}
        and roles["schema"] == SCHEMA and roles["roles_interchangeable"] is False,
        "the two named original source roles are absent or interchangeable")
    for field, role in ((FROZEN_FIELD, "donor"), (CURRENT_FIELD, "current")):
        observed = select_sources(roles[field], names)
        require(set(roles[field]) == set(names) and bridge.same(observed, wanted[role]),
                "the exact " + role + " seven-original role differs")
    require(bridge.same(roles[FROZEN_FIELD], select_sources(manifest["historical_sources"], names))
            and bridge.same(roles[CURRENT_FIELD], select_sources(manifest["sources"], names))
            and bridge.same(roles[CURRENT_FIELD], manifest["overwritten_reference_sources"]),
            "a named role disagrees with its complete package source domain")
    require(bridge.same(roles["donor"], manifest["donor"])
            and bridge.same(roles["producer"], manifest["producer"]),
            "an original source role belongs to another Git context")
    require_contexts(roles["donor"], roles["producer"])
    return roles


def binding(manifest, raw_manifest):
    """Retain the V9 binding prefix and append only the distinct frozen table."""
    from hia.platform.worker_ingress_consumer_v9 import package as retained_package

    require(type(raw_manifest) is bytes and bridge.same(json.loads(raw_manifest), manifest),
            "the source-role binding has another actual manifest")
    roles = validate(manifest)
    original = retained_package.binding(manifest, raw_manifest)
    require(("pub const " + FROZEN_CONSTANT).encode() not in original,
            "the retained renderer already contains a source-role table")
    rows = ["// V14 binds actual frozen donor originals separately from current SOURCES.",
            "pub const " + FROZEN_CONSTANT + ": &[(&str, usize, &str)] = &["]
    rows.extend("    (" + json.dumps(name) + ", " + str(row["bytes"]) + ", "
                + json.dumps(row["sha256"]) + "),"
                for name, row in sorted(roles[FROZEN_FIELD].items()))
    return original + ("\n".join(rows + ["];", ""])).encode()
