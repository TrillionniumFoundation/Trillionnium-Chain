"""Build a fixed offline version probe in a fresh scratch directory only."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess

from public_consumer import HERE,CHAIN,git_bytes,require
from public_consumer_build import stage


FIXTURE = "trillionnium/crates/trnm-pon-node/tests/grouped_verification_authority_v0.rs"
VECTOR = "formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json"
HASHES = {
    FIXTURE:"4a4445a44e6ec3e918c93c3b50c658ada96919f775c59ea1f571225d0a4df018",
    VECTOR:"12be018a805506efc4f8dc9ba47186f7c95a67565e29d1f611429d6b199e0bc1",
    "trillionnium/crates/trnm-pon-node/src/grouped_verification_authority_v0.rs":
        "4062c0ccf1c98157cf4e2369120de3500aec0caa8500bdf992eafb3a25ba7b02",
    "trillionnium/crates/trnm-pon-node/src/grouped_fresh_admission_v0.rs":
        "1497aad78223415b90f86c0562121acfed8b6263b7995ecc4bb9f50ba294a161",
    "trillionnium/crates/trnm-data-availability/src/cell/version.rs":
        "e0d11e7cddbb670af8411bed97612e738edf9a7c89b161e1ee4cdd9178cda832",
}


def build(root):
    target = root/"target"
    require(root.is_absolute() and not root.resolve().is_relative_to(CHAIN),"use external temporary space")
    for name,expected in HASHES.items():
        raw = git_bytes(CHAIN,"HEAD",name)
        require(sha256(raw).hexdigest()==expected,"changed native source")
        if name==VECTOR:
            (root/"vector.json").write_bytes(raw)
        else:
            require(raw==(root/name).read_bytes(),"staged native source changed")
        if name==FIXTURE:
            # Include only the deterministic material, local development fixture and
            # initial policy constructor. No submission helpers or proof generation.
            helpers = raw[raw.index(b"const NOW:"):raw.index(b"fn submission(")]
            (root/"fixture.rs").write_bytes(helpers)
    sysroot = Path(subprocess.check_output(["rustc","--print","sysroot"],text=True).strip())
    rustc = sysroot/"bin/rustc"
    env = dict(os.environ,RUSTC=str(rustc),LD_LIBRARY_PATH=str(sysroot/"lib"),
               CARGO_TARGET_DIR=str(target),CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",
               PUBLIC_VERSION_FIXTURE=str(root/"fixture.rs"),PUBLIC_VERSION_VECTOR=str(root/"vector.json"))
    subprocess.run([sysroot/"bin/cargo","build","--locked","--manifest-path","trillionnium/Cargo.toml",
                    "-p","trnm-pon-node","--lib","--jobs","1"],cwd=root,env=env,check=True)
    [witness] = (target/"debug/build").glob("trnm-sqlite-io-boundary-*/output")
    require("cargo:rustc-cfg=trnm_sqlite_layout_witness" in witness.read_text(),"missing SQLite layout")
    deps = target/"debug/deps"
    args = [rustc,"--edition","2021","-Dwarnings","-L","dependency="+str(deps)]
    for package in ("hex","tempfile","serde_json","trnm_crypto_primitives",
                    "trnm_protocol","trnm_data_availability","trnm_pon_node"):
        [lib] = deps.glob(f"lib{package}-*.rlib")
        args += ["--extern",package+"="+str(lib)]
    subprocess.run([*args,"-o",root/"version-probe","public_version_probe.rs"],
                   cwd=HERE,env=env,check=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory",type=Path)
    parser.add_argument("--compatibility-basis",type=Path)
    args = parser.parse_args()
    build(stage(args.new_directory,args.compatibility_basis))
