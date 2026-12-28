"""Add the opt-in Linux pen replay target to a fresh private projection."""
import argparse
import json
import os
from pathlib import Path
import tempfile

import stage

LOADER_SHA = "3cefcb09577644c478134de35900db6a9030b2da1b0513a17fa40a4674d14c69"
PROFILE = Path(stage.PROFILES[1]) / "Cargo.toml"
TESTS = Path(stage.PROFILES[0]) / "tests"
TARGET = '''
[[test]]
name = "native_pen"
path = "../hepta-selected-cell-source-v1/tests/pen_replay/main.rs"
'''


def change(text, old, new):
    stage.need(text.count(old) == 1, "unexpected fixture layout")
    return text.replace(old, new)


def common(text):
    # Work only on a separate copy of the fixed 264-file projection.
    text = text[:text.index("pub fn sealed_output(")]
    text = text[:text.rindex('#[cfg(target_os = "linux")]')].rstrip() + "\n"
    if "// A fixed two-float development fixture." in text:
        text = text[:text.index("// A fixed two-float development fixture.")].rstrip() + "\n"
    i = text.index("impl Cells {")
    j = text.index("        let directory = tempfile::tempdir().unwrap();", i)
    text = text[:i] + """impl Cells {
    pub fn from_pen(large_auxiliary:bool,environment_variant:u8,native:&[u8;10664])->Self{
""" + text[j:]
    i = text.index('        let header = br#')
    j = text.index('        let mut files', i)
    text = text[:i] + """        let header = crate::PEN_HEADER;
        let mut weights = (header.len() as u64).to_le_bytes().to_vec();
        weights.extend_from_slice(header);
        weights.extend_from_slice(&native[8..8704]);
""" + text[j:]
    text = change(text, "(1..8).collect()", "(1..9).collect()")
    text = change(text, "bindings().len(), 9", "bindings().len(), 10")
    anchor = "        let model_closure = CellReleaseClosureV1::new"
    text = change(text, anchor, """        let head = crate::HEAD_HEADER;
        let mut update = (head.len()as u64).to_le_bytes().to_vec();
        update.extend_from_slice(head);
        update.extend_from_slice(&native[8704..]);
        let policy = crate::tail_v1::descriptor(Digest32::of_bytes(native).into_array());
        update.extend_from_slice(&policy);
        files.push(insert_file(&store,&mut manifests,&ctx,&update,
                               "zz-head.safetensors",CellFileRoleV1::Adapter,vec![]));
""" + anchor)
    return change(text, "CellFileRoleV1::Base,\n                CellFileRoleV1::Configuration,",
                  "CellFileRoleV1::Base,\n                CellFileRoleV1::Adapter,\n"
                  "                CellFileRoleV1::Configuration,")


def withdrawal(text):
    start = text.index("fn withdraw_and_reopen(")
    # Keep the original fixture's local imports and transaction logic.
    imports = text[text.index("use codex_hepta_learning_artifacts::"):text.index("#[test]")]
    imports = change(imports, "use codex_hepta_types::{Digest32, StableId};",
                     "use codex_hepta_types::StableId;")
    imports = change(imports, "use common::{Cells, HeptaFixture, now};", "")
    imports = change(imports,
                     "use trnm_hepta_selected_cell_source_v1::SelectedCellSourceErrorV1;", "")
    text = change(text[start:], "    cells: &Cells,", "    store: &CellStoreV1,")
    stage.need("source.verify_complete(&cells.store)" in text, "withdrawal checks")
    text = text.replace("source.verify_complete(&cells.store)", "source.verify_complete(store)")
    text = change(text, "previous: Option<&common::Published>", "previous: &[common::Published]")
    text = text.replace("previous.into_iter().chain", "previous.iter().chain")
    text = change(text, "    let readback_before", imports + "    let readback_before")
    text = change(text, "    let receipt = service",
                  "    assert_eq!(head.witness.generation.get(), 5);\n    let receipt = service")
    text = change(text, "    drop(service);",
                  "    drop(service);\n    reopen::observe(directory.path(), &config.owner_trust, &head);")
    stage.need(text.rstrip().endswith("}"), "unexpected withdrawal helper")
    return text.rstrip()[:-1] + """    assert_eq!(previous.len(), 3);
    println!("REVOCATION count=4 generation=5");
}
"""


def project(base, donor, loader, calibration, meter, dest):
    stage.need(not dest.exists() and not dest.is_symlink(), "fresh private output required")
    code = loader.read_bytes()
    stage.need(stage.digest(code) == LOADER_SHA, "unexpected local loader")
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        root = Path(scratch) / "input"
        result = stage.stage(base, donor, root)
        tests = root / TESTS
        folder = tests / "pen_replay"
        folder.mkdir(mode=0o700)
        content = {
            "common.rs": common((tests / "common/mod.rs").read_text("utf8")).encode(),
            "revoke.rs": withdrawal((tests / "durable_revocation.rs").read_text("utf8")).encode(),
            "main.rs": (stage.HERE / "pen_replay.rs").read_bytes(),
            "frozen.rs": code,
            "observe.py": (stage.HERE / "observe.py").read_bytes(),
            "observe.rs": (stage.HERE / "observe.rs").read_bytes(),
            "meter.py": (stage.HERE / "meter.py").read_bytes(),
            "meter.rs": (stage.HERE / "meter.rs").read_bytes(),
            "reopen.rs": (stage.HERE / "reopen.rs").read_bytes(),
            "selection.rs": (stage.HERE / "selection.rs").read_bytes(),
            "inflight.rs": (stage.HERE / "inflight.rs").read_bytes(),
        }
        for name, pin in [("tail_v1.rs", "1e3e97af30a5493dd9bd5950b81834cec2562147ac2677942fe64c1b5965c88d"),
                          ("tail_v1_tests.rs", "51e78f2d89821e298ee4d56db2af195c9d1158bf382c24d0c0e5a46036c18671")]:
            data = (calibration / name).read_bytes()
            stage.need(stage.digest(data) == pin, "unexpected local calibration module")
            content[name] = data
        for name, pin in [
            ("cell_transition.py", "0d51f2d60c17ca30c309706636dc72fcc36053d37583a3aea79a3c8bbcb4b5fc"),
            ("history_store.py", "f278cbee5a111a158eedd9f24a8c44305853839b40b768fd5c5f2896d5054fc5"),
            ("receipt_store.py", "f9ff3a2dd89763fbdbf17faea422b3829b17291185a090f19b83782af928edf4"),
        ]:
            data = (meter / name).read_bytes()
            stage.need(stage.digest(data) == pin, "unexpected local meter dependency")
            content[name] = data
        for name, pin in [
            ("formal/pon-nakamoto-v1/contract_wire.py", "cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6"),
            ("formal/pon-nakamoto-v1/inference_receipt.py", "25eb9504d99f3e555c7d7adad8e7f6d5b2ad160b19b8576035d18b521c64bd76"),
            ("config/pon/ledger-v1.json", "6755e36aab0ab9f4743da331a8dcd3374d657ff80f027ecf28db922e6d5ea39a"),
            ("config/pon/work-profile-v1.json", "03f7537b2fc3fa0c2f7036dd73d7088ba1ce50eafe6f2c907087d30385320880"),
            ("config/pon/model-family-v1.json", "30b250db074e7fbb5776c1474371258a6110cc1742e0e9970232a799ab790ca1"),
            ("config/pon/devnet-v1.json", "4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4"),
        ]:
            data = (stage.HERE.parents[2] / name).read_bytes()
            stage.need(stage.digest(data) == pin, "unexpected development reference")
            content["reference/" + name] = data
        manifest = root / PROFILE
        before = manifest.read_bytes()
        for name, data in content.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            with (folder / name).open("xb") as f:
                f.write(data)
            stage.need((folder / name).read_bytes() == data, "target readback")
        with manifest.open("ab") as f:
            f.write(TARGET.encode())
        stage.need(manifest.read_bytes() == before + TARGET.encode(), "manifest readback")
        files = stage.inventory(root)
        stage.need(len(files) == 286, "unexpected file count")
        result.update(replay_files=len(files), replay_sha256=stage.identity(files))
        dest.mkdir(mode=0o700)
        root.replace(dest)
    return result


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "donor", "loader", "calibration", "meter", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    print(json.dumps(project(args.base, args.donor, args.loader, args.calibration, args.meter, args.output), sort_keys=True))
