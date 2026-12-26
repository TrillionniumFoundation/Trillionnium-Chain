"""Prepare a deterministic observer synchronization test on a disposable detached checkout."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HEAD = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PREFIX = Path("trillionnium/crates/trnm-pon-node/src/ingress/public_v3")
INPUTS = {
    "request_observation.rs": "7189b674366d156778bfc815371c667c3cd293546a2daae8c9a4b792a7c05d81",
    "request_observation_snapshot_tests.rs": "755238ecceba52fd6b5724d456d54262920d166ee5d519bf06607bca12b0e2e5"
}
NAME = "registry_snapshot_does_not_omit_unrelated_accepted_connections"
HELPER = """
pub(super) fn signal_first_copy(tx: std::sync::mpsc::SyncSender<()>) {
    let mut pending = Some(tx);
    AFTER_ROW_COPY.with(|hook| {
        *hook.borrow_mut() = Some(Box::new(move || {
            if let Some(first) = pending.take() {
                // Send only for the first row, even if more connections arrive.
                let _ = first.send(());
            }
        }));
    });
}
"""
NEW = """        // The observer drops the row before waiting on the task owner.
        // Wait for its thread-local post-copy hook while the task is held.
        let task_guard = cell.task.lock().unwrap();
        let (copied_tx, copied_rx) = std::sync::mpsc::sync_channel(1);
        let reader = observer.clone();
        let snapshot_thread = thread::spawn(move || {
            super::snapshot_lock_tests::signal_first_copy(copied_tx);
            reader.snapshot()
        });
        let reader_entered = copied_rx
            .recv_timeout(std::time::Duration::from_secs(5))
            .is_ok();
        let reader_paused = !snapshot_thread.is_finished();
        let row_available = cell.row.try_lock().is_ok();
"""
CHECKS = """        assert!(reader_paused, "snapshot ended with the task owner held");
        assert!(row_available, "snapshot retained the reactor row");
"""


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def edit(raw):
    text = raw.decode()
    start = text.index("    fn " + NAME + "() {")
    a = text.index("        // Stop the live reader", start)
    b = text.index("        let second = observer.connection();", a)
    c = text.index("        assert!(second_retained,", b)
    need("#[cfg(test)]" in text[:start], "test module")
    need("let reader_entered = loop {" in text[a:b], "original observation")
    return (text[:a] + NEW + text[b:c] + CHECKS + text[c:]).encode()


def candidate(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    need(git("rev-parse", "HEAD") == HEAD and not git("branch", "--show-current"), "detached V10b")
    need(not git("status", "--porcelain"), "clean candidate")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    files = {}
    for name, pin in INPUTS.items():
        p = root / PREFIX / name
        need(p.resolve() == p and p.stat().st_nlink == 1, "independent source")
        raw = p.read_bytes()
        need(sha(raw) == pin, "source hash")
        files[p] = edit(raw) if name == "request_observation.rs" else raw + HELPER.encode()
    return files


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("copy", type=Path)
    p.add_argument("--apply-to-copy", action="store_true")
    args = p.parse_args()
    for path, data in candidate(args.copy.resolve()).items():
        print(path.name, sha(data))
        if args.apply_to_copy:
            path.write_bytes(data)
