//! Explicitly provisioned TAS1 floor custodian. No TCA1 decisions are generated.
#[cfg(unix)]
use std::{env, ffi::OsString, path::PathBuf, process::ExitCode};
#[cfg(unix)]
use trnm_checkpoint_store::cell_adoption_floor_v1::{
    read_cell_adoption_journal_checkpoint_v1, write_new_cell_adoption_journal_checkpoint_v1,
    CellAdoptionFloorAuthorityV1, CellAdoptionFloorNamespaceV1, UnixCellAdoptionFloorStoreV1,
};

#[cfg(unix)]
fn usage() -> ! {
    eprintln!("usage:\n  trnm-cell-adoption-floor-v1 register-new <socket> <new-log> <scope-hex32> <policy-hex64>\n  trnm-cell-adoption-floor-v1 reopen <socket> <existing-log> <independently-retained-pin>\n  trnm-cell-adoption-floor-v1 journal-checkpoint <live-socket> <new-export>\nMissing recovery is never automatically provisioned. No command grants model-use or settlement authority.");
    std::process::exit(64)
}
#[cfg(unix)]
fn path(args: &mut impl Iterator<Item = OsString>) -> PathBuf {
    args.next().map(PathBuf::from).unwrap_or_else(|| usage())
}
#[cfg(unix)]
fn digest<const N: usize>(args: &mut impl Iterator<Item = OsString>) -> [u8; N] {
    let value = args
        .next()
        .and_then(|s| s.into_string().ok())
        .unwrap_or_else(|| usage());
    if value.len() != N * 2
        || !value
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
    {
        usage();
    }
    std::array::from_fn(|i| {
        u8::from_str_radix(&value[i * 2..i * 2 + 2], 16).unwrap_or_else(|_| usage())
    })
}
#[cfg(unix)]
fn main() -> ExitCode {
    let mut args = env::args_os().skip(1);
    let mode = args.next().unwrap_or_else(|| usage());
    let result = match mode.to_str() {
        Some("register-new") => {
            let socket = path(&mut args);
            let log = path(&mut args);
            let scope = digest::<32>(&mut args);
            let policy = digest::<64>(&mut args);
            if args.next().is_some() {
                usage();
            }
            let namespace = match CellAdoptionFloorNamespaceV1::new(scope, policy) {
                Ok(value) => value,
                Err(error) => {
                    eprintln!("{error}");
                    return ExitCode::from(1);
                }
            };
            CellAdoptionFloorAuthorityV1::register_new(log, namespace)
                .and_then(|owner| owner.serve_unix(socket))
        }
        Some("reopen") => {
            let socket = path(&mut args);
            let log = path(&mut args);
            let pin = path(&mut args);
            if args.next().is_some() {
                usage();
            }
            read_cell_adoption_journal_checkpoint_v1(pin)
                .and_then(|pin| CellAdoptionFloorAuthorityV1::reopen(log, pin))
                .and_then(|owner| owner.serve_unix(socket))
        }
        Some("journal-checkpoint") => {
            let socket = path(&mut args);
            let destination = path(&mut args);
            if args.next().is_some() {
                usage();
            }
            UnixCellAdoptionFloorStoreV1::new(socket)
                .and_then(|client| client.journal_checkpoint())
                .and_then(|pin| write_new_cell_adoption_journal_checkpoint_v1(destination, pin))
        }
        _ => usage(),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("adoption floor custodian failed: {error}");
            ExitCode::from(1)
        }
    }
}
#[cfg(not(unix))]
fn main() -> std::process::ExitCode {
    eprintln!(
        "adoption floor custody requires the original Unix private storage and socket profile"
    );
    std::process::ExitCode::FAILURE
}
