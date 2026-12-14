"""Derive the complete static v6 observer from the frozen facade qualification.

Every splice has one explicit anchor. The original function extraction, history
matrix, process boundary, comparison, and actual poisoned-guard observation stay
unchanged. Only product linkage, final-image checks, and evidence binding differ.
"""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = HERE.parent / "worker_private_submission_facade_v6/qualify.py"
FROZEN_SHA256 = "79ee5597ef9ac3486cff4d8cbe96c8483a9656f1587d9a195dad0f6366afffdb"
SCHEMA = "trnm.worker-private-submission-static-qualification.v6"


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Static v6 qualification anchor is not unique: " + repr(old))
    return source.replace(old, new, 1)


STATIC_HELPERS = '''def static_link_args(output, archive):
    return ["-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",
            "-C", "link-arg=-Wl,--whole-archive," + str(archive) + ",--no-whole-archive",
            "-C", "link-arg=-Wl,--no-gc-sections",
            "-C", "link-arg=-Wl,-T," + str(archive.parent / "owner_sections.ld"),
            "-C", "link-arg=-Wl,-z,noexecstack,-z,relro,-z,now",
            "-C", "link-arg=-Wl,-rpath," + str(output)]


def validate_needed(needed):
    fixture = "libtrnm_continuation_fixture.so"
    runtime = {"libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2", "libm.so.6"}
    require(len(needed) == len(set(needed)) and needed.count(fixture) == 1
            and {"libc.so.6", "libgcc_s.so.1"} <= set(needed)
            and set(needed) <= runtime | {fixture},
            "Static observer has an undeclared dependency or no exact clock fixture")
    return tuple(needed)


def dynamic_names(path, tag):
    _, sections, _, string = build.elf(Path(path).read_bytes())
    return [string(sections[".dynstr"]["data"], value)
            for current, value in struct.iter_unpack("<QQ", sections[".dynamic"]["data"])
            if current == tag]


def inspect_static_observer(executable, archive, fixture):
    directory = archive.parent
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    require(manifest["status"] == "PASS" and len(manifest["members"]) == 19
            and len(manifest["member_order"]) == 19 and len(set(manifest["public"])) == 23
            and manifest["public"] == list(build.PUBLIC)
            and len(manifest["genuine_hia_objects"]) == 11,
            "Static qualification requires the complete 19/23/11 product")
    dynamic = directory / "native/libtrnm_worker_private_manual_continuation_v4.so"
    require(identity(dynamic) == manifest["dynamic_reference"], "Dynamic construction reference changed")
    require(fixture.name == "libtrnm_continuation_fixture.so"
            and dynamic_names(fixture, 14) == [fixture.name]
            and set(dynamic_names(fixture, 1)) <= {"libc.so.6", "ld-linux-x86-64.so.2"},
            "Qualification fixture has an unexpected SONAME or dependency")
    needed = validate_needed(dynamic_names(executable, 1))
    inspection = build.inspect_consumer(executable, directory, expected_needed=needed,
                                        expected_runpaths=(str(fixture.parent),))
    require(len(inspection["public"]) == 23 and len(inspection["genuine_hia_text"]) == 11
            and inspection["native_private_dso_loaded"] is False,
            "Complete static observer image was not inspected")
    return {**inspection, "static_manifest": identity(directory / "static-owner.json"),
            "archive": identity(archive), "archive_members": 19, "qualification_fixture": identity(fixture),
            "host_dependencies_independently_restricted": True,
            "dynamic_reference_linked": False}


'''


def replacements():
    return (
        ("description",
         '"""Qualify all three complete safe entries against unchanged original functions."""',
         '"""Qualify the nineteen-object static owner through all three complete safe entries."""'),
        ("struct-import", "import stat\n", "import stat\nimport struct\n"),
        ("static-product-and-frozen-composition",
         "from . import build, compose\n\nHERE, ROOT = build.HERE, build.ROOT\n",
         "from hia.platform.worker_private_submission_facade_v6 import compose\n"
         "from . import build, derive\n\nHERE, ROOT = compose.HERE, build.ROOT\n"),
        ("static-image-helpers",
         "def poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture):\n",
         STATIC_HELPERS + "def poison_allocator_control(output, project, modules, exact, compiler, cargo, target, environment, library, fixture):\n"),
        ("poison-static-link",
         '        "-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",\n'
         '        "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_manual_continuation_v4",\n'
         '        "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],\n',
         '        *static_link_args(output, library)],\n'),
        ("poison-final-image",
         '    shutil.copy2(target / "release/poison_guard_observer", executable)\n',
         '    shutil.copy2(target / "release/poison_guard_observer", executable)\n'
         '    inspection = inspect_static_observer(executable, library, fixture)\n'
         '    save(output / "static-poison-observer-inspection.json", inspection)\n'),
        ("poison-final-interval",
         '    save(output / "poison-allocation-observation.json", result)\n',
         '    require(inspect_static_observer(executable, library, fixture) == inspection,\n'
         '            "Static poison observer changed during the actual guard observation")\n'
         '    result["static_inspection"] = inspection\n'
         '    save(output / "poison-allocation-observation.json", result)\n'),
        ("qualification-namespace", '"trnm.worker-private-submission-facade-qualification.v6"',
         '"' + SCHEMA + '"'),
        ("qualification-scope",
         '"scope": "Three complete safe entry points retaining original owned results and one real custodian",\n',
         '"scope": "Three complete safe entries, one actual Rust custodian, and nineteen static native objects",\n'
         '             "native_private_shared_object_linked": False, "static_native_objects": 19,\n'),
        ("derivation-self-check",
         '    try:\n        command(output, "preflight", ["bash", "scripts/project-preflight.sh", "--audit"])\n',
         '    try:\n        derivation = derive.verify()\n'
         '        save(output / "qualifier-derivation.json", derivation)\n'
         '        command(output, "preflight", ["bash", "scripts/project-preflight.sh", "--audit"])\n'),
        ("complete-observer-static-link",
         '            "-L", "native=" + str(output), "-l", "dylib=trnm_continuation_fixture",\n'
         '            "-L", "native=" + str(library.parent), "-l", "dylib=trnm_worker_private_manual_continuation_v4",\n'
         '            "-C", "link-arg=-Wl,-rpath," + str(output), "-C", "link-arg=-Wl,-rpath," + str(library.parent)],\n',
         '            *static_link_args(output, library)],\n'),
        ("complete-observer-final-image",
         '        shutil.copy2(target / "release/continuation_observer", executable)\n',
         '        shutil.copy2(target / "release/continuation_observer", executable)\n'
         '        inspection = inspect_static_observer(executable, library, fixture)\n'
         '        save(output / "static-observer-inspection.json", inspection)\n'),
        ("static-artifact-interval",
         '        artifacts = {str(path): identity(path) for path in (library, executable, fixture, compiler, cargo, cc, cxx)}\n',
         '        artifacts = {str(path): identity(path) for path in (library, executable, fixture, compiler, cargo, cc, cxx,\n'
         '            library.parent / "static-owner.json", library.parent / "owner_sections.ld",\n'
         '            library.parent / "native/libtrnm_worker_private_manual_continuation_v4.so",\n'
         '            *(library.parent / "objects" / name for name in native["member_order"]))}\n'),
        ("complete-observer-final-interval-and-roster",
         '        require(sources() == before, "Qualification source changed")\n',
         '        require(sources() == before, "Qualification source changed")\n'
         '        require(inspect_static_observer(executable, library, fixture) == inspection,\n'
         '                "Static observer changed during the full original-function matrix")\n'
         '        require(len(histories) == 68 and sum(len(pair["original"]) for pair in histories.values()) == 77\n'
         '                and len(ownership) == 3, "Frozen complete qualification coverage changed")\n'),
        ("static-result-binding",
         '            "histories": histories, "comparisons": comparisons, "native": native["artifact"],\n'
         '            "native_inspection": native["inspection"], "original": original_proof["artifact"],\n',
         '            "histories": histories, "comparisons": comparisons, "native": native["archive"],\n'
         '            "native_inspection": inspection, "original": original_proof["artifact"],\n'
         '            "static_manifest": identity(library.parent / "static-owner.json"),\n'
         '            "qualifier_derivation": derivation, "public_entries": 23, "genuine_hia_bodies": 11,\n'),
    )


def qualifier(raw=None):
    raw = FROZEN.read_bytes() if raw is None else raw
    if sha256(raw).hexdigest() != FROZEN_SHA256:
        raise ValueError("Frozen facade qualification changed")
    source = raw.decode()
    for _, old, new in replacements():
        source = once(source, old, new)
    return source.encode()


def verify():
    expected = qualifier()
    actual = (HERE / "qualify.py").read_bytes()
    if actual != expected:
        raise ValueError("Static v6 qualification differs from its exact derivation")
    return {"schema": "trnm.worker-private-submission-static-derivation.v6",
            "original": {"path": FROZEN.relative_to(HERE.parents[2]).as_posix(),
                         "sha256": FROZEN_SHA256, "bytes": FROZEN.stat().st_size},
            "derived": {"sha256": sha256(actual).hexdigest(), "bytes": len(actual)},
            "qualification_schema": SCHEMA,
            "anchors": [{"name": name, "old_sha256": sha256(old.encode()).hexdigest(),
                         "new_sha256": sha256(new.encode()).hexdigest(), "occurrences": 1}
                        for name, old, new in replacements()],
            "original_functions_changed": False, "history_matrix_changed": False,
            "actual_poison_guard_observation_changed": False,
            "frozen_sixteen_object_package_changed": False}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        verify()
    else:
        with (HERE / "qualify.py").open("xb") as stream:
            stream.write(qualifier())
