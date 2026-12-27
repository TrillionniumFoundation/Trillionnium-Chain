#![no_std]
#![no_main]
use core::arch::asm;
use core::panic::PanicInfo;
#[panic_handler] fn panic(_: &PanicInfo)->!{exit(90)}
#[unsafe(no_mangle)] extern "C" fn abort()->!{exit(91)}
#[unsafe(no_mangle)] extern "C" fn rust_eh_personality()->!{exit(95)}
#[unsafe(no_mangle)] unsafe extern "C" fn memset(p:*mut u8,v:i32,n:usize)->*mut u8{
    for i in 0..n{unsafe{core::ptr::write_volatile(p.add(i),v as u8)}} p
}
#[unsafe(no_mangle)] unsafe extern "C" fn memcpy(p:*mut u8,s:*const u8,n:usize)->*mut u8{
    for i in 0..n{unsafe{core::ptr::write_volatile(p.add(i),core::ptr::read_volatile(s.add(i)))}}p
}
fn exit(code:u64)->!{unsafe{asm!("svc 0",in("x8") 93u64,in("x0") code,options(noreturn))}}
fn write_all(mut data:&[u8]){
    while !data.is_empty(){let n:i64;unsafe{asm!("svc 0",in("x8") 64u64,inlateout("x0") 1u64=>n,in("x1") data.as_ptr(),in("x2") data.len(),options(nostack))}
        if n<=0 || n as usize>data.len(){exit(92)}data=&data[n as usize..];}
}
unsafe extern "C" {fn f0(input:*const u8,input_len:u64,out:*mut u8,out_len:u64,scratch:*mut u8,scratch_len:u64)->u64;}
fn frame(op:u64,a:u64,b:u64)->[u8;32]{
    let mut data=[0u8;32];data[..8].copy_from_slice(b"EXFP0001");
    data[8..16].copy_from_slice(&op.to_le_bytes());data[16..24].copy_from_slice(&a.to_le_bytes());data[24..].copy_from_slice(&b.to_le_bytes());data
}
fn u64at(s:&[u8],n:usize)->u64{let mut a=[0u8;8];a.copy_from_slice(&s[n..n+8]);u64::from_le_bytes(a)}
fn invoke(raw:[u8;32],n:u64,out_len:u64,want_code:u64)->u64{
    let before=raw;let mut output=[0xa7u8;19];let mut scratch=*b"unchanged";
    let r=unsafe{f0(raw.as_ptr(),n,output.as_mut_ptr(),out_len,scratch.as_mut_ptr(),9)};
    if r!=want_code || raw!=before || scratch!=*b"unchanged"{exit(96)}
    if want_code==0{
        if output[8..]!=[0xa7u8;11]{exit(97)}
        u64at(&output,0)
    }else{
        if output!=[0xa7u8;19]{exit(98)}r
    }
}
#[unsafe(no_mangle)] extern "C" fn _start()->!{
    let input=include_bytes!("byte-input.bin");if input.len()%24!=0{exit(93)}
    let mut out=[0u8;4096];let mut at=0;
    for row in input.chunks_exact(24){
        let value=invoke(frame(u64at(row,0),u64at(row,8),u64at(row,16)),32,19,0);
        out[at..at+8].copy_from_slice(&value.to_le_bytes());at+=8;
        if at==out.len(){write_all(&out);at=0;}
    }
    write_all(&out[..at]);
    let mut bad=frame(1,0,0);bad[..8].copy_from_slice(b"badmagic");
    let controls=[
        invoke(frame(0,0,0),0,19,1),
        invoke(frame(9,0,0),32,19,3),
        invoke(bad,32,19,2),
        invoke(frame(1,0xbff0000000000000,0),32,19,4),
        invoke(frame(2,0x7ff0000000000000,0),32,19,4),
        invoke(frame(1,0x7ff8000000000001,0),32,19,4),
        invoke(frame(3,0x3ff0000000000000,0),32,19,4),
        invoke(frame(3,0x3ff0000000000000,0x8000000000000000),32,19,4),
        invoke(frame(0,123,0),32,7,100)
    ];
    for value in controls{write_all(&value.to_le_bytes())}
    exit(0)
}
