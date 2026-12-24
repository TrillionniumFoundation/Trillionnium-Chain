"""Copy the frozen normal factory and change only its test entry spelling."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FACTORY = "hia/platform/worker_private_pending_error_bridge/adapter.rs"
TESTS = "hia/platform/worker_private_pending_error_bridge/adapter_tests.rs"
PINS = {
    FACTORY: (12847, "d55def495ed8b034adf5afc10879c0cc0a4010d2aeb37500f5150a1e691d9c25"),
    TESTS: (43220, "1f1c050431b3fbc189156080a4fcce2283b4d56956b2e82f745d315fda33d259"),
}


def checked(name):
    path = ROOT / name
    if path.is_symlink() or path.stat().st_nlink != 1:
        raise ValueError("Frozen factory input is linked: " + name)
    raw = path.read_bytes()
    if (len(raw), sha256(raw).hexdigest()) != PINS[name]:
        raise ValueError("Frozen factory input changed: " + name)
    return raw


def normal_module(project):
    destination = Path(project) / "copies"
    package = destination / "worker_private_pending_error_bridge"
    package.mkdir(parents=True)
    factory, tests = checked(FACTORY), checked(TESTS)
    old, new = b".prepare_automatic(", b".prepare_automatic_v5("
    if tests.count(old) != 1 or new in tests:
        raise ValueError("Frozen tests no longer have the one reviewed entry call")
    derived = tests.replace(old, new, 1)
    factory_path, tests_path = package / "adapter.rs", package / "adapter_tests.rs"
    factory_path.write_bytes(factory)
    tests_path.write_bytes(derived)
    serde = destination / "worker_private_automatic_submission_v2"
    serde.mkdir()
    copied = [factory_path, tests_path]
    for name in ("serde_error.rs", "serde_error_tests.rs"):
        source = HERE.parent / "worker_private_automatic_submission_v2" / name
        target = serde / name
        target.write_bytes(source.read_bytes())
        copied.append(target)
    proof = {"frozen_factory": {"bytes": len(factory), "sha256": sha256(factory).hexdigest()},
             "frozen_test_source": {"bytes": len(tests), "sha256": sha256(tests).hexdigest()},
             "derived_tests": {"bytes": len(derived), "sha256": sha256(derived).hexdigest()},
             "reviewed_test_entry_substitutions": 1,
             "original_test_source_modified": False, "factory_bytes_modified": False,
             "old_entry": old.decode(), "new_entry": new.decode(),
             "original_business_functions_modified": False}
    return factory_path, proof, copied
