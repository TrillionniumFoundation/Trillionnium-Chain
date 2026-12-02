// Appended as a fixed module only in the disposable Linux x64 boundary clone.
use sha2::{Digest, Sha256};
use std::{ffi::{c_void,CString},fs::File,io::Write,os::fd::{AsRawFd,FromRawFd}};
use crate::{BoundaryError,Result};

const SOURCE_PIN:&str="a3fed2b83d684702c4a3a6478d4b2dde1870a0c181aa5ab15022001c5c296bef";
const DIRECT_PIN:&str="683f43d47faf397854ba47c5acc3d31304cc4412eba4ca9d1e4418bbbc56c659";
const SELFHOST_PIN:&str="bb20ba45b7d83f76221352436cbfe0e73dfe39237326b7dbaa2db76b3d54a5ef";
const FRAME:usize=20+160+2*4096;
type Entry=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;

fn refused()->BoundaryError{BoundaryError("fixed private Auth ABR1 image refused".into())}
fn invalid()->BoundaryError{BoundaryError("fixed private Auth ABR1 layout refused".into())}

/// Immutable fixed-export test mapping. No database, transaction, path,
/// selector, raw pointer or callable address crosses this safe interface.
pub struct PrivateAuthAbr1Fixture {
    entry:Entry,
    mapping:*mut c_void,
    _sealed:File,
}

impl PrivateAuthAbr1Fixture{
    pub fn from_verified_image(source:&[u8],image:&[u8])->Result<Self>{
        if source.len()>64*1024 || !(64..=1<<20).contains(&image.len())
            || !image.starts_with(b"\x7fELF")
            || format!("{:x}",Sha256::digest(source))!=SOURCE_PIN
            || !matches!(format!("{:x}",Sha256::digest(image)).as_str(),DIRECT_PIN|SELFHOST_PIN)
        {return Err(refused());}
        // SAFETY: fixed C string, no executing image before both allowlists.
        let fd=unsafe{libc::memfd_create(c"trnm-private-auth-abr1-test".as_ptr(),
            libc::MFD_CLOEXEC|libc::MFD_ALLOW_SEALING)};
        if fd<0{return Err(refused());}
        // SAFETY: just-created uniquely owned fd, transferred once.
        let mut sealed=unsafe{File::from_raw_fd(fd)};
        sealed.write_all(image).map_err(|_|refused())?;
        let seals=libc::F_SEAL_WRITE|libc::F_SEAL_GROW|libc::F_SEAL_SHRINK|libc::F_SEAL_SEAL;
        // SAFETY: appropriate typed commands on a valid owned memfd.
        if unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_ADD_SEALS,seals)}!=0
            || unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_GET_SEALS)}!=seals
        {return Err(refused());}
        let filename=CString::new(format!("/proc/self/fd/{fd}")).map_err(|_|refused())?;
        // SAFETY: this path refers to the pinned, sealed, still-owned fd.
        let mapping=unsafe{libc::dlopen(filename.as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL)};
        if mapping.is_null(){return Err(refused());}
        // SAFETY: known exact stock image, sole fixed symbol and pinned ABI.
        let symbol=unsafe{libc::dlsym(mapping,c"f0".as_ptr())};
        if symbol.is_null(){
            // SAFETY: successful dlopen above; no other owner of this handle.
            unsafe{libc::dlclose(mapping);}
            return Err(refused());
        }
        // SAFETY: allowlisted ELF/compiler output defines exactly this ABI.
        let entry=unsafe{std::mem::transmute::<*mut c_void,Entry>(symbol)};
        Ok(Self{entry,mapping,_sealed:sealed})
    }

    pub fn layout(&self,input:&[u8])->Result<[u64;4]>{
        if !(20..=FRAME).contains(&input.len()) || !input.starts_with(b"ABR1"){
            return Err(invalid());
        }
        let mut owned=[0u8;FRAME];
        owned[..input.len()].copy_from_slice(input);
        let mut output=[0xa5;36];
        let mut scratch=[0x7d;4];
        // SAFETY: independent bounded buffers, ABI fixed by both exact pins,
        // sealed mapping retained for the entire synchronous call.
        let status=unsafe{(self.entry)(owned.as_mut_ptr().cast_const(),input.len() as u64,
            output.as_mut_ptr(),output.len() as u64,scratch.as_mut_ptr(),scratch.len() as u64)};
        if status!=0 || &owned[..input.len()]!=input || output[32..]!=[0xa5;4]
            || scratch!=[0x7d;4]{return Err(invalid());}
        Ok(std::array::from_fn(|j|u64::from_le_bytes(output[8*j..8*j+8].try_into().unwrap())))
    }
}

impl Drop for PrivateAuthAbr1Fixture{
    fn drop(&mut self){
        // SAFETY: one owned successful dlopen; no exposed function address.
        unsafe{libc::dlclose(self.mapping);}
    }
}

mod dtr {
use super::*;

const SOURCE_PIN:&str="ebd0ca7d13f12919e71e83126beffa13b9ead20ecef0dde886080bce094cced4";
const DIRECT_PIN:&str="5ca38c82c2c987778ce05a49765d1fc3839111dfbf94ea05a36720b5a437b66b";
const SELFHOST_PIN:&str="934cb0165a1bc55837eaa36bda2efa69bc3d18224d3275d3656d0c7f07a37ce3";
const FRAME:usize=20+160+2*4096;
type Entry=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;

fn refused()->BoundaryError{BoundaryError("fixed private Auth DTR image refused".into())}
fn invalid()->BoundaryError{BoundaryError("fixed private Auth DTR layout refused".into())}

/// Immutable fixed-export test mapping. No database, transaction, path,
/// selector, raw pointer or callable address crosses this safe interface.
pub struct PrivateAuthDtrFixture {
    entry:Entry,
    mapping:*mut c_void,
    _sealed:File,
}

impl PrivateAuthDtrFixture{
    pub fn from_verified_image(source:&[u8],image:&[u8])->Result<Self>{
        if source.len()>64*1024 || !(64..=1<<20).contains(&image.len())
            || !image.starts_with(b"\x7fELF")
            || format!("{:x}",Sha256::digest(source))!=SOURCE_PIN
            || !matches!(format!("{:x}",Sha256::digest(image)).as_str(),DIRECT_PIN|SELFHOST_PIN)
        {return Err(refused());}
        // SAFETY: fixed C string, no executing image before both allowlists.
        let fd=unsafe{libc::memfd_create(c"trnm-private-auth-dtr-test".as_ptr(),
            libc::MFD_CLOEXEC|libc::MFD_ALLOW_SEALING)};
        if fd<0{return Err(refused());}
        // SAFETY: just-created uniquely owned fd, transferred once.
        let mut sealed=unsafe{File::from_raw_fd(fd)};
        sealed.write_all(image).map_err(|_|refused())?;
        let seals=libc::F_SEAL_WRITE|libc::F_SEAL_GROW|libc::F_SEAL_SHRINK|libc::F_SEAL_SEAL;
        // SAFETY: appropriate typed commands on a valid owned memfd.
        if unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_ADD_SEALS,seals)}!=0
            || unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_GET_SEALS)}!=seals
        {return Err(refused());}
        let filename=CString::new(format!("/proc/self/fd/{fd}")).map_err(|_|refused())?;
        // SAFETY: this path refers to the pinned, sealed, still-owned fd.
        let mapping=unsafe{libc::dlopen(filename.as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL)};
        if mapping.is_null(){return Err(refused());}
        // SAFETY: known exact stock image, sole fixed symbol and pinned ABI.
        let symbol=unsafe{libc::dlsym(mapping,c"f0".as_ptr())};
        if symbol.is_null(){
            // SAFETY: successful dlopen above; no other owner of this handle.
            unsafe{libc::dlclose(mapping);}
            return Err(refused());
        }
        // SAFETY: allowlisted ELF/compiler output defines exactly this ABI.
        let entry=unsafe{std::mem::transmute::<*mut c_void,Entry>(symbol)};
        Ok(Self{entry,mapping,_sealed:sealed})
    }


    // Status 65002 alone denotes whole-row output exceeds the fixed cap.
    // All wrapper/native/guard failures are errors with no fallback.
    pub fn canonical_tuple(&self,input:&[u8])->Result<Option<Vec<u8>>>{
        if !(20..=FRAME).contains(&input.len()) || !input.starts_with(b"ABR1"){return Err(invalid());}
        let mut owned=[0u8;FRAME];
        owned[..input.len()].copy_from_slice(input);
        let mut output=[0xa5;4100];
        let mut scratch=[0x7d;13];
        // SAFETY: exact pinned private f0; independently live disjoint bounded regions.
        let status=unsafe{(self.entry)(owned.as_mut_ptr().cast_const(),input.len() as u64,
            output.as_mut_ptr(),output.len() as u64,scratch.as_mut_ptr(),scratch.len() as u64)};
        if &owned[..input.len()]!=input || scratch!=[0x7d;13]{return Err(invalid());}
        if status==65002 && output.iter().all(|&b|b==0xa5){return Ok(None);}
        if !(10..=4096).contains(&status){return Err(invalid());}
        let used=status as usize;
        if !output[used..].iter().all(|&b|b==0xa5){return Err(invalid());}
        Ok(Some(output[..used].to_vec()))
    }
}

impl Drop for PrivateAuthDtrFixture{
    fn drop(&mut self){
        // SAFETY: exact sole mapping ownership.
        unsafe{libc::dlclose(self.mapping);}
    }
}
}
pub use dtr::PrivateAuthDtrFixture;

mod adr {
use super::*;

const SOURCE_PIN:&str="47cddd4414c7996bbcf95d99a09c568eba9c30150a177b946a6885181623e0d7";
const DIRECT_PIN:&str="3dd6fee7f0ed19ce8720f6cc546823821dd3bf9ee84a78dc10117501722bd79e";
const SELFHOST_PIN:&str="1ab8b5badb969e94ab4fc3f5117aadd5a9f1e55efa3b837a3777673deafe4f76";
const FRAME:usize=32808;
type Entry=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;

fn refused()->BoundaryError{BoundaryError("fixed private Auth ADR1 image refused".into())}
fn invalid()->BoundaryError{BoundaryError("fixed private Auth ADR1 layout refused".into())}

/// Immutable fixed-export test mapping. No database, transaction, path,
/// selector, raw pointer or callable address crosses this safe interface.
pub struct PrivateAuthAdrFixture {
    entry:Entry,
    mapping:*mut c_void,
    _sealed:File,
}

impl PrivateAuthAdrFixture{
    pub fn from_verified_image(source:&[u8],image:&[u8])->Result<Self>{
        if source.len()>64*1024 || !(64..=1<<20).contains(&image.len())
            || !image.starts_with(b"\x7fELF")
            || format!("{:x}",Sha256::digest(source))!=SOURCE_PIN
            || !matches!(format!("{:x}",Sha256::digest(image)).as_str(),DIRECT_PIN|SELFHOST_PIN)
        {return Err(refused());}
        // SAFETY: fixed C string, no executing image before both allowlists.
        let fd=unsafe{libc::memfd_create(c"trnm-private-auth-adr1-test".as_ptr(),
            libc::MFD_CLOEXEC|libc::MFD_ALLOW_SEALING)};
        if fd<0{return Err(refused());}
        // SAFETY: just-created uniquely owned fd, transferred once.
        let mut sealed=unsafe{File::from_raw_fd(fd)};
        sealed.write_all(image).map_err(|_|refused())?;
        let seals=libc::F_SEAL_WRITE|libc::F_SEAL_GROW|libc::F_SEAL_SHRINK|libc::F_SEAL_SEAL;
        // SAFETY: appropriate typed commands on a valid owned memfd.
        if unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_ADD_SEALS,seals)}!=0
            || unsafe{libc::fcntl(sealed.as_raw_fd(),libc::F_GET_SEALS)}!=seals
        {return Err(refused());}
        let filename=CString::new(format!("/proc/self/fd/{fd}")).map_err(|_|refused())?;
        // SAFETY: this path refers to the pinned, sealed, still-owned fd.
        let mapping=unsafe{libc::dlopen(filename.as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL)};
        if mapping.is_null(){return Err(refused());}
        // SAFETY: known exact stock image, sole fixed symbol and pinned ABI.
        let symbol=unsafe{libc::dlsym(mapping,c"f0".as_ptr())};
        if symbol.is_null(){
            // SAFETY: successful dlopen above; no other owner of this handle.
            unsafe{libc::dlclose(mapping);}
            return Err(refused());
        }
        // SAFETY: allowlisted ELF/compiler output defines exactly this ABI.
        let entry=unsafe{std::mem::transmute::<*mut c_void,Entry>(symbol)};
        Ok(Self{entry,mapping,_sealed:sealed})
    }


    /// The only callable symbol: ADR1 f0(input, output, scratch).
    pub fn fold(&self,input:&[u8])->Result<[u8;32]>{
        if !(8..=32808).contains(&input.len()) || !input.starts_with(b"ADR1"){return Err(invalid());}
        let mut owned=[0u8;32808];
        owned[..input.len()].copy_from_slice(input);
        let mut output=[0xa5;36];
        let mut scratch=[0x7d;1668];
        // SAFETY: exactly pinned byte ABI and disjoint private spans; no SQLite
        // pointer, path or callback ever crosses the contained mapping.
        let status=unsafe{(self.entry)(owned.as_mut_ptr().cast_const(),input.len() as u64,
            output.as_mut_ptr(),output.len() as u64,scratch.as_mut_ptr(),scratch.len() as u64)};
        if status!=0 || &owned[..input.len()]!=input ||
            !owned[input.len()..].iter().all(|&x|x==0) ||
            output[32..]!=[0xa5;4] || scratch[1664..]!=[0x7d;4]{return Err(invalid());}
        Ok(output[..32].try_into().unwrap())
    }
}

impl Drop for PrivateAuthAdrFixture{
    fn drop(&mut self){
        // SAFETY: exactly one acquired handle, held for every synchronous call.
        unsafe{libc::dlclose(self.mapping);}
    }
}
}
pub use adr::PrivateAuthAdrFixture;
