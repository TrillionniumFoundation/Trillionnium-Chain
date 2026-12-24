"""Exact serde157 current Node ordinary build/admission; original .149 stays immutable."""
from pathlib import Path
import json,tomllib
from hia.platform.node_authenticated_ingress.qualify import (
    identity,regular,file_identity,validate_cargo_configuration,configuration_descriptor,read_json,unique,check_names,
)
from hia.platform.node_authenticated_ingress.ready_current_support import require
CURRENT_LOCK={'bytes': 42774, 'sha256': '7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'}
CURRENT_SERDE_ROW={'name': 'serde_json', 'version': '1.0.157', 'source': 'registry+https://github.com/rust-lang/crates.io-index', 'checksum': 'debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc', 'dependencies': ['itoa', 'memchr', 'serde', 'serde_core', 'zmij']}
def require_current_lock(tree):
    path=regular(tree,"trillionnium/Cargo.lock")
    raw=path.read_bytes();require(identity(raw)==CURRENT_LOCK,"current exact serde157 lock differs")
    rows=[x for x in tomllib.loads(raw.decode())["package"] if x["name"]=="serde_json"]
    require(rows==[CURRENT_SERDE_ROW],"current exact serde157 package row differs")
    return CURRENT_LOCK

def require_current_serde_artifacts(rows):
    require(len(rows)==1 and set(rows[0]["features"])=={"default","std"}
            and rows[0]["package_id"].endswith("serde_json@1.0.157"),
            "current exact serde157 JSON feature graph differs")
    return rows[0]

def compile_current(self, label, tree_label, features):
    tree = self.trees[tree_label]["path"]
    require_current_lock(tree)
    require(label in ("default", "native") and features == (["--all-features"] if label == "native" else []), "wrong actual current Node profile")
    self.check_tree(tree_label)
    cargo_configuration = validate_cargo_configuration(self.env, [tree])
    raw, receipt = self.command("compile-" + label, [
        self.cargo, "test", "--locked", "--manifest-path", tree / "trillionnium/Cargo.toml",
        "-p", "trnm-pon-node", "--lib", "--no-run", "--message-format=json",
        "-j", "1", *features,
    ], tree, timeout=900)
    events = [json.loads(line) for line in raw.splitlines() if line.startswith(b"{")]
    require(events and events[-1] == {"reason": "build-finished", "success": True}, "Actual current Cargo completion record missing")
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
    serde = [row for row in artifacts if row["target"]["name"] == "serde_json"]
    binaries = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
                and row.get("executable") and row["profile"].get("test")]
    require_current_serde_artifacts(serde)
    if len(binaries) != 1:
        raise ValueError("Unexpected actual current locked Cargo feature graph")
    artifact = binaries[0]
    profile = artifact["profile"]
    if (str(profile["opt_level"]) != "3" or profile["debuginfo"] != 2 or not profile["debug_assertions"]
            or not profile["overflow_checks"]):
        raise ValueError("Original Node test profile changed")
    if ("hia-classical-auth-native" in artifact["features"]) != (label == "native"):
        raise ValueError("Wrong actual authentication feature")
    content = Path(artifact["executable"]).read_bytes()
    binary = self.output / ("node-tests-" + label)
    binary.write_bytes(content)
    binary.chmod(0o700)
    self.binaries[label] = {"path": binary, "identity": identity(content),
                            "tree": tree_label}
    self.check_tree(tree_label)
    require_current_lock(tree)
    after_configuration = validate_cargo_configuration(self.env, [tree])
    if after_configuration != cargo_configuration:
        raise ValueError("Cargo configuration lookup roots changed during compilation")
    return {"cargo_configuration": {"before": cargo_configuration, "after": after_configuration},
            "artifact": artifact, "binary": identity(content), "serde_json": serde[0],
            "process": receipt, "cargo_artifacts": artifacts}

def validate_current_build_report(profile, producer, bundle, expected_manifest, compiler):
    require(profile in ("default", "native"), "current dependency reader refuses historical profile")
    require(producer["locked_graphs"]["current"] == CURRENT_LOCK and expected_manifest["trillionnium/Cargo.lock"] == CURRENT_LOCK, "current exact serde157 locked graph differs")
    built = producer["build"]
    materialization = producer["source_materialization"]
    expected_manifest_digest = identity(json.dumps(expected_manifest, sort_keys=True,
        separators=(",", ":")).encode())["sha256"]
    if (set(materialization) != {"kind", "independent_reconstruction", "compiled_manifest_sha256"}
            or materialization["kind"] not in {"fresh_independent_snapshot", "verified_readonly_source_cache"}
            or materialization["compiled_manifest_sha256"] != expected_manifest_digest):
        raise ValueError("Producer source materialization differs from independent reconstruction")
    report = read_json(regular(bundle, "stages/compile-" + profile + "/receipt.json"))
    if built["process"] != report or report["exit_code"] != 0 or report["timed_out"]:
        raise ValueError("Producer did not complete an actual successful compilation")
    source_root = Path(producer["compiled_source_root"])
    cargo_home = Path(producer["compiler"]["env"]["CARGO_HOME"])
    expected_configuration = configuration_descriptor(cargo_home, [source_root])
    if built["cargo_configuration"] != {"before": expected_configuration, "after": expected_configuration}:
        raise ValueError("Producer did not bind both actual Cargo configuration observations")
    cargo = Path(producer["compiler"]["env"]["RUSTC"]).with_name("cargo")
    expected_argv = [str(cargo), "test", "--locked", "--manifest-path",
        str(source_root / "trillionnium/Cargo.toml"), "-p", "trnm-pon-node",
        "--lib", "--no-run", "--message-format=json", "-j", "1"]
    if profile == "native":
        expected_argv += ["--all-features"]
    if report["argv"] != expected_argv or report["cwd"] != str(source_root):
        raise ValueError("Actual producer used a different Cargo entry")
    raw_path = regular(bundle, "stages/compile-" + profile + "/stdout.raw")
    err_path = regular(bundle, "stages/compile-" + profile + "/stderr.raw")
    if file_identity(raw_path) != report["stdout"] or file_identity(err_path) != report["stderr"]:
        raise ValueError("Producer raw compilation observation differs")
    events = [json.loads(line, object_pairs_hook=unique)
              for line in raw_path.read_bytes().splitlines() if line.startswith(b"{")]
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
    if not events or events[-1] != {"reason": "build-finished", "success": True}:
        raise ValueError("Actual Cargo completion record missing")
    if artifacts != built["cargo_artifacts"]:
        raise ValueError("Actual compiled dependency graph changed")
    nodes = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
             and row.get("executable") and row["profile"].get("test")]
    serde = [row for row in artifacts if row["target"]["name"] == "serde_json"]
    if len(nodes) != 1 or nodes[0] != built["artifact"] or len(serde) != 1 or serde[0] != built["serde_json"]:
        raise ValueError("Wrong complete Node/serde artifact")
    artifact = nodes[0]
    mode = artifact["profile"]
    if (str(mode["opt_level"]) != "3" or mode["debuginfo"] != 2
            or not mode["debug_assertions"] or not mode["overflow_checks"] or not mode["test"]):
        raise ValueError("Producer relaxed the original Node test profile")
    require_current_serde_artifacts(serde)
    if ("hia-classical-auth-native" in artifact["features"]) != (profile == "native"):
        raise ValueError("Producer selected the wrong actual authentication feature")
    if artifact["target"]["src_path"] != str(source_root / "trillionnium/crates/trnm-pon-node/src/lib.rs"):
        raise ValueError("Producer compiled a different Node source")
    if producer["compiled_source_inputs"] != expected_manifest:
        raise ValueError("Producer compiled source differs from independently reconstructed input")
    for key in ("version", "binary", "cargo", "environment_contract"):
        if producer["compiler"][key] != compiler[key]:
            raise ValueError("Producer actual compiler identity differs")
    version = regular(bundle, "stages/rustc-version/stdout.raw").read_bytes()
    if version.decode() != producer["compiler"]["version"]:
        raise ValueError("Producer compiler observation differs")
    binary = regular(bundle, "node-tests")
    if file_identity(binary) != built["binary"]:
        raise ValueError("Actual produced Node executable changed")
    raw_list = regular(bundle, "stages/" + profile + "-list/stdout.raw")
    listing = read_json(regular(bundle, "stages/" + profile + "-list/receipt.json"))
    if (listing != producer["list_process"] or listing["exit_code"] != 0 or listing["timed_out"]
            or listing["stdout"] != file_identity(raw_list)):
        raise ValueError("Producer test-list observation changed")
    if check_names(profile, raw_list.read_bytes()) != producer["available_test_names"]:
        raise ValueError("Producer actual tests changed")
    return built
