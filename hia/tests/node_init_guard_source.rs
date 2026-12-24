#[cfg(feature = "hia-node-init-io-native")]
fn initialization_guard_result(
    observed: trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation<'_>,
) -> Result<()> {
    use trnm_sqlite_io_boundary::node_init_guard_validation::{classify, GuardVerdict};
    match classify(observed)? {
        GuardVerdict::Accepted => Ok(()),
        GuardVerdict::Workers => ensure(false, "WORKERS"),
        GuardVerdict::Namespace => ensure(false, "NAMESPACE"),
        GuardVerdict::NamespaceNotEmpty => ensure(false, "NAMESPACE_NOT_EMPTY"),
        GuardVerdict::NamespaceChanged => ensure(false, "NAMESPACE_CHANGED"),
    }
}

fn initialization_workers(workers: usize, ordinary: bool) -> Result<()> {
    #[cfg(feature = "hia-node-init-io-native")]
    if ordinary {
        use trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation;
        return initialization_guard_result(GuardObservation::Workers { count: workers });
    }
    #[cfg(not(feature = "hia-node-init-io-native"))]
    let _ = ordinary;
    ensure([1, 2, 4, 8].contains(&workers), "WORKERS")
}

fn initialization_directory(directory: bool, symlink: bool, ordinary: bool) -> Result<()> {
    #[cfg(feature = "hia-node-init-io-native")]
    if ordinary {
        use trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation;
        return initialization_guard_result(GuardObservation::Directory { directory, symlink });
    }
    #[cfg(not(feature = "hia-node-init-io-native"))]
    let _ = ordinary;
    ensure(directory && !symlink, "NAMESPACE")
}

fn initialization_entry(name: &std::ffi::OsStr, required: bool, ordinary: bool) -> Result<()> {
    #[cfg(feature = "hia-node-init-io-native")]
    if ordinary {
        use std::os::unix::ffi::OsStrExt;
        use trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation;
        return initialization_guard_result(GuardObservation::Entry {
            name: name.as_bytes(),
            owner_marker_required: required,
        });
    }
    #[cfg(not(feature = "hia-node-init-io-native"))]
    let _ = ordinary;
    ensure(
        name == "owner.lock" || (required && name == "owner-task-policy.required"),
        "NAMESPACE_NOT_EMPTY",
    )
}

fn initialization_inode(previous: (u64, u64), current: (u64, u64), ordinary: bool) -> Result<()> {
    #[cfg(feature = "hia-node-init-io-native")]
    if ordinary {
        use trnm_sqlite_io_boundary::node_init_guard_validation::GuardObservation;
        return initialization_guard_result(GuardObservation::Inode { previous, current });
    }
    #[cfg(not(feature = "hia-node-init-io-native"))]
    let _ = ordinary;
    ensure(previous == current, "NAMESPACE_CHANGED")
}
