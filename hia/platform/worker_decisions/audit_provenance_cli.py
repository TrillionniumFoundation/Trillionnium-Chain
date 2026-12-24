"""Qualify native provenance normalization through both real Worker CLIs.

Every normalization expectation is an explicit canonical fixture case.
Only immutable earlier transport and pure validators are reused; their
historical qualification and strict-binding entrypoints are never invoked.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from hia.platform.worker_decisions import audit_jsonl_cli as jsonl

index = jsonl.index
transport, display = index.transport, index.display
require = transport.require
ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "trnm.worker-audit-provenance-cli-qualification.v1"
MODES, FORMATS = index.MODES, index.FORMATS
MAX_LOG_BYTES, MAX_RECORDS = index.MAX_LOG_BYTES, index.MAX_RECORDS
NEAR_LIMIT_BYTES = MAX_LOG_BYTES - 4096
WIDE_BYTES = (17 << 20) + 4097
SCENARIOS = ("empty", "all-excluded", "options-and-v2", "protocol-aliases",
    "unicode-boundaries", "post-trim-limits", "complete-pipeline-1025",
    "wide-request-id", "wide-protocol", "wide-compliance",
    "full-100000", "near-journal-limit")
QUERY_SCENARIOS = SCENARIOS
QUERY_NAMES = index.QUERY_NAMES
EXPORT_INVOCATIONS = len(SCENARIOS) * len(MODES) * len(FORMATS)
QUERY_INVOCATIONS = len(QUERY_SCENARIOS) * len(MODES) * len(QUERY_NAMES)
AUDIT_PATH = index.AUDIT_PATH
MAIN_PATH = "trillionnium/crates/trnm-worker-agent/src/main.rs"
JSONL_PATH = "hia/platform/worker_decisions/audit_jsonl_cli.py"
INDEX_PATH = "hia/platform/worker_decisions/audit_index_cli.py"
SOURCE_PATHS = tuple(sorted(set(jsonl.SOURCE_PATHS) | {
    "hia/platform/worker_decisions/audit_provenance_cli.py",
    "hia/tests/test_worker_audit_provenance_cli.py",
    "hia/src/worker_agent/audit_provenance.hepta",
    "hia/src/worker_agent/audit_metadata_normalize.hepta",
    "hia/src/worker_agent/audit_provenance.md",
    "hia/tests/test_worker_audit_provenance.py",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs",
    "hia/tests/rust_worker_audit_provenance_boundary.rs",
    "hia/tests/worker_audit_eighth_parent_original.py",
    "hia/tests/worker_audit_verified_eighth_parent.py",
    "hia/tests/test_worker_audit_provenance_original.py", MAIN_PATH,
}))
# Exact independently reviewed ninth consumer and immutable transport identities.
# Actual qualification additionally requires the strict ninth inverse and pinned artifacts.
REVIEWED = {
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144,
        "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"
    },
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244,
        "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"
    },
    "hia/platform/worker_decisions/audit_jsonl_cli.py": {
        "bytes": 18264,
        "sha256": "fa6c80e82c8507913ec17ea0c17d89da91ccaa46d141fdf6ae799265bad3305b"
    },
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532,
        "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"
    },
    "hia/tests/rust_worker_audit_provenance_boundary.rs": {
        "bytes": 42724,
        "sha256": "bdab0a495bc2fcbb7073e56fc4cbc57fe67e4ba1b7d863053361e34d3c81ab10"
    },
    "trillionnium/crates/trnm-worker-agent/src/audit.rs": {
        "bytes": 106753,
        "sha256": "b285a476bcf2f7d8b39edb8d7db5ddbf9210ffd26e3d018853c56a1f04377ad5"
    },
    "trillionnium/crates/trnm-worker-agent/src/main.rs": {
        "bytes": 78851,
        "sha256": "047fa77a03660bd33310ccff706a49ded4ad7c66d30d98cd620cecd0e538f27c"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs": {
        "bytes": 5834,
        "sha256": "0a6833998e2523c6eb73c2bf511d7f91b933f9bfc226622bc10c61c7f996ee70"
    },
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs": {
        "bytes": 5287,
        "sha256": "dc1e5a8bd808eba3587989b7a4f52aa5906bc90dafd4c201255e4278972bcaa3"
    }
}
REVIEWED_PATHS = frozenset((AUDIT_PATH, MAIN_PATH, JSONL_PATH, INDEX_PATH,
    index.TRANSPORT_PATH, index.DISPLAY_PATH,
    "trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs",
    "trillionnium/crates/trnm-worker-task-state-boundary/src/audit_provenance.rs",
    "hia/tests/rust_worker_audit_provenance_boundary.rs"))
FIELDS = ("provider_request_id", "agent_protocol", "compliance_profile")
RUST_WHITESPACE = (9, 10, 11, 12, 13, 32, 0x85, 0xa0, 0x1680,
    *range(0x2000, 0x200b), 0x2028, 0x2029, 0x202f, 0x205f, 0x3000)
FILLERS = (0xfeff, 0x200b, 0x200c, 0x200d, 0x200e, 0x200f, 0x061c,
    0x2060, 0x2061, 0x2062, 0x2063, 0x2064, 0x2066, 0x2067, 0x2068,
    0x2069, 0x00ad, 0x034f, 0x180e, 0xfe0e, 0xfe0f)
ORIGINAL_PROTOCOL_SHA256 = "aef246b670223da85aa2b72204f801ba8f8fa108ce651fd0baef166e032f9bef"

FROZEN_HELPERS = {
    "hia/platform/worker_decisions/audit_jsonl_cli.py": {
        "bytes": 18264,
        "sha256": "fa6c80e82c8507913ec17ea0c17d89da91ccaa46d141fdf6ae799265bad3305b"
    },
    "hia/platform/worker_decisions/audit_index_cli.py": {
        "bytes": 27244,
        "sha256": "8126d6b0fbb8b3969117d13e0ca71daeecba53de32d9eb4d3a8bb0ded0a7b146"
    },
    "hia/platform/worker_decisions/audit_display_cli.py": {
        "bytes": 26144,
        "sha256": "337a7e56a677d09c4521af36eec0e9d84cf0f30b081814790e4fee14a35caa94"
    },
    "hia/platform/worker_decisions/audit_selection_cli.py": {
        "bytes": 24532,
        "sha256": "aeab1b75590b57a4476cd264a9adeeed4dcc0d8abbd75ce860a80aeb2cba46a3"
    }
}

MCP_ALIASES = (
    "mcp",
    "mcpv",
    "mcpv1",
    "mcpv2",
    "mcpjsonrpc",
    "mcpjsonrpcv",
    "mcpjsonrpcv1",
    "mcpjsonrpcv2",
    "mcpoverjsonrpc",
    "mcpoverjsonrpcv",
    "mcpoverjsonrpcv1",
    "mcpoverjsonrpcv2",
    "mcpstdio",
    "mcpstdiov",
    "mcpstdiov1",
    "mcpstdiov2",
    "mcpoverstdio",
    "mcpoverstdiov",
    "mcpoverstdiov1",
    "mcpoverstdiov2",
    "mcpsse",
    "mcpssev",
    "mcpssev1",
    "mcpssev2",
    "mcpoversse",
    "mcpoverssev",
    "mcpoverssev1",
    "mcpoverssev2",
    "modelcontextprotocol",
    "modelcontextprotocolv",
    "modelcontextprotocolv1",
    "modelcontextprotocolv2",
    "modelcontextprotocoljsonrpc",
    "modelcontextprotocoljsonrpcv",
    "modelcontextprotocoljsonrpcv1",
    "modelcontextprotocoljsonrpcv2",
    "modelcontextprotocolstdio",
    "modelcontextprotocolstdiov",
    "modelcontextprotocolstdiov1",
    "modelcontextprotocolstdiov2",
    "modelcontextprotocolsse",
    "modelcontextprotocolssev",
    "modelcontextprotocolssev1",
    "modelcontextprotocolssev2",
    "mcpstreamablehttp",
    "mcpstreamablehttpv",
    "mcpstreamablehttpv1",
    "mcpstreamablehttpv2",
    "mcpoverstreamablehttp",
    "mcpoverstreamablehttpv",
    "mcpoverstreamablehttpv1",
    "mcpoverstreamablehttpv2",
    "modelcontextprotocolstreamablehttp",
    "modelcontextprotocolstreamablehttpv",
    "modelcontextprotocolstreamablehttpv1",
    "modelcontextprotocolstreamablehttpv2",
    "modelcontextprotocoloverstreamablehttp",
    "modelcontextprotocoloverstreamablehttpv",
    "modelcontextprotocoloverstreamablehttpv1",
    "modelcontextprotocoloverstreamablehttpv2",
    "mcphttp",
    "mcphttpv",
    "mcpoverhttp",
    "mcpoverhttpv",
    "modelcontextprotocolhttp",
    "modelcontextprotocolhttpv",
    "modelcontextprotocoloverhttp",
    "modelcontextprotocoloverhttpv",
    "openaimcp",
    "openaimcpprotocol",
    "openaimodelcontextprotocol",
    "openaimodelcontextprotocolv",
    "openaimodelcontextprotocolv1",
    "openaimodelcontextprotocolv2",
    "openaimcphttp",
    "openaimcphttpv",
    "openaimcpoverhttp",
    "openaimcpoverhttpv",
    "openaimcpstreamablehttp",
    "openaimcpstreamablehttpv",
    "openaimcpoverstreamablehttp",
    "openaimcpoverstreamablehttpv",
    "openaimcpsse",
    "openaimcpssev",
    "openaimcpoversse",
    "openaimcpoverssev",
    "openaimodelcontextprotocolstreamablehttp",
    "openaimodelcontextprotocolstreamablehttpv",
    "openaimodelcontextprotocoloverstreamablehttp",
    "openaimodelcontextprotocoloverstreamablehttpv",
    "openaimodelcontextprotocolsse",
    "openaimodelcontextprotocolssev",
    "openaimodelcontextprotocoloversse",
    "openaimodelcontextprotocoloverssev",
    "mcpwebsocket",
    "mcpwebsocketv",
    "mcpwebsockets",
    "mcpwebsocketsv",
    "mcpws",
    "mcpwsv",
    "mcpoverwebsocket",
    "mcpoverwebsocketv",
    "mcpoverwebsockets",
    "mcpoverwebsocketsv",
    "mcpoverws",
    "mcpoverwsv",
    "modelcontextprotocolwebsocket",
    "modelcontextprotocolwebsocketv",
    "modelcontextprotocolwebsockets",
    "modelcontextprotocolwebsocketsv",
    "modelcontextprotocoloverwebsocket",
    "modelcontextprotocoloverwebsocketv",
    "modelcontextprotocoloverwebsockets",
    "modelcontextprotocoloverwebsocketsv",
    "openaimcpwebsocket",
    "openaimcpwebsocketv",
    "openaimcpwebsockets",
    "openaimcpwebsocketsv",
    "openaimcpoverwebsocket",
    "openaimcpoverwebsocketv",
    "openaimcpoverwebsockets",
    "openaimcpoverwebsocketsv",
    "openaimodelcontextprotocolwebsocket",
    "openaimodelcontextprotocolwebsocketv",
    "openaimodelcontextprotocolwebsockets",
    "openaimodelcontextprotocolwebsocketsv",
    "openaimodelcontextprotocoloverwebsocket",
    "openaimodelcontextprotocoloverwebsocketv",
    "openaimodelcontextprotocoloverwebsockets",
    "openaimodelcontextprotocoloverwebsocketsv",
    "anthropicmcp",
    "anthropicmcpprotocol",
    "anthropicmodelcontextprotocol",
    "anthropicmodelcontextprotocolv",
    "anthropicmodelcontextprotocolv1",
    "anthropicmodelcontextprotocolv2",
    "anthropicmcphttp",
    "anthropicmcphttpv",
    "anthropicmcpoverhttp",
    "anthropicmcpoverhttpv",
    "anthropicmcpstreamablehttp",
    "anthropicmcpstreamablehttpv",
    "anthropicmcpoverstreamablehttp",
    "anthropicmcpoverstreamablehttpv",
    "anthropicmcpsse",
    "anthropicmcpssev",
    "anthropicmcpoversse",
    "anthropicmcpoverssev",
    "anthropicmodelcontextprotocolhttp",
    "anthropicmodelcontextprotocolhttpv",
    "anthropicmodelcontextprotocoloverhttp",
    "anthropicmodelcontextprotocoloverhttpv",
    "anthropicmodelcontextprotocolstreamablehttp",
    "anthropicmodelcontextprotocolstreamablehttpv",
    "anthropicmodelcontextprotocoloverstreamablehttp",
    "anthropicmodelcontextprotocoloverstreamablehttpv",
    "anthropicmodelcontextprotocolsse",
    "anthropicmodelcontextprotocolssev",
    "anthropicmodelcontextprotocoloversse",
    "anthropicmodelcontextprotocoloverssev",
    "anthropicmcpwebsocket",
    "anthropicmcpwebsocketv",
    "anthropicmcpwebsockets",
    "anthropicmcpwebsocketsv",
    "anthropicmcpoverwebsocket",
    "anthropicmcpoverwebsocketv",
    "anthropicmcpoverwebsockets",
    "anthropicmcpoverwebsocketsv",
    "anthropicmodelcontextprotocolwebsocket",
    "anthropicmodelcontextprotocolwebsocketv",
    "anthropicmodelcontextprotocolwebsockets",
    "anthropicmodelcontextprotocolwebsocketsv",
    "anthropicmodelcontextprotocoloverwebsocket",
    "anthropicmodelcontextprotocoloverwebsocketv",
    "anthropicmodelcontextprotocoloverwebsockets",
    "anthropicmodelcontextprotocoloverwebsocketsv",
)

A2A_ALIASES = (
    "a2a",
    "a2av",
    "a2av1",
    "a2av2",
    "a2ajsonrpc",
    "a2ajsonrpcv",
    "a2ajsonrpcv1",
    "a2ajsonrpcv2",
    "a2aoverjsonrpc",
    "a2aoverjsonrpcv",
    "a2aoverjsonrpcv1",
    "a2aoverjsonrpcv2",
    "a2astdio",
    "a2astdiov",
    "a2astdiov1",
    "a2astdiov2",
    "a2aoverstdio",
    "a2aoverstdiov",
    "a2aoverstdiov1",
    "a2aoverstdiov2",
    "a2asse",
    "a2assev",
    "a2assev1",
    "a2assev2",
    "a2aoversse",
    "a2aoverssev",
    "a2aoverssev1",
    "a2aoverssev2",
    "a2aprotocol",
    "agent2agent",
    "agenttoagent",
    "agent2agentprotocol",
    "agenttoagentprotocol",
    "agent2agentprotocolv",
    "agent2agentprotocolv1",
    "agent2agentprotocolv2",
    "agenttoagentprotocolv",
    "agenttoagentprotocolv1",
    "agenttoagentprotocolv2",
    "agent2agentv",
    "agent2agentv1",
    "agent2agentv2",
    "agenttoagentv",
    "agenttoagentv1",
    "agenttoagentv2",
    "agent2agentjsonrpc",
    "agent2agentjsonrpcv",
    "agent2agentjsonrpcv1",
    "agent2agentjsonrpcv2",
    "agent2agentstdio",
    "agent2agentstdiov",
    "agent2agentstdiov1",
    "agent2agentstdiov2",
    "agenttoagentjsonrpc",
    "agenttoagentjsonrpcv",
    "agenttoagentjsonrpcv1",
    "agenttoagentjsonrpcv2",
    "agenttoagentstdio",
    "agenttoagentstdiov",
    "agenttoagentstdiov1",
    "agenttoagentstdiov2",
    "agent2agentprotocoljsonrpc",
    "agent2agentprotocoljsonrpcv",
    "agent2agentprotocoljsonrpcv1",
    "agent2agentprotocoljsonrpcv2",
    "agent2agentprotocolstdio",
    "agent2agentprotocolstdiov",
    "agent2agentprotocolstdiov1",
    "agent2agentprotocolstdiov2",
    "agenttoagentprotocoljsonrpc",
    "agenttoagentprotocoljsonrpcv",
    "agenttoagentprotocoljsonrpcv1",
    "agenttoagentprotocoljsonrpcv2",
    "agenttoagentprotocolstdio",
    "agenttoagentprotocolstdiov",
    "agenttoagentprotocolstdiov1",
    "agenttoagentprotocolstdiov2",
    "a2astreamablehttp",
    "a2astreamablehttpv",
    "a2astreamablehttpv1",
    "a2astreamablehttpv2",
    "a2aoverstreamablehttp",
    "a2aoverstreamablehttpv",
    "a2aoverstreamablehttpv1",
    "a2aoverstreamablehttpv2",
    "a2ahttp",
    "a2ahttpv",
    "a2aoverhttp",
    "a2aoverhttpv",
    "a2awebsocket",
    "a2awebsocketv",
    "a2awebsockets",
    "a2awebsocketsv",
    "a2aws",
    "a2awsv",
    "a2aoverwebsocket",
    "a2aoverwebsocketv",
    "a2aoverwebsockets",
    "a2aoverwebsocketsv",
    "a2aoverws",
    "a2aoverwsv",
    "agent2agenthttp",
    "agent2agenthttpv",
    "agenttoagenthttp",
    "agenttoagenthttpv",
    "agent2agentprotocolhttp",
    "agent2agentprotocolhttpv",
    "agenttoagentprotocolhttp",
    "agenttoagentprotocolhttpv",
    "agent2agentwebsocket",
    "agent2agentwebsocketv",
    "agent2agentwebsockets",
    "agent2agentwebsocketsv",
    "agent2agentoverwebsocket",
    "agent2agentoverwebsocketv",
    "agent2agentoverwebsockets",
    "agent2agentoverwebsocketsv",
    "agenttoagentwebsocket",
    "agenttoagentwebsocketv",
    "agenttoagentwebsockets",
    "agenttoagentwebsocketsv",
    "agenttoagentoverwebsocket",
    "agenttoagentoverwebsocketv",
    "agenttoagentoverwebsockets",
    "agenttoagentoverwebsocketsv",
    "agent2agentprotocolwebsocket",
    "agent2agentprotocolwebsocketv",
    "agent2agentprotocolwebsockets",
    "agent2agentprotocolwebsocketsv",
    "agent2agentprotocoloverwebsocket",
    "agent2agentprotocoloverwebsocketv",
    "agent2agentprotocoloverwebsockets",
    "agent2agentprotocoloverwebsocketsv",
    "agenttoagentprotocolwebsocket",
    "agenttoagentprotocolwebsocketv",
    "agenttoagentprotocolwebsockets",
    "agenttoagentprotocolwebsocketsv",
    "agenttoagentprotocoloverwebsocket",
    "agenttoagentprotocoloverwebsocketv",
    "agenttoagentprotocoloverwebsockets",
    "agenttoagentprotocoloverwebsocketsv",
    "agent2agentstreamablehttp",
    "agent2agentstreamablehttpv",
    "agent2agentstreamablehttpv1",
    "agent2agentstreamablehttpv2",
    "agenttoagentstreamablehttp",
    "agenttoagentstreamablehttpv",
    "agenttoagentstreamablehttpv1",
    "agenttoagentstreamablehttpv2",
    "googlea2a",
    "googlea2av",
    "googlea2ajsonrpc",
    "googlea2ajsonrpcv",
    "googlea2aoverjsonrpc",
    "googlea2aoverjsonrpcv",
    "googlea2aprotocol",
    "googlea2ahttp",
    "googlea2ahttpv",
    "googlea2aoverhttp",
    "googlea2aoverhttpv",
    "googleagent2agent",
    "googleagent2agentprotocol",
    "googleagent2agentv",
    "googleagent2agentprotocolv",
    "googleagent2agentjsonrpc",
    "googleagent2agentjsonrpcv",
    "googleagent2agentstreamablehttp",
    "googleagent2agentstreamablehttpv",
    "googleagent2agentoverstreamablehttp",
    "googleagent2agentoverstreamablehttpv",
    "googleagenttoagent",
    "googleagenttoagentprotocol",
    "googleagenttoagentv",
    "googleagenttoagentprotocolv",
    "googleagenttoagentjsonrpc",
    "googleagenttoagentjsonrpcv",
    "googleagenttoagentstreamablehttp",
    "googleagenttoagentstreamablehttpv",
    "googleagenttoagentoverstreamablehttp",
    "googleagenttoagentoverstreamablehttpv",
    "googleagent2agenthttp",
    "googleagent2agenthttpv",
    "googleagent2agentoverhttp",
    "googleagent2agentoverhttpv",
    "googleagent2agentwebsocket",
    "googleagent2agentwebsocketv",
    "googleagent2agentwebsockets",
    "googleagent2agentwebsocketsv",
    "googleagent2agentoverwebsocket",
    "googleagent2agentoverwebsocketv",
    "googleagent2agentoverwebsockets",
    "googleagent2agentoverwebsocketsv",
    "googleagenttoagenthttp",
    "googleagenttoagenthttpv",
    "googleagenttoagentoverhttp",
    "googleagenttoagentoverhttpv",
    "googleagenttoagentwebsocket",
    "googleagenttoagentwebsocketv",
    "googleagenttoagentwebsockets",
    "googleagenttoagentwebsocketsv",
    "googleagenttoagentoverwebsocket",
    "googleagenttoagentoverwebsocketv",
    "googleagenttoagentoverwebsockets",
    "googleagenttoagentoverwebsocketsv",
)

REQUEST_CASES = (
    ("request-none", None, None), ("request-empty", "", None),
    ("request-white", " \t\u2003 ", None),
    ("request-canonical", "Req_123-ab.C", "Req_123-ab.C"),
    ("request-edges", " \0\ufeffReq_123-ab.C\u200b\u007f ", "Req_123-ab.C"),
    ("request-leading-separator", "-Req", None),
    ("request-trailing-separator", "Req.", None),
    ("request-interior-space", "Req A", None),
    ("request-interior-control", "Req\0A", None),
    ("request-unicode", "Req鏈", None),
    ("request-fillers-only", "\ufeff\u200b", None),
)
PROTOCOL_CASES = (
    ("protocol-none", None, None), ("protocol-empty", "", None),
    ("protocol-white", " \t\u2003 ", None),
    ("protocol-punctuation", "m.c.p-2026", "mcp"),
    ("protocol-a2a", "A2A", "a2a"),
    ("protocol-future-version", "Google Agent To Agent Over WebSockets v20261222", "a2a"),
    ("protocol-unknown", "unknown", None),
    ("protocol-interior-control", "MC\0P", None),
    ("protocol-nonwhite-filler", "\ufeffMCP", None),
    ("protocol-unicode", "mcp鏈", None),
    ("protocol-numeric-only", "20261222", None),
)
PROFILE_CASES = (
    ("profile-none", None, None), ("profile-empty", "", None),
    ("profile-white", " \t\u2003 ", None),
    ("profile-separators", "CN.PII/RESTRICTED_V1", "cn-pii-restricted-v1"),
    ("profile-space", "EU AUDIT", "eu-audit"),
    ("profile-backslash", "EU\\AUDIT", "eu-audit"),
    ("profile-adjacent", "EU  AUDIT", None),
    ("profile-tab", "EU\tAUDIT", None),
    ("profile-single", "restricted", None),
    ("profile-trailing", "audit-", None),
    ("profile-leading-digit", "9-audit", None),
    ("profile-unicode", "EU-鏈", None),
)
DEFAULT_CASES = (REQUEST_CASES[3], PROTOCOL_CASES[3], PROFILE_CASES[3])

def record(number):
    return {
        "request_id": f"r{number % 19}", "task_id": jsonl.TASKS[number % len(jsonl.TASKS)],
        "status": index.INCLUDED[number % len(index.INCLUDED)],
        "channel": "i", "user_id": "u", "session_id": "s", "text": "",
        "idempotency_key": f"p{number}", "created_at_unix_ms": 7,
        "provenance_schema_version": "LLM/v2",
        "llm_provenance": {"provider": " P ", "model": " M ", "adapter": " A "},
        "reputation_delta": jsonl.DELTAS[number % len(jsonl.DELTAS)]}

def tagged(number, choices=DEFAULT_CASES, *, schema="LLM/v2"):
    require(len(choices) == 3, "Provenance case needs exactly three tagged fields")
    row = record(number)
    row["provenance_schema_version"] = schema
    tags, canonical = [], []
    for position, (tag, raw, wanted) in enumerate(choices):
        require(isinstance(tag, str) and tag and (raw is None or isinstance(raw, str))
                and (wanted is None or isinstance(wanted, str)),
                "Provenance canonical case representation differs")
        if position == 0:
            row[FIELDS[position]] = raw
        else:
            row["llm_provenance"][FIELDS[position]] = raw
        tags.append(tag); canonical.append(wanted)
    return {"row": row, "canonical": tuple(canonical), "tags": tuple(tags)}

def replace_case(number, field, choice, *, schema="LLM/v2"):
    choices = list(DEFAULT_CASES); choices[field] = choice
    return tagged(number, choices, schema=schema)

def project_case(case):
    row, wanted = case["row"], case["canonical"]
    provenance = row.get("llm_provenance") or {}
    schema = display.canonical_schema(row.get("provenance_schema_version"))
    provider = display.canonical_label(provenance.get("provider"), 64)
    model = display.canonical_label(provenance.get("model"), 128)
    adapter = display.canonical_label(provenance.get("adapter"), 64)
    request, protocol, profile = wanted
    if schema != "llm.v2":
        protocol = profile = None
    fingerprint = None
    if schema is not None and any(value is not None for value in
                                  (provider, model, adapter, protocol, profile)):
        values = (schema, provider, model, adapter, protocol, profile)
        material = ";".join(key + "=" + (value if value is not None else "-")
            for key, value in zip(("schema", "provider", "model", "adapter",
                                  "agent_protocol", "compliance_profile"), values))
        # Only functional interoperability with the unchanged original constructor.
        fingerprint = sha256(material.encode("utf-8")).hexdigest()
    result = {"request_id": row["request_id"], "task_id": row["task_id"], "status": row["status"],
        "provider_request_id": request, "provenance_schema_version": schema,
        "provenance_fingerprint": fingerprint, "provider": provider, "model": model,
        "adapter": adapter, "agent_protocol": protocol, "compliance_profile": profile}
    result.update(zip(jsonl.REPUTATION_FIELDS,
                      jsonl.REPUTATION.get(row.get("reputation_delta"), (None,) * 7)))
    require(tuple(result) == display.EXPORT_FIELDS,
            "Canonical provenance projection lost the original eighteen fields")
    return result

def expectations(cases):
    return [project_case(case) for case in cases if case["row"]["status"] in index.INCLUDED]

def surround_exact(text, size, unit):
    width = len(unit.encode("utf-8")); remaining = size - len(text.encode("utf-8"))
    require(remaining >= 0 and width > 0, "Wide provenance fixture extent is invalid")
    copies, suffix = divmod(remaining, width)
    return unit * (copies // 2) + text + unit * (copies - copies // 2) + " " * suffix

def success_cases(scenario):
    require(scenario in SCENARIOS, "Unknown provenance scenario")
    if scenario == "empty":
        return []
    if scenario == "all-excluded":
        result = [tagged(i) for i in range(129)]
        for i, case in enumerate(result):
            case["row"]["status"] = ("pending", "REJECTED", "rejected ")[i % 3]
        return result
    if scenario == "options-and-v2":
        result = []
        for field, catalog in enumerate((REQUEST_CASES, PROTOCOL_CASES, PROFILE_CASES)):
            for choice in catalog:
                for schema in (None, "", "LLM/v1", "L-L_M/v.2", "unknown"):
                    result.append(replace_case(len(result), field, choice, schema=schema))
        absent = tagged(len(result), (REQUEST_CASES[0], PROTOCOL_CASES[0], PROFILE_CASES[0]))
        absent["row"]["llm_provenance"] = None
        result.append(absent)
        return result
    if scenario == "protocol-aliases":
        result = []
        for canonical, aliases in (("mcp", MCP_ALIASES), ("a2a", A2A_ALIASES)):
            for alias in aliases:
                values = (alias, alias.upper() + "20261222",
                          "\u2003" + ".".join(alias) + "-20261222\u3000")
                for variant, value in enumerate(values):
                    result.append(replace_case(len(result), 1,
                        (f"alias-{canonical}-{alias}-{variant}", value, canonical)))
        return result
    if scenario == "unicode-boundaries":
        result = []
        for kind, scalars in (("white", RUST_WHITESPACE), ("filler", FILLERS),
                              ("control", (*range(32), *range(127, 160)))):
            for cp in scalars:
                c = chr(cp)
                for field, text, canonical in ((0, "Req_1.X", "Req_1.X"),
                                               (1, "MCP", "mcp"), (2, "CN-PII", "cn-pii")):
                    edge = canonical if field == 0 or cp in RUST_WHITESPACE else None
                    inside = (None if field == 0 else
                              "mcp" if field == 1 and cp == 32 else
                              "a-b" if field == 2 and cp == 32 else None)
                    internal = f"M{c}CP" if field == 1 else f"A{c}B"
                    for where, raw, expected in (("edge", f"{c}{text}{c}", edge),
                                                  ("inside", internal, inside)):
                        result.append(replace_case(len(result), field,
                            (f"{kind}-{cp:x}-{field}-{where}", raw, expected)))
        return result
    if scenario == "post-trim-limits":
        result = []
        for length in (0, 1, 2, 3, 63, 64, 65, 127, 128, 129, 4097):
            request = "R" * length
            profile = "A-" + "b" * (length - 2) if length >= 3 else "A" * length
            protocol = "MCP" + "." * (length - 3) if length >= 3 else "M" * length
            choices = ((request, request if 1 <= length <= 128 else None),
                       (protocol, "mcp" if 3 <= length <= 128 else None),
                       (profile, profile.lower() if 3 <= length <= 64 else None))
            for field, (raw, canonical) in enumerate(choices):
                for edge in ("", "\u2003"):
                    result.append(replace_case(len(result), field,
                        (f"limit-{field}-{length}-{bool(edge)}", edge + raw + edge, canonical)))
        return result
    if scenario == "complete-pipeline-1025":
        result = [tagged(i, (REQUEST_CASES[i % len(REQUEST_CASES)],
            PROTOCOL_CASES[i % len(PROTOCOL_CASES)], PROFILE_CASES[i % len(PROFILE_CASES)]),
            schema=(None, "LLM/v1", "LLM/v2", "LLM_v2")[i % 4]) for i in range(1025)]
        result[63]["row"]["status"] = "pending"
        result[128]["row"]["status"] = "REJECTED"
        # The same input object is serialized twice, preserving duplicate order.
        result.extend((result[1], result[64], result[1]))
        return result
    if scenario == "full-100000":
        result = []
        for i in range(MAX_RECORDS):
            canonical = "mcp" if i % 2 else "a2a"
            case = tagged(i, (
                ("full-request", f" \ufeffR-{i:06d}\0 ", f"R-{i:06d}"),
                ("full-protocol", "M.C.P-2026" if i % 2 else "A2A", canonical),
                ("full-profile", f"P.{i:06d}", f"p-{i:06d}")))
            result.append(case)
        return result
    result = [tagged(i) for i in range(3)]
    if scenario == "near-journal-limit":
        result[1] = replace_case(1, 0, ("near-request", "", "Near_Req-1"))
        size = NEAR_LIMIT_BYTES - len(transport.encode([c["row"] for c in result]))
        raw = surround_exact("Near_Req-1", size, "\ufeff")
        result[1] = replace_case(1, 0, ("near-request", raw, "Near_Req-1"))
        require(len(transport.encode([c["row"] for c in result])) == NEAR_LIMIT_BYTES,
                "Near-limit provenance journal extent differs")
        return result
    field = {"wide-request-id": 0, "wide-protocol": 1, "wide-compliance": 2}[scenario]
    canonical = ("Wide_Req-1", "mcp", "cn-pii")[field]
    raw = surround_exact(canonical, WIDE_BYTES, "\ufeff" if field == 0 else "\u2003")
    result[1] = replace_case(1, field, (f"wide-{field}-valid", raw, canonical))
    result[2] = replace_case(2, field, (f"wide-{field}-none", "!" * WIDE_BYTES, None))
    return result

def raw_fields(row):
    provenance = row.get("llm_provenance") or {}
    return row.get(FIELDS[0]), provenance.get(FIELDS[1]), provenance.get(FIELDS[2])

def fixture_summary(scenario, cases, source, expected):
    require(len(source) <= MAX_LOG_BYTES and len(cases) <= MAX_RECORDS,
            "Provenance fixture exceeds the original journal domain")
    maxima = tuple(max((len((raw_fields(c["row"])[i] or "").encode("utf-8"))
                         for c in cases), default=0) for i in range(3))
    if scenario.startswith("wide-"):
        field = {"wide-request-id": 0, "wide-protocol": 1, "wide-compliance": 2}[scenario]
        require(maxima[field] == WIDE_BYTES and maxima[field] > 17 << 20
                and all(value < 4097 for i, value in enumerate(maxima) if i != field),
                "Wide provenance fixture changed its sole admitted field")
        require(project_case(cases[1])[FIELDS[field]] is not None
                and project_case(cases[2])[FIELDS[field]] is None,
                "Wide valid/semantic-None provenance cases changed")
    if scenario == "near-journal-limit":
        require(len(source) == NEAR_LIMIT_BYTES and maxima[0] > 63 << 20
                and max(maxima[1:]) < 129, "Near-limit single provenance field changed")
    if scenario == "full-100000":
        require(len(cases) == len(expected) == MAX_RECORDS,
                "Full provenance fixture lost original attendance")
    payload = jsonl.jsonl_bytes(expected)
    require(len(payload) <= MAX_LOG_BYTES
            and all(len(line) <= 1 << 20 for line in payload.split(b"\n")),
            "Normalized provenance output exceeds original query artifact limits")
    index_bytes = index.pretty(index.expected_index(expected))
    require(len(index_bytes) <= MAX_LOG_BYTES,
            "Provenance index exceeds the original query artifact limit")
    return {"input_records": len(cases), "selected_records": len(expected),
        "journal_bytes": len(source), "maximum_raw_field_bytes": dict(zip(FIELDS, maxima)),
        "canonical_case_tags": dict(sorted(Counter(tag for c in cases for tag in c["tags"]).items())),
        "expected_complete_jsonl": transport.identity(payload),
        "expected_index": transport.identity(index_bytes), "actual_queries_expected": True}

jsonl_bytes = jsonl.jsonl_bytes
validate_complete_jsonl = jsonl.validate_complete_jsonl
validate_observation = jsonl.validate_observation
QUERY_RECORD_FIELDS = (*display.EXPORT_FIELDS, "proof_type", "settlement_status", "timestamp_unix_ms")

def source_snapshot():
    return {name: transport.file_identity(ROOT / name) for name in SOURCE_PATHS}

def validate_reviewed(sources):
    require(set(REVIEWED) == REVIEWED_PATHS
            and all(sources.get(name) == expected for name, expected in REVIEWED.items())
            and all(REVIEWED.get(name) == identity for name, identity in FROZEN_HELPERS.items()),
            "Provenance CLI requires the exact reviewed ninth consumer and immutable helpers")

def strict_binding(sources):
    validate_reviewed(sources)
    from hia.tests import worker_audit_original as original
    for module, relative in ((jsonl, JSONL_PATH), (index, INDEX_PATH),
        (transport, index.TRANSPORT_PATH), (display, index.DISPLAY_PATH),
        (original, "hia/tests/worker_audit_original.py")):
        require(Path(module.__file__).resolve() == ROOT / relative,
                "Provenance qualification belongs to another checkout")
    binding = original.original_audit_binding(ROOT)
    require(binding["active_file_bytes"] == REVIEWED[AUDIT_PATH]["bytes"]
            and binding["active_file_sha256"] == REVIEWED[AUDIT_PATH]["sha256"]
            and binding.get("provenance_projection_applied") is True,
            "Provenance CLI requires the strict active ninth consumer inverse")
    return binding

def validate_query_payload(payload, expected, spec):
    wanted = index.query_value(expected, expected, spec)
    value = display.json_value(payload)
    require(isinstance(value, dict) and isinstance(value.get("records"), list)
            and all(isinstance(row, dict) and set(row) == set(QUERY_RECORD_FIELDS)
                    for row in value["records"]),
            "Provenance query requires all twenty-one original record fields")
    require(payload == index.pretty(wanted) + b"\n",
            "Provenance query differs from complete independent original bytes")
    return value

def validate_query(observation, worker, expected):
    verified = index.validate_query(observation, worker, expected)
    payload = transport.regular(Path(observation["process"]["directory"]) / "stdout.raw").read_bytes()
    validate_query_payload(payload, expected, observation["spec"])
    verified["complete_independent_twenty_one_field_query_checked"] = True
    return verified

def compare_queries(observations):
    require(set(observations) == set(MODES), "Provenance query profile roster differs")
    left, right = (observations[mode] for mode in MODES)
    require(tuple(row["name"] for row in left) == tuple(row["name"] for row in right) == QUERY_NAMES,
            "Provenance complete query roster differs")
    result = {}
    for a, b in zip(left, right):
        first, second = (Path(row["process"]["directory"]) / "stdout.raw" for row in (a, b))
        require(transport.equal_files(first, second),
                "Default/selected complete query bytes differ")
        result[a["name"]] = transport.file_identity(first)
    return result
def validate_roster(report):
    require(report["schema"] == SCHEMA and set(report["successes"]) == set(SCENARIOS)
            and report["success_invocations"] == EXPORT_INVOCATIONS
            and report["query_invocations"] == QUERY_INVOCATIONS,
            "Provenance actual invocation roster differs")
    for scenario, row in report["successes"].items():
        require(set(row["observations"]) == set(MODES) and set(row["queries"]) == set(MODES),
                "Provenance Worker profile or query roster differs")
        for mode, observed in row["observations"].items():
            require(set(observed) == set(FORMATS), "Provenance actual format roster differs")
            names = tuple(item["name"] for item in row["queries"][mode])
            require(names == (QUERY_NAMES if scenario in QUERY_SCENARIOS else ()),
                    "Provenance actual query roster differs")

def qualify(output, workers):
    require(set(workers) == set(MODES), "Provenance CLI requires both real Worker profiles")
    workers = {mode: transport.regular(Path(workers[mode]).absolute(), allow_hardlinks=True)
               for mode in MODES}
    before_workers = {mode: transport.file_identity(worker, allow_hardlinks=True)
                      for mode, worker in workers.items()}
    require(workers["default"] != workers["selfhost"] and
            before_workers["default"] != before_workers["selfhost"],
            "Provenance CLI requires two independently built Workers")
    output = Path(output).absolute()
    require(not output.is_relative_to(ROOT) and not output.exists() and ".." not in output.parts
            and not any(path.is_symlink() for path in (output, *output.parents)),
            "Provenance evidence must be a fresh external nonaliased directory")
    sources = source_snapshot()
    binding = strict_binding(sources)
    output.mkdir(mode=0o700)
    fixtures, invocations, queries = output / "fixtures", output / "invocations", output / "queries"
    for path in (fixtures, invocations, queries):
        path.mkdir(mode=0o700)
    report = {"schema": SCHEMA, "status": "RUNNING", "directory": str(output),
        "sources_before": sources, "audit_binding": binding, "workers_before": before_workers,
        "journal_limit_bytes": MAX_LOG_BYTES, "journal_limit_records": MAX_RECORDS,
        "successes": {}, "success_invocations": 0, "query_invocations": 0,
        "unexpected_nonzero_is_failure": True, "synthetic_worker_observations": False,
        "complete_original_eighteen_fields_independent": True,
        "historical_index_qualification_invoked": False,
        "historical_jsonl_qualification_or_binding_invoked": False,
        "canonical_normalization_cases_independent": True}
    transport.save(output / "result.json", report)
    try:
        for scenario in SCENARIOS:
            cases = success_cases(scenario)
            rows = [case["row"] for case in cases]
            source = transport.encode(rows)
            expected = expectations(cases)
            summary = fixture_summary(scenario, cases, source, expected)
            summary["fixture"] = transport.prepare_fixture(fixtures / scenario, source)
            summary["expectation_files"] = index.expectation_files(fixtures / scenario, expected)
            del cases, rows, source
            summary["observations"], summary["verification"], summary["queries"] = {}, {}, {}
            report["successes"][scenario] = summary
            for mode in MODES:
                summary["observations"][mode], summary["verification"][mode] = {}, {}
                for extension in FORMATS:
                    observation = transport.invoke(invocations / f"{scenario}-{mode}-{extension}",
                        workers[mode], summary["fixture"], extension, "absent-parent")
                    summary["observations"][mode][extension] = observation
                    report["success_invocations"] += 1
                    transport.save(output / "result.json", report)
                    verified, _ = validate_observation(observation, expected,
                                                       summary["fixture"], workers[mode])
                    summary["verification"][mode][extension] = verified
                summary["queries"][mode] = []
                if scenario in QUERY_SCENARIOS:
                    destination = summary["observations"][mode]["jsonl"]["destination"]
                    for spec in index.query_specs(expected):
                        observation = index.invoke_query(queries / f"{scenario}-{mode}-{spec[0]}",
                            workers[mode], destination, expected, spec)
                        summary["queries"][mode].append(observation)
                        report["query_invocations"] += 1
                        transport.save(output / "result.json", report)
                        validate_query(observation, workers[mode], expected)
            summary["comparison"] = transport.compare_success(summary["observations"])
            summary["query_comparison"] = compare_queries(summary["queries"])
            transport.save(output / "result.json", report)
        validate_roster(report)
        for summary in report["successes"].values():
            expected = index.read_expectation(summary)
            require(transport.identity(jsonl_bytes(expected)) == summary["expected_complete_jsonl"],
                    "Independent complete original export expectation changed")
            for mode in MODES:
                for extension in FORMATS:
                    validate_observation(summary["observations"][mode][extension],
                                         expected, summary["fixture"], workers[mode])
                for observation in summary["queries"][mode]:
                    validate_query(observation, workers[mode], expected)
            transport.compare_success(summary["observations"])
            require(compare_queries(summary["queries"]) == summary["query_comparison"],
                    "Provenance final complete query comparison changed")
        report["sources_after"] = source_snapshot()
        report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True)
                                    for mode, worker in workers.items()}
        require(report["sources_after"] == sources and report["workers_after"] == before_workers
                and strict_binding(report["sources_after"]) == binding,
                "Provenance sources, strict inverse or actual executable identities changed")
        report["status"] = "PASS"
    except Exception as error:
        report["status"], report["error"] = "FAIL", repr(error)
        try:
            report["sources_after"] = source_snapshot()
            report["workers_after"] = {mode: transport.file_identity(worker, allow_hardlinks=True)
                                      for mode, worker in workers.items()}
        except Exception as capture_error:
            report["final_snapshot_error"] = repr(capture_error)
        transport.save(output / "result.json", report)
        raise
    transport.save(output / "result.json", report)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--default-worker", type=Path, required=True)
    parser.add_argument("--selected-worker", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.output, {"default": args.default_worker, "selfhost": args.selected_worker})
    print(json.dumps({"schema": SCHEMA, "status": report["status"],
        "success_invocations": report["success_invocations"], "query_invocations": report["query_invocations"],
        "result": str(Path(report["directory"]) / "result.json")}, sort_keys=True))

if __name__ == "__main__":
    main()
