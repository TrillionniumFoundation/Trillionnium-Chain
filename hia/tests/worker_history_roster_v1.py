"""Recover exact Worker guard IDs from pinned source bytes without imports or execution."""
from __future__ import annotations

import ast
from functools import lru_cache
import hashlib

SOURCE_PINS = {
    "hia/tests/test_worker_audit_index_original.py": [
        22257,
        "30f78f13c7cb2a8e254227ef1effb299eaf8e54321e6ac3968371e6c8ef4cdb5"
    ],
    "hia/tests/test_worker_audit_index_validation_original.py": [
        31307,
        "32e2e7d11ccb84517f16a3550f127956e5915da824b10020598ad2d8c462cf75"
    ],
    "hia/tests/test_worker_audit_jsonl_original.py": [
        25476,
        "d7554d11b252d93087a5de5fae39720114dde337f64959951faf72d72c266d8a"
    ],
    "hia/tests/test_worker_audit_lookup_original.py": [
        32843,
        "2071aeeed07712b75491e73d4a4cedf3f5094d138cb20f012e62e94d68f44071"
    ],
    "hia/tests/test_worker_audit_original.py": [
        40733,
        "67e6df2db1e9a2e7291cf75c0e4e547e05142578386081cf50e10eb7d5acecb1"
    ],
    "hia/tests/test_worker_audit_path_format_original.py": [
        9816,
        "5d3119af393972e843d6c36bc6cf13e4dd016f2d37ef8c6849d333924642c73c"
    ],
    "hia/tests/test_worker_audit_provenance_original.py": [
        27239,
        "3b1f52010fb7e2fed359479a29d1e58768eef7bd81747a9b3f9df20ddc1c674c"
    ],
    "hia/tests/test_worker_audit_query_offsets_original.py": [
        33995,
        "794c26101ec9de82214bcaf5553b0c1f930087cda6bc12f0f14ba75de0091e6e"
    ],
    "hia/tests/test_worker_audit_query_original.py": [
        27096,
        "b05cd8ce55c865d58eacc56e9142facec8b9f47cf2e6bf76b21d5ef903461e7b"
    ],
    "hia/tests/test_worker_retry_main_original.py": [
        13393,
        "51aa1fd4410cb2818b2262c16a0f86d93e8c1bd9b958162f905df52adac9dcd5"
    ],
    "hia/tests/worker_audit_verified_eighth_parent.py": [
        15100,
        "4ca7e9cb4cc2c348cb97bd0b807ca8a0530575f28ee11995edf3cca440d45d03"
    ],
    "hia/tests/worker_audit_verified_eleventh_parent.py": [
        20280,
        "1c58d0b5b6d2c7a62242d41507549e303d7077ff7ad91fb5ecb104c86ae3ef95"
    ],
    "hia/tests/worker_audit_verified_fourteenth_parent.py": [
        17862,
        "1c343f419ace584a21c84e802cde17f1bfd0d5fc50e064126832ab676316cb5a"
    ],
    "hia/tests/worker_audit_verified_ninth_parent.py": [
        17248,
        "282a31e6506b4d6dd7cc0a9f30d1f861ebf7f820c7f4ec0a0d69b4e0f7df9ab9"
    ],
    "hia/tests/worker_audit_verified_seventh_parent.py": [
        14591,
        "d19795ba04799cdd7c6e992c2e1b297007f1cf9d10dc2298976e7c165804f66a"
    ],
    "hia/tests/worker_audit_verified_sixth_parent.py": [
        8972,
        "605f3fa39961c33b98808d892d302cdb470e80700db34de7dfc6f04b97c2f741"
    ],
    "hia/tests/worker_audit_verified_tenth_parent.py": [
        18676,
        "98844c6c739c261ba0d674c1fa4eeab115b9091a8ca77b793a63d35000f05271"
    ],
    "hia/tests/worker_audit_verified_thirteenth_parent.py": [
        24219,
        "9bb02ded40357360bb608c8d747109b54fe5fe62f3d60bbfcdde0f4c39d35257"
    ],
    "hia/tests/worker_audit_verified_twelfth_parent.py": [
        21604,
        "ddab7476e33a9a138ad0fba446e3453ef994a62882253e13bf52711272d57dd0"
    ]
}
FAMILIES = {
    "index": [
        "test_worker_audit_index_original.py",
        9,
        "hia.tests.verified_seventh_parent_index_guards"
    ],
    "index_validation": [
        "test_worker_audit_index_validation_original.py",
        9,
        "hia.tests.verified_eleventh_parent_index_validation_guards"
    ],
    "jsonl": [
        "test_worker_audit_jsonl_original.py",
        8,
        "hia.tests.verified_eighth_parent_jsonl_guards"
    ],
    "lookup": [
        "test_worker_audit_lookup_original.py",
        9,
        "hia.tests.verified_twelfth_parent_lookup_guards"
    ],
    "original": [
        "test_worker_audit_original.py",
        29,
        "hia.tests.verified_sixth_parent_audit_guards"
    ],
    "path_format": [
        "test_worker_audit_path_format_original.py",
        8,
        "hia.tests.test_worker_audit_path_format_original"
    ],
    "provenance": [
        "test_worker_audit_provenance_original.py",
        9,
        "hia.tests.verified_ninth_parent_provenance_guards"
    ],
    "query": [
        "test_worker_audit_query_original.py",
        9,
        "hia.tests.verified_tenth_parent_query_guards"
    ],
    "query_offsets": [
        "test_worker_audit_query_offsets_original.py",
        9,
        "hia.tests.verified_thirteenth_parent_query_offsets_guards"
    ],
    "retry_main": [
        "test_worker_retry_main_original.py",
        16,
        "hia.tests.test_worker_retry_main_original"
    ]
}
ORDINALS = ("sixth", "seventh", "eighth", "ninth", "tenth", "eleventh",
            "twelfth", "thirteenth", "fourteenth")
TERMINAL_MODULES = {
    "original": ("sixth", "HISTORICAL_MODULE_NAME"),
    "index": ("seventh", "HISTORICAL_INDEX_MODULE_NAME"),
    "jsonl": ("eighth", "HISTORICAL_JSONL_MODULE_NAME"),
    "provenance": ("ninth", "HISTORICAL_PROVENANCE_MODULE_NAME"),
    "query": ("tenth", "HISTORICAL_QUERY_MODULE_NAME"),
    "index_validation": ("eleventh", "HISTORICAL_VALIDATION_MODULE_NAME"),
    "lookup": ("twelfth", "HISTORICAL_LOOKUP_MODULE_NAME"),
    "query_offsets": ("thirteenth", "HISTORICAL_OFFSETS_MODULE_NAME"),
}
HISTORICAL_PARTITION_MODULES = {
    row[2]: "hia.tests." + row[0].removesuffix(".py")
    for kind, row in FAMILIES.items() if kind in TERMINAL_MODULES
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def literal_constants(raw, required=()):
    """Read literal containers and already bound names; execute no source."""
    values, assigned = {}, set()

    def value(node):
        if isinstance(node, ast.Name):
            need(node.id in values, "Unbound Worker roster static name")
            return values[node.id]
        if isinstance(node, ast.Constant):
            need(type(node.value) in (str, bytes, int, bool, type(None)),
                 "Unsupported Worker roster constant")
            return node.value
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            items = [value(item) for item in node.elts]
            if isinstance(node, ast.Tuple):
                return tuple(items)
            if isinstance(node, ast.List):
                return items
            need(len(set(items)) == len(items), "Duplicate Worker roster static set item")
            return set(items)
        if isinstance(node, ast.Dict):
            need(all(key is not None for key in node.keys),
                 "Worker roster mapping expansion is not admitted")
            pairs = [(value(key), value(item)) for key, item in zip(node.keys, node.values)]
            need(len(dict(pairs)) == len(pairs), "Duplicate Worker roster static key")
            return dict(pairs)
        raise ValueError("Nonliteral Worker roster assignment")

    for node in ast.parse(raw).body:
        if not isinstance(node, ast.Assign):
            continue
        names = [target.id for target in node.targets if isinstance(target, ast.Name)]
        for name in names:
            need(name not in assigned, "Worker roster static constant rebound")
            assigned.add(name)
        try:
            literal = value(node.value)
        except (TypeError, ValueError):
            # ROOT and other runtime expressions are not source authorities.
            # Any required table omitted here is rejected below.
            continue
        for name in names:
            values[name] = literal
    need(all(name in values for name in required), "Missing literal Worker roster authority")
    return values


def inverse(raw, active, parent, expected, label):
    need(type(raw) is bytes and type(active) is bytes and active
         and type(parent) is bytes and raw.count(active) == 1,
         "Worker roster hook boundary differs: " + label)
    prior = raw.replace(active, parent, 1)
    need(identity(prior) == tuple(expected), "Worker roster complete parent pin differs: " + label)
    return prior


def terminal_names(raw, module, expected_count):
    tree = ast.parse(raw)
    need(not any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and node.name == "load_tests" for node in tree.body),
         "Worker roster terminal still has a discovery hook")
    expected_base = ast.dump(ast.parse("unittest.TestCase", mode="eval").body)
    classes = []
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        methods = [item for item in node.body
                   if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and item.name.startswith("test")]
        if not methods:
            continue
        need(len(node.bases) == 1 and ast.dump(node.bases[0]) == expected_base
             and not node.decorator_list and not node.keywords,
             "Worker roster terminal test class differs")
        need(not any(isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                     and item.name in ("id", "__getattribute__", "__getattr__")
                     for item in node.body),
             "Worker roster terminal changes test identity")
        need(all(isinstance(item, ast.FunctionDef) and not item.decorator_list for item in methods),
             "Worker roster terminal test behavior has a discovery override")
        names = sorted(item.name for item in methods)
        need(len(names) == len(set(names)), "Duplicate Worker roster terminal method")
        classes.append((node.name, tuple(names)))
    names = tuple(module + "." + name + "." + method
                  for name, methods in sorted(classes) for method in methods)
    need(type(expected_count) is int and expected_count > 0
         and len(names) == len(set(names)) == expected_count,
         "Worker roster terminal identities differ from exact original count")
    return names


@lru_cache(maxsize=1)
def recover(material):
    """Cache only pure immutable bytes; callers re-read every pinned input."""
    sources = dict(material)
    need(len(material) == len(sources) and set(sources) == set(SOURCE_PINS),
         "Worker roster source set differs")
    for name, raw in sources.items():
        need(type(raw) is bytes and identity(raw) == tuple(SOURCE_PINS[name]),
             "Worker roster pinned input differs: " + name)
    providers = {}
    for ordinal in ORDINALS:
        name = "hia/tests/worker_audit_verified_" + ordinal + "_parent.py"
        providers[ordinal] = literal_constants(sources[name])
    p14 = providers["fourteenth"]
    need(set(p14["KINDS"]) == set(FAMILIES), "Worker roster family set differs")
    states, chains = {}, {}
    for kind, (filename, count) in p14["KINDS"].items():
        expected_filename, expected_count, _ = FAMILIES[kind]
        need((filename, count) == (expected_filename, expected_count),
             "Worker roster family declaration differs")
        relative = "hia/tests/" + filename
        raw = sources[relative]
        need(identity(raw) == tuple(p14["ACTIVE_TESTS"][filename])
             and tuple(p14["ACTIVE_TESTS"][filename]) == tuple(SOURCE_PINS[relative]),
             "Worker roster active entry point differs")
        active, parent = p14["HOOKS"][filename]
        prior = inverse(raw, active, parent, p14["PARENT_TESTS"][filename], "fourteenth/" + kind)
        states[kind] = prior
        chains[kind] = [("fourteenth", identity(raw), identity(prior))]
    for ordinal in reversed(ORDINALS[2:-1]):
        provider = providers[ordinal]
        for kind, (filename, size, digest, count) in provider["PARENT_TESTS"].items():
            need(kind in states and filename == FAMILIES[kind][0]
                 and count == FAMILIES[kind][1], "Worker roster inherited family differs")
            raw = states[kind]
            active, parent = provider["HOOKS"][kind]
            prior = inverse(raw, active, parent, (size, digest), ordinal + "/" + kind)
            states[kind] = prior
            chains[kind].append((ordinal, identity(raw), identity(prior)))
    p7 = providers["seventh"]
    special = (
        ("original", p7["EIGHTH_ORIGINAL_LOAD_HOOK"], p7["SEVENTH_ORIGINAL_LOAD_HOOK"],
         p7["ORIGINAL_TEST_BYTES"], p7["ORIGINAL_TEST_SHA256"]),
        ("index", p7["EIGHTH_INDEX_LOAD_HOOK"], b"",
         p7["INDEX_TEST_BYTES"], p7["INDEX_TEST_SHA256"]),
    )
    for kind, active, parent, size, digest in special:
        raw = states[kind]
        prior = inverse(raw, active, parent, (size, digest), "seventh/" + kind)
        states[kind] = prior
        chains[kind].append(("seventh", identity(raw), identity(prior)))
    p6 = providers["sixth"]
    raw = states["original"]
    prior = inverse(raw, p6["HISTORY_LOAD_HOOK"], b"",
                    (p6["HISTORICAL_TEST_BYTES"], p6["HISTORICAL_TEST_SHA256"]), "sixth/original")
    states["original"] = prior
    chains["original"].append(("sixth", identity(raw), identity(prior)))
    records = []
    for kind, (filename, count, expected_module) in sorted(FAMILIES.items()):
        if kind in TERMINAL_MODULES:
            ordinal, key = TERMINAL_MODULES[kind]
            module = providers[ordinal][key]
        else:
            module = "hia.tests." + filename.removesuffix(".py")
        need(module == expected_module, "Worker roster original module identity differs")
        names = terminal_names(states[kind], module, count)
        records.append((kind, filename, count, module, identity(states[kind]),
                        names, tuple(chains[kind])))
    need(sum(row[2] for row in records) == 115
         and len({name for row in records for name in row[5]}) == 115,
         "Worker roster total original identity set differs")
    return tuple(records)


def derive_rosters(root, reader):
    captured = {name: reader(root, name, pin) for name, pin in sorted(SOURCE_PINS.items())}
    records = recover(tuple((name, value[0]) for name, value in sorted(captured.items())))
    families = {
        kind: {"source_filename": filename, "count": count, "module_prefix": module,
               "terminal_source": {"bytes": terminal[0], "sha256": terminal[1]},
               "names": names, "exact_inverse_chain": chain}
        for kind, filename, count, module, terminal, names, chain in records
    }
    need({name: reader(root, name, SOURCE_PINS[name]) for name in captured} == captured,
         "Worker roster source interval changed during discovery")
    return families, captured


def historical_partition_identity(identifier):
    """Route the finite original modules without changing emitted test IDs."""
    if type(identifier) is not str:
        return None
    parts = identifier.split(".")
    if len(parts) < 5:
        return None
    prefix = ".".join(parts[:3])
    prior = HISTORICAL_PARTITION_MODULES.get(prefix)
    return None if prior is None else prior + "." + ".".join(parts[3:])

COMPONENT_ORIGINAL = "hia/tests/component_partition_worker_original_v1.py"
COMPONENT_ORIGINAL_PIN = (238790, "c7514f52021e7c5a0b29c17b4040b9cb804d610756534fa672133235e58c31bd")
COMPONENT_ORIGINAL_COMMIT = "a20a6c24e4e5ae888892f2923f74974f0356a587"
COMPONENT_ORIGINAL_TREE = "5d3f2b79f7aa43b2af899519bef3c2db58a6df1a"
COMPONENT_ORIGINAL_BLOB = "1001aa0a9b974ad24fd79e34c85012fbcadbe9bb"
COMPONENT_TEST_EDITS = (
    (b'self.assertEqual(workers, sorted(i for i in ids if i.split(".")[2].startswith("test_worker_")))',
     b'self.assertEqual(workers, part.worker_owner_identifiers(root, ids))'),
    (b'self.assertEqual({i.split(".")[2] for i in workers},',
     b'self.assertEqual(part.worker_owner_entry_modules(root, workers),'),
)


def current_component_test_source(root):
    from hia.tests.worker_history_partition_v1 import regular
    original, _ = regular(root, COMPONENT_ORIGINAL, COMPONENT_ORIGINAL_PIN)
    current = original
    for before, after in COMPONENT_TEST_EDITS:
        need(current.count(before) == 1, "Original component ownership assertion boundary differs")
        current = current.replace(before, after, 1)
    return current


def worker_owner_inventory(root, identifiers, *, only_workers=False):
    """Bind full original IDs; normalize modules only for ownership comparisons."""
    from hia.tests.worker_history_partition_v1 import regular
    families, _ = derive_rosters(root, regular)
    expected_map = {row["module_prefix"]: "hia.tests." + row["source_filename"].removesuffix(".py")
                    for kind, row in families.items() if kind in TERMINAL_MODULES}
    need(HISTORICAL_PARTITION_MODULES == expected_map and len(expected_map) == 8,
         "Worker owner family-to-entry mapping differs from pinned source")
    fixed = {name: row["source_filename"].removesuffix(".py")
             for row in families.values() for name in row["names"]}
    need(type(identifiers) in (list, tuple)
         and all(type(name) is str and name.startswith("hia.tests.")
                 and len(name.split(".")) >= 5
                 and all(part.isidentifier() for part in name.split(".")) for name in identifiers),
         "Worker owner inventory has a noncanonical identity")
    need(len(identifiers) == len(set(identifiers)) and set(fixed) <= set(identifiers),
         "Worker owner inventory duplicates or omits an original identity")
    selected, modules = [], set()
    for name in identifiers:
        module = name.split(".")[2]
        prefix = "hia.tests." + module
        if prefix in expected_map:
            need(name in fixed, "Worker owner historical family has an unknown method")
        if name in fixed:
            selected.append(name)
            modules.add(fixed[name])
        elif module.startswith("test_worker_"):
            # This is the unchanged ordinary Worker ownership rule.
            selected.append(name)
            modules.add(module)
        else:
            need(not only_workers, "Worker owner inventory claims an unknown historical prefix")
    return sorted(selected), modules


def worker_owner_identifiers(root, identifiers):
    return worker_owner_inventory(root, identifiers)[0]


def worker_owner_entry_modules(root, identifiers):
    return worker_owner_inventory(root, identifiers, only_workers=True)[1]
