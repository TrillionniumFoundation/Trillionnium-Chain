"""Two uniform-volume controls on the same Node library.

Generate the secondary caller from the mixed caller, retaining the complete
native observation checks. No Rust project source is written by this module.
"""
from pathlib import Path
import argparse
import json
import subprocess
import tempfile
import time

from run import HERE, ROOT, build, digest, dump, inputs, require, sha

VOLUME_ORDER = ((96, 0), (256, 1), (256, 0), (96, 1))


def caller(here):
    text = (here / "observer.rs").read_text()
    begin = text.index("// For this workload")
    end = text.index("fn main()")
    text = text[:begin] + text[end:]
    begin = text.index("        for offset in 0..6 {")
    end = text.index("            assert!((1..=256)")
    replacement = """        for offset in 0..2 {
            let j = [1, 4][(rotation + offset + h - 1) % 2];
            let first = cursor[j];
            let mut stop = first;
            while stop < entries.len() && entries[stop].at + 6 <= h && stop - first < 256 {
                stop += 1;
            }
            if stop == first || (stop - first < 256 && h < entries[first].at + 6 + j - 1) {
                continue;
            }
"""
    text = text[:begin] + replacement + text[end:]
    replacements = {
        "assert_eq!(args.len(), 3);": """assert_eq!(args.len(), 4);
    let volume = args[3].parse::<usize>().unwrap();
    assert!(matches!(volume, 96 | 256));""",
        "assert!(rotation < 6);": "assert!(rotation < 2);",
        "[1, 2, 4, 8][(h - 1) % 4]": "volume as u64",
    }
    for before, after in replacements.items():
        require(text.count(before) == 1, "mixed caller shape")
        text = text.replace(before, after)
    return text[:text.index("    assert_eq!(entries.len(), 240);")] + """    let n = volume * 64;
    assert_eq!(entries.len(), n);
    assert_eq!(unique.len(), n);
    assert_eq!(cursor, [0, n, 0, 0, n, 0]);
    println!("e,{},{}", cpu() - c0, begin.elapsed().as_nanos());
    let mut ids = Vec::with_capacity(32 * n);
    for entry in &entries {
        assert_eq!(entry.seen[1], entry.at + 6);
        assert!((entry.at + 6..=entry.at + 9).contains(&entry.seen[4]));
        ids.extend_from_slice(&entry.tx);
    }
    let id = hash(b"public-native-confirmation-volume", &[&ids]);
    println!("v,{volume},{n},{}", hex::encode(id));
}
"""


def collect(root, here, out):
    before = inputs(root, here)
    before["volume.py"] = sha(here / "volume.py")
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="trnm-confirmation-volume-") as work:
        tmp = Path(work)
        source = tmp / "source"
        source.mkdir()
        (source / "observer.rs").write_text(caller(here))
        exe, meta = build(root, source, tmp)
        meta["source_sha256"] = before
        meta["caller_sha256"] = sha(source / "observer.rs")
        meta["runs"] = []
        for i, (volume, rotation) in enumerate(VOLUME_ORDER, 1):
            require(sha(exe) == meta["binary_sha256"], "binary changed")
            with tempfile.TemporaryDirectory(dir=tmp) as data:
                start = time.monotonic_ns()
                p = subprocess.run([exe, "legacy", str(rotation), str(volume)], cwd=data,
                                   env={"LANG": "C", "TMPDIR": data, "RAYON_NUM_THREADS": "1"},
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   stdin=subprocess.DEVNULL, timeout=180)
                elapsed = time.monotonic_ns() - start
            if p.returncode or p.stderr:
                (out / f"failed-{i}.log").write_bytes(p.stdout + p.stderr)
                raise RuntimeError(f"volume trial {i} failed")
            require(len(p.stdout) < 50_000, "record size")
            (out / f"run-{i:02}.csv").write_bytes(p.stdout)
            meta["runs"].append(dict(trial=i, owner="legacy", volume=volume, rotation=rotation,
                                     exit=0, stderr_bytes=0, process_wall_ns=elapsed,
                                     stdout_sha256=digest(p.stdout)))
            print(i, volume, rotation, round(elapsed / 1e9, 3), flush=True)
    require(inputs(root, here) | {"volume.py": sha(here / "volume.py")} == before,
            "source changed")
    (out / "receipts.json").write_text(dump(meta))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new local result directory")
    args = parser.parse_args()
    collect(ROOT, HERE, args.out.resolve())
