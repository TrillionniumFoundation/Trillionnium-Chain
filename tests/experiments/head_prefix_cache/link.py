"""Compile a standalone SQLite model with already built Rust dependencies."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main(lib, temp, rustix, output):
    if output.exists():
        raise FileExistsError(output)
    if lib.parent != temp.parent or lib.parent != rustix.parent:
        raise ValueError('expected one existing dependency directory')
    flags = ['--edition', '2021', '-C', 'opt-level=1', '-C', 'debug-assertions=yes',
             '-C', 'overflow-checks=yes', '-C', 'debuginfo=0', '-C', 'codegen-units=1',
             '-C', 'strip=symbols']
    src = [ROOT/'experiment.rs', ROOT/'upstream.rs']
    subprocess.run(['rustc', *flags, '-L', f'dependency={lib.parent}', '--extern',
                    f'rusqlite={lib}', '--extern', f'tempfile={temp}', '--extern', f'rustix={rustix}', src[0], '-o', output],
                   check=True)
    print(json.dumps({
        'rustc': subprocess.check_output(['rustc', '--version'], text=True).strip(),
        'flags': flags, 'sha256': {p.name: digest(p) for p in [lib, temp, rustix, *src]},
        'binary_sha256': digest(output),
    }, indent=2))


if __name__=='__main__':
    if len(sys.argv)!=5:
        raise SystemExit("link.py RUSQLITE_RLIB TEMPFILE_RLIB RUSTIX_RLIB NEW_BINARY")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True),
         Path(sys.argv[3]).resolve(strict=True), Path(sys.argv[4]).resolve())
