//! Pure HIA state tests. The fixed std oracle receives controlled observations;
//! this harness never calls filesystem syscalls.
use std::{ffi::OsStr, os::unix::ffi::OsStrExt, path::Path};
const HEADER: usize = 96;
const INVALID: u32 = u32::MAX;
const SHORT: u32 = u32::MAX - 1;
const NUL: u64 = 0x1_0000_0002;
type Action = [u64; 16];
unsafe extern "C" {
    fn trnm_node_directory_create_all_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        scratch: *mut u8,
        scratch_len: usize,
    ) -> u32;
}
fn word(frame: &mut [u8], at: usize, value: u64) {
    frame[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn initial(path: &[u8], cache: u64) -> Vec<u8> {
    let mut f = vec![0; HEADER];
    f[..4].copy_from_slice(b"NDA1");
    word(&mut f, 32, cache);
    word(&mut f, 40, cache);
    f.extend_from_slice(path);
    f.push(0);
    f
}
fn phase(f: &[u8]) -> u32 {
    u32::from_le_bytes(f[4..8].try_into().unwrap())
}
fn observe(mut f: Vec<u8>, a: Action, raw: i64, mode: u64, cache: u64) -> Vec<u8> {
    f[4..8].copy_from_slice(&(a[0] as u32).to_le_bytes());
    for (at, v) in [
        (8, a[2]),
        (16, a[3]),
        (24, a[4]),
        (48, raw as u64),
        (56, mode),
        (64, a[6]),
        (72, a[7]),
    ] {
        word(&mut f, at, v);
    }
    if a[0] == 1 {
        word(&mut f, 32, cache);
        word(&mut f, 40, cache);
    }
    if a[0] == 2 || a[0] == 4 {
        word(&mut f, 40, cache);
    }
    f
}
fn invoke(input: &[u8], capacity: usize) -> (u32, Action) {
    assert!(capacity <= 256);
    let before = input.to_vec();
    let mut output = [0xa7; 288];
    let mut scratch = [0x39; 32];
    let status = unsafe {
        trnm_node_directory_create_all_step_hia_v1(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr().add(16),
            capacity,
            scratch.as_mut_ptr(),
            scratch.len(),
        )
    };
    assert_eq!(input, before);
    assert_eq!(scratch, [0x39; 32]);
    assert_eq!(&output[..16], &[0xa7; 16]);
    let mut a = [0; 16];
    if status == 0 {
        assert!(capacity >= 128);
        for (j, v) in a.iter_mut().enumerate() {
            *v = u64::from_le_bytes(output[16 + j * 8..24 + j * 8].try_into().unwrap());
        }
        assert_eq!(&output[144..], &[0xa7; 144]);
        assert_eq!(a[0], a[12]);
        assert_eq!(&a[13..], &[0; 3]);
        assert!(a[8] <= 2);
        if a[0] == 0 {
            assert_eq!(&a[2..8], &[0; 6]);
            assert_eq!(&a[9..], &[0; 7]);
        }
    } else {
        assert_eq!(output, [0xa7; 288]);
    }
    (status, a)
}
fn next(input: &[u8]) -> Action {
    let (s, a) = invoke(input, 128);
    assert_eq!(s, 0);
    a
}

// The original iterator is Copy: the second use restarts at the complete path.
fn oracle(
    path: &[u8],
    missing: usize,
    stop_errno: i32,
    directory: bool,
) -> (Result<(), i32>, Vec<(bool, Vec<u8>)>) {
    let p = Path::new(OsStr::from_bytes(path));
    let mut calls = Vec::new();
    let mut count = 0;
    let mut mkdir = |p: &Path, calls: &mut Vec<(bool, Vec<u8>)>| {
        calls.push((false, p.as_os_str().as_bytes().to_vec()));
        count += 1;
        if count <= missing {
            Err(2)
        } else if stop_errno != 0 {
            Err(stop_errno)
        } else {
            Ok(())
        }
    };
    if p == Path::new("") || p.parent().is_none() {
        return (Ok(()), calls);
    }
    let ancestors = p.ancestors();
    let mut uncreated = 0;
    for ancestor in ancestors {
        if ancestor == Path::new("") || ancestor.parent().is_none() {
            break;
        }
        match mkdir(ancestor, &mut calls) {
            Ok(()) => break,
            Err(2) => uncreated += 1,
            Err(17) => {
                calls.push((true, ancestor.as_os_str().as_bytes().to_vec()));
                if directory {
                    break;
                } else {
                    return (Err(17), calls);
                }
            }
            Err(e) => return (Err(e), calls),
        }
    }
    let mut pending = Vec::with_capacity(uncreated);
    pending.extend(ancestors.take(uncreated));
    for p in pending.iter().rev() {
        if let Err(e) = mkdir(p, &mut calls) {
            if e != 17 {
                return (Err(e), calls);
            }
            calls.push((true, p.as_os_str().as_bytes().to_vec()));
            if !directory {
                return (Err(e), calls);
            }
        }
    }
    (Ok(()), calls)
}
fn drive(
    path: &[u8],
    missing: usize,
    stop_errno: i32,
    directory: bool,
) -> (Result<(), i32>, Vec<(bool, Vec<u8>)>) {
    let mut f = initial(path, 1);
    let mut calls = Vec::new();
    let mut count = 0;
    for _ in 0..(path.len() + 2) * 8 {
        let a = next(&f);
        match a[0] {
            0 => return (if a[1] == 0 { Ok(()) } else { Err(a[1] as i32) }, calls),
            1 => {
                assert_eq!((a[9], a[10], a[11]), (83, 511, 0));
                calls.push((false, path[..a[5] as usize].to_vec()));
                count += 1;
                let error = if count <= missing { 2 } else { stop_errno };
                f = observe(f, a, -i64::from(error), 0, 1);
            }
            2 => {
                assert_eq!((a[9], a[10], a[11]), (332, 0, 4095));
                calls.push((true, path[..a[5] as usize].to_vec()));
                f = observe(f, a, 0, if directory { 0o40755 } else { 0o100644 }, 1);
            }
            _ => panic!("unexpected action with Present cache: {a:?}"),
        }
    }
    panic!("finite controlled operation did not terminate");
}

#[test]
fn mkdir_ancestor_extents_match_locked_path_components() {
    let mut paths = vec![
        Vec::new(),
        b"/".to_vec(),
        b"////".to_vec(),
        b".".to_vec(),
        b"./".to_vec(),
        b"././".to_vec(),
        b"/./".to_vec(),
        b"a//b/./c//".to_vec(),
        b"./a/../b".to_vec(),
        b"../a/../../b".to_vec(),
        b"\\x\\y".to_vec(),
        [vec![b'a'; 383], b"/b".to_vec()].concat(),
        [vec![b'b'; 384], b"/./c".to_vec()].concat(),
    ];
    let alphabet = [b'a', b'/', b'.', 0xff];
    for len in 1..=4_u32 {
        for mut n in 0..4_usize.pow(len) {
            let mut p = vec![0; len as usize];
            for v in &mut p {
                *v = alphabet[n % 4];
                n /= 4;
            }
            paths.push(p);
        }
    }
    for p in paths {
        let count = Path::new(OsStr::from_bytes(&p)).ancestors().count();
        for missing in 0..=count {
            assert_eq!(
                drive(&p, missing, 0, true),
                oracle(&p, missing, 0, true),
                "path={p:?} missing={missing}"
            );
        }
    }
}
#[test]
fn mkdir_ascending_descending_errors_and_eexist_races_match_oracle() {
    for p in [b"a/b/c".as_slice(), b"./a//b/../c/.", b"/a//b/./c", b"."] {
        for missing in 0..=5 {
            for error in [0, 1, 2, 4, 5, 13, 17, 20, 28, 30, 36, 40, 4095] {
                for is_dir in [false, true] {
                    assert_eq!(
                        drive(p, missing, error, is_dir),
                        oracle(p, missing, error, is_dir)
                    );
                }
            }
        }
    }
    let begin = initial(b"a/b", 1);
    let first = next(&begin);
    for errno in 1..=4095_i64 {
        let returned = observe(begin.clone(), first, -errno, 0, 1);
        let a = next(&returned);
        if errno == 2 {
            assert_eq!(a[0], 1);
            assert_eq!(&b"a/b"[..a[5] as usize], b"a");
        } else if errno == 17 {
            assert_eq!(a[0], 2);
        } else {
            assert_eq!((a[0], a[1]), (0, errno as u64));
        }
        let mut descending = returned;
        word(&mut descending, 8, 1);
        word(&mut descending, 24, 1);
        let b = next(&descending);
        if errno == 17 {
            assert_eq!(b[0], 2);
        } else {
            assert_eq!((b[0], b[1]), (0, errno as u64));
        }
    }
    for p in [b"\0".as_slice(), b"a\0/b", b"/x\0/."] {
        let a = next(&initial(p, 0));
        assert_eq!((a[0], a[1]), (0, NUL));
    }
}

#[test]
fn mkdir_metadata_cache_probe_and_full_mode_semantics() {
    for cache in 0..=2 {
        let f = initial(b"d", cache);
        let a = next(&f);
        let exists = observe(f, a, -17, 0, cache);
        let m = next(&exists);
        assert_eq!(m[0], if cache == 2 { 4 } else { 2 });
        for mode in [0, 0o100644, 0o120777, 0o40700, 0o040000, 0xffff] {
            let done = next(&observe(exists.clone(), m, 0, mode, cache));
            assert_eq!(
                (done[0], done[1]),
                (0, if mode & 0o170000 == 0o040000 { 0 } else { 17 })
            );
            assert_eq!(done[8], if cache == 0 { 1 } else { 0 });
        }
        if cache == 2 {
            let done = next(&observe(exists.clone(), m, 0, 0xffff_4000, 2));
            assert_eq!((done[0], done[1]), (0, 0));
            for e in [1, 2, 4, 5, 13, 14, 38, 4095] {
                assert_eq!(next(&observe(exists.clone(), m, -e, 0, 2))[1], 17);
            }
            continue;
        }
        for latest in 0..=2 {
            for e in [1, 2, 4, 5, 13, 14, 38, 4095] {
                let failed = observe(exists.clone(), m, -e, 0, latest);
                let p = next(&failed);
                if latest == 1 {
                    assert_eq!((p[0], p[1]), (0, 17));
                    continue;
                }
                assert_eq!((p[0], p[7], p[9], p[11]), (3, e as u64, 332, 4095));
                for probe_errno in [0, 1, 4, 14, 38, 4095] {
                    let probe = observe(failed.clone(), p, -probe_errno, 0, latest);
                    let fallback = next(&probe);
                    if probe_errno == 14 {
                        assert_eq!((fallback[0], fallback[1], fallback[8]), (0, 17, 1));
                    } else {
                        assert_eq!((fallback[0], fallback[8], fallback[9]), (4, 2, 262));
                        for (raw, mode, want) in
                            [(0, 0o40755, 0), (0, 0o100644, 17), (-4, 0, 17), (-2, 0, 17)]
                        {
                            let done = next(&observe(probe.clone(), fallback, raw, mode, 2));
                            assert_eq!((done[0], done[1]), (0, want));
                        }
                    }
                }
            }
        }
    }
}
#[test]
fn mkdir_malformed_and_short_frames_preserve_all_spans() {
    let seed = initial(b"a/b", 0);
    let mkdir = observe(seed.clone(), next(&seed), -17, 0, 0);
    let statx = observe(mkdir.clone(), next(&mkdir), -13, 0, 0);
    let probe = observe(statx.clone(), next(&statx), -14, 0, 0);
    let fallback_seed = initial(b"a/b", 2);
    let fallback_mkdir = observe(fallback_seed.clone(), next(&fallback_seed), -17, 0, 2);
    let fallback = observe(fallback_mkdir.clone(), next(&fallback_mkdir), 0, 0o40755, 2);
    let mut bad: Vec<Vec<u8>> = (0..97).map(|n| seed[..n].to_vec()).collect();
    for at in [0, 4, 8, 16, 24, 48, 56, 64, 72, 80, 88] {
        let mut b = seed.clone();
        b[at] ^= 0x80;
        bad.push(b);
    }
    for at in [32, 40] {
        let mut b = seed.clone();
        word(&mut b, at, u64::MAX);
        bad.push(b);
    }
    let mut tail = seed.clone();
    *tail.last_mut().unwrap() = 1;
    bad.push(tail);
    for at in [8, 16, 24] {
        let mut b = mkdir.clone();
        word(&mut b, at, u64::MAX);
        bad.push(b);
    }
    for raw in [1_u64, 1 << 32, 1 << 63, (-4096_i64) as u64] {
        let mut b = mkdir.clone();
        word(&mut b, 48, raw);
        bad.push(b);
    }
    let mut nul = mkdir.clone();
    nul[HEADER] = 0;
    bad.push(nul);
    let mut fake = mkdir.clone();
    word(&mut fake, 24, 1);
    bad.push(fake);
    let mut fake = mkdir.clone();
    word(&mut fake, 8, 1);
    bad.push(fake);
    let mut wrong_cache = statx.clone();
    word(&mut wrong_cache, 32, 2);
    bad.push(wrong_cache);
    let mut wrong_mode = statx.clone();
    word(&mut wrong_mode, 56, 1);
    bad.push(wrong_mode);
    let mut probe_cache = probe.clone();
    word(&mut probe_cache, 40, 1);
    bad.push(probe_cache);
    let mut saved = probe.clone();
    word(&mut saved, 72, 0);
    bad.push(saved);
    let mut large = fallback.clone();
    word(&mut large, 56, 1 << 32);
    bad.push(large);
    let mut nul_bad = initial(b"a\0b", 0);
    word(&mut nul_bad, 88, 1);
    bad.push(nul_bad);
    for b in bad {
        for capacity in [0, 1, 127, 128, 256] {
            assert_eq!(
                invoke(&b, capacity).0,
                INVALID,
                "phase={}",
                if b.len() >= 8 { phase(&b) } else { 99 }
            );
        }
    }
    for f in [
        seed,
        mkdir,
        statx,
        probe,
        fallback,
        initial(b"", 0),
        initial(b"/./", 2),
        initial(b"a\0b", 0),
    ] {
        for capacity in 0..128 {
            assert_eq!(invoke(&f, capacity).0, SHORT);
        }
        let exact = invoke(&f, 128);
        assert_eq!(exact.0, 0);
        assert_eq!(invoke(&f, 129), exact);
        assert_eq!(invoke(&f, 256), exact);
    }
}
