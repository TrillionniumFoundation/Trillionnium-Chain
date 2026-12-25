//! Exercise the seven selected initialization modules through the public crate.
#[cfg(feature = "hia-node-init-io-native")]
fn main() -> std::io::Result<()> {
    use std::{
        collections::BTreeMap,
        fs::{self, File, OpenOptions},
        os::unix::fs::{MetadataExt, OpenOptionsExt},
        path::PathBuf,
    };
    use trnm_sqlite_io_boundary::{
        node_directory_sync, node_init_cleanup,
        node_init_guard_validation::{self, GuardObservation, GuardVerdict},
        node_init_io,
        node_init_marker_validation::{self, MarkerVerdict},
        node_init_path_validation::{self, PathObservation, PathVerdict},
        node_init_schema_validation::{self, SchemaVerdict},
    };

    struct Directory(PathBuf);
    impl Drop for Directory {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    let root =
        std::env::temp_dir().join(format!("trnm-node-init-roundtrip-{}", std::process::id()));
    fs::create_dir(&root)?;
    let root = Directory(root);
    let marker = root.0.join("owner-marker");
    let observed = fs::symlink_metadata(&root.0)?;
    assert_eq!(
        node_init_guard_validation::classify(GuardObservation::Directory {
            directory: observed.is_dir(),
            symlink: observed.file_type().is_symlink(),
        })?,
        GuardVerdict::Accepted
    );
    assert_eq!(
        node_init_guard_validation::classify(GuardObservation::Inode {
            previous: (observed.dev(), observed.ino()),
            current: (observed.dev(), observed.ino()),
        })?,
        GuardVerdict::Accepted
    );

    let encoded = node_init_io::encode_marker(&[0x11; 32], &[0x22; 32], &[0x33; 32])?;
    assert_eq!(encoded.len(), 234);
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&marker)?;
    node_init_io::write_all_sync(&mut output, &encoded)?;
    node_init_io::sync(&output)?;
    drop(output);
    node_directory_sync::sync(&root.0)?;

    let observed = fs::symlink_metadata(&marker)?;
    assert_eq!(
        node_init_path_validation::classify(PathObservation::Metadata {
            regular: observed.is_file(),
            symlink: observed.file_type().is_symlink(),
            links: observed.nlink(),
        })?,
        PathVerdict::Accepted
    );
    let mut input = File::open(&marker)?;
    assert_eq!(
        node_init_io::read_prefix(&mut input, encoded.len() + 1)?,
        encoded
    );
    drop(input);

    let mut input = File::open(&marker)?;
    let observed = input.metadata()?;
    let retained = node_init_marker_validation::prepare(
        &mut input,
        observed.mode(),
        observed.nlink(),
        &encoded,
    )?;
    drop(input);
    assert_eq!(retained.finish()?, MarkerVerdict::Accepted);

    let mut different = encoded.clone();
    different[100] ^= 1;
    let mut input = File::open(&marker)?;
    let observed = input.metadata()?;
    let retained = node_init_marker_validation::prepare(
        &mut input,
        observed.mode(),
        observed.nlink(),
        &different,
    )?;
    drop(input);
    assert_eq!(retained.finish()?, MarkerVerdict::ContextMismatch);

    let expected = BTreeMap::from([(
        "state".to_owned(),
        "CREATE TABLE state (key TEXT PRIMARY KEY, value BLOB)".to_owned(),
    )]);
    assert_eq!(
        node_init_schema_validation::classify(&expected, &expected, false)?,
        SchemaVerdict::Existing
    );
    let changed = BTreeMap::from([(
        "state".to_owned(),
        "CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT)".to_owned(),
    )]);
    assert_eq!(
        node_init_schema_validation::classify(&changed, &expected, false)?,
        SchemaVerdict::SchemaMismatch
    );

    node_init_cleanup::cleanup(&marker, &root.0)?;
    assert!(!marker.try_exists()?);
    node_directory_sync::sync(&root.0)?;
    println!("seven public Node initialization modules completed");
    Ok(())
}

#[cfg(not(feature = "hia-node-init-io-native"))]
fn main() {
    println!("Node initialization native profile is disabled");
}
