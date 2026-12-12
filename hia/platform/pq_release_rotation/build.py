"""Compose new actual HIA rotation with the unchanged qualified native owners."""
from pathlib import Path
import argparse
import json
import os
import shutil
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from hia.platform.pq_tuf_owner.build import Build as BoundBuild, PQ_OBJECTS
from hia.platform.pq_release_transition import contract as transition_contract
from hia.platform.pq_release_transition.build import require_initial_receipt
from hia.platform.pq_release_owner.build import require_owner_addressing
from hia.platform.pq_auth.build_owned import identity
from hia.tools import ml_dsa_original


def require_transition_receipt(directory):
    directory = Path(directory)
    report = json.loads((directory / "build.json").read_text())
    assert report["status"] == "PASS"
    assert report["source_before"] == report["source_after"]
    assert report["final_image"] == transition_contract.IMAGE
    assert report["emitted_object"] == report["reference_object"] == transition_contract.OBJECT
    assert identity(directory / "pq-release-transition.so") == transition_contract.IMAGE
    expected = json.loads((ROOT / "hia/platform/pq_release_transition/owned_exports.json").read_text())
    assert report["exports"] == sorted(expected["exports"])
    assert [row["name"] for row in report["builds"]] == ["transition-emitter"]
    assert [row["name"] for row in report["stages"]] == [
        "preflight", "check-owner-authoring", "emit-transition", "independent-reference",
        "inspect-transition", "inspect-relocations", "link-owned", "public-symbols", "dynamic-dependencies"]
    assert len(report["native_invocations"]) == 4
    for row in report["builds"]:
        assert row["receipt"]["compiler_sha256"] == os.environ["HIA_NATIVE_COMPILER_SHA256"]
        assert row["receipt"]["claims"]["fallback_used"] is False
        assert row["receipt"]["claims"]["python_emitter_used"] is False
    for row in report["native_invocations"] + report["stages"]:
        assert row["exit_code"] == 0 and row["timed_out"] is False
    for name, expected in report["source_before"].items():
        assert identity(ROOT / name) == expected
        assert identity(directory / "inputs" / name) == expected
    for name, expected in report["artifacts"].items():
        assert identity(directory / name) == expected
    require_initial_receipt(directory / "initial-dependency")
    transition_contract.require_source_pins()
    return report


class Build(BoundBuild):
    def __init__(self, output, pq_build, transition_build):
        super().__init__(output, pq_build)
        self.transition_build = Path(transition_build).absolute()
        self.report.update(schema="trnm.pq-release-rotation-build.v1",
                           same_process_tuf_owner=False, release_root_rotation_owner=True,
                           release_event_recovery_owner=True, complete_release_authority=False)

    def run(self):
        try:
            for name in ("scripts/project-preflight.sh", "trillionnium/Cargo.toml",
                         *ml_dsa_original.boundary_inputs(ROOT)):
                self.capture(ROOT / name)
            self.stage("preflight", ml_dsa_original.PREFLIGHT_COMMAND)
            for path in sorted(HERE.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    self.capture(path)
            for name in ("hia/platform/pq_tuf_owner/build.py",
                         "hia/platform/pq_release_owner/build.py", "hia/platform/pq_release_owner/contract.py",
                         "hia/platform/pq_release_transition/build.py", "hia/platform/pq_release_transition/contract.py",
                         "hia/platform/model_state_owner/authoring/structured_ssa.py",
                         "hia/platform/pq_auth/build_owned.py", "hia/platform/pq_auth/qualification/contract.py",
                         "hia/tools/ml_dsa_original.py", "hia/tools/toolchain.py", "hia/toolchain.lock.json",
                         "hia/qualification/compiler-binding.json",
                         "trillionnium/crates/trnm-release-bundle/src/pq_release.rs"):
                self.capture(ROOT / name)
            self.platform = {}
            for name in ("ld", "objcopy", "objdump", "nm", "as", "readelf"):
                path = Path("/usr/bin", name).resolve(strict=True)
                self.platform[name] = str(path)
                self.report["platform_tools"][name] = {"path": str(path), **identity(path)}
            self.bind_pq()
            transition = require_transition_receipt(self.transition_build)
            shutil.copytree(self.transition_build, self.output / "transition-dependency")
            assert require_transition_receipt(self.output / "transition-dependency") == transition
            for name in transition["source_before"]:
                self.capture(ROOT / name)
            self.report["transition_dependency"] = identity(self.transition_build / "build.json")
            self.stage("check-owner-authoring", [sys.executable, "-I", "-S", "-B",
                HERE / "authoring/generate_owner.py", "--check", "--receipt", self.output / "owner-authoring.json"])
            self.native_unit("rotation-emitter", HERE / "owned_emitter.hepta", None)
            emitted = self.output / "rotation-owned.o"
            request = {"image": str(self.output / "rotation-emitter.so"),
                       "sha256": identity(self.output / "rotation-emitter.so")["sha256"], "output": str(emitted)}
            observed = json.loads(self.stage("emit-rotation", [sys.executable, "-I", "-S", "-B",
                HERE / "emit_owned.py"], json.dumps(request).encode()))
            assert observed["status"] == "PASS" and observed["host_compiler_modules_loaded"] == []
            assert identity(emitted) == {"bytes": observed["object_bytes"], "sha256": observed["object_sha256"]}
            reference = self.output / "rotation-reference.o"
            self.stage("independent-reference", [self.platform["as"], "--64", HERE / "owner_linux_x64.S", "-o", reference])
            assert emitted.read_bytes() == reference.read_bytes()
            assert identity(emitted)["sha256"] == json.loads((self.output / "owner-authoring.json").read_text())["owner_object_sha256"]
            disassembly = self.stage("inspect-rotation", [self.platform["objdump"], "-dr", "-Mintel", emitted]).decode()
            require_owner_addressing(disassembly)
            self.stage("inspect-relocations", [self.platform["readelf"], "-rW", emitted])
            final = self.output / "pq-release-rotation.so"
            dependency = self.output / "transition-dependency"
            initial = dependency / "initial-dependency"
            self.stage("link-owned", [self.platform["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs",
                "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "-Bsymbolic-functions", "--version-script=" + str(HERE / "owned.map"), emitted,
                dependency / "transition-owned.o", initial / "release-owned.o",
                initial / "sha256-private.o", initial / "sha512-private.o",
                *[self.output / "pq-dependency" / name for name in PQ_OBJECTS], "-lc", "-o", final])
            symbols = self.stage("public-symbols", [self.platform["nm"], "-D", "--defined-only", final]).decode().splitlines()
            actual = sorted(row.split()[-1] for row in symbols if row.strip())
            expected = sorted(json.loads((HERE / "owned_exports.json").read_text())["exports"])
            assert actual == expected and len(actual) == len(set(actual))
            dynamic = self.stage("dynamic-dependencies", [self.platform["readelf"], "-dW", final]).decode()
            needed = [row for row in dynamic.splitlines() if "(NEEDED)" in row]
            assert len(needed) == 1 and "[libc.so.6]" in needed[0]
            after = {name: identity(ROOT / name) for name in self.sources}
            assert after == self.sources
            for row in self.report["platform_tools"].values():
                assert identity(Path(row["path"])) == {key: row[key] for key in ("bytes", "sha256")}
            self.report.update(status="PASS", source_after=after, exports=actual,
                emitted_object=identity(emitted), reference_object=identity(reference), final_image=identity(final), needed=needed,
                artifacts={p.relative_to(self.output).as_posix(): identity(p)
                    for p in self.output.rglob("*") if p.is_file() and p.suffix in (".o", ".so", ".hepta")})
            return self.report
        except BaseException:
            self.report["traceback"] = traceback.format_exc()
            raise
        finally:
            self.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "pq-build", "transition-build"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = Build(args.output, args.pq_build, args.transition_build).run()
    print(json.dumps({key: result[key] for key in ("status", "final_image", "seconds")}))
