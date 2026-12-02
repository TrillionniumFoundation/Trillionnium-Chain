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

mod frontier {
use super::*;

const SOURCE_PIN:&str="0c21dea76292677da20a1fac246a2dfaf7ae08e726d50e2827870e4778e501b4";
const DIRECT_PIN:&str="ba3bc7cf86f0a92bd3f6fb27f71bea6b894822eb9f9011d2e5b4462a6231277e";
const SELFHOST_PIN:&str="15c5e4c92ec20f2054993911ddc036bc8a366a750f587681f9d164b3c2fc8075";
const FRAME:usize=32808;
type Entry=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;

fn refused()->BoundaryError{BoundaryError("fixed private Auth Delta frontier image refused".into())}
fn invalid()->BoundaryError{BoundaryError("fixed private Auth Delta frontier layout refused".into())}

/// Immutable fixed-export test mapping. No database, transaction, path,
/// selector, raw pointer or callable address crosses this safe interface.
pub struct PrivateAuthDeltaFrontierFixture {
    entry:Entry,
    mapping:*mut c_void,
    _sealed:File,
}

impl PrivateAuthDeltaFrontierFixture{
    pub fn from_verified_image(source:&[u8],image:&[u8])->Result<Self>{
        if source.len()>64*1024 || !(64..=1<<20).contains(&image.len())
            || !image.starts_with(b"\x7fELF")
            || format!("{:x}",Sha256::digest(source))!=SOURCE_PIN
            || !matches!(format!("{:x}",Sha256::digest(image)).as_str(),DIRECT_PIN|SELFHOST_PIN)
        {return Err(refused());}
        // SAFETY: fixed C string, no executing image before both allowlists.
        let fd=unsafe{libc::memfd_create(c"trnm-private-auth-adf-test".as_ptr(),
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


    pub fn begin(&self)->Result<AuthFrontierRun<'_>>{
        let mut run=AuthFrontierRun{image:self,arena:[0;2068],count:0};
        run.arena[2064..].fill(0x7d);
        run.invoke(&[0],false)?;
        if run.stored_count()!=0{return Err(invalid());}
        Ok(run)
    }
}
pub struct AuthFrontierRun<'a>{image:&'a PrivateAuthDeltaFrontierFixture,arena:[u8;2068],count:u64}
impl AuthFrontierRun<'_>{
    fn stored_count(&self)->u64{
        u64::from_le_bytes(self.arena[2056..2064].try_into().unwrap())
    }
    fn invoke(&mut self,input:&[u8],publishes:bool)->Result<[u8;32]>{
        let mut raw=[0u8;33737];
        raw[..input.len()].copy_from_slice(input);
        let mut out=[0xa5u8;36];
        // SAFETY: two exact allowlisted f0 images; disjoint bounded private spans.
        let ret=unsafe{(self.image.entry)(raw.as_mut_ptr().cast_const(),input.len() as u64,
            out.as_mut_ptr(),out.len() as u64,self.arena.as_mut_ptr(),self.arena.len() as u64)};
        if ret!=0 || &raw[..input.len()]!=input || !raw[input.len()..].iter().all(|&x|x==0)
            || self.arena[2064..]!=[0x7d;4] || out[32..]!=[0xa5;4]
            || !publishes && out!=[0xa5;36] {return Err(invalid());}
        Ok(out[..32].try_into().unwrap())
    }
    pub fn append_original_tuple(&mut self,canonical:&[u8])->Result<()>{
        if !(1..=33736).contains(&canonical.len()) || self.count>=131072{return Err(invalid());}
        let mut frame=Vec::with_capacity(1+canonical.len());
        frame.push(1); frame.extend_from_slice(canonical);
        self.invoke(&frame,false)?;
        self.count+=1;
        if self.stored_count()!=self.count{return Err(invalid());}
        Ok(())
    }
    pub fn finish(mut self)->Result<[u8;32]>{
        let lanes:[u8;576]=self.arena[1408..1984].try_into().unwrap();
        let result=self.invoke(&[2],true)?;
        if self.stored_count()!=self.count || self.arena[1408..1984]!=lanes{return Err(invalid());}
        Ok(result)
    }
}
impl Drop for PrivateAuthDeltaFrontierFixture{
    fn drop(&mut self){
        // SAFETY: one successful owned mapping, no outstanding safe borrow.
        unsafe{libc::dlclose(self.mapping);}
    }
}
}
pub use frontier::PrivateAuthDeltaFrontierFixture;

mod dtr2 {
use super::*;

const SOURCE_PIN:&str="05e3ea3ca1f207e495e576b492960e6a955c2070ec99890504a10c36adc46222";
const DIRECT_PIN:&str="e929cdb7fbbdf7ed22ba1943fd12a5285fccf836e93f42eb461fb8883f43faaf";
const SELFHOST_PIN:&str="247d31bbea59abb41b53f13c50d386288a3583d30344aba4929390c825c45132";
const FRAME:usize=20+160+2*4096;
type Entry=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;

fn refused()->BoundaryError{BoundaryError("fixed private Auth DTR2 image refused".into())}
fn invalid()->BoundaryError{BoundaryError("fixed private Auth DTR2 layout refused".into())}

/// Immutable fixed-export test mapping. No database, transaction, path,
/// selector, raw pointer or callable address crosses this safe interface.
pub struct PrivateAuthDtr2Fixture {
    entry:Entry,
    mapping:*mut c_void,
    _sealed:File,
}

impl PrivateAuthDtr2Fixture{
    pub fn from_verified_image(source:&[u8],image:&[u8])->Result<Self>{
        if source.len()>64*1024 || !(64..=1<<20).contains(&image.len())
            || !image.starts_with(b"\x7fELF")
            || format!("{:x}",Sha256::digest(source))!=SOURCE_PIN
            || !matches!(format!("{:x}",Sha256::digest(image)).as_str(),DIRECT_PIN|SELFHOST_PIN)
        {return Err(refused());}
        // SAFETY: fixed C string, no executing image before both allowlists.
        let fd=unsafe{libc::memfd_create(c"trnm-private-auth-dtr2-test".as_ptr(),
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
    pub fn canonical_tuple(&self,input:&[u8])->Result<Vec<u8>>{
        if !(20..=FRAME).contains(&input.len()) || !input.starts_with(b"ABR1"){return Err(invalid());}
        let mut owned=[0u8;FRAME];
        owned[..input.len()].copy_from_slice(input);
        let mut output=[0xa5;33740];
        let mut scratch=[0x7d;13];
        // SAFETY: exact pinned private f0; independently live disjoint bounded regions.
        let status=unsafe{(self.entry)(owned.as_mut_ptr().cast_const(),input.len() as u64,
            output.as_mut_ptr(),output.len() as u64,scratch.as_mut_ptr(),scratch.len() as u64)};
        if &owned[..input.len()]!=input || scratch!=[0x7d;13]{return Err(invalid());}
        if !(10..=33736).contains(&status){return Err(invalid());}
        let used=status as usize;
        if !output[used..].iter().all(|&b|b==0xa5){return Err(invalid());}
        Ok(output[..used].to_vec())
    }
}

impl Drop for PrivateAuthDtr2Fixture{
    fn drop(&mut self){
        // SAFETY: exact sole mapping ownership.
        unsafe{libc::dlclose(self.mapping);}
    }
}
}
pub use dtr2::PrivateAuthDtr2Fixture;
