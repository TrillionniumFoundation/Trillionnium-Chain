//! Complete original install declarations are inserted unchanged. The thin
//! observers forward actual calls and keep each thread's observations private.
use std::cell::Cell;
use std::io::{self, Read, Write};
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering::SeqCst};

#[derive(Clone, Copy)]
struct Trace { stage: u32, property: u32, wait: i64, pid: u32 }
const EMPTY: Trace = Trace { stage: 1, property: u32::MAX, wait: -4096, pid: 0 };
thread_local! { static TRACE: Cell<Trace> = const { Cell::new(EMPTY) }; }
static INITIAL_ERRNO: AtomicU32 = AtomicU32::new(0);
static SET_ATTEMPTS: AtomicU64 = AtomicU64::new(0);
static REQUESTS: AtomicU64 = AtomicU64::new(0);

fn change(f: impl FnOnce(&mut Trace)) {
    TRACE.with(|cell| { let mut row=cell.get(); f(&mut row); cell.set(row); });
}

mod original {
    use super::*;
    use anyhow::{Context, Result};
    use std::fs::File;
    use std::io::ErrorKind;
    use std::os::fd::{AsFd, OwnedFd};
    use std::path::Path;
    use std::sync::OnceLock;
    use rustix::process::{Pid, PidfdFlags, WaitId, WaitIdOptions, WaitIdStatus};

    fn getpid() -> Pid {
        let pid=rustix::process::getpid();
        change(|row| row.pid=pid.as_raw_nonzero().get() as u32);
        pid
    }
    fn set_child_subreaper(pid: Option<Pid>) -> rustix::io::Result<()> {
        SET_ATTEMPTS.fetch_add(1,SeqCst);
        let result=rustix::process::set_child_subreaper(pid);
        if let Err(error)=result { INITIAL_ERRNO.store(error.raw_os_error() as u32,SeqCst); }
        result
    }
    fn child_subreaper() -> rustix::io::Result<Option<Pid>> {
        change(|row| row.stage=2);
        let result=rustix::process::child_subreaper();
        if let Ok(value)=result {
            change(|row| {row.property=value.map_or(0,|pid| pid.as_raw_nonzero().get() as u32);
                         row.stage=if value.is_some() {4} else {3};});
        }
        result
    }
    mod fs {
        use super::*;
        pub fn read_dir(path: impl AsRef<Path>) -> io::Result<std::fs::ReadDir> {
            change(|row| row.stage=5);
            std::fs::read_dir(path)
        }
    }
    fn pidfd_open(pid: Pid,flags: PidfdFlags) -> rustix::io::Result<OwnedFd> {
        change(|row| row.stage=6);
        rustix::process::pidfd_open(pid,flags)
    }
    fn waitid(id: WaitId<'_>,flags: WaitIdOptions) -> rustix::io::Result<Option<WaitIdStatus>> {
        change(|row| row.stage=7);
        let result=rustix::process::waitid(id,flags);
        change(|row| row.wait=result.as_ref().err().map_or(0,|error| -i64::from(error.raw_os_error())));
        result
    }

            const MAX_PROC_BYTES: u64 = 1024 * 1024;

            static INSTALLED: OnceLock<std::result::Result<(), String>> = OnceLock::new();

            #[derive(Clone, Copy, Debug, PartialEq, Eq)]
        struct Identity {
            pid: u32,
            parent: u32,
            group: u32,
            starttime: u64,
        }

            fn read_bounded(path: &Path) -> Result<Vec<u8>> {
            let mut bytes = Vec::new();
            File::open(path)?
                .take(MAX_PROC_BYTES + 1)
                .read_to_end(&mut bytes)?;
            anyhow::ensure!(
                bytes.len() as u64 <= MAX_PROC_BYTES,
                "worker proc input limit"
            );
            Ok(bytes)
        }

            fn parse_identity(bytes: &[u8]) -> Result<Identity> {
            let value = std::str::from_utf8(bytes)?;
            // comm may contain whitespace and ')'; the final ')' precedes state.
            let (prefix, fields) = value.rsplit_once(')').context("worker proc stat shape")?;
            let pid = prefix
                .split_once(' ')
                .context("worker proc pid")?
                .0
                .parse()?;
            let fields: Vec<_> = fields.split_whitespace().collect();
            anyhow::ensure!(fields.len() >= 20, "worker proc stat fields");
            Ok(Identity {
                pid,
                parent: fields[1].parse()?,
                group: fields[2].parse()?,
                starttime: fields[19].parse()?,
            })
        }

            fn identity(pid: u32) -> Result<Option<Identity>> {
            match read_bounded(Path::new(&format!("/proc/{pid}/stat"))) {
                Ok(bytes) => Ok(Some(parse_identity(&bytes)?)),
                Err(error)
                    if error
                        .downcast_ref::<std::io::Error>()
                        .is_some_and(|e| e.kind() == ErrorKind::NotFound) =>
                {
                    Ok(None)
                }
                Err(error) => Err(error),
            }
        }

            pub(super) fn install() -> Result<()> {
            let result = INSTALLED.get_or_init(|| {
                set_child_subreaper(Some(getpid())).map_err(|error| error.to_string())
            });
            anyhow::ensure!(result.is_ok(), "worker subreaper install: {result:?}");
            anyhow::ensure!(
                child_subreaper()?.is_some(),
                "worker subreaper was disabled"
            );
            let own = getpid();
            identity(own.as_raw_nonzero().get() as u32)?.context("worker proc unavailable")?;
            fs::read_dir("/proc/self/task")?;
            // Refuse unsupported pidfd-wait kernels before spawning an adapter.
            let descriptor = pidfd_open(own, PidfdFlags::empty())?;
            match waitid(
                WaitId::PidFd(descriptor.as_fd()),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
            ) {
                Err(rustix::io::Errno::CHILD) => Ok(()),
                other => anyhow::bail!("worker pidfd wait availability: {other:?}"),
            }
        }


    pub fn cached_state() -> u32 {
        match INSTALLED.get() { None=>0,Some(Ok(()))=>1,Some(Err(_))=>2 }
    }
}

fn errno_from(error: &anyhow::Error) -> Option<u32> {
    error.downcast_ref::<io::Error>().and_then(io::Error::raw_os_error)
        .or_else(|| error.downcast_ref::<rustix::io::Errno>().map(|e|e.raw_os_error()))
        .map(|value|value as u32)
}

fn reader_error(error: &anyhow::Error) -> (u32,u32) {
    if let Some(value)=errno_from(error) { return (2,value); }
    if error.downcast_ref::<std::str::Utf8Error>().is_some() { return (3,1); }
    if let Some(integer)=error.downcast_ref::<std::num::ParseIntError>() {
        return (3,match integer.kind() {
            std::num::IntErrorKind::Empty=>4,std::num::IntErrorKind::InvalidDigit=>5,
            std::num::IntErrorKind::PosOverflow=>6,other=>panic!("unexpected unsigned error: {other:?}"),
        });
    }
    match error.to_string().as_str() {
        "worker proc unavailable"=>(1,2),"worker proc input limit"=>(4,100),
        "worker proc stat shape"=>(3,2),"worker proc pid"=>(3,3),"worker proc stat fields"=>(3,7),
        other=>panic!("unclassified original proc error: {other}"),
    }
}

fn observe() -> [u8;128] {
    TRACE.with(|cell|cell.set(EMPTY));
    let ordinal=REQUESTS.fetch_add(1,SeqCst)+1;
    let mut reader_kind=u32::MAX;
    let mut reader_detail=0;
    let (failed,stage,detail)=match original::install() {
        Ok(())=>{reader_kind=0;(0_u32,8_u32,0_u32)},
        Err(error)=>{
            let trace=TRACE.with(Cell::get);
            let detail=match trace.stage {
                1=>INITIAL_ERRNO.load(SeqCst),3=>0,
                4=>{(reader_kind,reader_detail)=reader_error(&error);reader_detail},
                7=>(-trace.wait).max(0) as u32,
                _=>errno_from(&error).expect("original errno cause"),
            };
            if trace.stage>=5 {reader_kind=0;}
            (1,trace.stage,detail)
        }
    };
    let trace=TRACE.with(Cell::get);
    let mut output=[0_u8;128];output[..8].copy_from_slice(b"WSHC0001");
    for (offset,value) in [(8,1),(12,failed),(16,stage),(20,detail),(24,original::cached_state()),
                           (28,INITIAL_ERRNO.load(SeqCst)),(48,trace.pid),(52,trace.property),
                           (76,reader_kind),(80,reader_detail)] {
        output[offset..offset+4].copy_from_slice(&value.to_le_bytes());
    }
    for (offset,value) in [(32,ordinal),(40,SET_ATTEMPTS.load(SeqCst)),(88,(-4096_i64) as u64),
                           (96,(-4096_i64) as u64),(104,(-4096_i64) as u64),(112,trace.wait as u64)] {
        output[offset..offset+8].copy_from_slice(&value.to_le_bytes());
    }
    output
}

/// # Safety
/// output must identify 128 writable nonoverlapping bytes owned by the caller.
#[no_mangle]
pub unsafe extern "C" fn trnm_original_install(output: *mut u8) {
    let observation=observe();
    unsafe {std::ptr::copy_nonoverlapping(observation.as_ptr(),output,128);}
}

#[allow(dead_code)]
fn main() -> io::Result<()> {
    if std::env::args().len()!=1 {std::process::exit(64);}
    let mut input=io::stdin().lock();let mut output=io::stdout().lock();let mut command=[0_u8];
    loop {
        match input.read(&mut command)? {
            0=>break,
            1 if command[0]==1=>{output.write_all(&observe())?;output.flush()?;},
            _=>std::process::exit(64),
        }
    }
    Ok(())
}
