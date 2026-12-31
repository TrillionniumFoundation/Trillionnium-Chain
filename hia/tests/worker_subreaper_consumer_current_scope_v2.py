"""Exact full eight-control successor of the frozen Subreaper consumer tests."""
from pathlib import Path

from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.platform.worker_subreaper_current_v2 import source_contract as source

ROOT = source.ROOT
HISTORICAL = "hia/tests/test_worker_subreaper_consumer.py"
CURRENT = "hia/tests/test_worker_subreaper_consumer_current_v2.py"
ORIGINAL_BYTES = 4932
ORIGINAL_SHA256 = "ddcb37d663e8b94c1579043379dc2a0b94d88b71a7514e7f16bc75e9236207a5"
PATCHES = (
    ('"""Controls for the explicit ordinary subreaper consumer and its publication."""',
     '"""Complete current-source controls for the ordinary Subreaper consumer."""'),
    ("from hia.platform.worker_subreaper_consumer_v1 import libc_profile,oracle,publish,source_contract",
     "from hia.platform.worker_subreaper_consumer_v1 import libc_profile\n"
     "from hia.platform.worker_subreaper_current_v2 import oracle,publish,source_contract"),
    ("class OrdinarySubreaperConsumerTests(unittest.TestCase):",
     "class CurrentOrdinarySubreaperConsumerTests(unittest.TestCase):"),
    ("cls.sources=publish.stable_sources(publish.capture(cls.root))",
     "cls.sources=publish.loader_sources(source_contract.capture(cls.root))"),
    ("report=publish._verify_candidate(self.root)",
     "report=publish.verify_candidate(self.root)"),
    ('self.assertEqual(len(report["sources"]),80)',
     'self.assertEqual(len(publish.loader_sources(report["source_physical"])),80)'),
    ('source_contract.verify(self.root)["original_deadline_placement_unchanged"]',
     'source_contract.verify(self.root)["original_runtime_bodies_unchanged"]'),
    ('self.assertEqual(report["source_sha256"],oracle.SOURCE_SHA256)',
     'self.assertEqual(report["sha256"],source_contract.load_contract(self.root)'
     '["transitions"][oracle.RELATIVE]["prior_sha256"])'),
)


def successor(original):
    source.require(type(original) is bytes and source.identity(original) == {
        "bytes": ORIGINAL_BYTES, "sha256": ORIGINAL_SHA256,
    }, "complete historical eight-control source differs")
    current = original
    for before, after in PATCHES:
        prior, replacement = before.encode(), after.encode()
        source.require(current.count(prior) == 1, "ambiguous eight-control successor edit")
        current = current.replace(prior, replacement)
    return current


def verify(root=ROOT):
    root = Path(root)
    before = {name: provenance.pin(root / name) for name in (HISTORICAL, CURRENT)}
    source.require(all(pin["mode"] == 0o644 for pin in before.values()),
                   "eight-control source mode differs")
    original, current = ((root / name).read_bytes() for name in (HISTORICAL, CURRENT))
    source.require(current == successor(original), "complete eight-control successor differs")
    source.require(all(source.identity(raw) == {key: before[name][key]
                   for key in ("bytes", "sha256")} for name, raw in (
                       (HISTORICAL, original), (CURRENT, current))),
                   "eight-control source capture differs")
    source.unchanged(root, before)
    return {"status": "PASS_COMPLETE_EIGHT_CONTROL_SUCCESSOR",
            "historical": before[HISTORICAL], "current": before[CURRENT],
            "finite_edits": len(PATCHES), "original_assertions_retained": True}
