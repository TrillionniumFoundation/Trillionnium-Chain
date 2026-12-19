"""Closed source relation to retained V10; no original module is modified."""
import hashlib
from pathlib import Path

OLD = "hia/platform/worker_ingress_graph_v10/"
NEW = "hia/platform/worker_ingress_current_graph_v42/"
RETAINED = {
    "contract.py": (27579, "15ddf6ae76dd8183f75c0a5b69bf51ce71677bf1c37940a0e21cdc3506523ad7"),
    "package.py": (10436, "0f2c7f70940905e6002367869c89b436089d7387ea9f75add4248a5eed0aaa6c"),
    "worker.py": (14585, "3e8674846ed33927117f636bf5c84004b2f09b3390f2e082f3e16efbaf46840c"),
    "qualify.py": (15977, "5b961c9fd2881df941f555f534b1dc1169ebdb5429b240fc374895bcd162653c"),
    "README.md": (7374, "c57ba58672eb406f173edbed537f3f907cdd37a1a3c84caa260fc7db423bd243"),
}
WORKER_EDITS = (
    ('    try:\n        data = c.original.manifest(c.ROOT)',
     '    phase_metadata = None\n    try:\n        data = c.original.manifest(c.ROOT)'),
    ('        c.require(metadata["workspace_root"] == str(WORKSPACE)\n'
     '                  and len(metadata["workspace_members"]) == 28,\n'
     '                  "Actual locked workspace graph differs")',
     '        phase_metadata = c.current_metadata(c.ROOT, role, result["source_admission"],\n'
     '                                            metadata, cargo, env, commands)\n'
     '        result["current_v42_metadata"] = phase_metadata'),
    ('                      workspace_packages=28, locked_graph="PASS")',
     '                      workspace_packages=phase_metadata["workspace_members"], locked_graph="PASS")'),
    ('            c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, donor),\n'
     '                      "The effective composed source admission changed during execution")',
     '            c.require(result["source_admission"] == c.effective_admission(c.ROOT, role, donor),\n'
     '                      "The effective composed source admission changed during execution")\n'
     '            if phase_metadata is not None:\n'
     '                result["current_v42_metadata"] = c.close_metadata(c.ROOT, role, phase_metadata)'),
)
PACKAGE_EDITS = (
    ('            graph_relation=admission["graph_relation"],\n',
     '            graph_relation=admission["graph_relation"],\n'
     '            current_v42_producer_graph=admission["current_v42_producer_graph"],\n'),
)
QUALIFY_EDITS = (
    ('feature/chain-worker-current-graph-v10-qualified', 'feature/chain-worker-current-v42-qualified'),
    ('hia.platform.worker_ingress_graph_v10.package', 'hia.platform.worker_ingress_current_graph_v42.package'),
    ('hia.platform.worker_ingress_graph_v10.worker', 'hia.platform.worker_ingress_current_graph_v42.worker'),
)


def require(value, message):
    if not value:
        raise ValueError("V42 Worker source relation: " + message)


def derive(raw, edits):
    text = raw.decode()
    for before, after in edits:
        require(text.count(before) == 1, "source adaptation is missing or ambiguous")
        text = text.replace(before, after, 1)
    return text.encode()


def retained_sources(root):
    result = {}
    for name, expected in RETAINED.items():
        path = Path(root) / OLD / name
        require(path.resolve(strict=True) == path and path.is_file() and not path.is_symlink(),
                "retained source is not a regular actual input")
        raw = path.read_bytes()
        require((len(raw), hashlib.sha256(raw).hexdigest()) == expected,
                "frozen V10 source changed: " + name)
        result[name] = raw
    return result


def expected_sources(root):
    old = retained_sources(root)
    return {"worker.py": derive(old["worker.py"], WORKER_EDITS),
            "package.py": derive(old["package.py"], PACKAGE_EDITS),
            "qualify.py": derive(old["qualify.py"], QUALIFY_EDITS)}


def verify_sources(root):
    for name, expected in expected_sources(root).items():
        path = Path(root) / NEW / name
        require(path.resolve(strict=True) == path and path.is_file() and not path.is_symlink()
                and path.read_bytes() == expected, "new phase changed retained execution: " + name)
    return True
