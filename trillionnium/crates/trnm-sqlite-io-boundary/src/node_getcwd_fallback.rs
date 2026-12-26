//! Fixed-buffer glibc-compatible generic getcwd traversal on Linux x86-64.
//!
//! HIA owns parent traversal, inode hints, the second scan, fdopendir checks,
//! prepend/capacity decisions, errno priority, and normal descriptor cleanup.
//! Rust transports bounded buffers and exact native actions. This module does
//! not select raw getcwd, grow the caller's span, change cwd, or call libc's
//! getcwd/realpath. The caller selects this generic fallback.

#[cfg(not(all(
    target_os = "linux",
    target_arch = "x86_64",
    target_pointer_width = "64"
)))]
compile_error!("Node generic getcwd HIA requires native Linux x86_64");

use std::io;

const STATE: usize = 192;
const EVENT: usize = 128;
const HEADER: usize = 464;
const GUARD: usize = 16;
const SENTINEL: u8 = 0xa7;
const WORD_GUARD: u64 = 0x932b_a170_5ec4_d68f;
const NONE: u64 = u64::MAX;
const AT_FDCWD: u64 = (-100_i64) as u64;

unsafe extern "C" {
    fn trnm_node_getcwd_fallback_step_hia_v1(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        path: *mut u8,
        path_len: usize,
    ) -> u32;
    fn trnm_node_getcwd_entries_hia_v1(frame: *mut u8, frame_len: usize, fields: *mut u64) -> u64;
    fn trnm_node_getcwd_fallback_lstat_dot_v1(stat: *mut u8) -> i64;
    fn trnm_node_getcwd_fallback_lstat_root_v1(stat: *mut u8) -> i64;
    fn trnm_node_getcwd_fallback_open_parent_v1(fd: u64) -> i64;
    fn trnm_node_getcwd_fallback_fstat_v1(fd: u64, stat: *mut u8) -> i64;
    fn trnm_node_getcwd_fallback_getfl_v1(fd: u64) -> i64;
    fn trnm_node_getcwd_fallback_setfd_v1(fd: u64) -> i64;
    fn trnm_node_getcwd_fallback_entry_stat_v1(fd: u64, name: *const u8, stat: *mut u8) -> i64;
    fn trnm_node_getcwd_fallback_rewind_v1(fd: u64) -> i64;
    fn trnm_node_getcwd_fallback_close_v1(fd: u64) -> i64;
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}
fn no_memory() -> io::Error {
    io::Error::from_raw_os_error(12)
}
fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(bytes[at..at + 8].try_into().unwrap())
}
fn set_word(bytes: &mut [u8], at: usize, value: u64) {
    bytes[at..at + 8].copy_from_slice(&value.to_le_bytes());
}
fn guarded(bytes: &[u8], len: usize) -> bool {
    bytes[..GUARD].iter().all(|&v| v == SENTINEL)
        && bytes[GUARD + len..].iter().all(|&v| v == SENTINEL)
}
fn storage(len: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    bytes.try_reserve_exact(len).map_err(|_| no_memory())?;
    bytes.resize(len, SENTINEL);
    Ok(bytes)
}

#[derive(Default)]
struct Owned {
    fds: [Option<u64>; 2],
}
impl Owned {
    fn contains(&self, fd: u64) -> bool {
        self.fds.contains(&Some(fd))
    }
    fn require(&self, fd: u64) -> io::Result<()> {
        if fd <= i32::MAX as u64 && self.contains(fd) {
            Ok(())
        } else {
            Err(invalid("generic cwd requested an unowned descriptor"))
        }
    }
    fn adopt(&mut self, fd: u64) -> io::Result<()> {
        if fd > i32::MAX as u64 || self.contains(fd) {
            return Err(invalid("generic cwd returned an invalid descriptor"));
        }
        let free = self
            .fds
            .iter_mut()
            .find(|v| v.is_none())
            .ok_or_else(|| invalid("generic cwd exceeded two owned descriptors"))?;
        *free = Some(fd);
        Ok(())
    }
    fn take(&mut self, fd: u64) -> io::Result<()> {
        self.require(fd)?;
        let slot = self.fds.iter_mut().find(|v| **v == Some(fd)).unwrap();
        *slot = None;
        Ok(())
    }
    fn empty(&self) -> bool {
        self.fds.iter().all(Option::is_none)
    }
}
impl Drop for Owned {
    fn drop(&mut self) {
        for slot in &mut self.fds {
            if let Some(fd) = slot.take() {
                // SAFETY: only descriptors actually opened and adopted by this
                // invocation enter the registry. A close result is never retried.
                let _ = unsafe { trnm_node_getcwd_fallback_close_v1(fd) };
            }
        }
    }
}

struct Directory {
    fd: u64,
    capacity: usize,
    bytes: Vec<u8>,
}
impl Directory {
    fn new(fd: u64, capacity: usize) -> io::Result<Self> {
        let mut value = Self {
            fd,
            capacity,
            bytes: storage(64 + capacity + 2 * GUARD)?,
        };
        value.frame_mut().fill(0);
        value.frame_mut()[..4].copy_from_slice(b"NDN1");
        value.frame_mut()[4..8].copy_from_slice(&3_u32.to_le_bytes());
        set_word(value.frame_mut(), 8, fd);
        set_word(value.frame_mut(), 16, capacity as u64);
        Ok(value)
    }
    fn frame(&self) -> &[u8] {
        &self.bytes[GUARD..GUARD + 64 + self.capacity]
    }
    fn frame_mut(&mut self) -> &mut [u8] {
        &mut self.bytes[GUARD..GUARD + 64 + self.capacity]
    }
    fn intact(&self) -> bool {
        let frame = self.frame();
        guarded(&self.bytes, 64 + self.capacity)
            && &frame[..4] == b"NDN1"
            && word(frame, 8) == self.fd
            && word(frame, 16) == self.capacity as u64
            && word(frame, 48) == 0
            && word(frame, 56) == 0
    }
}

struct Driver {
    state: [u8; STATE],
    event: [u8; EVENT],
    stat: [u8; 144 + 2 * GUARD],
    directory: Option<Directory>,
    input: Vec<u8>,
    owned: Owned,
}
impl Driver {
    fn new(capacity: usize) -> Self {
        let mut state = [0; STATE];
        state[..4].copy_from_slice(b"NGF1");
        set_word(&mut state, 24, capacity as u64);
        set_word(&mut state, 40, NONE);
        set_word(&mut state, 48, NONE);
        let mut stat = [SENTINEL; 144 + 2 * GUARD];
        stat[GUARD..GUARD + 144].fill(0);
        Self {
            state,
            event: [0; EVENT],
            stat,
            directory: None,
            input: Vec::new(),
            owned: Owned::default(),
        }
    }

    fn step(&mut self, path: &mut [u8]) -> io::Result<[u64; 8]> {
        let directory = self.directory.as_ref().map(Directory::frame).unwrap_or(&[]);
        let length = HEADER + directory.len();
        let mut small = [SENTINEL; HEADER + 2 * GUARD];
        let bytes: &mut [u8] = if directory.is_empty() {
            &mut small
        } else {
            if self.input.capacity() < length + 2 * GUARD {
                return Err(invalid("generic cwd input capacity was not admitted"));
            }
            self.input.resize(length + 2 * GUARD, SENTINEL);
            &mut self.input
        };
        bytes.fill(SENTINEL);
        set_word(&mut self.event, 56, directory.len() as u64);
        set_word(&mut self.event, 64, path.len() as u64);
        let frame = &mut bytes[GUARD..GUARD + length];
        frame[..STATE].copy_from_slice(&self.state);
        frame[STATE..STATE + EVENT].copy_from_slice(&self.event);
        frame[320..HEADER].copy_from_slice(&self.stat[GUARD..GUARD + 144]);
        frame[HEADER..].copy_from_slice(directory);
        let mut result = [SENTINEL; 256 + 2 * GUARD];
        // SAFETY: the read-only frame, guarded result and exclusive caller path
        // are initialized, disjoint, and passed with their precise extents.
        let status = unsafe {
            trnm_node_getcwd_fallback_step_hia_v1(
                frame.as_ptr(),
                length,
                result.as_mut_ptr().add(GUARD),
                256,
                path.as_mut_ptr(),
                path.len(),
            )
        };
        let frame = &bytes[GUARD..GUARD + length];
        if !guarded(bytes, length)
            || !guarded(&result, 256)
            || frame[..STATE] != self.state
            || frame[STATE..STATE + EVENT] != self.event
            || frame[320..HEADER] != self.stat[GUARD..GUARD + 144]
            || &frame[HEADER..] != directory
        {
            return Err(invalid(
                "generic cwd crossed or changed its read-only frame",
            ));
        }
        if status != 0 {
            return Err(invalid("generic cwd state contract refused its input"));
        }
        let next = &result[GUARD..GUARD + 256];
        if &next[..4] != b"NGF1"
            || word(next, 24) != path.len() as u64
            || next[224..].iter().any(|&v| v != 0)
        {
            return Err(invalid("generic cwd published an invalid action frame"));
        }
        let action = std::array::from_fn(|index| word(next, STATE + index * 8));
        self.state.copy_from_slice(&next[..STATE]);
        Ok(action)
    }

    fn directory(&self, fd: u64, capacity: u64) -> io::Result<&Directory> {
        self.owned.require(fd)?;
        let directory = self
            .directory
            .as_ref()
            .ok_or_else(|| invalid("generic cwd requested a missing directory frame"))?;
        if directory.fd != fd || directory.capacity as u64 != capacity || !directory.intact() {
            return Err(invalid("generic cwd directory identity or guards differ"));
        }
        Ok(directory)
    }

    fn allocate_directory(&mut self, fd: u64, capacity: usize) -> io::Result<()> {
        if self.directory.is_some() || !(32768..=1048576).contains(&capacity) {
            return Err(invalid("generic cwd directory allocation request differs"));
        }
        let directory = Directory::new(fd, capacity)?;
        let required = HEADER + 64 + capacity + 2 * GUARD;
        if self.input.capacity() < required {
            self.input
                .try_reserve_exact(required - self.input.len())
                .map_err(|_| no_memory())?;
        }
        self.directory = Some(directory);
        Ok(())
    }

    fn run(mut self, output: &mut [u8]) -> io::Result<usize> {
        loop {
            let [op, a, b, c, _, _, _, _] = self.step(output)?;
            self.event.fill(0);
            self.stat[GUARD..GUARD + 144].fill(0);
            let raw: u64 = match op {
                0 => {
                    if !self.owned.empty() || self.directory.is_some() {
                        return Err(invalid("generic cwd finished with live descriptors"));
                    }
                    if a != 0 {
                        if a > 4095 || b != 0 || c != 0 {
                            return Err(invalid("generic cwd published an invalid errno"));
                        }
                        return Err(io::Error::from_raw_os_error(a as i32));
                    }
                    let offset =
                        usize::try_from(b).map_err(|_| invalid("cwd result offset overflow"))?;
                    let count =
                        usize::try_from(c).map_err(|_| invalid("cwd result length overflow"))?;
                    if count < 2
                        || offset.checked_add(count) != Some(output.len())
                        || output[offset] != b'/'
                        || output[output.len() - 1] != 0
                        || output[offset..output.len() - 1].contains(&0)
                    {
                        return Err(invalid(
                            "generic cwd result has invalid fixed-buffer framing",
                        ));
                    }
                    output.copy_within(offset..offset + count, 0);
                    return Ok(count);
                }
                1 | 2 => {
                    if a != 0 || b != 0 || c != 0 {
                        return Err(invalid("generic cwd fixed stat request differs"));
                    }
                    // SAFETY: each primitive uses its fixed pathname and flags;
                    // the complete x86-64 stat span is guarded and writable.
                    unsafe {
                        if op == 1 {
                            trnm_node_getcwd_fallback_lstat_dot_v1(
                                self.stat.as_mut_ptr().add(GUARD),
                            ) as u64
                        } else {
                            trnm_node_getcwd_fallback_lstat_root_v1(
                                self.stat.as_mut_ptr().add(GUARD),
                            ) as u64
                        }
                    }
                }
                3 => {
                    if b != 0 || c != 0 {
                        return Err(invalid("generic cwd parent-open arguments differ"));
                    }
                    if a == AT_FDCWD {
                        if !self.owned.empty() {
                            return Err(invalid(
                                "generic cwd requested a second cwd-relative open",
                            ));
                        }
                    } else {
                        self.owned.require(a)?;
                    }
                    // SAFETY: the transport uses fixed "..", O_RDONLY and mode
                    // zero. Its dirfd is AT_FDCWD or this call's owned descriptor.
                    let value = unsafe { trnm_node_getcwd_fallback_open_parent_v1(a) };
                    if value >= 0 {
                        self.owned.adopt(value as u64)?;
                    }
                    value as u64
                }
                4 => {
                    if b != 0 || c != 0 {
                        return Err(invalid("generic cwd fd stat arguments differ"));
                    }
                    self.owned.require(a)?;
                    // SAFETY: owned fd and exact writable native stat span.
                    unsafe {
                        trnm_node_getcwd_fallback_fstat_v1(a, self.stat.as_mut_ptr().add(GUARD))
                            as u64
                    }
                }
                5 => {
                    if b > 1 || c != 0 {
                        return Err(invalid("generic cwd close arguments differ"));
                    }
                    if b == 1 {
                        let cap = self
                            .directory
                            .as_ref()
                            .ok_or_else(|| invalid("generic cwd close lacks a directory frame"))?
                            .capacity;
                        self.directory(a, cap as u64)?;
                    } else if self.directory.is_some() {
                        return Err(invalid(
                            "generic cwd pending close retained a directory frame",
                        ));
                    }
                    self.owned.take(a)?;
                    if b == 1 {
                        self.directory = None;
                    }
                    // SAFETY: fd ownership is consumed before close. Linux may
                    // release the fd even on error; neither layer retries it.
                    unsafe { trnm_node_getcwd_fallback_close_v1(a) as u64 }
                }
                6 | 7 => {
                    if b != 0 || c != 0 {
                        return Err(invalid("generic cwd fcntl arguments differ"));
                    }
                    self.owned.require(a)?;
                    // SAFETY: exact owned fd; commands/arguments are fixed in
                    // the transport (GETFL or SETFD with FD_CLOEXEC).
                    unsafe {
                        if op == 6 {
                            trnm_node_getcwd_fallback_getfl_v1(a) as u64
                        } else {
                            trnm_node_getcwd_fallback_setfd_v1(a) as u64
                        }
                    }
                }
                8 => {
                    if c != 0 || !(32768..=1048576).contains(&b) {
                        return Err(invalid("generic cwd allocation extent differs"));
                    }
                    self.owned.require(a)?;
                    match self.allocate_directory(a, b as usize) {
                        Ok(()) => 0,
                        Err(error) if error.raw_os_error() == Some(12) => (-12_i64) as u64,
                        Err(error) => return Err(error),
                    }
                }
                9 => {
                    if c != 0 {
                        return Err(invalid("generic cwd read arguments differ"));
                    }
                    self.directory(a, b)?;
                    let directory = self.directory.as_mut().unwrap();
                    let mut fields = [NONE; 8];
                    fields[0] = WORD_GUARD;
                    fields[7] = WORD_GUARD;
                    // SAFETY: the retained HIA iterator receives its exclusive
                    // guarded NDN1 frame and six disjoint guarded result words.
                    let status = unsafe {
                        trnm_node_getcwd_entries_hia_v1(
                            directory.bytes.as_mut_ptr().add(GUARD),
                            64 + directory.capacity,
                            fields.as_mut_ptr().add(1),
                        )
                    };
                    if !directory.intact() || fields[0] != WORD_GUARD || fields[7] != WORD_GUARD {
                        return Err(invalid(
                            "generic cwd directory native call crossed its spans",
                        ));
                    }
                    for (index, value) in fields[1..7].iter().enumerate() {
                        set_word(&mut self.event, 8 + index * 8, *value);
                    }
                    status
                }
                10 => {
                    if c != 0 {
                        return Err(invalid("generic cwd rewind arguments differ"));
                    }
                    self.directory(a, b)?;
                    // SAFETY: owned directory fd. HIA decides whether an
                    // ignored lseek errno survives the immediate next readdir.
                    let raw = unsafe { trnm_node_getcwd_fallback_rewind_v1(a) };
                    let frame = self.directory.as_mut().unwrap().frame_mut();
                    frame[4..8].copy_from_slice(&3_u32.to_le_bytes());
                    set_word(frame, 24, 0);
                    set_word(frame, 32, 0);
                    set_word(frame, 40, 0);
                    raw as u64
                }
                11 => {
                    let name = {
                        let cap = self
                            .directory
                            .as_ref()
                            .ok_or_else(|| invalid("generic cwd entry stat lacks a frame"))?
                            .capacity;
                        let directory = self.directory(a, cap as u64)?;
                        let frame = directory.frame();
                        let end = b
                            .checked_add(c)
                            .ok_or_else(|| invalid("generic cwd name extent overflow"))?;
                        if b < 19
                            || c == 0
                            || end >= word(frame, 24)
                            || word(frame, 24) > word(frame, 32)
                            || word(frame, 32) > cap as u64
                        {
                            return Err(invalid("generic cwd name outside its directory record"));
                        }
                        let name = &frame[64 + b as usize..64 + end as usize + 1];
                        if name.last() != Some(&0)
                            || name[..name.len() - 1].contains(&0)
                            || name[..name.len() - 1].contains(&b'/')
                        {
                            return Err(invalid("generic cwd name has invalid C framing"));
                        }
                        name.as_ptr()
                    };
                    // SAFETY: the directory allocation remains live and stable;
                    // name has a bounded NUL. Stat output is separate and exact.
                    unsafe {
                        trnm_node_getcwd_fallback_entry_stat_v1(
                            a,
                            name,
                            self.stat.as_mut_ptr().add(GUARD),
                        ) as u64
                    }
                }
                12 => {
                    if a != 0 || b != 0 || c != 0 {
                        return Err(invalid("generic cwd continuation arguments differ"));
                    }
                    0
                }
                _ => return Err(invalid("generic cwd published an unknown action")),
            };
            if !guarded(&self.stat, 144) {
                return Err(invalid("generic cwd metadata transport crossed its span"));
            }
            set_word(&mut self.event, 0, raw);
        }
    }
}

/// Resolve cwd through parent descriptors into the fixed caller-owned span.
///
/// Success returns the byte count including the final NUL. Size zero is
/// EINVAL; size one or insufficient capacity is ERANGE. Arbitrary Unix name
/// bytes are preserved. The function performs the generic traversal only:
/// raw79 selection, allocation/growth of output, and restarting belong to the
/// caller. A failing call may have written a suffix, as the generic libc path
/// does. No filesystem observation is retried or collapsed.
pub fn getcwd_fallback(output: &mut [u8]) -> io::Result<usize> {
    Driver::new(output.len()).run(output)
}
