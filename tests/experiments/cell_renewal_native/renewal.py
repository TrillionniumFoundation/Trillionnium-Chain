"""Two contiguous, separately funded synthetic versions on one ordinary development Node."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cell_service_payment"))
import settle
from build import ROOT, library, link, require, sha, stage


def once(text, old, new):
    require(text.count(old) == 1, "caller revision")
    return text.replace(old, new)


def program():
    prior = settle.program()
    require(sha(prior) == "e3bd7dc7d710442dc9bff6b9ef3a41574187a6d4958d17ecaa6df0ffac5565d4",
            "one-term driver")
    text = prior.decode().split("fn main() {")[0]
    for begin, end in (("fn request(", "fn read_complete("), ("fn record(", "fn signed(")):
        left = text.index(begin)
        text = text[:left] + text[text.index(end, left):]
    # Both generations use the original test material constructor. Give the
    # second synthetic release distinct bytes and advance its model generation.
    text = once(text, "fn version_material(directory: &Path)",
                "fn version_material(directory: &Path, term: u8)")
    text = once(text, "vec![17 + index;", "vec![17 + index + 40 * term;")
    text = once(text, "base.context().clone(),\n        2,",
                "base.context().clone(),\n        2 + u64::from(term),")
    text = once(text, "vec![byte;",
                "vec![byte + 40 * u8::from(c.retain_from_height == 16);")
    return text.encode() + (HERE/"renew.rs").read_bytes()


def case(binary, backend, width):
    env = dict(os.environ, TEST_VERSION_END="16", TEST_REPAIR_DEADLINE="14")
    with tempfile.TemporaryDirectory(prefix="two-terms-") as work:
        def observe(mode):
            p = subprocess.run([binary, mode, backend, "324", str(width)], cwd=work, env=env,
                               capture_output=True, timeout=240)
            require(p.returncode == 0 and not p.stderr, (mode, backend, width, p.stderr[-1000:]))
            return json.loads(p.stdout)
        return dict(backend=backend, width=width, service=observe("serve"), reopened=observe("reopen"))


def capture(binary, libs, dest):
    dest.mkdir()
    records = {}
    for backend in ("authenticated", "growth"):
        for width in (1, 2, 4, 8):
            row = case(binary, backend, width)
            name = f"{backend}-{width}.json"
            raw = (json.dumps(row, separators=(",", ":"), sort_keys=True)+"\n").encode()
            (dest/name).write_bytes(raw)
            records[name] = sha(raw)
            print(name, len(raw), row["reopened"]["balances"], flush=True)
    profiles = {k: {field: v[field] for field in ("features", "profile", "sha256")}
                for k, v in libs.items()}
    meta = dict(schema=1, production=False, external_payments=False, generated=sha(program()),
                records=records, binary=sha(binary.read_bytes()), libraries=profiles,
                config={f: sha((ROOT/"config/pon"/f).read_bytes())
                        for f in ("devnet-v1.json", "ledger-v1.json")})
    (dest/"meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    require(len(sys.argv) == 2, "one new output folder")
    destination = Path(sys.argv[1]).resolve()
    require(not destination.exists(), "choose an unused folder")
    with tempfile.TemporaryDirectory(prefix="renewal-build-") as tmp:
        work = Path(tmp)/"clean"
        stage(work)
        libraries = library(work, False, True)
        caller = link(work, libraries, program(), "renewal")
        capture(caller, libraries, destination)
