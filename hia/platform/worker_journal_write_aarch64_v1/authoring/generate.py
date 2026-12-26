"""Construct the reviewed ARM atomic-writer object from explicit image inputs."""
import argparse
from pathlib import Path
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1.authoring.generate import exact, generate, sections

REQUEST = b"WJWARM01"
OBJECT_BYTES = 32544
OBJECT_SHA256 = "12e6871709df7ad5e867143479ec286f6e6297ab871695a156dd242b1b04e88c"
FILE_SHA256 = "e025f5aeb68050bddb83111dac27100ea6ddb4f4f33de38c6b07f935e0095ca3"
STDIO_SHA256 = "c34e51f914ff25a39ce102ed56e6fcb3c29bcd0abf940bd101ffc65f6624a3aa"

def emitter(reference, file_image, stdio_image):
    exact(reference, OBJECT_BYTES, OBJECT_SHA256)
    exact(file_image, 12288, FILE_SHA256)
    exact(stdio_image, 12288, STDIO_SHA256)
    table = sections(reference)
    payload = file_image + stdio_image
    windows = []
    for name, offset, size, flags in (
        (".wjf_rx", 0, 8192, 6), (".wjf_rw", 8192, 4096, 3),
        (".wjs_rx", 12288, 8192, 6), (".wjs_rw", 20480, 4096, 3),
    ):
        section = table[name]
        if section[1:3] != (1, flags) or section[5] != size:
            raise ValueError("Complete writer platform section geometry differs")
        windows.append((section[4], offset, size))
    return generate(REQUEST, reference, payload, tuple(windows),
                    "trnm_worker_journal_atomic_write_aarch64_constructor_v1")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path, required=True)
    p.add_argument("--file-image", type=Path, required=True)
    p.add_argument("--stdio-image", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    raw = emitter(a.object.read_bytes(), a.file_image.read_bytes(), a.stdio_image.read_bytes())
    if a.check:
        if a.output.read_bytes() != raw:
            raise ValueError("Complete writer HIA authoring output differs")
    else:
        with a.output.open("xb") as stream:
            stream.write(raw)

if __name__ == "__main__":
    main()
