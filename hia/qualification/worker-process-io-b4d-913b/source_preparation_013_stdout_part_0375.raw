//! Standalone borrowed TCP_NODELAY proof; ordinary Node is not activated.
use std::{fs::OpenOptions,io::{self,Read,Write},net::{TcpListener,TcpStream,UdpSocket,Shutdown},
          os::{fd::AsRawFd,unix::net::UnixStream,unix::fs::OpenOptionsExt},time::Duration};
unsafe extern "C"{
 fn f0(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u64;
 fn nd_setsockopt_raw(fd:i32,syscall:u64,level:u64,name:u64,value:i32,len:u64)->i64;
 fn setsockopt(fd:i32,level:i32,name:i32,value:*const i32,len:u32)->i32;
 fn fcntl(fd:i32,cmd:i32,...)->i32;
}
const X:u8=0xa7;
fn raw_step(fields:[u64;4],ni:usize,no:usize)->(u64,[u8;96]){
 let mut i=[X;64];for(c,v)in i[16..48].chunks_exact_mut(8).zip(fields){c.copy_from_slice(&v.to_le_bytes());}let old=i;
 let mut o=[X;96];let mut s=[X;40];
 let rc=unsafe{f0(i.as_ptr().add(16),ni,o.as_mut_ptr().add(16),no,s.as_mut_ptr().add(16),8)};
 assert_eq!(i,old);assert_eq!(s,[X;40]);assert_eq!(&o[..16],&[X;16]);assert_eq!(&o[72..],&[X;24]);
 (rc,o)
}
fn step(fields:[u64;4])->io::Result<[u64;7]>{
 let(rc,o)=raw_step(fields,32,56);
 if rc!=0{return Err(io::Error::new(io::ErrorKind::InvalidData,"native nodelay contract"));}
 let mut out=[0u64;7];for(v,c)in out.iter_mut().zip(o[16..72].chunks_exact(8)){*v=u64::from_le_bytes(c.try_into().unwrap());}
 Ok(out)
}
fn set_raw(fd:i32,flag:bool)->io::Result<()>{
 let value=flag as u64;
 let [action,nr,level,name,v,len,reserved]=step([0,value,0,0])?;
 if [action,nr,level,name,v,len,reserved]!=[1,54,6,1,value,4,0]{return Err(io::Error::new(io::ErrorKind::InvalidData,"native nodelay request contract"));}
 let result=unsafe{nd_setsockopt_raw(fd,nr,level,name,v as i32,len)};
 match step([1,value,result as u64,0])?{
  [2,0,0,0,0,0,0]=>Ok(()),
  [3,n,0,0,0,0,0] if (1..=4095).contains(&n)=>Err(io::Error::from_raw_os_error(n as i32)),
  _=>Err(io::Error::new(io::ErrorKind::InvalidData,"native nodelay completion contract")),
 }
}
fn selected(stream:&TcpStream,flag:bool)->io::Result<()>{set_raw(stream.as_raw_fd(),flag)}
fn set(ours:bool,stream:&TcpStream,flag:bool)->io::Result<()>{if ours{selected(stream,flag)}else{stream.set_nodelay(flag)}}
// Raw-diagnostic oracle exactly mirrors pinned std generic setsockopt/cvt;
// ordinary typed TcpStream::set_nodelay runs separately on real streams.
fn original_raw(fd:i32,flag:bool)->io::Result<()>{
 let v=flag as i32;
 if unsafe{setsockopt(fd,6,1,&v,4)}==-1{Err(io::Error::last_os_error())}else{Ok(())}
}
fn flags(fd:i32,cmd:i32)->i32{let x=unsafe{fcntl(fd,cmd)};assert!(x>=0);x}
fn pair(addr:&str)->(TcpStream,TcpStream){
 let listener=TcpListener::bind(addr).unwrap();let a=TcpStream::connect(listener.local_addr().unwrap()).unwrap();let(b,_)=listener.accept().unwrap();
 (a,b)
}
fn compare_fault(fd:i32,expected:Option<i32>){
 for flag in [false,true]{
  let a=original_raw(fd,flag).unwrap_err();let b=set_raw(fd,flag).unwrap_err();
  assert_eq!(a.raw_os_error(),b.raw_os_error());assert_eq!(a.kind(),b.kind());assert_eq!(format!("{a:?}"),format!("{b:?}"));
  if let Some(e)=expected{assert_eq!(a.raw_os_error(),Some(e));}
 }
}
#[test]
fn ipv4_ipv6_nodelay_clone_guarded_options_and_data(){
 for addr in ["127.0.0.1:0","[::1]:0"]{for ours in [false,true]{
  let(mut a,mut b)=pair(addr);let clone=a.try_clone().unwrap();a.set_read_timeout(Some(Duration::from_millis(500))).unwrap();a.set_write_timeout(Some(Duration::from_millis(600))).unwrap();
  let fd=a.as_raw_fd();let f=flags(fd,3);let ff=flags(fd,1);let local=a.local_addr().unwrap();let peer=a.peer_addr().unwrap();let rt=a.read_timeout().unwrap();let wt=a.write_timeout().unwrap();
  for value in [true,true,false,false,true]{
   set(ours,&a,value).unwrap();assert_eq!(a.nodelay().unwrap(),value);assert_eq!(clone.nodelay().unwrap(),value);
   assert_eq!(flags(fd,3),f);assert_eq!(flags(fd,1),ff);assert_eq!(a.local_addr().unwrap(),local);assert_eq!(a.peer_addr().unwrap(),peer);assert_eq!(a.read_timeout().unwrap(),rt);assert_eq!(a.write_timeout().unwrap(),wt);
  }
  set(ours,&clone,false).unwrap();assert!(!a.nodelay().unwrap());drop(clone);
  a.write_all(b"a").unwrap();let mut one=[0];b.read_exact(&mut one).unwrap();assert_eq!(one,*b"a");
  b.write_all(b"b").unwrap();a.read_exact(&mut one).unwrap();assert_eq!(one,*b"b");
 }}
}
#[test]
fn borrowed_fd_close_lifetime_clone_survives_and_ebadf(){
 for ours in [false,true]{
  let(a,mut peer)=pair("127.0.0.1:0");let mut clone=a.try_clone().unwrap();let old=a.as_raw_fd();let survivor=clone.as_raw_fd();assert_ne!(old,survivor);
  set(ours,&a,true).unwrap();assert!(clone.nodelay().unwrap());drop(a);
  assert_eq!(unsafe{fcntl(old,1)},-1);assert_eq!(io::Error::last_os_error().raw_os_error(),Some(9));
  compare_fault(old,Some(9));assert!(flags(survivor,1)>=0);assert!(clone.nodelay().unwrap());
  set(ours,&clone,false).unwrap();clone.write_all(b"x").unwrap();let mut one=[0];peer.read_exact(&mut one).unwrap();assert_eq!(one,*b"x");
  clone.shutdown(Shutdown::Write).unwrap();assert_eq!(peer.read(&mut one).unwrap(),0);
  drop(clone);assert_eq!(unsafe{fcntl(survivor,1)},-1);compare_fault(survivor,Some(9));
 }
}
#[test]
fn real_faults_bad_fd_regular_file_udp_unix_socket(){
 compare_fault(-1,Some(9));
 let file=OpenOptions::new().read(true).write(true).create_new(true).mode(0o600).open("nodelay-fault-file").unwrap();
 compare_fault(file.as_raw_fd(),Some(88));assert!(flags(file.as_raw_fd(),1)>=0);drop(file);std::fs::remove_file("nodelay-fault-file").unwrap();
 let udp=UdpSocket::bind("127.0.0.1:0").unwrap();let addr=udp.local_addr().unwrap();
 compare_fault(udp.as_raw_fd(),Some(92));assert_eq!(udp.local_addr().unwrap(),addr);
 let (mut a,mut b)=UnixStream::pair().unwrap();compare_fault(a.as_raw_fd(),None);a.write_all(b"x").unwrap();let mut one=[0];b.read_exact(&mut one).unwrap();assert_eq!(one,*b"x");
}
#[test]
fn exact_one_setsockopt_for_each_original_and_hia_boolean_request(){
 let(a,_b)=pair("127.0.0.1:0");
 for ours in [false,true]{for value in [true,false]{set(ours,&a,value).unwrap();assert_eq!(a.nodelay().unwrap(),value);}}
}
#[test]
fn exact_request_errno_no_retry_and_atomic_malformed(){
 for flag in [0,1]{
  assert_eq!(step([0,flag,0,0]).unwrap(),[1,54,6,1,flag,4,0]);
  for value in [0,1,2147483647u64]{assert_eq!(step([1,flag,value,0]).unwrap(),[2,0,0,0,0,0,0]);}
  for e in [1,4,9,11,88,92,4095u64]{assert_eq!(step([1,flag,e.wrapping_neg(),0]).unwrap(),[3,e,0,0,0,0,0]);}
 }
 for v in [[0,2,0,0],[0,1,1,0],[0,1,0,1],[2,1,0,0],[1,0,2147483648,0],[1,0,(-4096i64)as u64,0]]{
  let(rc,o)=raw_step(v,32,56);assert_eq!(rc,u32::MAX as u64);assert_eq!(o,[X;96]);
 }
 let(rc,o)=raw_step([0,1,0,0],31,56);assert_eq!(rc,u32::MAX as u64);assert_eq!(o,[X;96]);
 let(rc,o)=raw_step([0,1,0,0],32,55);assert_eq!(rc,(u32::MAX-1)as u64);assert_eq!(o,[X;96]);
}
