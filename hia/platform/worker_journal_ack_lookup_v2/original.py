"""Byte-pinned original operations with an inert binary-path observation frame."""
from pathlib import Path
import hashlib
import os
import re

from hia.platform.worker_journal_ack_lookup import original as frozen
from hia.platform.worker_journal_typed_read import original as typed_original
from hia.platform.worker_journal_ingress_decode import original as compiler
from .build import ROOT, identity, require, save


MAIN = br'''fn main() -> Result<()> {
    use std::io::Read;
    use std::os::unix::ffi::OsStringExt;
    let mut request = Vec::new();
    io::stdin().lock().read_to_end(&mut request)?;
    assert!(request.len() >= 16);
    let path_bytes = u64::from_le_bytes(request[..8].try_into().unwrap()) as usize;
    let query_count = u64::from_le_bytes(request[8..16].try_into().unwrap()) as usize;
    assert_eq!(request.len(), 16 + path_bytes + 8 * query_count);
    let path = PathBuf::from(std::ffi::OsString::from_vec(request[16..16 + path_bytes].to_vec()));
    let queries: Vec<u64> = request[16 + path_bytes..].chunks_exact(8)
        .map(|raw| u64::from_le_bytes(raw.try_into().unwrap())).collect();
    let mut observed = match load_acked(&path) {
        Ok(set) => {
            let mut values: Vec<u64> = set.into_iter().collect();
            values.sort_unstable();
            json!({"ok": true, "values": values})
        }
        Err(error) => {
            let (_, raw) = failure(error);
            serde_json::from_slice::<serde_json::Value>(&raw)?
        }
    };
    let mut direct = Vec::new();
    let mut members = Vec::new();
    for query in &queries {
        match is_task_acked(&path, *query) {
            Ok(present) => {
                members.push(present);
                direct.push(json!({"ok": true, "present": present}));
            }
            Err(error) => {
                let (_, raw) = failure(error);
                direct.push(serde_json::from_slice::<serde_json::Value>(&raw)?);
            }
        }
    }
    observed["members"] = json!(members);
    observed["direct"] = json!(direct);
    serde_json::to_writer(io::stdout().lock(), &observed)?;
    Ok(())
}
'''


def source():
    driver, journal, functions, declarations = frozen.source()
    old = re.findall(rb"(?ms)^fn main\(.*?^\}\n", driver)
    require(len(old) == 1 and all(driver.count(raw) == 1 for raw in functions.values()),
            "Original complete lookup observer/functions are ambiguous")
    result = driver.replace(old[0], MAIN)
    require(all(result.count(raw) == 1 for raw in functions.values()),
            "Observation transport changed an original lookup operation")
    return result, journal, functions, declarations


def compile_original(output):
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    before = source()
    driver, journal, functions, declarations = before
    (out / "reference.rs").write_bytes(driver)
    (out / "worker_journal.rs").write_bytes(journal)
    _, typed = typed_original.compile_original(out / "typed-original")
    graph = out / "typed-original/locked-graph/dependency-target/debug/deps"
    externs = []
    for name in ("anyhow", "rustix", "serde", "serde_json"):
        found = list(graph.glob("lib" + name + "-*.rlib"))
        require(len(found) == 1, "Ambiguous original locked library: " + name)
        externs += ["--extern", name + "=" + str(found[0])]
    rustc = Path(typed["locked_graph"]["tools"]["rustc"]["path"])
    executable = out / "ack-lookup-reference"
    argv = [rustc, "--edition=2021", "-Dwarnings", "--check-cfg=cfg(worker_task_state_hia)",
            out / "reference.rs", "-L", "dependency=" + str(graph), *externs, "-o", executable]
    stdout, stderr, command = compiler.run(out, "compile-lookup", argv, cwd=ROOT,
        env={**os.environ, "RUSTC": str(rustc)}, timeout=60)
    require(not stdout and not stderr and source() == before, "Complete original lookup compilation differs")
    proof = {"schema": "trnm.original-worker-journal-ack-lookup-observation.v2", "status": "PASS",
             "source_main_sha256": frozen.MAIN_SHA256, "driver": identity(out / "reference.rs"),
             "journal": identity(out / "worker_journal.rs"), "typed_original": typed,
             "original_functions": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                                    for name, raw in functions.items()},
             "unchanged_operations": list(functions), "journal_declarations": declarations,
             "compiler_command": command, "artifact": identity(executable),
             "original_complete_file_read_for_each_direct_query": True,
             "binary_path_observation_including_nul": True, "original_hashset_iteration_order_claimed": False}
    save(out / "original-build.json", proof)
    return executable, proof
