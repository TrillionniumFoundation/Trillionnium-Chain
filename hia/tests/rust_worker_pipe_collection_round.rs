use std::{cell::Cell, io::{self, ErrorKind, Read, Write}, process::{Command, Stdio}, time::{Duration, Instant}};
extern crate self as anyhow;
#[macro_export]
macro_rules! ensure {
    ($v:expr, $($m:tt)*) => { if !$v { return Err(io::Error::other(format!($($m)*))); } };
}
type Result<T> = io::Result<T>;

struct Observed<'a> {
    source: Source<'a>,
    trace: &'a mut Vec<u8>,
}
enum Source<'a> { Script(&'a [u8]), Pipe(Box<dyn Read>) }
impl Read for Observed<'_> {
    fn read(&mut self, bytes: &mut [u8]) -> Result<usize> {
        let got = match &mut self.source {
            Source::Script(raw) => {
                let at = self.trace.len();
                let len = u16::from_le_bytes(raw[at+1..at+3].try_into().unwrap()) as usize;
                match raw[at] {
                    0 => Ok(0),
                    1 => { bytes[..len].fill(0x42); Ok(len) }
                    2 => Err(ErrorKind::WouldBlock.into()),
                    3 => Err(ErrorKind::Interrupted.into()),
                    4 => Err(ErrorKind::BrokenPipe.into()),
                    _ => panic!("invalid consumed fixture observation"),
                }
            }
            Source::Pipe(reader) => reader.read(bytes),
        };
        let (tag, len) = match &got {
            Ok(0) => (0, 0),
            Ok(n) => (1, *n as u16),
            Err(e) if e.kind() == ErrorKind::WouldBlock => (2, 0),
            Err(e) if e.kind() == ErrorKind::Interrupted => (3, 0),
            Err(_) => (4, 0),
        };
        self.trace.push(tag);
        self.trace.extend_from_slice(&len.to_le_bytes());
        if let Ok(n) = &got { if *n > 0 { LAST_READ.with(|last| last.set(*n)); } }
        got
    }
}

thread_local! {
    static SLEPT: Cell<bool> = const { Cell::new(false) };
    static LAST_READ: Cell<usize> = const { Cell::new(0) };
}
mod thread {
    pub fn sleep(_: std::time::Duration) { super::SLEPT.with(|v| v.set(true)); }
}
mod rustix {
    pub mod io {
        pub struct Errno;
        impl Errno { pub const INTR: std::io::ErrorKind = std::io::ErrorKind::Interrupted; }
    }
}
enum WaitId { Pid(()) }
struct WaitIdOptions;
impl WaitIdOptions {
    const EXITED: u8 = 1;
    const NOHANG: u8 = 2;
    const NOWAIT: u8 = 4;
}

fn packed(active: bool, read: &[u8], remaining: usize, error: u32) -> u32 {
    let progressed = error == 0 && read.chunks_exact(3).any(|b| b[0] == 1 || b[0] == 0);
    (remaining as u32) | (error << 24) | (u32::from(progressed) << 26)
        | (u32::from(active) << 27) | (((read.len()/3) as u32) << 28)
}

fn round(
    out: Option<Source<'_>>, err: Option<Source<'_>>, mut frame: [u8;55],
    physical: bool
) -> ([u8;55], [u8;9]) {
    let mut out_trace = Vec::new();
    let mut err_trace = Vec::new();
    let mut stdout = out.map(|source| Observed { source, trace: &mut out_trace });
    let mut stderr = err.map(|source| Observed { source, trace: &mut err_trace });
    let start = u32::from_le_bytes(frame[3..7].try_into().unwrap()) as usize;
    let mut budget = start;
    let (mut out, mut err) = (Vec::new(), Vec::new());
    let wait_visits = Cell::new(0);
    let wait_tag = frame[2];
    let waitid = |_: WaitId, flags| {
        assert_eq!(flags, 7);
        wait_visits.set(wait_visits.get()+1);
        match wait_tag {
            0 => Ok(None),
            1 => Ok(Some(())),
            2 => Err(ErrorKind::Interrupted),
            3 => Err(ErrorKind::PermissionDenied),
            _ => panic!("invalid wait observation"),
        }
    };
    let group = ();
    let timeout = Duration::from_secs(10);
    let started = Instant::now();
    SLEPT.with(|v| v.set(false));
    let mut fell_through = false;
    let result: Result<(Vec<u8>, Vec<u8>)> = (|| {
        // Include the original round with its unmodified continue and return.
        for _ in 0..1 {
            include_round!();
            fell_through = true;
        }
        Err(io::Error::other("fixture did not return collection"))
    })();
    let stdout_open = stdout.is_some();
    let stderr_open = stderr.is_some();
    let err_type = |e: &io::Error| if e.to_string().starts_with("worker adapter output limit exceeded (") { 1 } else { 2 };
    let (rc, out_fail, err_fail) = match (wait_visits.get(), &result) {
        (0, Err(e)) if err_trace.is_empty() => (1, err_type(e), 0),
        (0, Err(e)) => (2, 0, err_type(e)),
        (1, Ok((actual_out, actual_err))) => {
            if physical {
                assert_eq!(actual_out, &[0x71; 613]);
                assert_eq!(actual_err, &[0x92; 887]);
            }
            assert_eq!(actual_out.len() + actual_err.len(), start-budget);
            (4, 0, 0)
        },
        (1, Err(e)) if e.kind() == ErrorKind::PermissionDenied => (3, 0, 0),
        (1, _) if !fell_through => (5, 0, 0),
        (1, _) if SLEPT.with(|v| v.get()) => (6, 0, 0),
        (1, _) => (0, 0, 0),
        _ => panic!("fixture observed multiple waits"),
    };
    let charges = |trace: &[u8]| trace.chunks_exact(3).filter(|x| x[0] == 1)
        .map(|x| u16::from_le_bytes(x[1..3].try_into().unwrap()) as usize).sum::<usize>();
    let mut out_used = charges(&out_trace);
    if out_fail == 1 { out_used -= LAST_READ.with(|n| n.get()); }
    let after_out = start - out_used;
    let a = packed(stdout_open, &out_trace, after_out, out_fail);
    let b = if out_fail != 0 { u32::MAX } else {
        let er = charges(&err_trace) - if err_fail == 1 { LAST_READ.with(|n| n.get()) } else { 0 };
        assert_eq!(after_out-er, budget);
        packed(stderr_open, &err_trace, budget, err_fail)
    };
    if physical {
        frame[7..7+out_trace.len()].copy_from_slice(&out_trace);
        frame[31..31+err_trace.len()].copy_from_slice(&err_trace);
    }
    let mut answer = [rc,0,0,0,0,0,0,0,0];
    answer[1..5].copy_from_slice(&a.to_le_bytes());
    answer[5..9].copy_from_slice(&b.to_le_bytes());
    (frame, answer)
}

fn main() -> Result<()> {
    let mode = std::env::args().nth(1);
    if mode.as_deref() == Some("--child") {
        io::stdout().write_all(&[0x71;613])?;
        io::stderr().write_all(&[0x92;887])?;
        return Ok(());
    }
    let mut output = io::stdout().lock();
    if mode.as_deref() == Some("--pipes") {
        for budget in [MAX_OUTPUT_BYTES,1500,1499,612] {
            let mut child = Command::new(std::env::current_exe()?).arg("--child")
                .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
            let a = child.stdout.take().unwrap();
            let b = child.stderr.take().unwrap();
            assert!(child.wait()?.success());
            let mut frame = [0;55];
            frame[0..3].copy_from_slice(&[1,1,1]);
            frame[3..7].copy_from_slice(&(budget as u32).to_le_bytes());
            let (frame, rc) = round(Some(Source::Pipe(Box::new(a))),Some(Source::Pipe(Box::new(b))),frame,true);
            output.write_all(&frame)?;
            output.write_all(&rc)?;
        }
        return Ok(());
    }
    let mut inputs = Vec::new();
    io::stdin().read_to_end(&mut inputs)?;
    for frame in inputs.chunks_exact(55) {
        let a = (frame[0] == 1).then_some(Source::Script(&frame[7..31]));
        let b = (frame[1] == 1).then_some(Source::Script(&frame[31..55]));
        output.write_all(&round(a,b,frame.try_into().unwrap(),false).1)?;
    }
    assert_eq!(inputs.len()%55,0);
    Ok(())
}
