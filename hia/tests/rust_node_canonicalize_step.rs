#![deny(warnings)]
unsafe extern "C" {
    fn trnm_node_canonicalize_step_hia_v1(
        i: *const u8,
        il: usize,
        s: *mut u8,
        sl: usize,
        a: *mut u8,
        al: usize,
    ) -> u32;
}
fn w(a: &[u8], n: usize) -> usize {
    u64::from_le_bytes(a[n * 8..n * 8 + 8].try_into().unwrap()) as usize
}
struct M {
    input: Vec<u8>,
    state: Vec<u8>,
    a: Vec<u8>,
}
impl M {
    fn new(path: &[u8]) -> Self {
        let mut input = vec![0; 32];
        input[..4].copy_from_slice(b"NCR1");
        input[8..16].copy_from_slice(&(path.len() as u64).to_le_bytes());
        input.extend_from_slice(path);
        input.push(0);
        let mut m = Self {
            input,
            state: vec![0; 3200],
            a: vec![0; 64],
        };
        m.step();
        m
    }
    fn step(&mut self) {
        let mut s = vec![0x91; self.state.len() + 32];
        s[16..16 + self.state.len()].copy_from_slice(&self.state);
        let mut a = [0x6e; 96];
        let r = unsafe {
            trnm_node_canonicalize_step_hia_v1(
                self.input.as_ptr(),
                self.input.len(),
                s.as_mut_ptr().add(16),
                self.state.len(),
                a.as_mut_ptr().add(16),
                64,
            )
        };
        assert_eq!(
            r,
            0,
            "phase {} event {}",
            w(&self.state, 1),
            u32::from_le_bytes(self.input[4..8].try_into().unwrap())
        );
        assert_eq!(&s[..16], &[0x91; 16]);
        assert_eq!(&s[s.len() - 16..], &[0x91; 16]);
        assert_eq!(&a[..16], &[0x6e; 16]);
        assert_eq!(&a[80..], &[0x6e; 16]);
        self.state.copy_from_slice(&s[16..s.len() - 16]);
        self.a.copy_from_slice(&a[16..80]);
        assert_eq!(w(&self.a, 7), 0);
        assert_eq!(w(&self.a, 6), w(&self.state, 1));
    }
    fn kind(&self) -> usize {
        w(&self.a, 0)
    }
    fn path(&self) -> Vec<u8> {
        self.state[w(&self.a, 2)..w(&self.a, 2) + w(&self.a, 3)].to_vec()
    }
    fn reply(&mut self, status: u64, bytes: &[u8]) {
        let kind = self.kind();
        let event: u32 = match kind {
            1 => 1,
            2 => 2,
            3 => 3,
            6 => 5,
            _ => panic!("not observation {kind}"),
        };
        if status == 0 && (kind == 1 || kind == 2 || kind == 6) {
            let at = w(&self.a, 4);
            assert!(bytes.len() <= w(&self.a, 5));
            self.state[at..at + bytes.len()].copy_from_slice(bytes);
        } else {
            assert!(bytes.is_empty());
        }
        self.input[4..8].copy_from_slice(&event.to_le_bytes());
        self.input[16..24].copy_from_slice(&status.to_le_bytes());
        let count = if status == 0 && kind != 3 {
            bytes.len() as u64
        } else {
            0
        };
        self.input[24..32].copy_from_slice(&count.to_le_bytes());
        self.step();
    }
    fn grow(&mut self, fail: bool) {
        assert_eq!(self.kind(), 4);
        if !fail {
            self.state.resize(w(&self.a, 5), 0);
        }
        self.input[4..8].copy_from_slice(&4u32.to_le_bytes());
        self.input[16..24].copy_from_slice(&(if fail { 12u64 } else { 0 }).to_le_bytes());
        self.input[24..32].copy_from_slice(&0u64.to_le_bytes());
        self.step();
    }
    fn finish_ordinary(&mut self) -> Vec<u8> {
        loop {
            match self.kind() {
                0 => return self.path(),
                2 => self.reply(22, b""),
                3 => self.reply(0, b""),
                4 => self.grow(false),
                x => panic!("unexpected action {x} status {}", w(&self.a, 1)),
            }
        }
    }
}
#[test]
fn frames_atomic_rejection_and_initial_domain_errors() {
    let root = M::new(b"/");
    assert_eq!(root.kind(), 0);
    assert_eq!(root.path(), b"/");
    let empty = M::new(b"");
    assert_eq!((empty.kind(), w(&empty.a, 1)), (5, 2));
    let nul = M::new(b"/x\0y");
    assert_eq!((nul.kind(), w(&nul.a, 1)), (5, 0x1_0000_0002));
    let mut base = vec![0; 34];
    base[..4].copy_from_slice(b"NCR1");
    base[8..16].copy_from_slice(&1u64.to_le_bytes());
    base[32] = b'/';
    for bad in 0..7 {
        let mut input = base.clone();
        let mut state = vec![0u8; 3200];
        let mut action = vec![0xa5; 64];
        let mut sl = state.len();
        let mut al = action.len();
        match bad {
            0 => input[0] ^= 1,
            1 => input[8] = 2,
            2 => input[33] = 1,
            3 => input[4] = 7,
            4 => state[0] = 1,
            5 => sl = 127,
            6 => al = 63,
            _ => unreachable!(),
        };
        let saved_state = state.clone();
        let saved_action = action.clone();
        let code = unsafe {
            trnm_node_canonicalize_step_hia_v1(
                input.as_ptr(),
                input.len(),
                state.as_mut_ptr(),
                sl,
                action.as_mut_ptr(),
                al,
            )
        };
        assert_eq!(code, if bad == 6 { u32::MAX - 1 } else { u32::MAX });
        assert_eq!(state, saved_state);
        assert_eq!(action, saved_action);
    }
}
#[test]
fn component_order_and_suffix_error_precedence() {
    let mut m = M::new(b"/a/../b/./c");
    assert_eq!(m.path(), b"/a");
    m.reply(22, b"");
    assert_eq!((m.kind(), m.path()), (3, b"/a/".to_vec()));
    m.reply(0, b"");
    assert_eq!((m.kind(), m.path()), (2, b"/b".to_vec()));
    m.reply(22, b"");
    assert_eq!((m.kind(), m.path()), (2, b"/b/c".to_vec()));
    m.reply(22, b"");
    assert_eq!((m.kind(), m.path()), (0, b"/b/c".to_vec()));
    let mut missing = M::new(b"/missing/");
    missing.reply(2, b"");
    assert_eq!((missing.kind(), missing.path()), (3, b"/missing/".to_vec()));
    missing.reply(13, b"");
    assert_eq!((missing.kind(), w(&missing.a, 1)), (5, 13));
    for errno in [4u64, 5, 13, 36, 38, 40] {
        let mut e = M::new(b"/leaf");
        e.reply(errno, b"");
        assert_eq!((e.kind(), w(&e.a, 1)), (5, errno as usize));
    }
    for path in [b"/a/./".as_slice(), b"/a/..", b"/a/../next"] {
        let mut a = M::new(path);
        a.reply(22, b"");
        assert_eq!(a.kind(), 3);
    }
}
#[test]
fn cwd_fallback_and_growth_are_hia_actions() {
    let mut m = M::new(b"file");
    assert_eq!(m.kind(), 1);
    m.reply(0, b"(unreachable)/cwd\0");
    assert_eq!(m.kind(), 6);
    m.reply(34, b"");
    assert_eq!((m.kind(), w(&m.a, 2)), (4, 1));
    m.grow(false);
    assert_eq!((m.kind(), w(&m.a, 5)), (1, 2048));
    m.reply(36, b"");
    assert_eq!(m.kind(), 6);
    m.reply(0, b"/actual\0");
    assert_eq!((m.kind(), m.path()), (2, b"/actual/file".to_vec()));
    assert_eq!(m.finish_ordinary(), b"/actual/file");
    let mut denied = M::new(b".");
    denied.reply(4, b"");
    assert_eq!((denied.kind(), w(&denied.a, 1)), (5, 4));
    let mut allocation = M::new(b".");
    allocation.reply(34, b"");
    allocation.grow(true);
    assert_eq!((allocation.kind(), w(&allocation.a, 1)), (5, 12));
}
#[test]
fn three_buffers_expand_and_preserve_overlapping_suffixes() {
    let mut m = M::new(b"/s");
    m.reply(0, &vec![b'.'; 1023]);
    assert_eq!((m.kind(), w(&m.a, 2)), (4, 3));
    m.grow(false);
    assert_eq!(w(&m.a, 5), 2047);
    m.reply(0, b"target");
    assert_eq!(m.finish_ordinary(), b"/target");
    let mut overlap = M::new(b"/one/next/tail");
    overlap.reply(0, b"../prefix");
    assert_eq!(overlap.path(), b"/prefix");
    overlap.reply(0, b"new");
    assert_eq!(overlap.finish_ordinary(), b"/new/next/tail");
    let mut original = b"/s/".to_vec();
    original.extend(vec![b'd'; 400]);
    let mut extra = M::new(&original);
    let mut target = vec![b'/'; 700];
    target.push(b't');
    extra.reply(0, &target);
    assert_eq!((extra.kind(), w(&extra.a, 2)), (4, 2));
    extra.grow(false);
    let mut expected = b"/t/".to_vec();
    expected.extend(vec![b'd'; 400]);
    assert_eq!(extra.finish_ordinary(), expected);
    let mut original = vec![b'/'];
    original.extend(vec![b'a'; 1100]);
    let mut rname = M::new(&original);
    assert_eq!((rname.kind(), w(&rname.a, 2)), (4, 1));
    rname.grow(false);
    assert_eq!(rname.path(), original);
    assert_eq!(rname.finish_ordinary(), original);
}
#[test]
fn link_threshold_and_terminal_errors_remain_exact() {
    let mut m = M::new(b"/s");
    for n in 1..=40 {
        m.reply(0, b"s");
        assert_eq!(m.kind(), 2);
        assert_eq!(w(&m.state, 9), n);
    }
    m.reply(0, b"s");
    assert_eq!((m.kind(), w(&m.a, 1)), (5, 40));
    let mut a = M::new(b"/s/");
    a.reply(22, b"");
    a.reply(4, b"");
    assert_eq!((a.kind(), w(&a.a, 1)), (5, 4));
}
