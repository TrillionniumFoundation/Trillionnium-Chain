use std::{io::{self, ErrorKind, Read, Write}, process::{Command, Stdio}};
extern crate self as anyhow;
#[macro_export]
macro_rules! ensure {
    ($v:expr, $($m:tt)*) => { if !$v { return Err(io::Error::other(format!($($m)*))); } };
}
type Result<T> = io::Result<T>;

struct Replay<'a> { records: &'a [u8], used: u8 }
impl Read for Replay<'_> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        let start = usize::from(self.used) * 3;
        self.used += 1;
        let len = u16::from_le_bytes(self.records[start+1..start+3].try_into().unwrap()) as usize;
        match self.records[start] {
            0 => Ok(0),
            1 => { bytes[..len].fill(0x42); Ok(len) }
            2 => Err(io::ErrorKind::WouldBlock.into()),
            3 => Err(io::ErrorKind::Interrupted.into()),
            4 => Err(io::ErrorKind::BrokenPipe.into()),
            _ => panic!("invalid oracle descriptor"),
        }
    }
}
struct Trace<'a, R> { reader: R, records: &'a mut Vec<u8> }
impl<R: Read> Read for Trace<'_, R> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        let result = self.reader.read(bytes);
        let (tag, len) = match &result {
            Ok(0) => (0, 0),
            Ok(n) => (1, *n as u16),
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => (2, 0),
            Err(e) if e.kind() == io::ErrorKind::Interrupted => (3, 0),
            _ => (4, 0),
        };
        self.records.push(tag);
        self.records.extend_from_slice(&len.to_le_bytes());
        result
    }
}
fn observe(result: io::Result<bool>, active: bool, used: u8, left: usize) -> [u8; 8] {
    let (status, progress) = match result {
        Ok(p) => (0, u8::from(p)),
        Err(e) if e.to_string().starts_with("worker adapter output limit exceeded (") => (1, 0),
        Err(_) => (2, 0),
    };
    let mut bytes = [status, progress, u8::from(active), used, 0, 0, 0, 0];
    bytes[4..].copy_from_slice(&(left as u32).to_le_bytes());
    bytes
}
fn script(frame: &[u8]) -> [u8; 8] {
    let mut trace = Vec::new();
    let mut pipe = if frame[0] == 1 { Some(Trace { reader: Replay { records: &frame[5..], used: 0 }, records: &mut trace }) } else { None };
    let original = u32::from_le_bytes(frame[1..5].try_into().unwrap()) as usize;
    let mut budget = original;
    let mut received = Vec::new();
    let result = drain(&mut pipe, &mut received, &mut budget);
    assert_eq!(received.len(), original - budget);
    assert!(received.iter().all(|x| *x == 0x42));
    let active = pipe.is_some();
    drop(pipe);
    observe(result, active, (trace.len() / 3) as u8, budget)
}

fn real_pipe<R: Read>(reader: R, budget: &mut usize, expected: &[u8], output: &mut impl Write) -> io::Result<()> {
    let original = *budget;
    let mut trace = Vec::new();
    let mut pipe = Some(Trace { reader, records: &mut trace });
    let mut received = Vec::new();
    let result = drain(&mut pipe, &mut received, budget);
    let active = pipe.is_some();
    drop(pipe);
    assert_eq!(received.len(), original - *budget);
    if result.is_ok() { assert_eq!(received, expected); } else { assert!(received.is_empty()); }
    let observed = observe(result, active, (trace.len() / 3) as u8, *budget);
    trace.resize(24, 0);
    output.write_all(&[1])?;
    output.write_all(&(original as u32).to_le_bytes())?;
    output.write_all(&trace)?;
    output.write_all(&observed)
}
fn main() -> io::Result<()> {
    let arg = std::env::args().nth(1);
    if arg.as_deref() == Some("--child") {
        io::stdout().write_all(&[0x71; 613])?;
        io::stderr().write_all(&[0x92; 887])?;
        return Ok(());
    }
    let mut output = io::stdout().lock();
    if arg.as_deref() == Some("--pipes") {
        for allowance in [MAX_OUTPUT_BYTES, 1499] {
            let mut budget = allowance;
            let mut child = Command::new(std::env::current_exe()?).arg("--child")
                .stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn()?;
            let child_stdout = child.stdout.take().unwrap();
            let child_stderr = child.stderr.take().unwrap();
            assert!(child.wait()?.success());
            real_pipe(child_stdout, &mut budget, &[0x71; 613], &mut output)?;
            real_pipe(child_stderr, &mut budget, &[0x92; 887], &mut output)?;
        }
        return Ok(());
    }
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    assert_eq!(input.len() % 29, 0);
    for f in input.chunks_exact(29) { output.write_all(&script(f))?; }
    Ok(())
}
