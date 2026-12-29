//! Opt-in local files. The application approves full-file digests before any session.
use super::*;
use sha2::{Digest, Sha256};
use std::ffi::{OsStr, OsString};

struct Input {
    bytes: Vec<u8>,
    expected: String,
}
impl Input {
    fn read(path: &OsStr, expected: &OsStr) -> R<Self> {
        let file = fs::File::open(path)?;
        let meta = file.metadata()?;
        let cap = u64::from(PIECE) * MAX_REQUESTS as u64;
        if !meta.is_file() || !(2 * u64::from(PIECE) + 1..=cap).contains(&meta.len()) {
            return Err("expected a regular local file with three to eleven pieces".into());
        }
        let mut bytes = vec![];
        file.take(cap + 1).read_to_end(&mut bytes)?;
        let expected = expected.to_str().ok_or("expected SHA-256 hex")?.to_string();
        if bytes.len() as u64 != meta.len() || format!("{:x}", Sha256::digest(&bytes)) != expected {
            return Err("expected the approved bytes".into());
        }
        Ok(Self { bytes, expected })
    }
    fn fixture(&self, root: &Path, owner: &CellStoreV1) -> R<Fixture> {
        let f = Fixture::from_bytes(root, owner, &self.bytes)?;
        let m = f.binding.manifest();
        assert_eq!(digest_hex(m.payload_sha256()), self.expected);
        // The example assigns one owner per position, with distinct leaves
        // inside a single file. Across the two files, content may be shared.
        for (i, c) in m.chunks().iter().enumerate() {
            if m.chunks()[..i].iter().any(|prev| prev.sha256 == c.sha256) {
                return Err("this layout requires distinct leaves within each file".into());
            }
        }
        Ok(f)
    }
    fn export(&self, db: &CellStoreV1, f: &Fixture, root: &Path, index: usize) -> R<()> {
        let m = f.binding.manifest();
        let observation = f
            .content
            .verify_cached(db, &f.expected(), f.pin, &mut scan()?)?;
        assert_eq!(observation.usage().attempted_scans, 1);
        assert_eq!(
            observation.usage().reserved_payload_bytes,
            self.bytes.len() as u64 + CONFIG.len() as u64
        );
        let out = root.join(format!("v{index}.bin"));
        db.materialize(m, &out)?;
        let result = fs::read(out)?;
        assert!(result == self.bytes);
        let digest = format!("{:x}", Sha256::digest(&result));
        assert_eq!(digest, self.expected);
        println!(
            "{}",
            json!({"kind":"export","version":index,"bytes":result.len(),"sha256":digest,
            "manifest":digest_hex(m.id()),"verified":true})
        );
        Ok(())
    }
}

struct Supply {
    single: Group,
    striped: Group,
}
impl Supply {
    fn new(root: &Path, fixture: &Fixture, owner: &CellStoreV1) -> R<Self> {
        Ok(Self {
            single: Group::stores(root, fixture, owner, true, 1)?,
            striped: Group::new(root, fixture, owner, false)?,
        })
    }
    fn visit(&self, run: usize, mode: char, f: &Fixture, path: &Path, expected: &Input) -> R<()> {
        let group = if mode == 'N' {
            &self.single
        } else {
            &self.striped
        };
        group.visit(run, mode, f, path, Some(&expected.bytes))?;
        fs::remove_file(path.with_extension("delivered"))?;
        Ok(())
    }
}

fn transfer(
    root: &Path,
    inputs: &[Input; 2],
    fixtures: &[Fixture; 2],
    owners: &[CellStoreV1; 2],
    source: &[tempfile::TempDir; 2],
) -> R<()> {
    let supplies = [
        Supply::new(source[0].path(), &fixtures[0], &owners[0])?,
        Supply::new(source[1].path(), &fixtures[1], &owners[1])?,
    ];
    let mut run = 0;
    let orders = ["NLP", "NPL", "LNP", "LPN", "PNL", "PLN"];
    for (turn, order) in orders.iter().enumerate() {
        for mode in order.chars() {
            let trial = tempfile::tempdir_in(root)?;
            let growth = if turn + 1 == orders.len() && mode == 'P' {
                root.join("accepted.db")
            } else {
                trial.path().join("growth.db")
            };
            let cold = trial.path().join("cold.db");
            fixtures[0].provision(&owners[0], &store(&growth)?, &fixtures[0].aux, &[0])?;
            fixtures[1].provision(&owners[1], &store(&cold)?, &fixtures[1].aux, &[0])?;
            // Two independent cold transfers, an upgrade and both warm reads.
            for (index, dest) in [
                (0, &growth),
                (1, &cold),
                (1, &growth),
                (0, &growth),
                (1, &growth),
            ] {
                supplies[index].visit(run, mode, &fixtures[index], dest, &inputs[index])?;
                run += 1;
            }
        }
    }
    Ok(())
}

pub(super) fn execute(root: &Path, mode: &OsStr, args: Vec<OsString>) -> R<()> {
    let reopen=match mode.to_str(){
        Some("--local-pair") if args.len()==4=>false,
        Some("--reopen-pair") if args.len()==5=>true,
        _=>return Err("expected --local-pair FILE SHA256 FILE SHA256, or --reopen-pair with the same arguments and a final database path".into()),
    };
    let inputs = [
        Input::read(&args[0], &args[1])?,
        Input::read(&args[2], &args[3])?,
    ];
    fs::create_dir(root)?;
    let dirs = [tempfile::tempdir_in(root)?, tempfile::tempdir_in(root)?];
    let owners = [
        store(dirs[0].path().join("owner.db"))?,
        store(dirs[1].path().join("owner.db"))?,
    ];
    let fixtures = [
        inputs[0].fixture(dirs[0].path(), &owners[0])?,
        inputs[1].fixture(dirs[1].path(), &owners[1])?,
    ];
    let accepted = if reopen {
        PathBuf::from(&args[4])
    } else {
        transfer(root, &inputs, &fixtures, &owners, &dirs)?;
        root.join("accepted.db")
    };
    let db = read(&accepted)?;
    for (i, input) in inputs.iter().enumerate() {
        input.export(&db, &fixtures[i], root, i + 1)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preverified_prefix_pays_for_remaining_sources_only() -> R<()> {
        let owners = [0, 1, 2, 0, 1];
        let sizes = [16384, 16384, 16384, 16384, 260];
        let ledger = Credits::new(&owners, &sizes, 3, 151, 32768, &[0, 1, 2]);
        assert_eq!(ledger.quota.view(), [312, 17330, 24, 2]);
        let start = Instant::now();
        for i in [3, 4] {
            for phase in [Phase::InFlight, Phase::Pending, Phase::Committed] {
                ledger.advance(i, owners[i], phase, start)?;
            }
        }
        assert_eq!(ledger.receipt()["peak"], 16384);
        Ok(())
    }

    #[test]
    fn one_remaining_endpoint_keeps_the_full_bitfield() {
        let owners = [0, 1, 2, 0, 1, 2, 0, 1, 2];
        let ledger = Credits::new(
            &owners,
            &[16384; 9],
            3,
            152,
            32768,
            &[0, 1, 2, 3, 4, 5, 6, 7],
        );
        assert_eq!(ledger.quota.view(), [156, 16729, 12, 1]);
    }
}
