include!("fixture.rs");
unsafe extern "C" {
 fn f0(i:*const u8,n:usize,o:*mut u8,m:usize,s:*mut u8,k:usize)->u64;
 fn fold_u8(v:u8,p:bool)->u8;
 fn lt_i16(a:i16,b:i16)->bool;
}
fn guarded(){
 let mut i=[0x11u8;80];let mut o=[0x22u8;80];let mut s=[0x33u8;80];
 let (ip,op,sp)=(i.as_mut_ptr(),o.as_mut_ptr(),s.as_mut_ptr());
 let before=(i,o,s);
 let mut count=0;
 let mut check=|args:(*const u8,usize,*mut u8,usize,*mut u8,usize),expected:u64|{
  let r=unsafe{f0(args.0,args.1,args.2,args.3,args.4,args.5)};
  assert_eq!(r,expected);assert_eq!((i,o,s),before);count+=1;
  eprintln!("boundary_case={} packed_status={} all_guarded=true",count,r);
 };
 // All three explicit extent conditions require refusal before any dereference.
 check((ip,65,op,1,sp,1),1u64<<32);
 check((ip,1,op,65,sp,1),1u64<<32);
 check((ip,1,op,1,sp,65),1u64<<32);
 // Numeric null and address-range refusals: these values are not dereferenced.
 check((std::ptr::null(),1,op,1,sp,1),2u64<<32);
 check((ip,1,std::ptr::null_mut(),1,sp,1),2u64<<32);
 check((ip,1,op,1,std::ptr::null_mut(),1),2u64<<32);
 let wrap=usize::MAX as *mut u8;
 check((wrap,2,op,1,sp,1),3u64<<32);
 check((ip,1,wrap,2,sp,1),3u64<<32);
 check((ip,1,op,1,wrap,2),3u64<<32);
 // Real allocated overlapping numeric ranges; no Core entry or memory changes.
 check((ip,1,ip,1,sp,1),4u64<<32);
 check((ip,1,op,1,ip,1),4u64<<32);
 check((ip,1,op,1,op,1),4u64<<32);
 // Empty spans do not alias live ranges; Core ordinary semantics refuses without access.
 check((std::ptr::null(),0,op,1,sp,1),7);
 check((ip,1,ip,0,sp,1),7);
 check((ip,1,op,1,op,0),7);
 assert_eq!(count,15);
}
fn main(){
 run_fixture(|v,p|unsafe{fold_u8(v,p)},|a,b|unsafe{lt_i16(a,b)},|i,o,w|unsafe{f0(i.as_ptr(),i.len(),o.as_mut_ptr(),o.len(),w.as_mut_ptr(),w.len())});
 guarded();
}
