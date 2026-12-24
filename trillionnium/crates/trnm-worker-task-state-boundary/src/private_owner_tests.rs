use super::*;
use std::cell::Cell;
use std::fs::{self, File};
use std::io::Read;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

static SERIAL: AtomicU64 = AtomicU64::new(0);
const HASH: &str = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const SALT: &str = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const NEXT: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
const BAD_ROW: &str = r#"{"task_id":"abc\u0000界"}"#;

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!(
            "trnm-private-bridge-{}-{}",
            std::process::id(),
            SERIAL.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn path(&self, name: &str) -> PathBuf {
        self.0.join(name)
    }
}
impl Drop for Scratch {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}
fn automatic(task_id: u64, salt: &str) -> AutomaticSubmission<'_> {
    AutomaticSubmission {
        task_id,
        worker: "alice",
        result_hash: HASH,
        proposed_salt: salt,
    }
}
fn typed(task_id: u64) -> TypedSubmission<'static> {
    TypedSubmission {
        task_id,
        worker: "alice",
        commit_hash: "commit",
        result_hash: "result",
        salt: "salt",
    }
}
fn mapped(address: u64, buffer: &mut [u8]) -> bool {
    let mut file = File::open("/proc/self/maps").unwrap();
    let mut count = 0;
    loop {
        assert!(count < buffer.len(), "mapping observation buffer exhausted");
        let n = file.read(&mut buffer[count..]).unwrap();
        if n == 0 {
            break;
        }
        count += n;
    }
    std::str::from_utf8(&buffer[..count])
        .unwrap()
        .lines()
        .any(|line| {
            let range = line.split_once(' ').unwrap().0;
            let (begin, end) = range.split_once('-').unwrap();
            u64::from_str_radix(begin, 16).unwrap() <= address
                && address < u64::from_str_radix(end, 16).unwrap()
        })
}
fn malformed(owner: SharedOwner, path: &Path) {
    assert!(owner
        .append_raw(path, BAD_ROW)
        .unwrap()
        .status()
        .is_success());
}

#[test]
fn request_preserves_full_width_and_arbitrary_utf8() {
    let fields = ["", "a\0\n界", "'\\\"", "z"];
    let bytes = request(b"WPMREQ01", u64::MAX, &fields, false).unwrap();
    assert_eq!(&bytes[..8], b"WPMREQ01");
    assert_eq!(&bytes[8..16], &u64::MAX.to_le_bytes());
    for (index, field) in fields.iter().enumerate() {
        assert_eq!(
            &bytes[(index + 2) * 8..(index + 3) * 8],
            &(field.len() as u64).to_le_bytes()
        );
    }
    assert_eq!(&bytes[48..], fields.concat().as_bytes());
    let auto = request(b"WARPQ001", u64::MAX, &["\0界", "", "salt"], true).unwrap();
    assert_eq!(&auto[40..48], &[0; 8]);
    assert_eq!(&auto[48..], "\0界salt".as_bytes());
}

#[test]
fn native_raw_and_typed_reuse_one_private_journal() {
    let scratch = Scratch::new();
    let path = scratch.path("nested/private.jsonl");
    let owner = SharedOwner::new();
    let raw = owner.append_raw(&path, r#"{"raw":true}"#).unwrap();
    assert!(raw.status().is_success());
    assert_eq!(raw.words()[11..14], [1, 1, 1]);
    let before = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis();
    let typed = owner.append_typed(&path, typed(u64::MAX)).unwrap();
    let after = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis();
    assert!(typed.status().is_success());
    assert_eq!(typed.words()[2], 7);
    assert_eq!(&typed.words()[23..25], &raw.words()[7..9]);
    assert_eq!(typed.words()[8], u64::from_le_bytes(*b"WWCLKR01"));
    assert_eq!(typed.words()[10], 0);
    let stamp = u128::from(typed.words()[13]) | (u128::from(typed.words()[14]) << 64);
    assert!((before..=after).contains(&stamp));
    let task = u64::MAX;
    let record = format!(
        r#"{{"ts_unix_ms":{stamp},"task_id":{task},"worker":"alice","nonce":{task},"commit_hash":"commit","result_hash":"result","salt_hex":"salt","commit_cmd":"trnm-node tx commit-result {task} alice commit {task}","reveal_cmd":"trnm-node tx reveal-result {task} result salt"}}"#
    );
    assert_eq!(
        fs::read(&path).unwrap(),
        format!("{{\"raw\":true}}\n{record}\n").as_bytes()
    );
    assert_eq!(typed.words()[6], record.len() as u64);
}

#[test]
fn native_automatic_retains_original_salt_across_all_three_apis() {
    let scratch = Scratch::new();
    let path = scratch.path("private.jsonl");
    let owner = SharedOwner::new();
    let first = owner.automatic(&path, automatic(7, SALT)).unwrap();
    assert!(first.status().is_success());
    assert_eq!(first.words()[15], 2);
    assert_eq!(first.salt().unwrap(), SALT.as_bytes());
    let seed = fs::read_to_string(&path).unwrap();
    let raw = owner
        .append_raw(&path, seed.strip_suffix('\n').unwrap())
        .unwrap();
    assert!(raw.status().is_success());
    assert_eq!(&raw.words()[7..9], &first.words()[8..10]);
    let manual = owner.append_typed(&path, typed(99)).unwrap();
    assert!(manual.status().is_success());
    assert_eq!(&manual.words()[23..25], &first.words()[8..10]);
    let before = fs::read(&path).unwrap();
    let mut retained = owner.automatic(&path, automatic(7, NEXT)).unwrap();
    assert!(retained.status().is_success());
    assert_eq!(retained.words()[15], 1);
    assert_eq!(retained.salt().unwrap(), SALT.as_bytes());
    assert_eq!(retained.words()[24..32], [0; 8]);
    assert_eq!(fs::read(&path).unwrap(), before);
    assert!(retained.diagnostic().is_none());
    retained.try_release().unwrap();
    retained.try_release().unwrap();
}

#[test]
fn native_owned_diagnostic_survives_replacement_and_move() {
    let scratch = Scratch::new();
    let path = scratch.path("bad.jsonl");
    let owner = SharedOwner::new();
    malformed(owner, &path);
    let mut maps = vec![0_u8; 256 * 1024];
    let value = owner.automatic(&path, automatic(7, SALT)).unwrap();
    assert_eq!(
        value.status(),
        NativeStatus {
            category: Category::Domain,
            detail: 9
        }
    );
    let diagnostic = value.diagnostic().unwrap();
    assert_eq!(diagnostic.physical_row(), 1);
    assert_eq!(diagnostic.row_offset(), 0);
    assert_eq!(diagnostic.row_bytes(), BAD_ROW.len() as u64);
    assert_eq!(diagnostic.history_bytes(), BAD_ROW.len() as u64 + 1);
    assert_eq!(diagnostic.decoded_string(), Some("abc\0界"));
    let snapshot = diagnostic.bytes().to_vec();
    let address = value.words()[35];
    assert!(mapped(address, &mut maps));
    fs::rename(&path, scratch.path("old.jsonl")).unwrap();
    let fresh = owner.automatic(&path, automatic(7, NEXT)).unwrap();
    assert!(fresh.status().is_success());
    let mut moved = value;
    assert_eq!(moved.diagnostic().unwrap().bytes(), snapshot);
    moved.try_release().unwrap();
    assert!(moved.diagnostic().is_none());
    assert!(!mapped(address, &mut maps));
    moved.try_release().unwrap();
    assert_eq!(moved.words()[35..39], [0; 4]);

    for (name, row, expected) in [
        ("empty.jsonl", r#"{"task_id":""}"#, Some("")),
        ("nonstring.jsonl", r#"{"task_id":null}"#, None),
    ] {
        let path = scratch.path(name);
        assert!(owner.append_raw(&path, row).unwrap().status().is_success());
        let mut value = owner.automatic(&path, automatic(7, SALT)).unwrap();
        assert_eq!(
            value.status(),
            NativeStatus {
                category: Category::Domain,
                detail: 9
            }
        );
        let diagnostic = value.diagnostic().unwrap();
        assert_eq!(diagnostic.row_bytes(), row.len() as u64);
        assert_eq!(diagnostic.history_bytes(), row.len() as u64 + 1);
        assert_eq!(diagnostic.decoded_string(), expected);
        value.try_release().unwrap();
    }
}

#[test]
fn native_diagnostic_drop_releases_during_rust_unwind() {
    let scratch = Scratch::new();
    let path = scratch.path("bad.jsonl");
    let owner = SharedOwner::new();
    malformed(owner, &path);
    let before = failed_drop_releases();
    let address = Cell::new(0);
    let mut maps = vec![0_u8; 256 * 1024];
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let value = owner.automatic(&path, automatic(7, SALT)).unwrap();
        address.set(value.words()[35]);
        assert!(mapped(address.get(), &mut maps));
        panic!("ordinary caller unwinds after the completed native call");
    }));
    assert!(result.is_err());
    assert_ne!(address.get(), 0);
    assert!(!mapped(address.get(), &mut maps));
    assert_eq!(failed_drop_releases(), before);
}

#[test]
fn native_admission_failures_do_not_create_paths() {
    let scratch = Scratch::new();
    let path = scratch.path("absent/private.jsonl");
    let owner = SharedOwner::new();
    let raw = owner.append_raw(&path, "bad\nline").unwrap();
    assert_eq!(
        raw.status(),
        NativeStatus {
            category: Category::Domain,
            detail: 1
        }
    );
    assert!(!path.parent().unwrap().exists());
    let result = owner
        .automatic(
            &path,
            AutomaticSubmission {
                worker: "",
                ..automatic(1, SALT)
            },
        )
        .unwrap();
    assert_eq!(
        result.status(),
        NativeStatus {
            category: Category::Domain,
            detail: 1
        }
    );
    assert!(result.diagnostic().is_none());
    assert!(!path.parent().unwrap().exists());
    let nul = Path::new("path\0invalid");
    let result = owner.append_raw(nul, "{}").unwrap();
    assert!(matches!(
        result.status().category,
        Category::RustixIo | Category::StandardIo
    ));
    assert_ne!(result.status().detail, 0);
}

#[test]
fn native_shared_owner_serializes_mixed_threads() {
    let scratch = Scratch::new();
    let path = scratch.path("shared.jsonl");
    let owner = SharedOwner::new();
    assert!(owner
        .automatic(&path, automatic(1000, SALT))
        .unwrap()
        .status()
        .is_success());
    let seed = fs::read_to_string(&path).unwrap();
    let mut workers = Vec::new();
    for index in 0..8_u64 {
        let path = path.clone();
        let seed = seed.clone();
        workers.push(std::thread::spawn(move || {
            let shared = SharedOwner::new();
            assert!(shared
                .append_raw(&path, seed.strip_suffix('\n').unwrap())
                .unwrap()
                .status()
                .is_success());
            assert!(shared
                .append_typed(&path, typed(100_000 + index))
                .unwrap()
                .status()
                .is_success());
            let automatic = shared
                .automatic(&path, automatic(200_000 + index, NEXT))
                .unwrap();
            assert!(automatic.status().is_success());
            assert_eq!(automatic.salt().unwrap(), NEXT.as_bytes());
        }));
    }
    for worker in workers {
        worker.join().unwrap();
    }
    assert_eq!(fs::read_to_string(&path).unwrap().lines().count(), 25);
    let retained = owner.automatic(&path, automatic(1000, NEXT)).unwrap();
    assert!(retained.status().is_success());
    assert_eq!(retained.salt().unwrap(), SALT.as_bytes());
}

#[test]
fn invalid_owned_metadata_is_rejected_without_dereference_or_release() {
    let mut words = [0_u64; 40];
    words[3] = 3;
    words[4] = 9;
    assert!(ownership(&words).is_err());
    words[35] = 4096;
    words[36] = 320;
    words[37] = 320;
    words[38] = OWNED_MAGIC;
    assert!(ownership(&words).unwrap());
    for (index, value) in [
        (35, 0),
        (35, 4097),
        (36, 319),
        (36, u64::MAX),
        (37, 319),
        (37, u64::MAX),
        (38, 0),
        (3, 0),
        (4, 8),
    ] {
        let mut invalid = words;
        invalid[index] = value;
        assert!(ownership(&invalid).is_err());
    }
}
