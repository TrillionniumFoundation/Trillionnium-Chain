//! Explicit borrowed Linux x86-64 TCP_NODELAY adapter; no socket owner or production authority.
#![deny(unsafe_op_in_unsafe_fn)]
use std::{
    io,
    net::TcpStream,
    os::fd::{AsFd, AsRawFd, BorrowedFd},
};

const GUARD: usize = 16;
const MARK: u8 = 0xA7;

unsafe extern "C" {
    fn trnm_socket_nodelay_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
    fn trnm_socket_nodelay_setsockopt_raw_v1(
        fd: i32,
        syscall: u64,
        level: u64,
        option: u64,
        value: i32,
        length: u64,
    ) -> i64;
}
fn contract() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "SOCKET_NODELAY_NATIVE_CONTRACT")
}
fn native_step(fields: [u64; 4]) -> io::Result<[u64; 7]> {
    let mut i = [MARK; 32 + 2 * GUARD];
    for (chunk, value) in i[GUARD..GUARD + 32].chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let original = i;
    let mut o = [MARK; 56 + 2 * GUARD];
    let mut s = [MARK; 8 + 2 * GUARD];
    // Exact synchronous borrowed native entry; all buffers are live and disjoint.
    let rc = unsafe {
        trnm_socket_nodelay_step_hia_v1(
            i[GUARD..].as_ptr(),
            32,
            o[GUARD..].as_mut_ptr(),
            56,
            s[GUARD..].as_mut_ptr(),
            8,
        )
    };
    if rc != 0
        || i != original
        || s != [MARK; 8 + 2 * GUARD]
        || o[..GUARD] != [MARK; GUARD]
        || o[GUARD + 56..] != [MARK; GUARD]
    {
        return Err(contract());
    }
    let mut values = [0u64; 7];
    for (value, chunk) in values.iter_mut().zip(o[GUARD..GUARD + 56].chunks_exact(8)) {
        *value = u64::from_le_bytes(chunk.try_into().map_err(|_| contract())?);
    }
    Ok(values)
}
fn complete(raw: i64, flag: u64) -> io::Result<()> {
    match native_step([1, flag, raw as u64, 0])? {
        [2, 0, 0, 0, 0, 0, 0] => Ok(()),
        [3, n, 0, 0, 0, 0, 0] if (1..=4095).contains(&n) => {
            Err(io::Error::from_raw_os_error(n as i32))
        }
        _ => Err(contract()),
    }
}
fn perform_raw(fd: i32, nodelay: bool) -> io::Result<()> {
    let flag = nodelay as u64;
    let [action, syscall, level, option, value, length, reserved] = native_step([0, flag, 0, 0])?;
    if [action, syscall, level, option, value, length, reserved] != [1, 54, 6, 1, flag, 4, 0] {
        return Err(contract());
    }
    // Exactly one setsockopt with C int option and length. Native transport
    // never retries, closes, opens or transfers the borrowed descriptor.
    let raw = unsafe {
        trnm_socket_nodelay_setsockopt_raw_v1(fd, syscall, level, option, value as i32, length)
    };
    complete(raw, flag)
}
fn apply(fd: BorrowedFd<'_>, nodelay: bool) -> io::Result<()> {
    perform_raw(fd.as_raw_fd(), nodelay)
}
pub fn set_stream_nodelay(socket: &TcpStream, nodelay: bool) -> io::Result<()> {
    apply(socket.as_fd(), nodelay)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        fs::File,
        io::{Read, Write},
        net::{Shutdown, TcpListener, UdpSocket},
        os::unix::net::UnixStream,
        time::Duration,
    };
    unsafe extern "C" {
        fn fcntl(fd: i32, cmd: i32, ...) -> i32;
        fn setsockopt(fd: i32, level: i32, name: i32, value: *const i32, len: u32) -> i32;
    }
    fn flags(fd: i32, cmd: i32) -> i32 {
        let n = unsafe { fcntl(fd, cmd) };
        assert!(n >= 0);
        n
    }
    fn original_raw(fd: i32, flag: bool) -> io::Result<()> {
        let value = flag as i32;
        if unsafe { setsockopt(fd, 6, 1, &value, 4) } == -1 {
            Err(io::Error::last_os_error())
        } else {
            Ok(())
        }
    }
    #[test]
    fn typed_ipv4_ipv6_nodelay_preserves_options_flags_and_borrowed_ownership() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            for native in [false, true] {
                let listener = TcpListener::bind(addr).unwrap();
                let mut socket = TcpStream::connect(listener.local_addr().unwrap()).unwrap();
                let (mut peer, _) = listener.accept().unwrap();
                let clone = socket.try_clone().unwrap();
                let local = socket.local_addr().unwrap();
                let remote = socket.peer_addr().unwrap();
                socket
                    .set_read_timeout(Some(Duration::from_millis(500)))
                    .unwrap();
                socket
                    .set_write_timeout(Some(Duration::from_millis(600)))
                    .unwrap();
                let read_timeout = socket.read_timeout().unwrap();
                let write_timeout = socket.write_timeout().unwrap();
                let fd_flags = flags(socket.as_raw_fd(), 1);
                let status_flags = flags(socket.as_raw_fd(), 3);
                for flag in [true, false, true] {
                    if native {
                        set_stream_nodelay(&socket, flag).unwrap();
                    } else {
                        socket.set_nodelay(flag).unwrap();
                    }
                    assert_eq!(socket.nodelay().unwrap(), flag);
                    assert_eq!(clone.nodelay().unwrap(), flag);
                    assert_eq!(flags(socket.as_raw_fd(), 1), fd_flags);
                    assert_eq!(flags(socket.as_raw_fd(), 3), status_flags);
                    assert_eq!(socket.local_addr().unwrap(), local);
                    assert_eq!(socket.peer_addr().unwrap(), remote);
                    assert_eq!(socket.read_timeout().unwrap(), read_timeout);
                    assert_eq!(socket.write_timeout().unwrap(), write_timeout);
                }
                drop(clone);
                socket.write_all(b"N").unwrap();
                let mut data = [0];
                peer.read_exact(&mut data).unwrap();
                assert_eq!(&data, b"N");
                socket.shutdown(Shutdown::Write).unwrap();
                assert_eq!(peer.read(&mut data).unwrap(), 0);
                peer.write_all(b"R").unwrap();
                socket.read_exact(&mut data).unwrap();
                assert_eq!(&data, b"R");
            }
        }
    }
    #[test]
    fn native_raw_faults_match_exact_std_kernel_errno_without_invalid_typed_owners() {
        let regular = File::open("/dev/null").unwrap();
        let udp = UdpSocket::bind("127.0.0.1:0").unwrap();
        let (unix, _) = UnixStream::pair().unwrap();
        for (fd, expected) in [
            (-1, Some(9)),
            (regular.as_raw_fd(), Some(88)),
            (udp.as_raw_fd(), Some(92)),
            (unix.as_raw_fd(), None),
        ] {
            for flag in [false, true] {
                let original = original_raw(fd, flag).unwrap_err().raw_os_error();
                let selected = perform_raw(fd, flag).unwrap_err().raw_os_error();
                assert_eq!(selected, original);
                if let Some(expected) = expected {
                    assert_eq!(original, Some(expected));
                }
            }
        }
    }
    #[test]
    fn native_request_terminal_errno_and_contract_refusal() {
        for flag in [0, 1] {
            assert_eq!(
                native_step([0, flag, 0, 0]).unwrap(),
                [1, 54, 6, 1, flag, 4, 0]
            );
            assert!(complete(0, flag).is_ok());
            assert!(complete(i64::from(i32::MAX), flag).is_ok());
            for errno in [4, 9, 25, 88, 92, 4095] {
                assert_eq!(
                    complete(-i64::from(errno), flag)
                        .unwrap_err()
                        .raw_os_error(),
                    Some(errno)
                );
            }
            assert_eq!(
                complete(-4096, flag).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
            assert_eq!(
                complete(i64::from(i32::MAX) + 1, flag).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
        for fields in [[0, 2, 0, 0], [0, 1, 1, 0], [0, 1, 0, 1], [2, 1, 0, 0]] {
            assert_eq!(
                native_step(fields).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
    }
}
