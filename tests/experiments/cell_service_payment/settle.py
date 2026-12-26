"""Development-only storage payment observer, linked to unmodified Node."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cell_funding_pipeline"))
import pipeline
from build import AREA, ROOT, library, link, stage
from plan import replace, require, sha


def program():
    base = pipeline.driver()
    require(sha(base) == "61de500eef6d121496b0f890f4983ee9dafa26bf05209e3c341d2c56d5171420", "driver revision")
    src = base.decode().split("fn main() {")[0]
    for first, last in (("fn prepare(", "fn request("), ("fn state(", "fn read_complete("),
                        ("fn fund(", "fn config("), ("fn contract_for(", "fn small_work("),
                        ("fn outcome(", "fn terms(")):
        begin = src.index(first)
        src = src[:begin] + src[src.index(last, begin):]
    src = src.replace("native_cell_version_repair_subject_v3,", "")
    src = src.replace("NativeCellVersionRepairRequestV3,", "")
    src = replace(src, "retain_from_height: 1,", "retain_from_height: 7,", 4)
    src = replace(src, "fund(200)", "fund(price())")
    src = replace(src, "monetary_cap: 200,", "monetary_cap: price(),", 1)
    src = replace(src, "monetary_reservation: 200,", "monetary_reservation: price(),",
                  1)
    src = replace(src, "else { 200 };", "else { price() };")
    src = replace(src, "[200, 200, 200, 400]", "[price(), price(), price(), 400]")
    fixture = (ROOT / AREA.parent / "funding/tests.rs").read_bytes()
    require(sha(fixture) == "4f581072bec5c68c559176f9d9323731e89c5a5a55346a86d0bf4d94174304d3", "signed transaction fixture")
    text = fixture.decode()
    def part(a, b):
        return text[text.index(a):text.index(b, text.index(a) + 1)]
    helpers = part("fn signed(", "fn mine(").replace("&crate::Settings", "&Settings")
    helpers += part("fn balance(", "#[test]").replace(
        "node.state_backend == StateBackend::PermanentAccountGrowthV2", 'backend() == "growth"')
    return (src + "\n" + helpers + "\n").encode() + (HERE / "observe.rs").read_bytes()


def cases():
    for backend in ("authenticated", "growth"):
        for value in (200, 323, 324, 325, 343, 344, 400):
            for width in ((1, 2, 4, 8) if value in (200, 324) else (1, 8)):
                yield backend, value, width, 0
        for value in (200, 400):
            yield backend, value, 8, 10


def case(binary, backend, value, width, gap):
    env = dict(os.environ, TEST_VERSION_END="16", TEST_REPAIR_DEADLINE="14")
    with tempfile.TemporaryDirectory(prefix="store-") as tmp:
        def invoke(step):
            command = [binary, step, backend, str(value), str(width), str(gap)]
            p = subprocess.run(command, cwd=tmp, env=env, capture_output=True, timeout=120)
            require(p.returncode == 0 and not p.stderr, (step, backend, value, width, gap, p.stderr[-700:]))
            return json.loads(p.stdout)

        funding = invoke("fund")
        service = invoke("service")
        last = None if gap else invoke("readback")
        return dict(backend=backend, price=value, width=width, gap=gap,
                    funding=funding, service=service, reopened=last)


def capture(binary, dest, libs):
    dest.mkdir()
    records = {}
    for i, args in enumerate(cases(), 1):
        row = case(binary, *args)
        body = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
        key = f"case-{i:02}.json"
        (dest / key).write_bytes(body)
        records[key] = sha(body)
        print(i, *args, row["service"]["end"], flush=True)
    info = dict(fixture="signed-storage-terms-v1", production=False, network_payments=False,
                generated=sha(program()), binary=sha(binary.read_bytes()), cases=records,
                library={n: meta["sha256"] for n, meta in sorted(libs.items())},
                node_profile=libs["trnm_pon_node"]["profile"],
                config={f: sha((ROOT / "config/pon" / f).read_bytes())
                        for f in ("devnet-v1.json", "ledger-v1.json")})
    (dest / "meta.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")


def main():
    require(len(sys.argv) == 2, "supply a fresh observations path")
    destination = Path(sys.argv[1]).resolve()
    require(not destination.exists(), "new path required")
    with tempfile.TemporaryDirectory(prefix="cell-funds-") as tmp:
        work = Path(tmp) / "clean"
        stage(work)
        libs = library(work, False, True)
        binary = link(work, libs, program(), "price")
        capture(binary, destination, libs)


if __name__ == "__main__":
    main()
