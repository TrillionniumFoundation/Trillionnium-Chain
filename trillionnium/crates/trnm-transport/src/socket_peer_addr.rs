//! Explicit borrowed Linux x86-64 TCP peer address; ordinary reconnect only.
#![deny(unsafe_op_in_unsafe_fn)]
use std::{
    io,
    net::{Ipv4Addr, Ipv6Addr, SocketAddr, SocketAddrV4, SocketAddrV6, TcpStream},
    os::fd::{AsFd, AsRawFd, BorrowedFd},
};

const GUARD: usize = 16;
const MARK: u8 = 0xa7;
const REQUEST: [u64; 8] = [1, 52, 128, 4, 0, 0, 0, 0];

#[repr(C, align(8))]
struct GuardedStorage {
    before: [u8; GUARD],
    value: [u8; 128],
    after: [u8; GUARD],
}
#[repr(C)]
struct GuardedLen {
    before: u32,
    value: u32,
    after: u32,
}
unsafe extern "C" {
    fn trnm_socket_peer_addr_step_hia_v1(
        i: *const u8,
        n: usize,
        o: *mut u8,
        m: usize,
        s: *mut u8,
        k: usize,
    ) -> u64;
    fn trnm_socket_peer_addr_getpeername_raw_v1(
        fd: i32,
        nr: u64,
        storage: *mut u8,
        len: *mut u32,
    ) -> i64;
}
fn contract() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "SOCKET_PEER_ADDR_NATIVE_CONTRACT",
    )
}
fn step(header: [u64; 4], storage: &[u8; 128]) -> io::Result<[u64; 8]> {
    let mut input = [MARK; 160 + 2 * GUARD];
    for (chunk, value) in input[GUARD..GUARD + 32].chunks_exact_mut(8).zip(header) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    input[GUARD + 32..GUARD + 160].copy_from_slice(storage);
    let original = input;
    let mut output = [MARK; 64 + 2 * GUARD];
    let mut state = [MARK; 8 + 2 * GUARD];
    // Exact synchronous private E3 f0 entry with disjoint live guarded spans.
    let rc = unsafe {
        trnm_socket_peer_addr_step_hia_v1(
            input[GUARD..].as_ptr(),
            160,
            output[GUARD..].as_mut_ptr(),
            64,
            state[GUARD..].as_mut_ptr(),
            8,
        )
    };
    if rc != 0
        || input != original
        || state != [MARK; 8 + 2 * GUARD]
        || output[..GUARD] != [MARK; GUARD]
        || output[GUARD + 64..] != [MARK; GUARD]
    {
        return Err(contract());
    }
    let mut result = [0u64; 8];
    for (value, chunk) in result
        .iter_mut()
        .zip(output[GUARD..GUARD + 64].chunks_exact(8))
    {
        *value = u64::from_le_bytes(chunk.try_into().map_err(|_| contract())?);
    }
    Ok(result)
}
fn selected_result(words: [u64; 8]) -> io::Result<SocketAddr> {
    match words {
        [2, 4, port, addr, 0, 0, 0, 0] if port <= u16::MAX as u64 && addr <= u32::MAX as u64 => {
            Ok(SocketAddr::V4(SocketAddrV4::new(
                Ipv4Addr::from((addr as u32).to_le_bytes()),
                port as u16,
            )))
        }
        [2, 6, port, lo, hi, flow, scope, 0]
            if port <= u16::MAX as u64 && flow <= u32::MAX as u64 && scope <= u32::MAX as u64 =>
        {
            let mut octets = [0; 16];
            octets[..8].copy_from_slice(&lo.to_le_bytes());
            octets[8..].copy_from_slice(&hi.to_le_bytes());
            Ok(SocketAddr::V6(SocketAddrV6::new(
                Ipv6Addr::from(octets),
                port as u16,
                flow as u32,
                scope as u32,
            )))
        }
        [3, errno, 0, 0, 0, 0, 0, 0] if (1..=4095).contains(&errno) => {
            Err(io::Error::from_raw_os_error(errno as i32))
        }
        // Raw diagnostic only: ordinary TCP reconnect admits IPv4/IPv6.
        // This preserves kind/message, not std's private const_error payload.
        [4, 0, 0, 0, 0, 0, 0, 0] => Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "invalid argument",
        )),
        _ => Err(contract()),
    }
}
fn selected_raw(fd: i32) -> io::Result<SocketAddr> {
    let mut storage = GuardedStorage {
        before: [MARK; GUARD],
        value: [0; 128],
        after: [MARK; GUARD],
    };
    let mut len = GuardedLen {
        before: 0xa7a7a7a7,
        value: 128,
        after: 0xa7a7a7a7,
    };
    let action = step([0, 0, 0, 0], &storage.value)?;
    if action != REQUEST {
        return Err(contract());
    }
    // Exactly one authorized borrowed getpeername with independently guarded
    // aligned storage and LP64 socklen_t. No retry, ownership or socket setup.
    let raw = unsafe {
        trnm_socket_peer_addr_getpeername_raw_v1(
            fd,
            action[1],
            storage.value.as_mut_ptr(),
            &mut len.value,
        )
    };
    if storage.before != [MARK; GUARD]
        || storage.after != [MARK; GUARD]
        || len.before != 0xa7a7a7a7
        || len.after != 0xa7a7a7a7
    {
        return Err(contract());
    }
    selected_result(step(
        [1, raw as u64, u64::from(len.value), 0],
        &storage.value,
    )?)
}
fn apply(fd: BorrowedFd<'_>) -> io::Result<SocketAddr> {
    selected_raw(fd.as_raw_fd())
}
/// Selected owner for the ordinary reconnect's current real TCP peer.
/// The caller retains its descriptor and the original deadline/reconnect policy.
pub fn tcp_peer_addr(socket: &TcpStream) -> io::Result<SocketAddr> {
    apply(socket.as_fd())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs::OpenOptions,
        io::{Read, Write},
        net::{Shutdown, TcpListener, UdpSocket},
        os::unix::{fs::OpenOptionsExt, net::UnixStream},
    };
    #[repr(C, align(8))]
    struct Storage([u8; 128]);
    unsafe extern "C" {
        fn getpeername(fd: i32, storage: *mut u8, len: *mut u32) -> i32;
        fn fcntl(fd: i32, cmd: i32, ...) -> i32;
    }
    fn original_decode(b: &[u8; 128], len: usize) -> io::Result<SocketAddr> {
        let family = u16::from_ne_bytes(b[..2].try_into().unwrap());
        match family {
            2 => {
                assert!(len >= 16);
                Ok(SocketAddr::V4(SocketAddrV4::new(
                    Ipv4Addr::from(<[u8; 4]>::try_from(&b[4..8]).unwrap()),
                    u16::from_be_bytes(b[2..4].try_into().unwrap()),
                )))
            }
            10 => {
                assert!(len >= 28);
                Ok(SocketAddr::V6(SocketAddrV6::new(
                    Ipv6Addr::from(<[u8; 16]>::try_from(&b[8..24]).unwrap()),
                    u16::from_be_bytes(b[2..4].try_into().unwrap()),
                    u32::from_ne_bytes(b[4..8].try_into().unwrap()),
                    u32::from_ne_bytes(b[24..28].try_into().unwrap()),
                )))
            }
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "invalid argument",
            )),
        }
    }
    fn original_raw(fd: i32) -> io::Result<SocketAddr> {
        let mut storage = Storage([0; 128]);
        let mut len = 128u32;
        if unsafe { getpeername(fd, storage.0.as_mut_ptr(), &mut len) } == -1 {
            return Err(io::Error::last_os_error());
        }
        original_decode(&storage.0, len as usize)
    }
    fn pair(addr: &str) -> (TcpStream, TcpStream) {
        let l = TcpListener::bind(addr).unwrap();
        let a = TcpStream::connect(l.local_addr().unwrap()).unwrap();
        let (b, _) = l.accept().unwrap();
        (a, b)
    }
    fn fdflags(fd: i32) -> i32 {
        let x = unsafe { fcntl(fd, 1) };
        assert!(x >= 0);
        x
    }
    fn compare_fault(fd: i32, expected: Option<i32>) {
        let a = original_raw(fd).unwrap_err();
        let b = selected_raw(fd).unwrap_err();
        assert_eq!(a.raw_os_error(), b.raw_os_error());
        assert_eq!(a.kind(), b.kind());
        assert_eq!(a.to_string(), b.to_string());
        if let Some(e) = expected {
            assert_eq!(a.raw_os_error(), Some(e));
            assert_eq!(format!("{a:?}"), format!("{b:?}"));
            assert_eq!(a.get_ref().is_some(), b.get_ref().is_some());
        } else {
            assert_eq!(a.kind(), io::ErrorKind::InvalidInput);
            assert_eq!(a.to_string(), "invalid argument");
        }
    }
    #[test]
    fn ipv4_ipv6_typed_peer_addr_matches_original_and_preserves_data() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            let (mut a, mut b) = pair(addr);
            for s in [&a, &b] {
                let fd = s.as_raw_fd();
                let old = fdflags(fd);
                let original = s.peer_addr().unwrap();
                for _ in 0..64 {
                    assert_eq!(tcp_peer_addr(s).unwrap(), original);
                }
                assert_eq!(fdflags(fd), old);
            }
            assert_eq!(tcp_peer_addr(&a).unwrap(), b.local_addr().unwrap());
            assert_eq!(tcp_peer_addr(&b).unwrap(), a.local_addr().unwrap());
            a.write_all(b"x").unwrap();
            let mut one = [0];
            b.read_exact(&mut one).unwrap();
            assert_eq!(one, *b"x");
            b.write_all(b"y").unwrap();
            a.read_exact(&mut one).unwrap();
            assert_eq!(one, *b"y");
        }
    }
    #[test]
    fn cloned_fd_lifetime_half_close_then_real_ebadf() {
        // A closed descriptor number has no remaining ownership. Another
        // parallel test opening a socket can reuse it between F_GETFD,
        // original getpeername and selected getpeername. Run this exact
        // lifetime fixture alone in a fresh process, not a crate-wide lock
        // that unrelated descriptor allocators could bypass.
        const TEST: &str = "socket_peer_addr::tests::cloned_fd_lifetime_half_close_then_real_ebadf";
        const CHILD: &str = "TRNM_SOCKET_PEER_ADDR_LIFETIME_TEST_CHILD";
        const ARGS: [&str; 5] = [
            "--exact",
            TEST,
            "--test-threads=1",
            "--nocapture",
            "--format=pretty",
        ];
        let isolated = std::env::var_os(CHILD).as_deref() == Some(std::ffi::OsStr::new("1"))
            && std::env::args_os()
                .skip(1)
                .eq(ARGS.map(std::ffi::OsString::from));
        if !isolated {
            let child = std::process::Command::new(std::env::current_exe().unwrap())
                .args(ARGS)
                .env(CHILD, "1")
                .output()
                .unwrap();
            let stdout = String::from_utf8(child.stdout).unwrap();
            assert!(
                child.status.success()
                    && stdout.contains(&format!("test {TEST} ... ok"))
                    && stdout.contains("test result: ok. 1 passed; 0 failed; 0 ignored;"),
                "isolated peer-address lifetime fixture failed: {}\n{}\n{}",
                child.status,
                stdout,
                String::from_utf8_lossy(&child.stderr)
            );
            return;
        }
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            let (a, mut b) = pair(addr);
            let mut c = a.try_clone().unwrap();
            let old = a.as_raw_fd();
            let survivor = c.as_raw_fd();
            let want = a.peer_addr().unwrap();
            assert_eq!(tcp_peer_addr(&a).unwrap(), want);
            drop(a);
            assert_eq!(unsafe { fcntl(old, 1) }, -1);
            assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
            compare_fault(old, Some(9));
            assert_eq!(tcp_peer_addr(&c).unwrap(), want);
            assert_eq!(tcp_peer_addr(&c).unwrap(), c.peer_addr().unwrap());
            assert!(fdflags(survivor) >= 0);
            c.write_all(b"k").unwrap();
            let mut one = [0];
            b.read_exact(&mut one).unwrap();
            assert_eq!(one, *b"k");
            c.shutdown(Shutdown::Write).unwrap();
            assert_eq!(b.read(&mut one).unwrap(), 0);
            assert_eq!(tcp_peer_addr(&c).unwrap(), c.peer_addr().unwrap());
            b.write_all(b"v").unwrap();
            c.read_exact(&mut one).unwrap();
            assert_eq!(one, *b"v");
            drop(c);
            assert_eq!(unsafe { fcntl(survivor, 1) }, -1);
            assert_eq!(io::Error::last_os_error().raw_os_error(), Some(9));
            compare_fault(survivor, Some(9));
        }
    }
    #[test]
    fn raw_real_faults_listener_udp_file_unix_socket_and_bad_fd() {
        compare_fault(-1, Some(9));
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let local = listener.local_addr().unwrap();
        compare_fault(listener.as_raw_fd(), Some(107));
        assert_eq!(listener.local_addr().unwrap(), local);
        let udp = UdpSocket::bind("127.0.0.1:0").unwrap();
        let local = udp.local_addr().unwrap();
        compare_fault(udp.as_raw_fd(), Some(107));
        assert_eq!(udp.local_addr().unwrap(), local);
        let f = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open("peeraddr-fault-file")
            .unwrap();
        compare_fault(f.as_raw_fd(), Some(88));
        assert!(fdflags(f.as_raw_fd()) >= 0);
        drop(f);
        std::fs::remove_file("peeraddr-fault-file").unwrap();
        let (mut a, mut b) = UnixStream::pair().unwrap();
        compare_fault(a.as_raw_fd(), None);
        a.write_all(b"u").unwrap();
        let mut v = [0];
        b.read_exact(&mut v).unwrap();
        assert_eq!(v, *b"u");
    }
    #[test]
    fn exact_one_getpeername_per_original_and_selected_query() {
        let (a, b) = pair("127.0.0.1:0");
        for s in [&a, &b] {
            let original = s.peer_addr().unwrap();
            assert_eq!(tcp_peer_addr(s).unwrap(), original);
        }
    }
    #[test]
    fn original_sockaddr_byte_order_scope_flowinfo_and_family_controls() {
        for port in [0, 1, 255, 256, 32768, 65535u16] {
            for byte in [0, 1, 127, 128, 255u8] {
                let mut b = [0xa5; 128];
                b[..2].copy_from_slice(&2u16.to_ne_bytes());
                b[2..4].copy_from_slice(&port.to_be_bytes());
                b[4..8].copy_from_slice(&[byte, byte ^ 0x55, byte ^ 0xaa, 255 - byte]);
                for len in [16, 17, 128] {
                    for raw in [0, 1, i32::MAX as u64] {
                        assert_eq!(
                            selected_result(step([1, raw, len, 0], &b).unwrap()).unwrap(),
                            original_decode(&b, len as usize).unwrap()
                        );
                    }
                }
                for flow in [0, 1, 0x1234_5678, u32::MAX] {
                    for scope in [0, 1, 0x8765_4321, u32::MAX] {
                        let mut b = [0xce; 128];
                        b[..2].copy_from_slice(&10u16.to_ne_bytes());
                        b[2..4].copy_from_slice(&port.to_be_bytes());
                        b[4..8].copy_from_slice(&flow.to_ne_bytes());
                        for (i, v) in b[8..24].iter_mut().enumerate() {
                            *v = byte.wrapping_add(i as u8 * 7);
                        }
                        b[24..28].copy_from_slice(&scope.to_ne_bytes());
                        for len in [28, 29, 128] {
                            assert_eq!(
                                selected_result(step([1, 0, len, 0], &b).unwrap()).unwrap(),
                                original_decode(&b, len as usize).unwrap()
                            );
                        }
                    }
                }
            }
        }
        for family in [0, 1, 3, 9, 11, 255, 65535u16] {
            let mut b = [0; 128];
            b[..2].copy_from_slice(&family.to_ne_bytes());
            let a = original_decode(&b, 128).unwrap_err();
            let s = selected_result(step([1, 0, 128, 0], &b).unwrap()).unwrap_err();
            assert_eq!(a.kind(), s.kind());
            assert_eq!(a.to_string(), s.to_string());
        }
    }

    #[test]
    fn all_errno_no_retry_and_contract_refuses_malformed_frames() {
        let zeros = [0u8; 128];
        assert_eq!(step([0, 0, 0, 0], &zeros).unwrap(), REQUEST);
        for e in 1..=4095u64 {
            for len in [0, 128, u64::MAX] {
                let words = step([1, e.wrapping_neg(), len, 0], &[0xff; 128]).unwrap();
                assert_eq!(words, [3, e, 0, 0, 0, 0, 0, 0]);
                let err = selected_result(words).unwrap_err();
                assert_eq!(err.raw_os_error(), Some(e as i32));
            }
        }
        for family in [2, 10u16] {
            let mut b = [0; 128];
            b[..2].copy_from_slice(&family.to_ne_bytes());
            let min = if family == 2 { 16 } else { 28 };
            for len in (0..min).chain([129, u64::MAX]) {
                let err = step([1, 0, len, 0], &b).unwrap_err();
                assert_eq!(err.kind(), io::ErrorKind::InvalidData);
            }
        }
        for h in [
            [0, 1, 0, 0],
            [0, 0, 1, 0],
            [0, 0, 0, 1],
            [2, 0, 0, 0],
            [1, 2147483648, 128, 0],
            [1, (-4096i64) as u64, 128, 0],
        ] {
            assert_eq!(
                step(h, &zeros).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
        for words in [
            [2, 4, 65536, 0, 0, 0, 0, 0],
            [2, 4, 1, 1u64 << 32, 0, 0, 0, 0],
            [2, 6, 65536, 0, 0, 0, 0, 0],
            [2, 6, 1, 0, 0, 1u64 << 32, 0, 0],
            [2, 6, 1, 0, 0, 0, 1u64 << 32, 0],
            [3, 0, 0, 0, 0, 0, 0, 0],
            [3, 4096, 0, 0, 0, 0, 0, 0],
            [3, 1, 1, 0, 0, 0, 0, 0],
            [4, 1, 0, 0, 0, 0, 0, 0],
            REQUEST,
        ] {
            let err = selected_result(words).unwrap_err();
            assert_eq!(err.kind(), io::ErrorKind::InvalidData);
            assert_eq!(err.to_string(), "SOCKET_PEER_ADDR_NATIVE_CONTRACT");
        }
    }
}
