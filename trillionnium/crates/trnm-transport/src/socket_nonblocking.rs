//! Explicit borrowed Linux x86-64 FIONBIO adapter; no socket owner or production authority.
#![deny(unsafe_op_in_unsafe_fn)]
use std::{
    io,
    net::{TcpListener, TcpStream},
    os::fd::{AsFd, AsRawFd, BorrowedFd},
};

const GUARD: usize = 16;
const MARK: u8 = 0xA7;

unsafe extern "C" {
    fn trnm_socket_nonblocking_step_hia_v1(
        i: *const u8,
        il: usize,
        o: *mut u8,
        ol: usize,
        s: *mut u8,
        sl: usize,
    ) -> u64;
    fn trnm_socket_nonblocking_ioctl_raw_v1(
        fd: i32,
        syscall: u64,
        request: u64,
        option: i32,
    ) -> i64;
}
fn contract() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "SOCKET_NONBLOCKING_NATIVE_CONTRACT",
    )
}
fn native_step(fields: [u64; 4]) -> io::Result<[u64; 4]> {
    let mut i = [MARK; 32 + 2 * GUARD];
    for (chunk, value) in i[GUARD..GUARD + 32].chunks_exact_mut(8).zip(fields) {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let original = i;
    let mut o = [MARK; 32 + 2 * GUARD];
    let mut s = [MARK; 8 + 2 * GUARD];
    // Exact synchronous borrowed native entry, disjoint live guarded buffers.
    let rc = unsafe {
        trnm_socket_nonblocking_step_hia_v1(
            i[GUARD..].as_ptr(),
            32,
            o[GUARD..].as_mut_ptr(),
            32,
            s[GUARD..].as_mut_ptr(),
            8,
        )
    };
    if rc != 0
        || i != original
        || s != [MARK; 8 + 2 * GUARD]
        || o[..GUARD] != [MARK; GUARD]
        || o[GUARD + 32..] != [MARK; GUARD]
    {
        return Err(contract());
    }
    let mut values = [0u64; 4];
    for (value, chunk) in values.iter_mut().zip(o[GUARD..GUARD + 32].chunks_exact(8)) {
        *value = u64::from_le_bytes(chunk.try_into().map_err(|_| contract())?);
    }
    Ok(values)
}
fn complete(raw: i64, flag: u64) -> io::Result<()> {
    match native_step([1, flag, raw as u64, 0])? {
        [2, 0, 0, 0] => Ok(()),
        [3, n, 0, 0] if (1..=4095).contains(&n) => Err(io::Error::from_raw_os_error(n as i32)),
        _ => Err(contract()),
    }
}
fn perform_raw(fd: i32, nonblocking: bool) -> io::Result<()> {
    let flag = nonblocking as u64;
    let [action, syscall, request, value] = native_step([0, flag, 0, 0])?;
    if action != 1 || syscall != 16 || request != 0x5421 || value != flag {
        return Err(contract());
    }
    // Exact HIA requested ioctl with a C int option. Native transport never
    // retries, closes, opens or transfers the descriptor.
    let raw = unsafe { trnm_socket_nonblocking_ioctl_raw_v1(fd, syscall, request, value as i32) };
    complete(raw, flag)
}
fn apply(fd: BorrowedFd<'_>, nonblocking: bool) -> io::Result<()> {
    perform_raw(fd.as_raw_fd(), nonblocking)
}
pub fn set_listener_nonblocking(socket: &TcpListener, nonblocking: bool) -> io::Result<()> {
    apply(socket.as_fd(), nonblocking)
}
pub fn set_stream_nonblocking(socket: &TcpStream, nonblocking: bool) -> io::Result<()> {
    apply(socket.as_fd(), nonblocking)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        io::{Read, Write},
        thread,
        time::Duration,
    };
    unsafe extern "C" {
        fn fcntl(fd: i32, cmd: i32, ...) -> i32;
    }
    const O_NONBLOCK: i32 = 0x800;
    fn flags(fd: i32) -> i32 {
        let n = unsafe { fcntl(fd, 3) };
        assert!(n >= 0);
        n
    }
    fn descriptor_flags(fd: i32) -> i32 {
        let n = unsafe { fcntl(fd, 1) };
        assert!(n >= 0);
        n
    }
    #[test]
    fn borrowed_listener_and_accepted_stream_preserve_actual_ipv4_ipv6_behavior() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            for native in [false, true] {
                let l = TcpListener::bind(addr).unwrap();
                let clone = l.try_clone().unwrap();
                let before = flags(l.as_raw_fd());
                let fd_before = descriptor_flags(l.as_raw_fd());
                let local = l.local_addr().unwrap();
                if native {
                    set_listener_nonblocking(&l, true).unwrap();
                } else {
                    l.set_nonblocking(true).unwrap();
                }
                assert_eq!(flags(l.as_raw_fd()), before | O_NONBLOCK);
                assert_eq!(flags(clone.as_raw_fd()), before | O_NONBLOCK);
                assert_eq!(descriptor_flags(l.as_raw_fd()), fd_before);
                assert_eq!(l.local_addr().unwrap(), local);
                assert_eq!(l.accept().unwrap_err().raw_os_error(), Some(11));
                let mut peer = TcpStream::connect(local).unwrap();
                let (mut accepted, remote) = l.accept().unwrap();
                assert_eq!(remote, peer.local_addr().unwrap());
                assert_eq!(flags(accepted.as_raw_fd()) & O_NONBLOCK, 0);
                accepted.set_nonblocking(true).unwrap();
                let options = flags(accepted.as_raw_fd());
                if native {
                    set_stream_nonblocking(&accepted, false).unwrap();
                } else {
                    accepted.set_nonblocking(false).unwrap();
                }
                assert_eq!(flags(accepted.as_raw_fd()), options & !O_NONBLOCK);
                peer.write_all(b"K").unwrap();
                let mut data = [0];
                accepted.read_exact(&mut data).unwrap();
                assert_eq!(&data, b"K");
                if native {
                    set_listener_nonblocking(&clone, false).unwrap();
                } else {
                    clone.set_nonblocking(false).unwrap();
                }
                assert_eq!(flags(l.as_raw_fd()), before & !O_NONBLOCK);
                drop(clone);
                let peer2 = TcpStream::connect(local).unwrap();
                let _ = l.accept().unwrap();
                drop(peer2);
            }
        }
    }
    #[test]
    fn borrowed_stream_modes_preserve_addresses_timeouts_flags_and_reuse() {
        for addr in ["127.0.0.1:0", "[::1]:0"] {
            for native in [false, true] {
                let l = TcpListener::bind(addr).unwrap();
                let mut socket = TcpStream::connect(l.local_addr().unwrap()).unwrap();
                let (mut peer, _) = l.accept().unwrap();
                let clone = socket.try_clone().unwrap();
                socket
                    .set_read_timeout(Some(Duration::from_millis(500)))
                    .unwrap();
                socket
                    .set_write_timeout(Some(Duration::from_millis(600)))
                    .unwrap();
                socket.set_nodelay(true).unwrap();
                let local = socket.local_addr().unwrap();
                let remote = socket.peer_addr().unwrap();
                let rt = socket.read_timeout().unwrap();
                let wt = socket.write_timeout().unwrap();
                let before = flags(socket.as_raw_fd());
                let fd_before = descriptor_flags(socket.as_raw_fd());
                if native {
                    set_stream_nonblocking(&socket, true).unwrap();
                } else {
                    socket.set_nonblocking(true).unwrap();
                }
                assert_eq!(flags(clone.as_raw_fd()), before | O_NONBLOCK);
                let mut data = [0];
                assert_eq!(socket.read(&mut data).unwrap_err().raw_os_error(), Some(11));
                if native {
                    set_stream_nonblocking(&clone, false).unwrap();
                } else {
                    clone.set_nonblocking(false).unwrap();
                }
                assert_eq!(flags(socket.as_raw_fd()), before & !O_NONBLOCK);
                assert_eq!(descriptor_flags(socket.as_raw_fd()), fd_before);
                assert_eq!(socket.local_addr().unwrap(), local);
                assert_eq!(socket.peer_addr().unwrap(), remote);
                assert_eq!(socket.read_timeout().unwrap(), rt);
                assert_eq!(socket.write_timeout().unwrap(), wt);
                assert!(socket.nodelay().unwrap());
                let h = thread::spawn(move || {
                    thread::sleep(Duration::from_millis(20));
                    peer.write_all(b"B").unwrap();
                    peer
                });
                socket.read_exact(&mut data).unwrap();
                assert_eq!(&data, b"B");
                let mut peer = h.join().unwrap();
                drop(clone);
                socket.write_all(b"C").unwrap();
                peer.read_exact(&mut data).unwrap();
                assert_eq!(&data, b"C");
            }
        }
    }
    #[test]
    fn actual_native_terminal_errno_and_invalid_contract_no_retry() {
        for flag in [0, 1] {
            assert_eq!(native_step([0, flag, 0, 0]).unwrap(), [1, 16, 0x5421, flag]);
            assert!(complete(0, flag).is_ok());
            for errno in [4, 9, 11, 25, 4095] {
                assert_eq!(
                    complete(-i64::from(errno), flag)
                        .unwrap_err()
                        .raw_os_error(),
                    Some(errno)
                );
            }
            assert_eq!(
                perform_raw(-1, flag != 0).unwrap_err().raw_os_error(),
                Some(9)
            );
            assert_eq!(
                complete(-4096, flag).unwrap_err().kind(),
                io::ErrorKind::InvalidData
            );
        }
        assert_eq!(
            native_step([0, 2, 0, 0]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
        assert_eq!(
            native_step([0, 1, 1, 0]).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }
}
