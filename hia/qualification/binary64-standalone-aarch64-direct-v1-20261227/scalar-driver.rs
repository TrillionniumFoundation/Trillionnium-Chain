#![no_std]
#![no_main]
use core::arch::asm;
use core::panic::PanicInfo;
#[panic_handler] fn panic(_: &PanicInfo)->! { exit(90) }
#[unsafe(no_mangle)] extern "C" fn abort()->! { exit(91) }
#[unsafe(no_mangle)] extern "C" fn rust_eh_personality()->! { exit(95) }
#[unsafe(no_mangle)] unsafe extern "C" fn memset(p:*mut u8,v:i32,n:usize)->*mut u8{
    for i in 0..n { unsafe{core::ptr::write_volatile(p.add(i),v as u8)} } p
}
fn exit(code: u64)->! { unsafe { asm!("svc 0", in("x8") 93u64, in("x0") code, options(noreturn)); } }
fn write_all(mut data: &[u8]) {
    while !data.is_empty() {
        let n: i64;
        unsafe {
            asm!("svc 0",in("x8") 64u64,inlateout("x0") 1u64=>n,in("x1") data.as_ptr(),in("x2") data.len(),options(nostack));
        }
        if n<=0 || n as usize>data.len(){exit(92)}
        data=&data[n as usize..];
    }
}
unsafe extern "C" {
    fn fp64_from_u64(a:u64)->u64;
    fn fp64_add(a:u64,b:u64)->u64;
    fn fp64_mul(a:u64,b:u64)->u64;
    fn fp64_div(a:u64,b:u64)->u64;
    fn fp64_valid(a:u64)->u64;
    fn fp64_jam(a:u64,b:u64)->u64;
    fn fp64_mantissa(a:u64)->u64;
    fn fp64_exponent(a:u64)->u64;
    fn fp64_product_low(a:u64,b:u64)->u64;
    fn fp64_product_high(a:u64,b:u64)->u64;
    fn fp64_pack(a:u64,b:u64,c:u64)->u64;
    fn fp64_ratio(a:u64,b:u64)->u64;
}
fn u64at(s:&[u8],start:usize)->u64 {
    let mut b=[0u8;8];b.copy_from_slice(&s[start..start+8]);u64::from_le_bytes(b)
}
#[unsafe(no_mangle)] extern "C" fn _start()->! {
    let input=include_bytes!("scalar-input.bin");
    if input.len()%32!=0{exit(93)}
    let mut buffer=[0u8;4096];let mut at=0;
    for row in input.chunks_exact(32) {
        let op=u64at(row,0);let a=u64at(row,8);let b=u64at(row,16);let c=u64at(row,24);
        let result=unsafe{match op{
            0=>fp64_from_u64(a),1=>fp64_add(a,b),2=>fp64_mul(a,b),3=>fp64_div(a,b),
            4=>fp64_valid(a),5=>fp64_jam(a,b),6=>fp64_mantissa(a),7=>fp64_exponent(a),
            8=>fp64_product_low(a,b),9=>fp64_product_high(a,b),10=>fp64_pack(a,b,c),11=>fp64_ratio(a,b),_=>exit(94),
        }};
        buffer[at..at+8].copy_from_slice(&result.to_le_bytes());at+=8;
        if at==buffer.len(){write_all(&buffer);at=0;}
    }
    write_all(&buffer[..at]);exit(0)
}
