//! Raw syscall oracle comparisons; all cwd changes occur in private children.
#![deny(warnings)]

#[cfg(not(test))]
#[path = "../../trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs"]
mod node_getcwd;

#[cfg(not(test))]
mod child {
    use super::node_getcwd;
    use std::ffi::{c_char, c_long, c_void, CStr};
    use std::{fs, io, path::PathBuf};

    unsafe extern "C" {
        fn syscall(number: c_long, ...) -> c_long;
        #[link_name = "getcwd"]
        fn libc_getcwd(output: *mut c_char, capacity: usize) -> *mut c_char;
        fn free(pointer: *mut c_void);
        fn gnu_get_libc_version() -> *const c_char;
        fn trnm_node_getcwd_hia_v1(
            input: *const u8,
            input_len: usize,
            output: *mut u8,
            capacity: usize,
            written: *mut usize,
        ) -> u64;
    }

    #[derive(Default)]
    struct Metrics {
        raw_comparisons: usize,
        glibc_comparisons: usize,
        long_path_bytes_with_nul: usize,
    }

    type Signature = Result<usize, (io::ErrorKind, Option<i32>, String)>;

    fn signature(value: io::Result<usize>) -> Signature {
        value.map_err(|error| (error.kind(), error.raw_os_error(), error.to_string()))
    }

    fn compare(capacity: usize, complete: Option<&[u8]>, metrics: &mut Metrics) -> Signature {
        let mut expected = vec![0xa7; capacity + 32];
        // SAFETY: Independent libc syscall entry receives a valid guarded
        // writable span and the unsigned-long capacity for raw syscall 79.
        let returned = unsafe { syscall(79 as c_long, expected.as_mut_ptr().add(16), capacity) };
        let oracle = signature(if returned < 0 {
            Err(io::Error::last_os_error())
        } else {
            Ok(returned as usize)
        });
        let mut actual = vec![0xa7; capacity + 32];
        let observed = signature(node_getcwd::getcwd_once(&mut actual[16..16 + capacity]));
        assert_eq!(observed, oracle, "capacity {capacity}");
        assert_eq!(actual, expected, "complete buffer including guards differs");
        assert!(actual[..16]
            .iter()
            .chain(&actual[16 + capacity..])
            .all(|&b| b == 0xa7));
        if let Ok(used) = &oracle {
            assert!(*used >= 2 && *used <= capacity);
            assert_eq!(actual[16 + used - 1], 0);
            assert!(!actual[16..16 + used - 1].contains(&0));
            assert!(actual[16 + used..].iter().all(|&b| b == 0xa7));
            if let Some(bytes) = complete {
                assert_eq!(&actual[16..16 + used], bytes);
            }
        }

        let mut input = [0u8; 32];
        input[..4].copy_from_slice(b"NGC1");
        input[8..16].copy_from_slice(&(capacity as u64).to_le_bytes());
        let before = input;
        let mut raw_output = vec![0xa7; capacity + 32];
        let mut count = [
            0x1234_5678_9abc_def0usize,
            usize::MAX,
            0xfedc_ba98_7654_3210,
        ];
        // SAFETY: All declared spans are live, disjoint, exactly bounded and guarded.
        let status = unsafe {
            trnm_node_getcwd_hia_v1(
                input.as_ptr(),
                input.len(),
                raw_output.as_mut_ptr().add(16),
                capacity,
                count.as_mut_ptr().add(1),
            )
        };
        assert_eq!(input, before);
        assert_eq!(count[0], 0x1234_5678_9abc_def0);
        assert_eq!(count[2], 0xfedc_ba98_7654_3210);
        assert_eq!(raw_output, expected);
        match &oracle {
            Ok(used) => {
                assert_eq!(status, 0);
                assert_eq!(count[1], *used);
            }
            Err((_, Some(errno), _)) => {
                assert_eq!(status, *errno as u64);
                assert_eq!(count[1], usize::MAX);
            }
            error => panic!("unexpected raw oracle error {error:?}"),
        }
        metrics.raw_comparisons += 1;
        oracle
    }

    fn dynamic(metrics: &mut Metrics) -> io::Result<Vec<u8>> {
        metrics.glibc_comparisons += 1;
        // SAFETY: glibc's documented NULL/zero extension allocates its own
        // terminated string; it is copied and freed with the same libc.
        let pointer = unsafe { libc_getcwd(std::ptr::null_mut(), 0) };
        if pointer.is_null() {
            return Err(io::Error::last_os_error());
        }
        let bytes = unsafe { CStr::from_ptr(pointer) }.to_bytes().to_vec();
        unsafe { free(pointer.cast()) };
        Ok(bytes)
    }

    fn fixed_glibc(capacity: usize, metrics: &mut Metrics) -> io::Result<Vec<u8>> {
        metrics.glibc_comparisons += 1;
        let mut guarded = vec![0xa7; capacity + 32];
        let output = unsafe { guarded.as_mut_ptr().add(16) };
        // SAFETY: Even at capacity zero this is a nonnull live pointer; libc
        // receives only the declared span, surrounded by initialized guards.
        let pointer = unsafe { libc_getcwd(output.cast(), capacity) };
        let error = if pointer.is_null() {
            Some(io::Error::last_os_error())
        } else {
            None
        };
        assert!(guarded[..16]
            .iter()
            .chain(&guarded[16 + capacity..])
            .all(|&b| b == 0xa7));
        if let Some(error) = error {
            return Err(error);
        }
        assert_eq!(pointer.cast::<u8>(), output);
        let used = guarded[16..16 + capacity]
            .iter()
            .position(|&b| b == 0)
            .unwrap();
        Ok(guarded[16..16 + used].to_vec())
    }

    fn unhex(text: &str) -> Vec<u8> {
        assert_eq!(text.len() % 2, 0);
        (0..text.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&text[i..i + 2], 16).unwrap())
            .collect()
    }

    fn expect_errno(value: Signature, errno: i32) {
        assert_eq!(value.unwrap_err().1, Some(errno));
    }

    fn basic(wanted: &[u8], metrics: &mut Metrics) {
        let bytes = dynamic(metrics).unwrap();
        assert_eq!(bytes, wanted);
        let mut complete = bytes.clone();
        complete.push(0);
        let mut capacities = vec![
            0,
            1,
            complete.len() - 1,
            complete.len(),
            complete.len() + 1,
            complete.len() + 32,
            4096,
        ];
        capacities.sort_unstable();
        capacities.dedup();
        for capacity in capacities {
            let raw = compare(capacity, Some(&complete), metrics);
            if capacity < complete.len() {
                expect_errno(raw, 34);
            } else {
                assert_eq!(raw.unwrap(), complete.len());
            }
            let libc = fixed_glibc(capacity, metrics);
            if capacity == 0 {
                assert_eq!(libc.unwrap_err().raw_os_error(), Some(22));
            } else if capacity < complete.len() {
                assert_eq!(libc.unwrap_err().raw_os_error(), Some(34));
            } else {
                assert_eq!(libc.unwrap(), bytes);
            }
        }
    }

    fn identity(wanted: &[u8], metrics: &mut Metrics) {
        use std::os::unix::ffi::OsStrExt;
        let root =
            PathBuf::from(std::env::var_os("TRNM_GETCWD_TEST_ROOT").unwrap()).join("identity");
        assert_eq!(dynamic(metrics).unwrap(), wanted);
        let mut complete = wanted.to_vec();
        complete.push(0);
        assert_eq!(
            compare(8192, Some(&complete), metrics).unwrap(),
            complete.len()
        );
        let old = root.join("held");
        let moved = root.join("moved");
        fs::rename(&old, &moved).unwrap();
        fs::create_dir(&old).unwrap();
        let after = moved.as_os_str().as_bytes().to_vec();
        assert_eq!(dynamic(metrics).unwrap(), after);
        let mut complete = after;
        complete.push(0);
        assert_eq!(
            compare(8192, Some(&complete), metrics).unwrap(),
            complete.len()
        );
        fs::remove_dir(&moved).unwrap();
        for capacity in [0, 1, 8192] {
            expect_errno(compare(capacity, None, metrics), 2);
        }
        assert_eq!(dynamic(metrics).unwrap_err().raw_os_error(), Some(2));
    }

    struct DeepCwd {
        components: Vec<String>,
    }
    impl Drop for DeepCwd {
        fn drop(&mut self) {
            while let Some(name) = self.components.pop() {
                std::env::set_current_dir("..").unwrap();
                fs::remove_dir(name).unwrap();
            }
        }
    }

    fn long_path(wanted: &[u8], metrics: &mut Metrics) {
        assert_eq!(dynamic(metrics).unwrap(), wanted);
        let mut expected = wanted.to_vec();
        let mut deep = DeepCwd { components: vec![] };
        while expected.len() + 1 <= 4352 {
            let name = format!("d{:02}-{}", deep.components.len(), "x".repeat(96));
            fs::create_dir(&name).unwrap();
            std::env::set_current_dir(&name).unwrap();
            expected.push(b'/');
            expected.extend_from_slice(name.as_bytes());
            deep.components.push(name);
        }
        assert!(expected.len() + 1 > 4096 && expected.len() + 1 < 8192);
        metrics.long_path_bytes_with_nul = expected.len() + 1;
        for capacity in [0, 1, 4096, 8192] {
            expect_errno(compare(capacity, None, metrics), 36);
        }
        assert_eq!(dynamic(metrics).unwrap(), expected);
        assert_eq!(fixed_glibc(8192, metrics).unwrap(), expected);
        assert_eq!(
            fixed_glibc(1, metrics).unwrap_err().raw_os_error(),
            Some(34)
        );
        assert_eq!(
            fixed_glibc(0, metrics).unwrap_err().raw_os_error(),
            Some(22)
        );
        drop(deep);
        assert_eq!(dynamic(metrics).unwrap(), wanted);
    }

    pub fn run() {
        let case = std::env::var("TRNM_GETCWD_CASE").unwrap();
        let wanted = unhex(&std::env::var("TRNM_GETCWD_EXPECTED_HEX").unwrap());
        let mut metrics = Metrics::default();
        match case.as_str() {
            "ordinary" | "raw" | "symlink" | "root" => basic(&wanted, &mut metrics),
            "identity" => identity(&wanted, &mut metrics),
            "long" => long_path(&wanted, &mut metrics),
            _ => panic!("unexpected child case"),
        }
        // SAFETY: glibc returns an immutable, static, terminated version string.
        let version = unsafe { CStr::from_ptr(gnu_get_libc_version()) }
            .to_str()
            .unwrap();
        println!("{{\"case\":\"{case}\",\"raw_comparisons\":{},\"hia_observations\":{},\"glibc_comparisons\":{},\"long_path_bytes_with_nul\":{},\"glibc_version\":\"{version}\",\"count_includes_terminal_nul\":true,\"child_only_cwd\":true}}",
            metrics.raw_comparisons, metrics.raw_comparisons * 2, metrics.glibc_comparisons,
            metrics.long_path_bytes_with_nul);
    }
}

#[cfg(not(test))]
fn main() {
    child::run();
}

#[cfg(test)]
mod tests {
    use std::ffi::OsString;
    use std::fs::{self, OpenOptions};
    use std::io::Write;
    use std::os::unix::ffi::{OsStrExt, OsStringExt};
    use std::os::unix::fs::symlink;
    use std::path::{Path, PathBuf};
    use std::process::Command;

    unsafe extern "C" {
        fn trnm_node_getcwd_hia_v1(
            input: *const u8,
            input_len: usize,
            output: *mut u8,
            capacity: usize,
            written: *mut usize,
        ) -> u64;
    }

    fn root() -> PathBuf {
        let root = PathBuf::from(std::env::var_os("TRNM_GETCWD_TEST_ROOT").unwrap());
        assert!(root.is_absolute());
        assert_eq!(fs::canonicalize(&root).unwrap(), root);
        root
    }

    fn hex(bytes: &[u8]) -> String {
        bytes.iter().map(|byte| format!("{byte:02x}")).collect()
    }

    fn save(path: &Path, bytes: &[u8]) {
        let mut file = OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(path)
            .unwrap();
        file.write_all(bytes).unwrap();
        file.sync_all().unwrap();
    }

    fn child(case: &str, cwd: &Path, expected: &Path) {
        let parent_cwd = std::env::current_dir().unwrap();
        let program = PathBuf::from(std::env::var_os("TRNM_GETCWD_CHILD").unwrap());
        assert_eq!(fs::canonicalize(&program).unwrap(), program);
        let output = Command::new(&program)
            .current_dir(cwd)
            .env("TRNM_GETCWD_CASE", case)
            .env(
                "TRNM_GETCWD_EXPECTED_HEX",
                hex(expected.as_os_str().as_bytes()),
            )
            .env("PWD", "/deliberately-unrelated-getcwd-fixture")
            .output()
            .unwrap();
        let root = root();
        save(&root.join(format!("{case}.stdout.raw")), &output.stdout);
        save(&root.join(format!("{case}.stderr.raw")), &output.stderr);
        let record = format!("{{\"case\":\"{case}\",\"program_hex\":\"{}\",\"cwd_hex\":\"{}\",\"expected_hex\":\"{}\",\"exit_code\":{},\"success\":{}}}\n",
            hex(program.as_os_str().as_bytes()), hex(cwd.as_os_str().as_bytes()),
            hex(expected.as_os_str().as_bytes()), output.status.code().unwrap_or(-1),
            output.status.success());
        save(
            &root.join(format!("{case}.command.json")),
            record.as_bytes(),
        );
        assert!(
            output.status.success(),
            "{case}: status {:?}; stdout {}; stderr {}",
            output.status.code(),
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(output.stderr.is_empty());
        let text = std::str::from_utf8(&output.stdout).unwrap();
        assert!(text.contains(&format!("\"case\":\"{case}\"")));
        assert!(text.contains("\"count_includes_terminal_nul\":true"));
        assert_eq!(std::env::current_dir().unwrap(), parent_cwd);
    }

    fn rejected_frames_are_atomic() {
        let mut valid = vec![0u8; 32];
        valid[..4].copy_from_slice(b"NGC1");
        valid[8..16].copy_from_slice(&16u64.to_le_bytes());
        for variant in 0..8 {
            let mut input = valid.clone();
            let mut size = input.len();
            match variant {
                0 => input[0] ^= 1,
                1 => {
                    input[4] = 1;
                    input[16] = 2;
                }
                2 => input[24] = 1,
                3 => input[8] = 15,
                4 => size = 31,
                5 => {
                    input.push(0);
                    size = 33;
                }
                6 => input[4] = 2,
                7 => input[16] = 1,
                _ => unreachable!(),
            }
            let before = input.clone();
            let mut output = [0xa7; 48];
            let mut count = [0x69usize, usize::MAX, 0x4d];
            // SAFETY: All actual spans remain valid, bounded, live and
            // disjoint even when the immutable frame must be refused.
            let status = unsafe {
                trnm_node_getcwd_hia_v1(
                    input.as_ptr(),
                    size,
                    output.as_mut_ptr().add(16),
                    16,
                    count.as_mut_ptr().add(1),
                )
            };
            assert_eq!(status, 0x1_0000_0001);
            assert_eq!(input, before);
            assert_eq!(output, [0xa7; 48]);
            assert_eq!(count, [0x69, usize::MAX, 0x4d]);
        }
    }

    #[test]
    fn raw_bytes_nul_capacity_and_guarded_frames() {
        let root = root();
        let ordinary = root.join("ordinary");
        fs::create_dir(&ordinary).unwrap();
        let raw = root.join(OsString::from_vec(b"raw-\xff-\x80".to_vec()));
        fs::create_dir(&raw).unwrap();
        let target = root.join("real-directory");
        fs::create_dir(&target).unwrap();
        let alias = root.join("alias");
        symlink("real-directory", &alias).unwrap();
        child("ordinary", &ordinary, &ordinary);
        child("raw", &raw, &raw);
        child("symlink", &alias, &target);
        child("root", Path::new("/"), Path::new("/"));
        rejected_frames_are_atomic();
    }

    #[test]
    fn rename_replacement_and_removed_cwd_keep_kernel_order() {
        let base = root().join("identity");
        fs::create_dir(&base).unwrap();
        let held = base.join("held");
        fs::create_dir(&held).unwrap();
        child("identity", &held, &held);
        assert!(base.join("held").is_dir());
        assert!(!base.join("moved").exists());
    }

    #[test]
    fn long_cwd_keeps_raw_and_glibc_scopes_distinct() {
        let base = root().join("long");
        fs::create_dir(&base).unwrap();
        child("long", &base, &base);
        assert_eq!(fs::read_dir(&base).unwrap().count(), 0);
    }
}
