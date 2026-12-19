//! Portable source delivery. The original and current source domains stay separate.
//! This executable does not select a Worker profile or qualify the delivered code.
use std::env;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::path::{Component, Path};

pub struct SourceFile {
    pub path: &'static str,
    pub mode: u32,
    pub bytes: &'static [u8],
}

include!(env!("TRNM_SOURCE_CARRIER_V3_INVENTORY"));

fn refuse(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn canonical_path(path: &str) -> bool {
    let mut parts = path.split('/');
    matches!(parts.next(), Some("current" | "frozen_hia_donor"))
        && parts.clone().next().is_some()
        && parts.all(|part| {
            !matches!(part, "" | "." | "..")
                && part
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"_.+-".contains(&byte))
        })
}

fn validate() -> io::Result<()> {
    if FILES.is_empty()
        || FILES.len() > 50_000
        || MANIFEST_SHA256.len() != 64
        || !MANIFEST_SHA256
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(refuse("invalid source carrier inventory"));
    }
    let mut previous = "";
    let mut bytes = 0_u64;
    let mut current = false;
    let mut donor = false;
    for file in FILES {
        if !canonical_path(file.path)
            || file.path <= previous
            || !matches!(file.mode, 0o644 | 0o755)
            || file.bytes.len() > 64 * 1024 * 1024
        {
            return Err(refuse("invalid source carrier entry"));
        }
        previous = file.path;
        current |= file.path.starts_with("current/");
        donor |= file.path.starts_with("frozen_hia_donor/");
        bytes = bytes
            .checked_add(file.bytes.len() as u64)
            .ok_or_else(|| refuse("source carrier size overflow"))?;
    }
    if !current || !donor || bytes != PAYLOAD_BYTES || bytes > 1024 * 1024 * 1024 {
        return Err(refuse("source carrier payload size differs"));
    }
    Ok(())
}

fn ordinary_parent(path: &Path) -> io::Result<()> {
    if !path.is_absolute() {
        return Err(refuse("source destination must be absolute"));
    }
    let parent = path
        .parent()
        .ok_or_else(|| refuse("source destination needs a parent"))?;
    let mut walked = std::path::PathBuf::new();
    for component in parent.components() {
        match component {
            Component::RootDir | Component::Normal(_) => walked.push(component.as_os_str()),
            _ => return Err(refuse("source destination must be canonical")),
        }
        let metadata = fs::symlink_metadata(&walked)?;
        if !metadata.is_dir() || metadata.file_type().is_symlink() {
            return Err(refuse(
                "source destination parent is not an ordinary directory",
            ));
        }
    }
    if !matches!(path.components().next_back(), Some(Component::Normal(_))) {
        return Err(refuse("source destination must have a leaf name"));
    }
    Ok(())
}

#[cfg(unix)]
fn private_directory(path: &Path) -> io::Result<()> {
    use std::os::unix::fs::DirBuilderExt;
    let mut builder = fs::DirBuilder::new();
    builder.mode(0o700).create(path)
}

#[cfg(not(unix))]
fn private_directory(_path: &Path) -> io::Result<()> {
    Err(refuse(
        "this carrier requires the qualified Unix file-mode contract",
    ))
}

fn write_new(path: &Path, bytes: &[u8], mode: u32) -> io::Result<()> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut output = options.open(path)?;
    output.write_all(bytes)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        output.set_permissions(fs::Permissions::from_mode(mode))?;
    }
    #[cfg(not(unix))]
    let _ = mode;
    output.sync_all()
}

fn unpack(destination: &Path, expected_manifest: &str) -> io::Result<()> {
    validate()?;
    if expected_manifest != MANIFEST_SHA256 {
        return Err(refuse(
            "source carrier manifest differs from the requested identity",
        ));
    }
    ordinary_parent(destination)?;
    private_directory(destination)?;
    for source in FILES {
        let target = destination.join(source.path);
        let relative_parent = Path::new(source.path)
            .parent()
            .ok_or_else(|| refuse("source entry lacks a domain directory"))?;
        let mut directory = destination.to_path_buf();
        for component in relative_parent.components() {
            directory.push(component);
            match private_directory(&directory) {
                Ok(()) => {}
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
                    let metadata = fs::symlink_metadata(&directory)?;
                    if !metadata.is_dir() || metadata.file_type().is_symlink() {
                        return Err(refuse("source output directory was replaced"));
                    }
                }
                Err(error) => return Err(error),
            }
        }
        write_new(&target, source.bytes, source.mode)?;
    }
    // A failed or interrupted export has no completion manifest. Keep partial
    // output for diagnosis and never remove an output path after an error.
    write_new(&destination.join("manifest.json"), MANIFEST_JSON, 0o644)?;
    File::open(destination)?.sync_all()?;
    println!(
        "{{\"schema\":\"trnm.source-carrier-unpack.v3\",\"files\":{},\"bytes\":{},\"manifest_sha256\":\"{}\",\"application_qualified\":false}}",
        FILES.len(),
        PAYLOAD_BYTES,
        MANIFEST_SHA256
    );
    Ok(())
}

fn run() -> io::Result<()> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    match args.as_slice() {
        [operation] if operation == "manifest" => {
            validate()?;
            io::stdout().lock().write_all(MANIFEST_JSON)
        }
        [operation, destination, expected] if operation == "unpack" => unpack(
            Path::new(destination),
            expected
                .to_str()
                .ok_or_else(|| refuse("manifest identity is not UTF-8"))?,
        ),
        _ => Err(refuse(
            "usage: source_carrier_v3 manifest | unpack ABSENT_ABSOLUTE_DIRECTORY MANIFEST_SHA256",
        )),
    }
}

fn main() {
    if let Err(error) = run() {
        eprintln!("source carrier v3: {error}");
        std::process::exit(1);
    }
}
