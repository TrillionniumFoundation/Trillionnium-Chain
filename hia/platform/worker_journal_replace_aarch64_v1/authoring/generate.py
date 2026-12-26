"""Construct the reviewed ARM snapshot-replacement object from owned images."""
import argparse
from pathlib import Path
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1.authoring.generate import exact, generate, sections

REQUEST = b"WJRCARM1"
OBJECT_BYTES = 74256
OBJECT_SHA256 = "8bfb4708c6f059463c709f021e6c8c31ff9723be9bff30afaaa5afcdef74608d"
READER_SHA256 = "3e295e2881988f1ca8dab60afca139adb7a9406cb5dab523c30b3ca2f0e36e83"
LOCK_SHA256 = "a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28"

def emitter(reference, reader_image, lock_image):
    exact(reference, OBJECT_BYTES, OBJECT_SHA256)
    exact(reader_image, 61440, READER_SHA256)
    exact(lock_image, 20480, LOCK_SHA256)
    if reader_image[49152:] != lock_image[8192:]:
        raise ValueError("Reader and Lock complete qualified File image differs")
    table = sections(reference)
    payload = lock_image[:8192] + reader_image
    windows = []
    for name, offset, size, flags in (
        (".wjl_rx", 0, 8192, 6),
        (".wjr_read_rx", 8192, 57344, 6),
        (".wjr_read_rw", 65536, 4096, 3),
    ):
        section = table[name]
        if section[1:3] != (1, flags) or section[5] != size:
            raise ValueError("Complete replacement platform section geometry differs")
        windows.append((section[4], offset, size))
    return generate(REQUEST, reference, payload, tuple(windows),
                    "trnm_worker_journal_replace_aarch64_constructor_v1")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path, required=True)
    p.add_argument("--reader-image", type=Path, required=True)
    p.add_argument("--lock-image", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    raw = emitter(a.object.read_bytes(), a.reader_image.read_bytes(), a.lock_image.read_bytes())
    if a.check:
        if a.output.read_bytes() != raw:
            raise ValueError("Complete replacement HIA authoring output differs")
    else:
        with a.output.open("xb") as stream:
            stream.write(raw)

if __name__ == "__main__":
    main()
