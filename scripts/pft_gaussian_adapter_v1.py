"""Explicitly pinned producer adapter; numerical verification lives in a separate module."""
from pathlib import Path
import builtins
import sys
import threading
import types

from pft_field_contract_v1 import (
    GAUSSIAN_SCHEMA, GAUSSIAN_FAMILY, GAUSSIAN_PROFILE,
    FEEDBACK_SCHEMA, FEEDBACK_FAMILY, FEEDBACK_PROFILE,
    digest, read_bounded, require, sha,
)

_LOADER_LOCK = threading.RLock()

def _load_source(module_path, expected_sha256, *, base_module=None):
    require(module_path is not None, "PFT_FIELD_GAUSSIAN_MODULE_REQUIRED")
    source = read_bounded(module_path)
    require(sha(source) == digest(expected_sha256), "PFT_FIELD_GAUSSIAN_CODE_PIN")
    name = "_pft_field_producer_" + expected_sha256
    module = types.ModuleType(name)
    module.__file__ = str(Path(module_path).resolve())
    if base_module is not None:
        original_import = builtins.__import__

        def pinned_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "gaussian_decoupling_field" and level == 0:
                return base_module
            return original_import(name, globals, locals, fromlist, level)

        module.__dict__["__builtins__"] = dict(vars(builtins), __import__=pinned_import)
    with _LOADER_LOCK:
        sys.modules[name] = module
        previous_bytecode_policy = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            exec(compile(source, module.__file__, "exec"), module.__dict__)
        except ImportError as error:
            raise ValueError("PFT_FIELD_GAUSSIAN_DEPENDENCY_MISSING") from error
        finally:
            sys.dont_write_bytecode = previous_bytecode_policy
            sys.modules.pop(name, None)
    return module


def load_gaussian_executor(module_path, expected_sha256):
    module = _load_source(module_path, expected_sha256)
    require((getattr(module, "SCHEMA", None), getattr(module, "FAMILY", None),
             getattr(module, "NUMERIC_PROFILE", None)) ==
            (GAUSSIAN_SCHEMA, GAUSSIAN_FAMILY, GAUSSIAN_PROFILE), "PFT_FIELD_GAUSSIAN_MODULE_PROFILE")
    require(callable(getattr(module, "GaussianField", None)) and callable(getattr(module, "fit_readout", None)),
            "PFT_FIELD_GAUSSIAN_MODULE_API")
    return module


def load_feedback_executor(module_path, expected_sha256, base_module):
    module = _load_source(module_path, expected_sha256, base_module=base_module)
    require((getattr(module, "SCHEMA", None), getattr(module, "FAMILY", None),
             getattr(module, "NUMERIC_PROFILE", None)) ==
            (FEEDBACK_SCHEMA, FEEDBACK_FAMILY, FEEDBACK_PROFILE), "PFT_FIELD_FEEDBACK_MODULE_PROFILE")
    require(callable(getattr(module, "GaussianFeedbackField", None)), "PFT_FIELD_FEEDBACK_MODULE_API")
    return module

def execute_gaussian(manifest, payloads, module_path, feedback_module_path=None):
    producer = load_gaussian_executor(module_path, manifest["producer_code_sha256"])
    kind = manifest["task_kind"]
    original = payloads[{"FieldSolve": "problem", "FieldEvaluate": "field", "FieldUpdate": "parent"}[kind]]
    feedback = manifest["family"] == FEEDBACK_FAMILY
    if feedback:
        wrapper = load_feedback_executor(feedback_module_path, manifest["feedback_code_sha256"], producer)
        field = wrapper.GaussianFeedbackField.from_dict(original)
    else:
        require(feedback_module_path is None, "PFT_FIELD_UNEXPECTED_FEEDBACK_MODULE")
        field = producer.GaussianField.from_dict(original)
    solver_name = "registered-analytic-feedback-field-constructor-v1" if feedback else "registered-analytic-field-constructor-v1"
    solver_report = dict(solver=solver_name, neural_backward_calls=0,
                         gradient_optimizer_steps=0, model_quality_evaluated=False)
    if kind == "FieldUpdate":
        pairs = payloads["pairs"]
        candidate, solver_report = producer.fit_readout(field.base if feedback else field, pairs["x"], pairs["y"], pairs["ridge"],
            sample_weights=pairs["sample_weights"], protected_inputs=pairs["protected_x"])
        field = field.with_base(candidate) if feedback else candidate
    query = payloads["query"]
    produced = field.evaluate(query["t"], query["x"])
    if manifest["output_semantics"] == "full_u_at_t_x":
        noise = field.noise_fields(query["t"], query["x"])
        produced.update(noise)
        if feedback:
            value = producer.np.concatenate((produced["control_u"], produced["semantic_u"]), axis=1)
            z = producer.np.concatenate((noise["control_z"], noise["semantic_z"]), axis=1)
            produced["driver"] = field.driver(value, z)
    else:
        produced = {"semantic_u": produced["semantic_u"]}
    point_values = {key: value.tolist() for key, value in produced.items()}
    if kind == "FieldEvaluate":
        return point_values
    return dict(field=field.to_dict(), solver_report=solver_report, point_values=point_values)
