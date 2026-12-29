use std::{cell::Cell,ffi::{c_int,c_long,c_void},io::Write,panic::{catch_unwind,AssertUnwindSafe},sync::atomic::{AtomicUsize,Ordering}};
#[path="original.rs"] mod original_reference;
#[path="binding.rs"] mod native;
unsafe extern "C" {
 fn prctl(option:c_int,...) -> c_int;
 fn syscall(number:c_long,...) -> c_long;
 fn mincore(address:*mut c_void,bytes:usize,vector:*mut u8) -> c_int;
 fn __errno_location() -> *mut c_int;
 fn fork() -> c_int;
 fn waitpid(pid:c_int,status:*mut c_int,flags:c_int) -> c_int;
 fn kill(pid:c_int,signal:c_int) -> c_int;
 fn alarm(seconds:u32) -> u32;
 fn _exit(status:c_int) -> !;
}
#[derive(Clone,Copy)]
struct ReleaseProof {probe:native::Probe,result:i32,errno:i32}
thread_local! {
 static IN_NATIVE:Cell<bool>=const {Cell::new(false)};
 static HOOK_CALLED:Cell<bool>=const {Cell::new(false)};
 static HOOK_PROOF:Cell<Option<ReleaseProof>>=const {Cell::new(None)};
}
static BASE:AtomicUsize=AtomicUsize::new(0);
fn released(probe:native::Probe)->ReleaseProof {
 let mut vector=0_u8;unsafe{*__errno_location()=0;}
 let result=unsafe{mincore(probe.handle as *mut c_void,4096,&mut vector)};
 let errno=unsafe{*__errno_location()};ReleaseProof{probe,result,errno}
}
#[derive(Debug,PartialEq,Eq)]
struct Semantic {
 kind:&'static str,display:String,debug:String,chain:Vec<String>,
 io:Option<(Option<i32>,String)>,rustix:Option<i32>,
 utf8:Option<(usize,Option<usize>)>,integer:Option<String>,
}
fn empty(kind:&'static str)->Semantic {
 Semantic{kind,display:String::new(),debug:String::new(),chain:Vec::new(),io:None,rustix:None,utf8:None,integer:None}
}

fn error_value(error:anyhow::Error)->Semantic {
 Semantic {
 kind:"Error",display:error.to_string(),debug:format!("{error:?}"),
 chain:error.chain().map(ToString::to_string).collect(),
 io:error.downcast_ref::<std::io::Error>().map(|e|(e.raw_os_error(),format!("{:?}",e.kind()))),
 rustix:error.downcast_ref::<rustix::io::Errno>().map(|e|e.raw_os_error()),
 utf8:error.downcast_ref::<std::str::Utf8Error>().map(|e|(e.valid_up_to(),e.error_len())),
 integer:error.downcast_ref::<std::num::ParseIntError>().map(|e|format!("{:?}",e.kind())),
 }
}
struct Record {semantic:Semantic,cache:u32,attempts:u64,ordinal:u64,proof:Option<ReleaseProof>,hook:bool}
fn invoke(selected:bool)->Record {
 IN_NATIVE.with(|s|s.set(selected));HOOK_CALLED.with(|s|s.set(false));
 HOOK_PROOF.with(|s|s.set(None));let _=native::probe_take();
 let outcome=catch_unwind(AssertUnwindSafe(||{
  if selected {native::install()} else {original_reference::consumer_install()}
 }));
 let hook=HOOK_CALLED.with(Cell::get);
 let proof=if selected {
  let value=HOOK_PROOF.with(|s|s.take()).or_else(||native::probe_take().map(released));
  let proof=value.expect("actual native result record absent");
  assert!(proof.probe.released);assert_eq!((proof.result,proof.errno),(-1,12));
  let base=native::probe_mapping().unwrap();assert_eq!(proof.probe.image_base,base);
  #[cfg(worker_subreaper_pidfd_probe)]
  assert_eq!(proof.probe.pidfd_callback,ordinary_pidfd_open as *const () as usize);
  #[cfg(not(worker_subreaper_pidfd_probe))]
  assert_eq!(proof.probe.pidfd_callback,0);

  let prior=BASE.compare_exchange(0,base,Ordering::SeqCst,Ordering::SeqCst).unwrap_or_else(|p|p);
  assert!(prior==0 || prior==base,"native process image reset");Some(proof)
 } else {assert!(HOOK_PROOF.with(|s|s.get()).is_none());None};
 let semantic=match outcome {
  Ok(Ok(()))=>empty("Ok"),Ok(Err(error))=>error_value(error),
  Err(payload)=>{
   let mut value=empty("PanicOther");
   if let Some(message)=payload.downcast_ref::<String>() {value.kind="PanicString";value.display=message.clone();}
   else if let Some(message)=payload.downcast_ref::<&'static str>() {value.kind="PanicStr";value.display=(*message).into();}
   assert!(hook);value
  }
 };
 let (cache,attempts,ordinal)=if let Some(value)=proof {
  let raw=&value.probe.raw;
  (u32::from_le_bytes(raw[24..28].try_into().unwrap()),u64::from_le_bytes(raw[40..48].try_into().unwrap()),u64::from_le_bytes(raw[32..40].try_into().unwrap()))
 } else {original_reference::consumer_state()};
 assert_eq!(attempts,1);Record{semantic,cache,attempts,ordinal,proof,hook}
}

fn hex(raw:&[u8])->String {
 const DIGITS:&[u8;16]=b"0123456789abcdef";
 let mut result=String::with_capacity(raw.len()*2);
 for byte in raw {result.push(DIGITS[(byte>>4) as usize] as char);result.push(DIGITS[(byte&15) as usize] as char);}result
}
fn emit(phase:&str,backend:&str,row:&Record) {
 let raw=row.proof.map(|p|hex(&p.probe.raw)).unwrap_or_default();
 let address=row.proof.map(|p|p.probe.handle).unwrap_or(0);
 let base=row.proof.map(|p|p.probe.image_base).unwrap_or(0);
 let release=row.proof.is_some_and(|p|p.probe.released && p.result==-1 && p.errno==12);
 println!("{{\"phase\":\"{phase}\",\"backend\":\"{backend}\",\"kind\":\"{}\",\"semantic_hex\":\"{}\",\"cache\":{},\"set_attempts\":{},\"ordinal\":{},\"raw_hex\":\"{raw}\",\"result_address\":{address},\"image_base\":{base},\"result_released\":{release},\"panic_hook\":{},\"pid\":{}}}",
 row.semantic.kind,hex(format!("{:?}",row.semantic).as_bytes()),row.cache,row.attempts,row.ordinal,row.hook,std::process::id());
}
fn pair(phase:&str,expected:&str,stage:Option<u32>) {
 let left=invoke(false);let right=invoke(true);
 emit(phase,"original",&left);emit(phase,"native",&right);
 assert_eq!(left.semantic,right.semantic,"same-process semantic difference: {phase}");
 assert_eq!(left.semantic.kind,expected,"unexpected original outcome: {phase}");
 assert_eq!((left.cache,left.attempts,left.ordinal),(right.cache,right.attempts,right.ordinal));
 if let Some(stage)=stage {assert_eq!(u32::from_le_bytes(right.proof.unwrap().probe.raw[16..20].try_into().unwrap()),stage);}
 if expected=="PanicString" {
  assert!(right.hook && right.proof.unwrap().probe.released);
  assert_eq!(left.semantic.display,"unexpected error during closedir: Os { code: 5, kind: Uncategorized, message: \"Input/output error\" }");
 }
}
#[derive(Clone,Copy)]
struct Fault {nr:u32,arg0:Option<u32>,errno:u32}
#[repr(C)]
struct Filter {code:u16,jt:u8,jf:u8,k:u32}
#[repr(C)]
struct Program {len:u16,filter:*const Filter}
fn attach(faults:&[Fault]) {
 if faults.is_empty(){return;}
 let mut rows=Vec::new();
 for fault in faults {
  assert!((1..=4095).contains(&fault.errno));
  rows.push(Filter{code:0x20,jt:0,jf:0,k:0});
  rows.push(Filter{code:0x15,jt:0,jf:if fault.arg0.is_some(){3}else{1},k:fault.nr});
  if let Some(value)=fault.arg0 {rows.push(Filter{code:0x20,jt:0,jf:0,k:16});rows.push(Filter{code:0x15,jt:0,jf:1,k:value});}
  rows.push(Filter{code:6,jt:0,jf:0,k:0x50000|fault.errno});
 }
 rows.push(Filter{code:6,jt:0,jf:0,k:0x7fff0000});
 let mut raw=Vec::new();
 for row in &rows {raw.extend(row.code.to_le_bytes());raw.extend([row.jt,row.jf]);raw.extend(row.k.to_le_bytes());}
 println!("{{\"filter_hex\":\"{}\",\"tid\":{}}}",hex(&raw),unsafe{syscall(186)});
 let program=Program{len:rows.len().try_into().unwrap(),filter:rows.as_ptr()};
 assert_eq!(unsafe{prctl(38,1_u64,0_u64,0_u64,0_u64)},0);
 assert_eq!(unsafe{syscall(317,1_u64,0_u64,&program as *const Program)},0);
}

fn fds()->Vec<(u32,String)> {
 let mut values=Vec::new();
 for entry in std::fs::read_dir("/proc/self/fd").unwrap() {
  let entry=entry.unwrap();let Ok(target)=std::fs::read_link(entry.path()) else {continue};
  if target==std::path::PathBuf::from(format!("/proc/{}/fd",std::process::id())) {continue;}
  values.push((entry.file_name().to_string_lossy().parse().unwrap(),target.to_string_lossy().into_owned()));
 }
 values.sort();values
}
fn filter_case(faults:Vec<Fault>,expected:&'static str,stage:Option<u32>,cached_failure:bool) {
 let close=faults.iter().find(|f|f.nr==3).map(|f|f.errno);let before=fds();
 std::thread::spawn(move||{
  attach(&faults);pair("fault-first",expected,stage);pair("fault-again",expected,stage);
 }).join().unwrap();
 let after=fds();
 println!("{{\"fd_before_hex\":\"{}\",\"fd_after_hex\":\"{}\"}}",hex(format!("{before:?}").as_bytes()),hex(format!("{after:?}").as_bytes()));
 if let Some(code)=close {
  let extra:Vec<_>=after.iter().filter(|row|!before.contains(row)).collect();
  assert_eq!(extra.len(),if code==4 {12}else{8},"actual injected close refusal descriptor count");
  for (_,path) in extra {assert!(path.ends_with("/stat") || path.ends_with("/task") || path=="anon_inode:[pidfd]");}
 } else {assert_eq!(before,after,"unfaulted close leaked descriptors");}
 pair("next-unfiltered-same-process",if cached_failure{"Error"}else{"Ok"},Some(if cached_failure{1}else{8}));
}
fn fork_case(failed:bool) {
 if failed {
  std::thread::spawn(||{attach(&[Fault{nr:157,arg0:Some(36),errno:13}]);pair("initial-cached-failure","Error",Some(1));}).join().unwrap();
 } else {pair("initial-success","Ok",Some(8));}
 let child=unsafe{fork()};assert!(child>=0);
 if child==0 {
  pair("fork-inherited-cache","Error",Some(if failed{1}else{3}));
  assert_eq!(unsafe{prctl(36,1_u64,0_u64,0_u64,0_u64)},0);
  pair("fork-property-restored",if failed{"Error"}else{"Ok"},Some(if failed{1}else{8}));
  std::io::stdout().flush().unwrap();unsafe{_exit(0)}
 }
 let mut status=0;assert_eq!(unsafe{waitpid(child,&mut status,0)},child);assert_eq!(status,0);
 pair("parent-preserved",if failed{"Error"}else{"Ok"},Some(if failed{1}else{8}));
}
#[repr(C,align(8))]
struct SigInfo([u8;128]);
fn wait_debug(pid:i32,options:rustix::process::WaitIdOptions,label:&str) {
 let mut raw=SigInfo([0;128]);
 assert_eq!(unsafe{syscall(247,1_i32,pid,&mut raw as *mut SigInfo,options.bits(),std::ptr::null::<c_void>())},0);
 let selected=rustix::process::waitid(rustix::process::WaitId::Pid(rustix::process::Pid::from_raw(pid).unwrap()),options).unwrap();
 let expected:std::result::Result<_,rustix::io::Errno>=Ok(selected);
 let exact=format!("{expected:?}");let actual=native::fixture_wait_debug(&raw.0);
 println!("{{\"wait_debug\":\"{label}\",\"siginfo_hex\":\"{}\",\"original_hex\":\"{}\",\"native_hex\":\"{}\"}}",hex(&raw.0),hex(exact.as_bytes()),hex(actual.as_bytes()));
 assert_eq!(actual,exact);
}
fn real_wait_debug() {
 use rustix::process::WaitIdOptions as O;
 let exited=unsafe{fork()};assert!(exited>=0);
 if exited==0 {unsafe{_exit(7)}}
 wait_debug(exited,O::EXITED|O::NOWAIT,"exited");
 let mut status=0;assert_eq!(unsafe{waitpid(exited,&mut status,0)},exited);assert_eq!(status,7<<8);
 let child=unsafe{fork()};assert!(child>=0);
 if child==0 {loop{unsafe{syscall(34);}}}
 wait_debug(child,O::EXITED|O::NOHANG|O::NOWAIT,"none");
 assert_eq!(unsafe{kill(child,19)},0);wait_debug(child,O::STOPPED|O::NOWAIT,"stopped");
 assert_eq!(unsafe{kill(child,18)},0);wait_debug(child,O::CONTINUED|O::NOWAIT,"continued");
 assert_eq!(unsafe{kill(child,15)},0);wait_debug(child,O::EXITED|O::NOWAIT,"killed");
 assert_eq!(unsafe{waitpid(child,&mut status,0)},child);assert_eq!(status&127,15);
}


#[cfg(worker_subreaper_pidfd_probe)]
fn pidfd_callback_threads() {
 let before=std::fs::read_dir("/proc/self/fd").unwrap().count();
 let mapped=native::probe_mapping().unwrap();
 let gate=std::sync::Arc::new(std::sync::Barrier::new(16));
 let completed=std::sync::Arc::new(std::sync::Barrier::new(16));
 let checked=std::sync::Arc::new(std::sync::Barrier::new(16));
 let entered=std::sync::Arc::new(AtomicUsize::new(0));
 let finished=std::sync::Arc::new(AtomicUsize::new(0));
 let mut threads=Vec::new();
 for _ in 0..16 {
  let gate=gate.clone();let completed=completed.clone();let checked=checked.clone();
  let entered=entered.clone();let finished=finished.clone();
  threads.push(std::thread::spawn(move||{
   let original=invoke(false);
   entered.fetch_add(1,Ordering::SeqCst);gate.wait();
   assert_eq!(entered.load(Ordering::SeqCst),16);
   let outcome=native::install();
   let probe=native::probe_take().expect("actual selected callback result");
   let return_order=finished.fetch_add(1,Ordering::SeqCst)+1;
   let immediate=released(probe);
   // A released address may be reused by another concurrent install. Keep all
   // callers alive; assert every release only after all native calls returned.
   // No caller allocates or exits between the completed and checked barriers.
   completed.wait();
   assert_eq!(finished.load(Ordering::SeqCst),16);
   let proof=released(probe);
   checked.wait();
   assert!(proof.probe.released);
   assert_eq!((proof.result,proof.errno),(-1,12));
   let semantic=match outcome {Ok(())=>empty("Ok"),Err(error)=>error_value(error)};
   assert_eq!(original.semantic,semantic);assert_eq!(semantic.kind,"Ok");
   let raw=&proof.probe.raw;
   assert_eq!(u32::from_le_bytes(raw[24..28].try_into().unwrap()),1);
   assert_eq!(u64::from_le_bytes(raw[40..48].try_into().unwrap()),1);
   assert_eq!(u32::from_le_bytes(raw[16..20].try_into().unwrap()),8);
   assert_eq!(proof.probe.image_base,mapped);
   assert_eq!(proof.probe.pidfd_callback,ordinary_pidfd_open as *const () as usize);
   [i64::try_from(u64::from_le_bytes(raw[32..40].try_into().unwrap())).unwrap(),
    i64::try_from(proof.probe.handle).unwrap(),i64::try_from(return_order).unwrap(),
    i64::from(immediate.result),i64::from(immediate.errno),
    i64::from(proof.result),i64::from(proof.errno)]
  }));
 }
 let mut results:Vec<_>=threads.into_iter().map(|thread|thread.join().unwrap()).collect();
 results.sort_unstable();
 assert_eq!(results.iter().map(|row|row[0]).collect::<Vec<_>>(),(1..=16).collect::<Vec<_>>());
 let returns:std::collections::BTreeSet<_>=results.iter().map(|row|row[2]).collect();
 assert_eq!(returns,(1..=16).collect::<std::collections::BTreeSet<_>>());
 assert_eq!(std::fs::read_dir("/proc/self/fd").unwrap().count(),before);
 let unique:std::collections::BTreeSet<_>=results.iter().map(|row|row[1]).collect();
 println!("{{\"pidfd_callback_threads\":16,\"entered\":16,\"returned\":16,\"ordinal_address_return_order_mincore_before_after\":{:?},\"unique_result_addresses\":{},\"released_results_checked_quiescent\":16}}",results,unique.len());
}
#[cfg(worker_subreaper_pidfd_probe)]
fn pidfd_callback_zero() {
 assert_eq!(unsafe{syscall(3,0_i32)},0);
 pair("pidfd-zero","Ok",Some(8));
 unsafe{*__errno_location()=0;}
 assert_eq!(unsafe{syscall(72,0_i32,1_i32)},-1);
 assert_eq!(unsafe{*__errno_location()},9);
 println!("{{\"pidfd_zero_descriptor_closed_after_original_and_native\":true}}");
}

fn main() {
 unsafe{alarm(20);}
 std::panic::set_hook(Box::new(|information|{
  HOOK_CALLED.with(|s|s.set(true));
  if IN_NATIVE.with(Cell::get) {let value=native::probe_take().map(released);HOOK_PROOF.with(|s|s.set(value));}
  eprintln!("{information}");
 }));
 let scenario=std::env::args().nth(1).expect("scenario");
 let simple=|nr,errno|vec![Fault{nr,arg0:None,errno}];
 match scenario.as_str() {
  "success"=>{pair("first","Ok",Some(8));pair("again","Ok",Some(8));},
  "set-denied"=>filter_case(vec![Fault{nr:157,arg0:Some(36),errno:13}],"Error",Some(1),true),
  "get-denied"=>filter_case(vec![Fault{nr:157,arg0:Some(37),errno:13}],"Error",Some(2),false),
  "open-denied"=>filter_case(simple(257,13),"Error",Some(4),false),
  "read-eio"=>filter_case(simple(0,5),"Error",Some(4),false),
  "fstat-denied"=>filter_case(simple(5,13),"Error",None,false),
  "fstat-close-precedence"=>filter_case(vec![Fault{nr:5,arg0:None,errno:13},Fault{nr:3,arg0:None,errno:5}],"Error",None,false),
  "pidfd-denied"=>filter_case(simple(434,13),"Error",Some(6),false),
  "wait-eintr"=>filter_case(simple(247,4),"Error",Some(7),false),
  "wait-eperm"=>filter_case(simple(247,1),"Error",Some(7),false),
  "wait-enosys"=>filter_case(simple(247,38),"Error",Some(7),false),
  "close-eio"=>filter_case(simple(3,5),"PanicString",Some(9),false),
  "close-eintr"=>filter_case(simple(3,4),"Ok",Some(8),false),
  "invalid-utf8"=>{
   let mut saved=[0_u8;16];assert_eq!(unsafe{prctl(16,saved.as_mut_ptr(),0_u64,0_u64,0_u64)},0);
   let name=[0xff_u8,b'x',0];assert_eq!(unsafe{prctl(15,name.as_ptr(),0_u64,0_u64,0_u64)},0);
   pair("invalid-first","Error",Some(4));pair("invalid-again","Error",Some(4));
   assert_eq!(unsafe{prctl(15,saved.as_ptr(),0_u64,0_u64,0_u64)},0);pair("restored","Ok",Some(8));
  },
  "property"=>{
   pair("initial","Ok",Some(8));assert_eq!(unsafe{prctl(36,0_u64,0_u64,0_u64,0_u64)},0);
   pair("disabled","Error",Some(3));assert_eq!(unsafe{prctl(36,1_u64,0_u64,0_u64,0_u64)},0);
   pair("restored","Ok",Some(8));
  },
  "fork-completed"=>fork_case(false),"fork-cached-failure"=>fork_case(true),
  "wait-debug"=>real_wait_debug(),
  #[cfg(worker_subreaper_pidfd_probe)]
  "pidfd-threads"=>pidfd_callback_threads(),
  #[cfg(worker_subreaper_pidfd_probe)]
  "pidfd-zero"=>pidfd_callback_zero(),
  _=>panic!("unknown scenario"),
 }
 unsafe{alarm(0);}
 println!("{{\"status\":\"PASS\",\"scenario\":\"{scenario}\"}}");
}
