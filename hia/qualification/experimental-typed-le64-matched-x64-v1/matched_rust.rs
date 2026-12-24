//! Independent plain Rust matched private scalar ABI.
fn span(offset:u64,len:usize)->Option<std::ops::Range<usize>> {
    let offset=usize::try_from(offset).ok()?;
    let remaining=len.checked_sub(offset)?;
    if remaining<8 {None} else {Some(offset..offset+8)}
}
#[no_mangle]
#[inline(never)]
pub extern "C" fn rust_transform(
    source: *const u8, source_len: u64, destination: *mut u8, destination_len: u64,
    source_id: u64, destination_id: u64, read_offset: u64, write_offset: u64,
    _scalar: u64, delta: u64, result: *mut u64,
) -> u32 {
    if source_id == destination_id { return 3; }
    let Ok(source_len)=usize::try_from(source_len) else { return 1; };
    let Some(read)=span(read_offset,source_len) else {return 1;};
    let Ok(destination_len)=usize::try_from(destination_len) else {return 2;};
    let Some(write)=span(write_offset,destination_len) else {return 2;};
    // Private fixture caller supplies separate live arrays and aligned result.
    // All logical geometry checks precede access; no allocation in this ABI.
    let source=unsafe {std::slice::from_raw_parts(source,source_len)};
    let destination=unsafe {std::slice::from_raw_parts_mut(destination,destination_len)};
    let value=u64::from_le_bytes(source[read].try_into().unwrap()).wrapping_add(delta);
    destination[write].copy_from_slice(&value.to_le_bytes());
    unsafe {*result=value;}
    0
}
