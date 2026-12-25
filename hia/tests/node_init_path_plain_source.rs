fn plain(path: &Path) -> Result<()> {
    match fs::symlink_metadata(path) {
        Ok(m) => ensure(
            m.is_file() && !m.file_type().is_symlink() && m.nlink() == 1,
            "NAMESPACE",
        ),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(()),
        Err(e) => Err(e.into()),
    }
}

#[cfg(not(feature = "hia-node-init-io-native"))]
fn initialization_plain(path: &Path, _ordinary: bool) -> Result<()> {
    plain(path)
}
#[cfg(feature = "hia-node-init-io-native")]
fn initialization_plain(path: &Path, ordinary: bool) -> Result<()> {
    if !ordinary {
        return plain(path);
    }
    use trnm_sqlite_io_boundary::node_init_path_validation::{
        classify, PathObservation, PathVerdict,
    };
    let observed = trnm_sqlite_io_boundary::node_path_metadata_statx::observe(path);
    let facts = match &observed {
        Ok(metadata) => PathObservation::Metadata {
            regular: metadata.is_file(),
            symlink: metadata.is_symlink(),
            links: metadata.nlink(),
        },
        Err(error) => PathObservation::IoError {
            not_found: error.kind() == std::io::ErrorKind::NotFound,
        },
    };
    match classify(facts)? {
        PathVerdict::Accepted => Ok(()),
        PathVerdict::Namespace => ensure(false, "NAMESPACE"),
        PathVerdict::PropagateIo => match observed {
            Err(error) => Err(error.into()),
            Ok(_) => Err(std::io::Error::new(
                std::io::ErrorKind::InvalidData,
                "pathname native requested a nonexistent I/O error",
            )
            .into()),
        },
    }
}
