"""An offline check of the sole C treatment, with a build-time object witness."""
import json
import subprocess
import tempfile
from pathlib import Path
import os

from build_engine import check

SQL_SOURCE = "0c657666d819f261cc4007526ad57e1669de9949df7a8ea847aa284a2bf0ee52"

PROBE = r"""
#include <stdio.h>
extern const char *sqlite3_libversion(void);
extern const char *sqlite3_sourceid(void);
extern const char *sqlite3_compileoption_get(int);
extern int sqlite3_threadsafe(void);
int main(void) {
    puts(sqlite3_libversion());
    puts(sqlite3_sourceid());
    printf("%d\n", sqlite3_threadsafe());
    for (int i = 0; ; i++) {
        const char *value = sqlite3_compileoption_get(i);
        if (value == NULL) break;
        puts(value);
    }
    return 0;
}
"""


def runtime_options(archive, work):
    with tempfile.TemporaryDirectory(dir=work) as t:
        folder = Path(t)
        src = folder / "probe.c"
        src.write_text(PROBE)
        exe = folder / "probe"
        subprocess.run(["/usr/bin/cc", src, archive, "-lm", "-ldl", "-lpthread", "-o", exe],
                       env=dict(os.environ, TMPDIR=t), cwd=folder, check=True)
        result = subprocess.check_output([exe], cwd=folder, text=True).splitlines()
    return dict(version=result[0], source_id=result[1], threadsafe=int(result[2]), options=result[3:])


def native(work, arm, digest):
    folder = work / ("target-" + arm) / "debug"
    archives = list((folder / "build").glob("*/out/*.a"))
    libs = {a.name: a for a in archives}
    check(len(archives) == len(libs) == 4, "native libraries")
    engine = libs.pop("libsqlite3.a")
    linked = list((folder / "deps").glob("liblibsqlite3_sys-*.rlib"))
    check(len(linked) == 1, "one bundled rlib")
    hashes = []
    for archive in (engine, linked[0]):
        names = subprocess.check_output(["ar", "t", archive], text=True).splitlines()
        objects = [n for n in names if n.endswith("-sqlite3.o")]
        check(len(objects) == 1, "one SQLite object")
        hashes.append(digest(subprocess.check_output(["ar", "p", archive, objects[0]])))
    check(hashes[0] == hashes[1], "actual bundled object")
    docs = [json.loads(line) for line in (work / f"build-{arm}.jsonl").read_bytes().splitlines()]
    witness = [r for r in docs if r["reason"] == "build-script-executed" and
               "trnm_sqlite_layout_witness" in r["cfgs"]]
    check(len(witness) == 1, "positive native fence")
    decision = {k: witness[0][k] for k in ("cfgs", "linked_libs", "env")}
    package = [r for r in docs if r["reason"] == "compiler-artifact" and
               r["target"]["name"] == "libsqlite3_sys" and not r["profile"]["test"]]
    check(len(package) == 1 and str(linked[0]) in package[0]["filenames"], "actual Cargo artifact")
    return dict(fence=decision, runtime=runtime_options(engine, work),
                engine=digest(engine.read_bytes()),
                other={name:digest(libs[name].read_bytes()) for name in sorted(libs)},
                archive_object=hashes[0], rlib_object=hashes[1], rlib=digest(linked[0].read_bytes()))


def review(inputs, valid):
    baseline, target = inputs["base"], inputs["opt"]
    for entry in (baseline, target):
        fence = entry["fence"]
        check(fence["cfgs"] == ["trnm_sqlite_layout_witness"] and
              fence["linked_libs"] == ["static=trnm_sqlite_layout_witness"] and
              fence["env"] == [["TRNM_SQLITE3_BUILD_FENCE", "sqlite-3.54.1-normal-native-linux-layout-v4"],
                               ["TRNM_SQLITE3_AMALGAMATION_SHA256", SQL_SOURCE]],
              "original build qualification")
        check(entry["archive_object"] == entry["rlib_object"], "rlib contains exact object")
        check(all(valid(entry[k]) for k in ("engine", "archive_object", "rlib")), "native bytes")
        check(set(entry["other"]) == {"libtrnm_sqlite_layout_witness.a", "libsha256.a", "libsha512.a"}
              and all(valid(v) for v in entry["other"].values()), "all native companions")
    check(all(baseline[k] != target[k] for k in ("archive_object", "engine", "rlib")),
          "distinct generated C objects")
    check(baseline["other"] == target["other"], "unchanged companion archives")
    r = baseline["runtime"]
    check(r == target["runtime"] and r["version"] == "3.54.1" and r["threadsafe"] == 1 and
          "ENABLE_API_ARMOR" in r["options"] and "THREADSAFE=1" in r["options"] and
          len(r["options"]) >= 20, "same runtime options and source")
    return dict(version=r["version"], source=r["source_id"], options=len(r["options"]),
                fence=dict(baseline["fence"]["env"])["TRNM_SQLITE3_BUILD_FENCE"])
