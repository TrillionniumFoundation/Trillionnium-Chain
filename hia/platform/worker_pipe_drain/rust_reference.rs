//! Qualification driver. Complete original operation bodies are inserted unchanged.
use std::cell::Cell;
use std::fs::File;
use std::io::{self, Read, Write};
use std::os::fd::{AsFd, AsRawFd, BorrowedFd, FromRawFd};
use std::rc::Rc;

mod original {
    use anyhow::Result;
    use rustix::fs::{fcntl_getfl, fcntl_setfl, OFlags};
    use std::{io::{ErrorKind, Read}, os::fd::AsFd};
    include_original_maximum!();
    include_original_nonblocking!();
    include_original_drain!();
    pub fn prepare(pipe: &impl AsFd) -> Result<()> { nonblocking(pipe) }
    pub fn step<R: Read>(pipe: &mut Option<R>, bytes: &mut Vec<u8>, remaining: &mut usize) -> Result<bool> {
        drain(pipe, bytes, remaining)
    }
}

#[repr(C)]
struct Filter { code: u16, jt: u8, jf: u8, value: u32 }
#[repr(C)]
struct Program { count: u16, filters: *const Filter }
#[repr(C)]
#[derive(Clone, Copy)]
struct View { data: *const u8, size: u64 }
extern "C" {
    fn mmap(address: *mut u8, length: usize, prot: i32, flags: i32, fd: i32, offset: i64) -> *mut u8;
    fn mprotect(address: *mut u8, length: usize, prot: i32) -> i32;
    fn munmap(address: *mut u8, length: usize) -> i32;
    fn mincore(address: *mut u8, length: usize, value: *mut u8) -> i32;
    fn pipe2(fds: *mut i32, flags: i32) -> i32;
    fn fcntl(fd: i32, command: i32, ...) -> i32;
    fn ioctl(fd: i32, request: usize, ...) -> i32;
    fn prctl(option: i32, ...) -> i32;
}
const LIMIT: usize = 8388608;
const ALLOCATION: usize = 16781312;

fn category(error: anyhow::Error) -> u64 {
    if let Some(error) = error.downcast_ref::<io::Error>() {
        return (1_u64 << 32) | u64::try_from(error.raw_os_error().unwrap()).unwrap();
    }
    if let Some(error) = error.downcast_ref::<rustix::io::Errno>() {
        return (2_u64 << 32) | u64::try_from(error.raw_os_error()).unwrap();
    }
    assert_eq!(error.to_string(), "worker adapter output limit exceeded (8388608 bytes)");
    3_u64 << 32
}

struct CountedPipe { file: File, attempts: Rc<Cell<u64>> }
impl Read for CountedPipe {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        self.attempts.set(self.attempts.get() + 1);
        self.file.read(bytes)
    }
}
impl AsFd for CountedPipe {
    fn as_fd(&self) -> BorrowedFd<'_> { self.file.as_fd() }
}

struct Native { image: *mut u8, image_size: usize, owner: *mut u8 }
impl Native {
    fn new(fds: [i32; 2]) -> Self {
        let bytes = include_bytes!("native-pipe.elf");
        let image = unsafe { mmap(std::ptr::null_mut(), bytes.len(), 3, 0x22, -1, 0) };
        assert_ne!(image as usize, usize::MAX);
        unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), image, bytes.len()); }
        assert_eq!(unsafe { mprotect(image, bytes.len(), 5) }, 0);
        let adopt = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(i64, i64) -> *mut u8>(
            image.add(NATIVE_ADOPT!())) };
        let owner = unsafe { adopt(i64::from(fds[0]), i64::from(fds[1])) };
        assert!(!owner.is_null());
        Self { image, image_size: bytes.len(), owner }
    }
    fn prepare(&self) -> u64 {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8) -> u64>(
            self.image.add(NATIVE_PREPARE!())) };
        unsafe { call(self.owner) }
    }
    fn step(&self, index: usize) -> u64 {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8, u64) -> u64>(
            self.image.add(NATIVE_STEP!())) };
        unsafe { call(self.owner, index as u64) }
    }
    fn both(&self) -> u64 {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8) -> u64>(
            self.image.add(NATIVE_BOTH!())) };
        unsafe { call(self.owner) }
    }
    fn snapshot(&self) -> [u64; 10] {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8, *mut u64) -> u64>(
            self.image.add(NATIVE_SNAPSHOT!())) };
        let mut value = [0_u64; 10];
        assert_eq!(unsafe { call(self.owner, value.as_mut_ptr()) }, 0);
        assert_eq!(value[0].to_le_bytes(), *b"PIPEOWN1");
        assert_eq!(value[7], ALLOCATION as u64);
        value
    }
    fn bytes(&self, index: usize) -> Vec<u8> {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8, u64) -> View>(
            self.image.add(NATIVE_VIEW!())) };
        let view = unsafe { call(self.owner, index as u64) };
        assert!(!view.data.is_null() && view.size <= LIMIT as u64);
        unsafe { std::slice::from_raw_parts(view.data, view.size as usize).to_vec() }
    }
    fn release(&mut self) -> bool {
        let call = unsafe { std::mem::transmute::<*mut u8, unsafe extern "C" fn(*mut u8) -> u64>(
            self.image.add(NATIVE_RELEASE!())) };
        assert_eq!(unsafe { call(self.owner) }, 0);
        for offset in [0, ALLOCATION - 4096] {
            let mut resident = 0_u8;
            assert_eq!(unsafe { mincore(self.owner.add(offset), 4096, &mut resident) }, -1);
            assert_eq!(io::Error::last_os_error().raw_os_error(), Some(12));
        }
        self.owner = std::ptr::null_mut();
        true
    }
}
impl Drop for Native {
    fn drop(&mut self) {
        assert!(self.owner.is_null(), "native pipe owner was not released");
        assert_eq!(unsafe { munmap(self.image, self.image_size) }, 0);
    }
}
enum Backend {
    Original { pipes: [Option<CountedPipe>; 2], bytes: [Vec<u8>; 2], remaining: usize,
               counts: [Rc<Cell<u64>>; 2], prepared: bool },
    Native(Native),
}
impl Backend {
    fn new(name: &str, fds: [i32; 2]) -> Self {
        if name == "native" { return Self::Native(Native::new(fds)); }
        assert_eq!(name, "original");
        let counts = [Rc::new(Cell::new(0)), Rc::new(Cell::new(0))];
        let pipes = std::array::from_fn(|i| if fds[i] < 0 { None } else {
            Some(CountedPipe { file: unsafe { File::from_raw_fd(fds[i]) }, attempts: Rc::clone(&counts[i]) })
        });
        Self::Original { pipes, bytes: [Vec::new(), Vec::new()], remaining: LIMIT, counts, prepared: false }
    }
    fn prepare(&mut self) -> u64 {
        match self {
            Self::Native(value) => value.prepare(),
            Self::Original { pipes, prepared, .. } => {
                for pipe in pipes.iter().flatten() {
                    if let Err(error) = original::prepare(pipe) { return category(error); }
                }
                *prepared = true;
                0
            }
        }
    }
    fn step(&mut self, i: usize) -> u64 {
        match self {
            Self::Native(value) => value.step(i),
            Self::Original { pipes, bytes, remaining, .. } => match original::step(&mut pipes[i], &mut bytes[i], remaining) {
                Ok(value) => u64::from(value), Err(error) => category(error),
            }
        }
    }
    fn both(&mut self) -> u64 {
        if let Self::Native(value) = self { return value.both(); }
        let first = self.step(0);
        if first >> 32 != 0 { return first; }
        let second = self.step(1);
        if second >> 32 != 0 { return second; }
        first | (second << 1)
    }
    fn snapshot(&self) -> [u64; 10] {
        match self {
            Self::Native(value) => value.snapshot(),
            Self::Original { pipes, bytes, remaining, counts, prepared } => [
                u64::from_le_bytes(*b"PIPEOWN1"), *remaining as u64,
                pipes[0].as_ref().map_or(u64::MAX, |p| p.file.as_raw_fd() as u64),
                pipes[1].as_ref().map_or(u64::MAX, |p| p.file.as_raw_fd() as u64),
                bytes[0].len() as u64, bytes[1].len() as u64, u64::from(*prepared), ALLOCATION as u64,
                counts[0].get(), counts[1].get(),
            ],
        }
    }
    fn bytes(&self, i: usize) -> Vec<u8> {
        match self { Self::Native(value) => value.bytes(i), Self::Original { bytes, .. } => bytes[i].clone() }
    }
    fn release(&mut self) -> bool {
        match self {
            Self::Native(value) => value.release(),
            Self::Original { pipes, bytes, .. } => {
                *pipes = [None, None];
                *bytes = [Vec::new(), Vec::new()];
                true
            }
        }
    }
}

fn install_filter(kind: &str, error: u32, fds: [i32; 2]) {
    if kind == "none" { return; }
    let parts: Vec<_> = kind.split('-').collect();
    let which = match parts[1] { "out" => 0, "err" => 1, _ => panic!("unknown filter stream") };
    let command = match parts[0] { "read" => None, "getfl" => Some(3), "setfl" => Some(4), _ => panic!("unknown filter") };
    let mut rows: Vec<(u16,u8,u8,u32)> = if let Some(value) = command {
        vec![(0x20,0,0,0),(0x15,0,5,72),(0x20,0,0,16),(0x15,0,3,fds[which] as u32),
             (0x20,0,0,24),(0x15,0,1,value),(6,0,0,0x50000|error),(6,0,0,0x7fff0000)]
    } else {
        vec![(0x20,0,0,0),(0x15,0,3,0),(0x20,0,0,16),(0x15,0,1,fds[which] as u32),
             (6,0,0,0x50000|error),(6,0,0,0x7fff0000)]
    };
    let filters: Vec<_> = rows.drain(..).map(|(code,jt,jf,value)|Filter{code,jt,jf,value}).collect();
    let program=Program{count:filters.len() as u16, filters:filters.as_ptr()};
    assert_eq!(unsafe { prctl(38,1_usize,0_usize,0_usize,0_usize) },0);
    assert_eq!(unsafe { prctl(22,2_usize,&program as *const Program,0_usize,0_usize) },0);
}
fn open_fds() -> usize { (0..1024).filter(|fd|unsafe { fcntl(*fd,1) }>=0).count() }
fn pending(fd: i32) -> i32 {
    let mut value=0_i32;
    if unsafe { ioctl(fd,0x541b,&mut value as *mut i32) }==0 { value }
    else { -io::Error::last_os_error().raw_os_error().unwrap() }
}
fn observe(owner: &Backend, code:u64, fds:[i32;2]) -> String {
    let state=owner.snapshot();
    let flags=fds.map(|fd|if fd<0 {-1} else {unsafe { fcntl(fd,3) }});
    format!("{{\"category\":{},\"detail\":{},\"progress\":{},\"remaining\":{},\"lengths\":[{},{}],\"alive\":[{},{}],\"prepared\":{},\"reads\":[{},{}],\"flags\":[{},{}],\"pending\":[{},{}]}}",
        code>>32,if code>>32==0 {0} else {code&0xffffffff},if code>>32==0 {code} else {0},
        state[1],state[4],state[5],state[2]!=u64::MAX,state[3]!=u64::MAX,state[6],state[8],state[9],
        flags[0],flags[1],pending(fds[0]),pending(fds[1]))
}
fn fill(writer:&mut Option<File>, count:usize, salt:u8) {
    let bytes:Vec<_>=(0..count).map(|index|(index as u8).wrapping_add(salt)).collect();
    writer.as_mut().unwrap().write_all(&bytes).unwrap();
}

fn main() {
    let args:Vec<_>=std::env::args().collect();
    assert_eq!(args.len(),6);
    let (backend,scenario,filter_kind,output)=(&args[1],args[2].as_str(),args[3].as_str(),&args[5]);
    let filter_errno:u32=args[4].parse().unwrap();
    let before=open_fds();
    let mut fds=[-1;2];
    let mut writers:[Option<File>;2]=[None,None];
    for i in 0..2 {
        if scenario=="absent" || (scenario=="one-absent" && i==1) {continue;}
        let mut pair=[-1;2];
        assert_eq!(unsafe {pipe2(pair.as_mut_ptr(),0x80000)},0);
        assert!(unsafe {fcntl(pair[0],1032)}>=8192,"actual pipe capacity insufficient");
        if scenario=="fairness" {assert!(unsafe {fcntl(pair[0],1031,131072)}>=131072,"actual fairness pipe capacity required");}
        fds[i]=pair[0];
        writers[i]=Some(unsafe {File::from_raw_fd(pair[1])});
    }
    let mut owner=Backend::new(backend,fds);
    if filter_kind.starts_with("getfl") || filter_kind.starts_with("setfl") {
        install_filter(filter_kind,filter_errno,fds);
    }
    let prepare=owner.prepare();
    let mut rows=vec![observe(&owner,prepare,fds)];
    if prepare==0 {
        match scenario {
            "empty"|"absent"|"one-absent"=>{
                let code=owner.both(); rows.push(observe(&owner,code,fds));
            }
            "eof"=>{
                writers=[None,None];
                let code=owner.both(); rows.push(observe(&owner,code,fds));
                let code=owner.both(); rows.push(observe(&owner,code,fds));
            }
            "binary"=>{
                fill(&mut writers[0],8192,19);fill(&mut writers[1],8191,211);
                writers=[None,None];
                let code=owner.both(); rows.push(observe(&owner,code,fds));
            }
            "fairness"=>{
                fill(&mut writers[0],73728,41);fill(&mut writers[1],8192,99);
                let code=owner.both(); rows.push(observe(&owner,code,fds));
                let state=owner.snapshot();assert_eq!(state[4],65536);assert_eq!(state[8],8);assert_eq!(pending(fds[0]),8192);
                assert_eq!(state[5],8192);assert_eq!(state[9],2);
                let code=owner.both(); rows.push(observe(&owner,code,fds));
                writers=[None,None];
                let code=owner.both(); rows.push(observe(&owner,code,fds));
            }
            "full-out"|"full-mixed"|"limit-order"=>{
                for index in 0..1024 {
                    let which=if scenario=="full-out" {0} else {index%2};
                    fill(&mut writers[which],8192,(index%251) as u8);
                    let code=owner.step(which);assert_eq!(code,1);
                    let state=owner.snapshot();assert_eq!(state[1],(LIMIT-(index+1)*8192) as u64);
                    if index%128==0 || index==1023 {rows.push(observe(&owner,code,fds));}
                }
                if scenario=="limit-order" {
                    fill(&mut writers[0],1,77);fill(&mut writers[1],1,88);
                    let code=owner.both();assert_eq!(code,3_u64<<32);rows.push(observe(&owner,code,fds));
                    assert_eq!(pending(fds[0]),0);assert_eq!(pending(fds[1]),1);
                } else {
                    writers=[None,None];
                    let code=owner.both();assert_eq!(code,3);rows.push(observe(&owner,code,fds));
                }
            }
            "tail-limit"=>{
                for index in 0..1023 {fill(&mut writers[0],8192,(index%251) as u8);assert_eq!(owner.step(0),1);}
                fill(&mut writers[1],8191,13);assert_eq!(owner.step(1),1);
                assert_eq!(owner.snapshot()[1],1);
                fill(&mut writers[0],2,23);let code=owner.step(0);assert_eq!(code,3_u64<<32);
                rows.push(observe(&owner,code,fds));assert_eq!(owner.snapshot()[1],1);
            }
            "filtered"|"prefix-filtered"=>{
                if scenario=="prefix-filtered" {
                    fill(&mut writers[0],4097,33);assert_eq!(owner.step(0),1);
                    rows.push(observe(&owner,1,fds));
                }
                fill(&mut writers[0],7,54);fill(&mut writers[1],9,75);
                install_filter(filter_kind,filter_errno,fds);
                let code=owner.both();rows.push(observe(&owner,code,fds));
            }
            "prepare-filtered"=>{},
            _=>panic!("unknown scenario"),
        }
    }
    let stdout=owner.bytes(0);let stderr=owner.bytes(1);
    let released=owner.release();
    for fd in fds {if fd>=0 {assert_eq!(unsafe {fcntl(fd,1)},-1);assert_eq!(io::Error::last_os_error().raw_os_error(),Some(9));}}
    drop(writers);drop(owner);
    let after=open_fds();assert_eq!(before,after);
    std::fs::write(format!("{output}.stdout.bin"),&stdout).unwrap();
    std::fs::write(format!("{output}.stderr.bin"),&stderr).unwrap();
    println!("{{\"backend\":\"{backend}\",\"scenario\":\"{scenario}\",\"released\":{released},\"before_fds\":{before},\"after_fds\":{after},\"output_lengths\":[{},{}],\"observations\":[{}]}}",stdout.len(),stderr.len(),rows.join(","));
}
