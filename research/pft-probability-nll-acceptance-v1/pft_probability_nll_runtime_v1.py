"""Pinned isolated Stage1 readback and bounded acceptance-report infrastructure."""
import builtins
from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import threading
import types
import uuid

PROFILE = json.loads(r'''{"accepted_task_kind":"FieldUpdate","additional_consensus_credit":0,"authorizes_consensus_weight":false,"authorizes_native_adoption":false,"authorizes_native_payment":false,"bound_semantics":"sufficient lower bound on exact normalized reference conditional-NLL gain","deployed_libm_all_input_bound":false,"family":"gaussian-positive-probability-fixed-basis-v1","ideal_gaussian_exp_interval_proof":false,"interval_engine_public_api":"log_interval only; no enlargement of frozen check_update budgets","interval_source_sha256":"15ad7b27cfd70838770e2fe47c38624948d0c035b7ca2eb452f4b5903c3e33ba","log_engine_derived_temporary_bits_bound":32768,"log_engine_input_bits_bound":130,"log_series_terms":32,"max_integer_bits":8192,"max_log_calls":4099,"max_outer_checkpoints":2000000,"max_pairs":2048,"max_report_bytes":16777216,"max_source_bytes":2097152,"native_loader_wire_compatible":false,"normalizer_semantics":"actual quantized coefficient row masses; no silent coefficient-row normalization","range_dyadic_bits":128,"reference_gate_semantics":"actual pinned Stage1 independent math.exp binary64 gates; exact interpretation thereafter","report_schema":"trnm.pft.probability-reference-nll-acceptance-report.v1","schema":"trnm.pft.probability-reference-nll-acceptance-profile.v1","source_counts_and_producer_rounding_envelopes_separate":true,"source_execution_authenticated":false,"stage1_freeze_sha256":"31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491","stage1_parent_commit":"29abf1dd04347cf14b2c665a765fbdd72a2a1ebd","stage1_profile_sha256":"cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c"}''')
PROFILE_SHA256 = "099abf676ff97abd47364b41356f78b868bcb3ce3fdde5c5e7da18f4b1d7efaa"
HERE = Path(__file__).resolve().parent
STAGE1_FREEZE_PATH = "research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json"
OWN_NAMES = {"pft_probability_nll_runtime_v1.py", "pft_probability_nll_exact_v1.py",
    "pft_probability_nll_acceptance_v1.py", "test_pft_probability_nll_acceptance_v1.py",
    "acceptance_profile_v1.json", "PFT_PROBABILITY_NLL_ACCEPTANCE_V1.md",
    "STATIC_REVIEW.md", "STATIC_PARSE.json"}
READER_MODULES = ("types", "contract", "arithmetic", "reports", "scalar", "task")
_LOCK = threading.RLock()


class AcceptanceError(ValueError):
    def __init__(self, code, details=None):
        super().__init__(code)
        self.code, self.details = code, details or {}


class AcceptanceBudgetError(AcceptanceError):
    pass


def require(ok, code, details=None, budget=False):
    if not ok:
        raise (AcceptanceBudgetError if budget else AcceptanceError)(code, details)


def sha(raw):
    require(type(raw) is bytes, "ACCEPTANCE_BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None,
            "ACCEPTANCE_DIGEST")
    return value


def strict_json(raw):
    require(type(raw) is bytes and 0 < len(raw) <= PROFILE["max_source_bytes"],
            "ACCEPTANCE_SOURCE_BYTES", budget=True)
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, "ACCEPTANCE_DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def integer(token):
        require(len(token) <= 32, "ACCEPTANCE_JSON_INTEGER_BUDGET", budget=True)
        return int(token)
    def number(token):
        answer = float(token)
        require(math.isfinite(answer), "ACCEPTANCE_JSON_NONFINITE")
        return answer
    def constant(_token):
        raise AcceptanceError("ACCEPTANCE_JSON_NONFINITE")
    value = json.loads(raw, object_pairs_hook=unique, parse_int=integer,
                       parse_float=number, parse_constant=constant)
    stack, nodes = [(value, 0)], 0
    while stack:
        item, depth = stack.pop()
        nodes += 1
        require(nodes <= 131072 and depth <= 24, "ACCEPTANCE_JSON_STRUCTURE_BUDGET", budget=True)
        if type(item) in (list, dict):
            stack.extend((x, depth+1) for x in (item.values() if type(item) is dict else item))
    return value


def checked_source(path, expected, size=None):
    path = Path(path)
    with path.open("rb") as stream:
        raw = stream.read(PROFILE["max_source_bytes"]+1)
    require(0 < len(raw) <= PROFILE["max_source_bytes"], "ACCEPTANCE_SOURCE_BYTES", budget=True)
    require(sha(raw) == digest(expected) and (size is None or len(raw) == size),
            "ACCEPTANCE_SOURCE_IDENTITY", {"path": str(path)})
    return raw


def verify_own_source(expected_freeze_sha256):
    raw = checked_source(HERE/"SOURCE_FREEZE.json", expected_freeze_sha256)
    freeze = strict_json(raw)
    require(freeze["schema"] == "trnm.pft.probability-nll-acceptance-source-freeze.v1"
            and freeze["acceptance_profile_sha256"] == PROFILE_SHA256,
            "ACCEPTANCE_FREEZE_SCHEMA")
    entries = freeze["files"]
    require(type(entries) is list and len(entries) == len(OWN_NAMES)
            and {x["path"] for x in entries} == OWN_NAMES, "ACCEPTANCE_FILE_COVERAGE")
    for item in entries:
        content = checked_source(HERE/item["path"], item["sha256"], item["bytes"])
        require(len(content.splitlines()) == item["lines"], "ACCEPTANCE_SOURCE_LINES")
        require(not item["path"].endswith(".py") or item["lines"] < 500,
                "ACCEPTANCE_SOURCE_LINE_BUDGET", budget=True)
        blob = hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest()
        require(blob == item["git_blob_sha"], "ACCEPTANCE_GIT_BLOB_IDENTITY")
    require(sha(canonical(PROFILE)) == PROFILE_SHA256, "ACCEPTANCE_PROFILE_EMBEDDED_IDENTITY")
    require((HERE/"acceptance_profile_v1.json").read_bytes() == canonical(PROFILE),
            "ACCEPTANCE_PROFILE_FILE_IDENTITY")
    return freeze


def verify_stage1_source(root):
    root = Path(root).resolve()
    raw = checked_source(root/STAGE1_FREEZE_PATH, PROFILE["stage1_freeze_sha256"])
    freeze = strict_json(raw)
    entries = [x for x in freeze["files"] if x["repository_path"] is not None]
    require(len(entries) == 12 and len({x["repository_path"] for x in entries}) == 12,
            "STAGE1_SOURCE_COVERAGE")
    sources = {}
    for item in entries:
        name = item["repository_path"]
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts, "STAGE1_SOURCE_RELATIVE_PATH")
        sources[name] = checked_source(root/path, item["sha256"], item["bytes"])
    return root, sources


@contextmanager
def isolated_reference(stage1_root, interval_module, phases, measured):
    """Load only the pinned reader graph and interval source, with private module identities."""
    root, sources = measured(phases, "stage1_source_bytes", lambda: verify_stage1_source(stage1_root))
    interval_raw = measured(phases, "interval_source_bytes",
        lambda: checked_source(interval_module, PROFILE["interval_source_sha256"]))
    prefix = "_pft_nll_"+uuid.uuid4().hex+"_"
    mapping, aliases = {}, {}
    original_import = builtins.__import__
    def private_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in mapping:
            return mapping[name]
        if name.startswith("pft_probability_") or name.split(".")[0] in (
                "numpy", "scipy", "gaussian_decoupling_field", "gaussian_probability_field"):
            raise AcceptanceError("REFERENCE_PRODUCER_IMPORT_FORBIDDEN", {"module": name})
        return original_import(name, globals, locals, fromlist, level)
    def load(name, raw, filename):
        alias = prefix+name
        require(alias not in sys.modules, "REFERENCE_ALIAS_ALREADY_PRESENT")
        module = types.ModuleType(alias)
        module.__file__, module.__package__ = str(filename), ""
        module.__builtins__ = dict(vars(builtins), __import__=private_import)
        aliases[alias] = module
        sys.modules[alias] = module
        exec(compile(raw, str(filename), "exec"), module.__dict__)
        mapping[name] = module
        return module
    with _LOCK:
        try:
            def reader_import():
                for short in READER_MODULES:
                    name = "pft_probability_"+short+"_v1"
                    load(name, sources["scripts/"+name+".py"], root/"scripts"/(name+".py"))
                return mapping
            measured(phases, "isolated_stage1_reader_import", reader_import)
            # The pinned engine initializes its 32-term log(2) interval during this import.
            engine = measured(phases, "isolated_log_engine_import",
                lambda: load("probability_interval_acceptance", interval_raw, Path(interval_module).resolve()))
            require(engine.PRECISION == 128 and engine.TERMS == 32 and engine.MAX_INPUT_BITS == 512
                    and engine.MAX_PAIRS == 256, "FROZEN_LOG_ENGINE_CONSTANTS")
            yield mapping, engine
        finally:
            for alias, module in aliases.items():
                if sys.modules.get(alias) is module:
                    del sys.modules[alias]


def admit_raw_inputs(manifest_raw, expected_manifest_sha256, payloads, result_raw):
    digest(expected_manifest_sha256)
    require(type(manifest_raw) is bytes and 0 < len(manifest_raw) <= 65536,
            "ACCEPTANCE_MANIFEST_BYTE_BUDGET", budget=True)
    require(type(result_raw) is bytes and 0 < len(result_raw) <= 2097152,
            "ACCEPTANCE_RESULT_BYTE_BUDGET", budget=True)
    require(type(payloads) is dict and 2 <= len(payloads) <= 4, "ACCEPTANCE_PAYLOAD_MAPPING")
    total = 0
    for key, value in payloads.items():
        require(type(key) is str and len(key) <= 16, "ACCEPTANCE_PAYLOAD_NAME")
        require(type(value) is bytes and 0 < len(value) <= 2097152,
                "ACCEPTANCE_PAYLOAD_BYTE_BUDGET", budget=True)
        total += len(value)
    require(total <= 8388608, "ACCEPTANCE_TOTAL_PAYLOAD_BUDGET", budget=True)
    require(sha(manifest_raw) == expected_manifest_sha256, "ACCEPTANCE_MANIFEST_BINDING")


def effects():
    return {"model_quality": "not-evaluated", "actual_consumer_use": "not-observed",
        "native_payment": "not-observed", "reference_service_settlement": "not-run",
        "additional_consensus_credit": 0, "authorizes_native_payment": False,
        "authorizes_native_adoption": False, "authorizes_consensus_weight": False,
        "production_activation": False, "native_loader_wire_compatible": False,
        "source_execution_authenticated": False, "external_data_provenance_authenticated": False}
