#![deny(warnings)]
const NONE: u64 = u64::MAX;
const EOS: u64 = 0x1_0000_0003;
const INVALID: u32 = u32::MAX;
unsafe extern "C" {
    fn trnm_node_getcwd_fallback_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        path: *mut u8,
        path_len: usize,
    ) -> u32;
}
fn word(b: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(b[at..at + 8].try_into().unwrap())
}
fn put(b: &mut [u8], at: usize, value: u64) {
    b[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn raw(errno: u64) -> u64 {
    0_u64.wrapping_sub(errno)
}
fn invoke(input: &[u8], path: &mut [u8], output_len: usize) -> (u32, Vec<u8>) {
    let mut guarded_input = vec![0x69; input.len() + 32];
    guarded_input[16..16 + input.len()].copy_from_slice(input);
    let before = guarded_input.clone();
    let before_path = path.to_vec();
    let mut result = vec![0xa7; output_len + 32];
    let mut guarded_path = vec![0x4d; path.len() + 32];
    guarded_path[16..16 + path.len()].copy_from_slice(path);
    // SAFETY: three exact disjoint guarded spans, actual Selfhost Core-u32 ABI.
    let code = unsafe {
        trnm_node_getcwd_fallback_step_hia_v1(
            guarded_input.as_ptr().add(16),
            input.len(),
            result.as_mut_ptr().add(16),
            output_len,
            guarded_path.as_mut_ptr().add(16),
            path.len(),
        )
    };
    assert_eq!(guarded_input, before);
    assert!(result[..16]
        .iter()
        .chain(result[16 + output_len..].iter())
        .all(|v| *v == 0xa7));
    assert!(guarded_path[..16]
        .iter()
        .chain(guarded_path[16 + path.len()..].iter())
        .all(|v| *v == 0x4d));
    if code != 0 {
        assert!(result.iter().all(|v| *v == 0xa7), "refusal changed output");
        assert_eq!(
            &guarded_path[16..16 + path.len()],
            before_path,
            "refusal changed path"
        );
    }
    let len = path.len();
    path.copy_from_slice(&guarded_path[16..16 + len]);
    (code, result[16..16 + output_len].to_vec())
}
#[derive(Clone)]
struct Sim {
    state: [u8; 192],
    raw: u64,
    fields: [u64; 6],
    stat: [u8; 144],
    dir: Vec<u8>,
    path: Vec<u8>,
}
impl Sim {
    fn new(cap: usize) -> Self {
        let mut s = Self {
            state: [0; 192],
            raw: 0,
            fields: [0; 6],
            stat: [0; 144],
            dir: vec![],
            path: vec![0x6d; cap],
        };
        s.state[..4].copy_from_slice(b"NGF1");
        put(&mut s.state, 24, cap as u64);
        put(&mut s.state, 40, NONE);
        put(&mut s.state, 48, NONE);
        s
    }
    fn input(&self) -> Vec<u8> {
        let mut input = vec![0; 464 + self.dir.len()];
        input[..192].copy_from_slice(&self.state);
        put(&mut input, 192, self.raw);
        for (n, value) in self.fields.iter().enumerate() {
            put(&mut input, 200 + n * 8, *value);
        }
        put(&mut input, 248, self.dir.len() as u64);
        put(&mut input, 256, self.path.len() as u64);
        input[320..464].copy_from_slice(&self.stat);
        input[464..].copy_from_slice(&self.dir);
        input
    }
    fn call(&mut self) -> [u64; 4] {
        let input = self.input();
        let (status, result) = invoke(&input, &mut self.path, 256);
        assert_eq!(
            status,
            0,
            "phase={}, raw={}",
            word(&self.state, 8),
            self.raw
        );
        assert!(result[224..].iter().all(|v| *v == 0));
        self.state.copy_from_slice(&result[..192]);
        self.raw = 0;
        self.fields = [0; 6];
        self.stat.fill(0);
        std::array::from_fn(|n| word(&result, 192 + n * 8))
    }
    fn metadata(&mut self, dev: u64, ino: u64, mode: u32, block: u64) -> [u64; 4] {
        put(&mut self.stat, 0, dev);
        put(&mut self.stat, 8, ino);
        self.stat[24..28].copy_from_slice(&mode.to_le_bytes());
        put(&mut self.stat, 56, block);
        self.call()
    }
    fn allocate(&mut self, fd: u64, capacity: usize) -> [u64; 4] {
        self.dir = vec![0; 64 + capacity];
        self.dir[..4].copy_from_slice(b"NDN1");
        self.dir[4..8].copy_from_slice(&3_u32.to_le_bytes());
        put(&mut self.dir, 8, fd);
        put(&mut self.dir, 16, capacity as u64);
        self.call()
    }
    fn entry(&mut self, ino: u64, name: &[u8]) -> [u64; 4] {
        let len = (19 + name.len() + 1 + 7) & !7;
        self.dir[4..8].copy_from_slice(&3_u32.to_le_bytes());
        put(&mut self.dir, 24, len as u64);
        put(&mut self.dir, 32, len as u64);
        put(&mut self.dir, 40, 0);
        self.dir[64..].fill(0);
        put(&mut self.dir, 64, ino);
        self.dir[80..82].copy_from_slice(&(len as u16).to_le_bytes());
        self.dir[82] = 4;
        self.dir[83..83 + name.len()].copy_from_slice(name);
        self.fields = [
            word(&self.dir, 8),
            word(&self.dir, 16),
            len as u64,
            len as u64,
            19,
            name.len() as u64,
        ];
        self.call()
    }
    fn eof(&mut self, errno: u64) -> [u64; 4] {
        self.raw = if errno == 0 { EOS } else { errno };
        self.fields = [NONE; 6];
        self.dir[4..8].copy_from_slice(&4_u32.to_le_bytes());
        put(&mut self.dir, 40, raw(errno));
        self.call()
    }
    fn rewind(&mut self, errno: u64) -> [u64; 4] {
        self.raw = raw(errno);
        self.dir[4..8].copy_from_slice(&3_u32.to_le_bytes());
        for at in [24, 32, 40] {
            put(&mut self.dir, at, 0);
        }
        self.call()
    }
    fn close(&mut self, errno: u64) -> [u64; 4] {
        self.dir.clear();
        self.raw = raw(errno);
        self.call()
    }
}
fn before_stream(cap: usize, child_dev: u64, parent_dev: u64, parent_ino: u64) -> Sim {
    let mut s = Sim::new(cap);
    assert_eq!(s.call(), [1, 0, 0, 0]);
    assert_eq!(s.metadata(child_dev, 11, 0o40755, 4096), [2, 0, 0, 0]);
    assert_eq!(s.metadata(1, 2, 0o40755, 4096), [12, 0, 0, 0]);
    assert_eq!(s.call(), [3, (-100_i64) as u64, 0, 0]);
    s.raw = 5;
    assert_eq!(s.call(), [4, 5, 0, 0]);
    assert_eq!(
        s.metadata(parent_dev, parent_ino, 0o40755, 4096),
        [4, 5, 0, 0]
    );
    s
}
fn scanning(cap: usize, child_dev: u64, parent_dev: u64, parent_ino: u64) -> Sim {
    let mut s = before_stream(cap, child_dev, parent_dev, parent_ino);
    assert_eq!(
        s.metadata(parent_dev, parent_ino, 0o40755, 4096),
        [6, 5, 0, 0]
    );
    assert_eq!(s.call(), [7, 5, 0, 0]);
    assert_eq!(s.call(), [8, 5, 32768, 0]);
    assert_eq!(s.allocate(5, 32768), [9, 5, 32768, 0]);
    s
}
fn fail_after_cleanup(s: &mut Sim, expected: u64, first: [u64; 4]) {
    assert_eq!(first[0], 5);
    let next = s.close(9);
    if next[0] == 5 {
        assert_eq!(s.close(4), [0, expected, 0, 0]);
    } else {
        assert_eq!(next, [0, expected, 0, 0]);
    }
}

#[test]
fn fixed_sizes_root_and_atomic_input_rejections() {
    for (capacity, errno) in [(0, 22), (1, 34)] {
        let mut s = Sim::new(capacity);
        let before = s.path.clone();
        assert_eq!(s.call(), [0, errno, 0, 0]);
        assert_eq!(s.path, before);
    }
    let mut s = Sim::new(2);
    assert_eq!(s.call()[0], 1);
    assert_eq!(s.metadata(1, 2, 0o40755, 4096)[0], 2);
    assert_eq!(s.metadata(1, 2, 0o40755, 4096)[0], 12);
    assert_eq!(s.call(), [0, 0, 0, 2]);
    assert_eq!(s.path, b"/\0");
    let s = Sim::new(16);
    let valid = s.input();
    assert_eq!(invoke(&valid, &mut vec![7; 16], 255).0, u32::MAX - 1);
    let mut malformed = vec![valid[..463].to_vec(), [valid.clone(), vec![0]].concat()];
    for (at, value) in [
        (0, 0),
        (8, 16),
        (16, 1),
        (24, 17),
        (152, 1),
        (192, 1),
        (200, 1),
        (248, 1),
        (256, 17),
        (264, 1),
    ] {
        let mut input = valid.clone();
        put(&mut input, at, value);
        malformed.push(input);
    }
    for input in malformed {
        for out in [0, 256] {
            assert_eq!(invoke(&input, &mut vec![7; 16], out).0, INVALID);
        }
    }
    let s = scanning(64, 1, 1, 2);
    let mut input = s.input();
    put(&mut input, 248, 1);
    input.truncate(465);
    assert_eq!(invoke(&input, &mut vec![7; 64], 256).0, INVALID);
}

#[test]
fn parent_scan_and_exact_fixed_capacity() {
    for capacity in [5, 6, 64] {
        let mut s = scanning(capacity, 1, 1, 2);
        assert_eq!(s.entry(11, b"leaf"), [11, 5, 19, 4]);
        let action = s.metadata(1, 11, 0o40755, 4096);
        if capacity == 5 {
            fail_after_cleanup(&mut s, 34, action);
        } else {
            assert_eq!(action, [12, 0, 0, 0]);
            assert_eq!(s.call(), [5, 5, 1, 0]);
            assert_eq!(s.close(0), [0, 0, (capacity - 6) as u64, 6]);
            assert_eq!(&s.path[capacity - 6..], b"/leaf\0");
        }
    }
}

#[test]
fn inode_hint_retry_and_rewind_error_priority() {
    let mut s = scanning(64, 1, 1, 2);
    assert_eq!(s.entry(999, b"leaf"), [9, 5, 32768, 0]);
    assert_eq!(s.eof(0), [10, 5, 32768, 0]);
    assert_eq!(s.rewind(0), [9, 5, 32768, 0]);
    assert_eq!(s.entry(999, b"leaf"), [11, 5, 19, 4]);
    assert_eq!(s.metadata(1, 11, 0o40755, 4096), [12, 0, 0, 0]);
    assert_eq!(s.call(), [5, 5, 1, 0]);
    assert_eq!(s.close(0), [0, 0, 58, 6]);
    let mut s = scanning(64, 1, 1, 2);
    assert_eq!(s.eof(0), [10, 5, 32768, 0]);
    assert_eq!(s.rewind(4), [9, 5, 32768, 0]);
    let action = s.eof(0);
    fail_after_cleanup(&mut s, 4, action);
    let mut dot = scanning(64, 1, 1, 2);
    assert_eq!(dot.eof(0)[0], 10);
    assert_eq!(dot.rewind(4)[0], 9);
    assert_eq!(dot.entry(11, b".")[0], 9);
    let action = dot.eof(0);
    fail_after_cleanup(&mut dot, 2, action);
    let mut s = scanning(64, 1, 1, 2);
    assert_eq!(s.eof(0)[0], 10);
    assert_eq!(s.rewind(4)[0], 9);
    assert_eq!(s.entry(11, b"leaf")[0], 11);
    s.raw = raw(5);
    assert_eq!(s.call()[0], 9);
    let action = s.eof(0);
    fail_after_cleanup(&mut s, 2, action);
}

#[test]
fn entry_observations_and_mount_boundary() {
    let mut s = scanning(64, 7, 1, 2);
    assert_eq!(s.entry(999, b"mount"), [11, 5, 19, 5]);
    s.raw = raw(5);
    assert_eq!(s.call(), [9, 5, 32768, 0]);
    assert_eq!(s.entry(999, b"link")[0], 11);
    assert_eq!(s.metadata(7, 11, 0o120777, 4096)[0], 9);
    assert_eq!(s.entry(999, b"wrong-device")[0], 11);
    assert_eq!(s.metadata(8, 11, 0o40755, 4096)[0], 9);
    assert_eq!(s.entry(999, b"wrong-inode")[0], 11);
    assert_eq!(s.metadata(7, 12, 0o40755, 4096)[0], 9);
    assert_eq!(s.entry(999, &[0xff, b'x'])[0], 11);
    assert_eq!(s.metadata(7, 11, 0o40755, 4096)[0], 12);
    assert_eq!(s.call()[0], 5);
    assert_eq!(s.close(0), [0, 0, 60, 4]);
    assert_eq!(&s.path[60..], &[b'/', 0xff, b'x', 0]);
    for (offset, length) in [(18, 1), (19, 0), (32768, 1), (19, u64::MAX)] {
        let mut s = scanning(64, 1, 1, 2);
        s.dir[4..8].copy_from_slice(&3_u32.to_le_bytes());
        put(&mut s.dir, 24, 24);
        put(&mut s.dir, 32, 24);
        s.fields = [5, 32768, 24, 24, offset, length];
        assert_eq!(invoke(&s.input(), &mut vec![7; 64], 256).0, INVALID);
    }
}

#[test]
fn two_descriptor_failure_cleanup_and_close_errors() {
    for failure_at_parent_stat in [false, true] {
        let mut s = scanning(64, 1, 1, 33);
        assert_eq!(s.entry(11, b"child")[0], 11);
        assert_eq!(s.metadata(1, 11, 0o40755, 4096)[0], 12);
        assert_eq!(s.call(), [3, 5, 0, 0]);
        s.raw = 6;
        assert_eq!(s.call(), [4, 6, 0, 0]);
        if failure_at_parent_stat {
            s.raw = raw(13);
            assert_eq!(s.call(), [5, 5, 1, 0]);
            assert_eq!(s.close(5), [5, 6, 0, 0]);
            assert_eq!(s.close(4), [0, 13, 0, 0]);
        } else {
            assert_eq!(s.metadata(1, 2, 0o40755, 4096), [5, 5, 1, 0]);
            assert_eq!(s.close(5), [5, 6, 0, 0]);
            assert_eq!(s.close(4), [0, 5, 0, 0]);
        }
    }
    let mut s = scanning(64, 1, 1, 2);
    assert_eq!(s.entry(11, b"leaf")[0], 11);
    assert_eq!(s.metadata(1, 11, 0o40755, 4096)[0], 12);
    assert_eq!(s.call(), [5, 5, 1, 0]);
    assert_eq!(s.close(5), [0, 5, 0, 0]);
}

#[test]
fn fdopendir_observation_order_and_failures() {
    let mut s = before_stream(64, 1, 1, 2);
    let action = s.metadata(1, 2, 0o100644, 4096);
    fail_after_cleanup(&mut s, 20, action);
    for (flags, errno) in [(2097152, 9), (1, 22), (raw(4), 4)] {
        let mut s = before_stream(64, 1, 1, 2);
        assert_eq!(s.metadata(1, 2, 0o40755, 4096), [6, 5, 0, 0]);
        s.raw = flags;
        let action = s.call();
        fail_after_cleanup(&mut s, errno, action);
    }
    let mut s = before_stream(64, 1, 1, 2);
    assert_eq!(s.metadata(1, 2, 0o40755, u64::MAX), [6, 5, 0, 0]);
    assert_eq!(s.call(), [7, 5, 0, 0]);
    assert_eq!(s.call(), [8, 5, 1048576, 0]);
    s.raw = raw(12);
    let action = s.call();
    fail_after_cleanup(&mut s, 12, action);
    let mut s = before_stream(64, 1, 1, 2);
    assert_eq!(s.metadata(1, 2, 0o40755, 65536)[0], 6);
    assert_eq!(s.call()[0], 7);
    s.raw = raw(4);
    let action = s.call();
    fail_after_cleanup(&mut s, 4, action);
    for first in [true, false] {
        let mut s = Sim::new(64);
        assert_eq!(s.call()[0], 1);
        if !first {
            assert_eq!(s.metadata(1, 11, 0o40755, 4096)[0], 2);
        }
        s.raw = raw(13);
        assert_eq!(s.call(), [0, 13, 0, 0]);
    }
}

#[test]
fn unmatched_eof_and_read_error_domains() {
    let mut s = scanning(64, 1, 1, 2);
    assert_eq!(s.eof(0)[0], 10);
    assert_eq!(s.rewind(0)[0], 9);
    let action = s.eof(0);
    fail_after_cleanup(&mut s, 2, action);
    for errno in [4, 5, 13, 4095] {
        let mut s = scanning(64, 1, 1, 2);
        let action = s.eof(errno);
        fail_after_cleanup(&mut s, errno, action);
    }
    for status in [4096, 0x1_0000_0001, u64::MAX] {
        let mut s = scanning(64, 1, 1, 2);
        s.raw = status;
        s.fields = [NONE; 6];
        assert_eq!(invoke(&s.input(), &mut vec![7; 64], 256).0, INVALID);
    }
}

unsafe extern "C" {
    fn trnm_node_getcwd_entries_hia_v1(frame: *mut u8, len: usize, fields: *mut u64) -> u64;
}
#[test]
fn private_iterator_yields_dot_records_to_outer_hia() {
    for name in [&b"."[..], &b".."[..], &b"\xff"[..]] {
        let mut bytes = vec![0xa7; 64 + 32768 + 32];
        let frame = &mut bytes[16..16 + 64 + 32768];
        frame.fill(0);
        frame[..4].copy_from_slice(b"NDN1");
        frame[4..8].copy_from_slice(&3_u32.to_le_bytes());
        put(frame, 8, 2147483647);
        put(frame, 16, 32768);
        put(frame, 32, 24);
        frame[80..82].copy_from_slice(&24_u16.to_le_bytes());
        frame[83..83 + name.len()].copy_from_slice(name);
        let mut fields = [NONE; 8];
        fields[0] = 7;
        fields[7] = 7;
        // SAFETY: a complete prepopulated record requests no syscall; fd is
        // never opened, closed, or dereferenced by this successful parse.
        let status = unsafe {
            trnm_node_getcwd_entries_hia_v1(
                frame.as_mut_ptr(),
                frame.len(),
                fields.as_mut_ptr().add(1),
            )
        };
        assert_eq!(status, 0);
        assert_eq!(
            fields,
            [7, 2147483647, 32768, 24, 24, 19, name.len() as u64, 7]
        );
        assert_eq!(&bytes[16 + 83..16 + 83 + name.len()], name);
        assert!(bytes[..16]
            .iter()
            .chain(bytes[16 + 64 + 32768..].iter())
            .all(|v| *v == 0xa7));
    }
}
