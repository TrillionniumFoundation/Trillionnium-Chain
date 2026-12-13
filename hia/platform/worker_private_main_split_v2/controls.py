"""Retain narrow extraction and actual-file drift controls on owned copies."""
from pathlib import Path
from hia.platform.worker_private_consumer_source_v2.controls import reject
from . import contract as c

NAMES = frozenset(("candidate-prefix", "candidate-suffix", "include-path", "duplicate-include",
                   "entry-body", "reference-body", "identity-inverse-refuses-split",
                   "candidate-source-drift", "reference-source-drift"))


def run(output, reference, candidate):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    raw = c.read_source(reference, c.MAIN)
    split = c.read_source(candidate, c.MAIN)
    entry = c.read_source(candidate, c.ENTRY)
    rows = {}
    variants = {
        "candidate-prefix": (bytes([split[0] ^ 1]) + split[1:], entry, raw, "reviewed include splice"),
        "candidate-suffix": (split[:-1] + bytes([split[-1] ^ 1]), entry, raw, "reviewed include splice"),
        "include-path": (split.replace(c.INCLUDE, b'include!("another.rs");\n'), entry, raw, "reviewed include splice"),
        "duplicate-include": (split + c.INCLUDE, entry, raw, "reviewed include splice"),
        "entry-body": (split, bytes([entry[0] ^ 1]) + entry[1:], raw, "extracted function changed"),
        "reference-body": (split, entry, raw[:-1] + bytes([raw[-1] ^ 1]), "actual original reference bytes"),
    }
    for label, (actual, body, original, error) in variants.items():
        rows[label] = reject(output, label,
            lambda actual=actual, body=body, original=original: c.inverse(actual, body, original), error,
            {"candidate": c.identity(actual), "entry": c.identity(body), "reference": c.identity(original)})
        folder = output / label
        (folder / "candidate-main.raw").write_bytes(actual)
        (folder / "entry.raw").write_bytes(body)
        (folder / "reference-main.raw").write_bytes(original)
    rows["identity-inverse-refuses-split"] = reject(output, "identity-inverse-refuses-split",
        lambda: c.original.identity_inverse(split, raw, raw), "Only the identity main inverse is admitted")
    for role, content in (("candidate", split), ("reference", raw)):
        root = output / (role + "-physical-copy")
        path = root / c.MAIN
        path.parent.mkdir(parents=True)
        path.write_bytes(content)
        expected = c.source_map(root, (c.MAIN,))
        path.write_bytes(bytes([content[0] ^ 1]) + content[1:])
        label = role + "-source-drift"
        rows[label] = reject(output, label,
            lambda root=root, expected=expected, role=role: c.original.require_map(root, expected, role),
            role + " source drift", {"mutated_copy": str(path), "before": expected,
                                      "after": c.source_map(root, (c.MAIN,)), "actual_domain_modified": False})
    c.require(set(rows) == NAMES, "Extraction mutation control roster differs")
    c.save(output / "controls.json", rows)
    return rows
