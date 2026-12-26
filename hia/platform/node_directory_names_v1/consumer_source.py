"""Read-only extraction of the exact Names29 Node consumer for bounded routing tests.

The test harness supplies explicit representation/guard doubles. Production
consumer source and its original selection expression are copied verbatim.
No actual parent or product qualification is created here.
"""
from __future__ import annotations
import hashlib
import json
import re

DEFINITION = json.loads("{\"helper\":\"fn initialization_entries(path: &Path, required: bool, ordinary: bool) -> Result<()> {\\n    #[cfg(feature = \\\"hia-node-init-io-native\\\")]\\n    if ordinary {\\n        for name in trnm_sqlite_io_boundary::node_directory_names::open(path)? {\\n            let name = name?;\\n            initialization_entry(&name, required, ordinary)?;\\n        }\\n        return Ok(());\\n    }\\n    for entry in fs::read_dir(path)? {\\n        let name = entry?.file_name();\\n        initialization_entry(&name, required, ordinary)?;\\n    }\\n    Ok(())\\n}\\n\\n\",\"call\":\"            initialization_entries(\\n                &directory,\\n                required_owner_marker.is_some(),\\n                ordinary_initialization_precheck,\\n            )?;\\n\",\"ordinary_declaration\":\"        let ordinary_initialization_precheck = !observation_only\\n            && !existing_owner_only\\n            && matches!(\\n                state_backend,\\n                StateBackend::Legacy | StateBackend::AuthenticatedV1\\n            );\",\"owner_freshness\":\"fs::read_dir(path)?.next().is_none()\",\"library_export\":\"#[cfg(all(feature = \\\"hia-node-init-io-native\\\", node_init_io_hia))]\\npub mod node_directory_names;\"}")

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _function(source, name):
    matches = list(re.finditer(r"(?m)^fn " + re.escape(name) + r"\(", source))
    require(len(matches) == 1, "one exact consumer function required: " + name)
    begin = matches[0].start()
    following = re.search(r"(?m)^fn ", source[matches[0].end():])
    end = matches[0].end() + following.start() if following else len(source)
    return source[begin:end].rstrip() + "\n"

def _method(source, name):
    matches = list(re.finditer(r"(?m)^    (?:pub )?fn " + re.escape(name) + r"\(", source))
    require(len(matches) == 1, "one original Node method required: " + name)
    begin = matches[0].start()
    following = re.search(r"(?m)^    (?:pub )?fn ", source[matches[0].end():])
    end = matches[0].end() + following.start() if following else len(source)
    return source[begin:end]

def extract(store, library):
    require(type(store) is bytes and type(library) is bytes, "complete source bytes required")
    source = store.decode("utf-8"); lib = library.decode("utf-8")
    helper = _function(source, "initialization_entries")
    entry = _function(source, "initialization_entry")
    require(helper == DEFINITION["helper"].rstrip() + "\n",
            "Names29 selection or streaming consumer body differs")
    require(source.count(DEFINITION["call"]) == 1
            and source.count(DEFINITION["ordinary_declaration"]) == 1
            and source.count(DEFINITION["owner_freshness"]) == 1,
            "current selected-call or original policy/selection scope differs")
    selected = _method(source, "open_selected_mode")
    owner = _method(source, "open_with_operator_task_policy")
    require(DEFINITION["call"] in selected and DEFINITION["ordinary_declaration"] in selected
            and DEFINITION["owner_freshness"] in owner and "initialization_entries(" not in owner,
            "ordinary enumeration escaped into operator-policy freshness")
    require(lib.count(DEFINITION["library_export"]) == 1
            and lib.count("pub mod node_directory_names;") == 1,
            "Names module is not uniquely gated by the original qualified feature")
    selection = ("fn selected_mode(observation_only: bool, existing_owner_only: bool, "
                 "state_backend: StateBackend) -> bool {\n"
                 + DEFINITION["ordinary_declaration"] + "\n    ordinary_initialization_precheck\n}\n")
    caller = ("fn initialization_namespace(directory: &Path, required: bool, "
              "ordinary_initialization_precheck: bool) -> Result<()> {\n"
              "    let required_owner_marker = if required { Some(()) } else { None };\n"
              + DEFINITION["call"] + "    Ok(())\n}\n")
    combined = (helper + "\n" + entry + "\n" + selection + "\n" + caller).encode()
    return combined, {
        "schema": "trnm.node-directory-names29.consumer-extraction.v1",
        "store": identity(store), "library": identity(library), "extracted": identity(combined),
        "new_consumer_function": identity(helper.encode()),
        "unchanged_entry_guard_source": identity(entry.encode()),
        "operator_policy_method_source": identity(owner.encode()),
        "ordinary_selection_expression": identity(DEFINITION["ordinary_declaration"].encode()),
        "source_function_copied_verbatim": True, "selected_call_copied_verbatim": True,
        "operator_policy_freshness_untouched": True,
        "module_requires_original_feature_and_build_cfg": True,
        "actual_parent_supplied": False, "product_qualification_claim": False,
    }
