//! Small ordinary Cargo example for the explicit borrowed TCP frame profile.
#[cfg(feature = "hia-tcp-frame-native")]
fn main() {
    use std::net::{TcpListener, TcpStream};
    use std::thread;
    use std::time::{Duration, Instant};
    use trnm_transport::tcp_frame::{
        read_exact_deadline, read_frame_deadline, write_exact_deadline, write_frame_deadline,
    };
    let listener = TcpListener::bind("127.0.0.1:0").expect("loopback listener");
    let mut client = TcpStream::connect(listener.local_addr().unwrap()).expect("loopback client");
    let (mut server, _) = listener.accept().expect("loopback server");
    let worker = thread::spawn(move || {
        let deadline = Instant::now() + Duration::from_secs(5);
        let frame = read_frame_deadline(&mut server, deadline).expect("native frame read");
        assert_eq!(frame, b"m04-native");
        write_frame_deadline(&mut server, &frame, deadline).expect("native frame write");
        let mut raw = [0; 3];
        read_exact_deadline(&mut server, &mut raw, deadline).expect("native exact read");
        assert_eq!(&raw, b"raw");
        write_exact_deadline(&mut server, &raw, deadline).expect("native exact write");
    });
    let deadline = Instant::now() + Duration::from_secs(5);
    write_frame_deadline(&mut client, b"m04-native", deadline).expect("native frame write");
    assert_eq!(
        read_frame_deadline(&mut client, deadline).expect("native frame read"),
        b"m04-native"
    );
    write_exact_deadline(&mut client, b"raw", deadline).expect("native exact write");
    let mut raw = [0; 3];
    read_exact_deadline(&mut client, &mut raw, deadline).expect("native exact read");
    assert_eq!(&raw, b"raw");
    worker.join().expect("loopback worker");
    println!("native borrowed frame and exact I/O passed");
}

#[cfg(not(feature = "hia-tcp-frame-native"))]
fn main() {
    assert_eq!(
        trnm_transport::MAX_CANDIDATE_PEER_FRAME_BYTES_V0,
        2 * 1024 * 1024
    );
    println!("default pure admission profile; native TCP frame feature is disabled");
}
