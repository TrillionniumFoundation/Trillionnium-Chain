use std::io::{self, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::time::Duration;

fn listener_nonblocking(socket: &TcpListener, value: bool) -> io::Result<()> {
    #[cfg(feature = "hia-socket-nonblocking-native")]
    return trnm_transport::socket_nonblocking::set_listener_nonblocking(socket, value);
    #[cfg(not(feature = "hia-socket-nonblocking-native"))]
    socket.set_nonblocking(value)
}

fn stream_nonblocking(socket: &TcpStream, value: bool) -> io::Result<()> {
    #[cfg(feature = "hia-socket-nonblocking-native")]
    return trnm_transport::socket_nonblocking::set_stream_nonblocking(socket, value);
    #[cfg(not(feature = "hia-socket-nonblocking-native"))]
    socket.set_nonblocking(value)
}

fn nodelay(socket: &TcpStream, value: bool) -> io::Result<()> {
    #[cfg(feature = "hia-socket-nodelay-native")]
    return trnm_transport::socket_nodelay::set_stream_nodelay(socket, value);
    #[cfg(not(feature = "hia-socket-nodelay-native"))]
    socket.set_nodelay(value)
}

fn peer(socket: &TcpStream) -> io::Result<SocketAddr> {
    #[cfg(feature = "hia-socket-peer-addr-native")]
    return trnm_transport::socket_peer_addr::tcp_peer_addr(socket);
    #[cfg(not(feature = "hia-socket-peer-addr-native"))]
    socket.peer_addr()
}

fn read_timeout(socket: &TcpStream, value: Option<Duration>) -> io::Result<()> {
    #[cfg(feature = "hia-socket-timeout-native")]
    return trnm_transport::socket_timeout::set_stream_read_timeout(socket, value);
    #[cfg(not(feature = "hia-socket-timeout-native"))]
    socket.set_read_timeout(value)
}

fn write_timeout(socket: &TcpStream, value: Option<Duration>) -> io::Result<()> {
    #[cfg(feature = "hia-socket-timeout-native")]
    return trnm_transport::socket_timeout::set_stream_write_timeout(socket, value);
    #[cfg(not(feature = "hia-socket-timeout-native"))]
    socket.set_write_timeout(value)
}

fn main() -> io::Result<()> {
    let listener = TcpListener::bind(("127.0.0.1", 0))?;
    listener_nonblocking(&listener, true)?;
    assert_eq!(
        listener.accept().unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
    listener_nonblocking(&listener, false)?;
    let address = listener.local_addr()?;
    let mut client = TcpStream::connect(address)?;
    let (mut server, accepted_peer) = listener.accept()?;
    assert_eq!(peer(&client)?, address);
    assert_eq!(peer(&server)?, accepted_peer);

    stream_nonblocking(&server, true)?;
    assert_eq!(
        server.read(&mut [0u8; 1]).unwrap_err().kind(),
        io::ErrorKind::WouldBlock
    );
    stream_nonblocking(&server, false)?;
    for value in [true, false] {
        nodelay(&client, value)?;
        assert_eq!(client.nodelay()?, value);
    }
    let duration = Duration::from_micros(1_500);
    read_timeout(&server, Some(duration))?;
    write_timeout(&server, Some(duration))?;
    assert!(server.read_timeout()?.unwrap() >= duration);
    assert!(server.write_timeout()?.unwrap() >= duration);
    for error in [
        read_timeout(&server, Some(Duration::ZERO)).unwrap_err(),
        write_timeout(&server, Some(Duration::ZERO)).unwrap_err(),
    ] {
        assert_eq!(error.kind(), io::ErrorKind::InvalidInput);
        assert_eq!(error.raw_os_error(), None);
        assert_eq!(error.to_string(), "cannot set a 0 duration timeout");
    }
    read_timeout(&server, None)?;
    write_timeout(&server, None)?;
    assert_eq!(server.read_timeout()?, None);
    assert_eq!(server.write_timeout()?, None);
    client.write_all(b"borrowed socket")?;
    let mut received = [0u8; 15];
    server.read_exact(&mut received)?;
    assert_eq!(&received, b"borrowed socket");
    server.write_all(b"ok")?;
    let mut reply = [0u8; 2];
    client.read_exact(&mut reply)?;
    assert_eq!(&reply, b"ok");
    println!(
        "socket_setup_profile ok nonblocking={} nodelay={} peer_addr={} timeout={} borrowed_socket_reuse=true",
        cfg!(feature = "hia-socket-nonblocking-native"),
        cfg!(feature = "hia-socket-nodelay-native"),
        cfg!(feature = "hia-socket-peer-addr-native"),
        cfg!(feature = "hia-socket-timeout-native"),
    );
    Ok(())
}
