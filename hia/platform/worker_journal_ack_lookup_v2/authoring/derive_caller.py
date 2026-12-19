"""Checked ABI-only derivation of the frozen ordinary six-call C example."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
SOURCE_SHA256 = "4891930d6ec874617f2ab417fe9fd075584731569f228d6ac9e682e8bb0c85fd"


def derive():
    raw = (ROOT / "hia/platform/worker_journal_ack_lookup/caller.c").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOURCE_SHA256
    text = raw.decode()
    for old, new in (
        ('"worker_journal_ack_lookup.h"', '"worker_journal_ack_lookup_v2.h"'),
        ("int main(int argc, char **argv)", "static int original_public_case(int argc, char **argv)"),
        ("trnm_worker_journal_ack_lookup_owner *owner = NULL;",
         "trnm_worker_journal_ack_lookup_owner_v2 *owner = NULL;\n    trnm_worker_journal_ack_lookup_diagnostic_v2 *failure = NULL;"),
        ("trnm_worker_journal_typed_read_error error;", "uint64_t error[40];"),
        ("error.kind", "error[1]"), ("error.phase", "error[2]"),
        ("&owner, &error)", "&owner, error, &failure) || failure"),
        ("&present, &error)", "&present, error, &failure) || failure"),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    assert text.count("_v1(") == 6
    return text.replace("_v1(", "_v2(").encode()


if __name__ == "__main__":
    (HERE / "original_caller.c").write_bytes(derive())
