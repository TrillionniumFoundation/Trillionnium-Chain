"""Fixed HIA read of the same description before the untouched Rust read."""
from hashlib import sha256
from pathlib import Path
import subprocess

from hia.tests import test_sqlite_node_lock_acquire as fixed

PLATFORM = fixed.ROOT / "hia/platform/sqlite_node_init_marker"
SOURCE = PLATFORM / "emit.hepta"
SOURCE_SHA = "adbb22f87b1ac9f36b2e6cafb4cfde6327b46d9b15e664913a86a2fff331b66d"
IMAGE_SHA = "aaeb6c4c9d59aa1e25c06c57865aac0829db98f1dad347bd9c3daac2aaa51ed1"
DRIVER = Path(__file__).with_name("rust_sqlite_node_init_marker.rs")
SELECT = "store::native_ancestry_tests::private_native_original_init_marker_prefix_preserves_original_recovery"
KEY = "TRNM_TEST_NODE_INIT_MARKER_IMAGE"
ANCHOR = b"    Ok(bounded_initialization_marker_bytes(file, expected_len)?)\n"
HOOK = b"""    #[cfg(test)]
    if let Some(native) = native_ancestry_tests::observe_original_marker_prefix(&file, expected_len) {
        let unchanged = bounded_initialization_marker_bytes(file, expected_len)?;
        assert_eq!(native, unchanged);
        return Ok(unchanged);
    }
"""


def prepare(test, directory):
    reference = fixed.reconstruct(directory, PLATFORM)
    test.assertEqual(sha256(reference).hexdigest(), IMAGE_SHA)
    images = fixed.metadata.SqliteNodeMetadata().emit(
        directory, SOURCE, SOURCE_SHA, IMAGE_SHA, bytes.fromhex("3c0000000f050f0b"), 404)
    fixture = directory / "private-marker-sample"
    fixture.write_bytes(b"regular disposable fixture")
    for image in images.values():
        test.assertEqual(image.read_bytes(), reference)
        with fixture.open("rb") as file:
            rejected = subprocess.run([image, "unexpected"], stdin=file, env={},
                                      timeout=4, capture_output=True)
            test.assertEqual((rejected.returncode, rejected.stdout, rejected.stderr), (70, b"", b""))
            test.assertEqual(file.tell(), 0)
    return reference, images


def instrument(body):
    if body.count(ANCHOR) != 1:
        raise ValueError("Original initialization marker read boundary changed")
    overlay = body.replace(ANCHOR, HOOK + ANCHOR)
    if overlay.replace(HOOK, b"") != body:
        raise ValueError("Original initialization marker reader changed")
    return overlay


def verify(test, workspace, binary, images, reference, clean_env):
    for stock, image in images.items():
        args = [binary, "--exact", SELECT, "--nocapture", "--test-threads=1"]
        result = subprocess.run(args, cwd=workspace, env={**clean_env, KEY: str(image)},
                                capture_output=True, timeout=30)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        test_line = f"test {SELECT} ... ".encode()
        rows = [line.removeprefix(test_line) for line in result.stdout.splitlines()]
        actual = [line for line in rows if line.startswith(b"HIA_INIT_MARKER_")]
        prefix = [b"HIA_INIT_MARKER_PREFIX " + str(n).encode() for n in (0, 233, 234, 235, 234)]
        test.assertEqual(actual, prefix + [b"HIA_INIT_MARKER_PROFILE legacy"] +
                         prefix + [b"HIA_INIT_MARKER_PROFILE authenticated"])
        test.assertEqual(image.read_bytes(), reference)
        print(f"Original Node initialization marker {stock}: both original storage profiles", flush=True)
