// Appended to verbatim, SHA-bound original State::apply and SQLite load.
// Expected events are immutable test inputs, not read from the tested database.
use std::{
    env, fs,
    io::{self, Write},
};

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let path = args.next().unwrap();
    let expected = fs::read(args.next().unwrap())?;
    let journal: Hash = expected[..32].try_into().unwrap();
    let cfg = ConfigurationV2::try_from_slice(&expected[32..132]).unwrap();
    let count = u64::from_le_bytes(expected[132..140].try_into().unwrap());
    let root: Hash = expected[140..172].try_into().unwrap();
    let mut cursor = 172;
    let mut state = State::default();
    for _ in 0..count {
        let width = u32::from_le_bytes(expected[cursor..cursor + 4].try_into().unwrap()) as usize;
        cursor += 4;
        let event = Event::try_from_slice(&expected[cursor..cursor + width]).unwrap();
        state.apply(&event, &cfg).unwrap();
        cursor += width;
    }
    assert_eq!(cursor, expected.len());
    let connection = Connection::open_with_flags(
        path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )
    .unwrap();
    let read = connection.unchecked_transaction().unwrap();
    let result = load(&read, &cfg, journal, Some((count, root, &state)));
    let mut output = io::stdout().lock();
    match result {
        Ok((_, actual_count, actual_root)) => {
            read.commit().unwrap();
            output.write_all(&[0])?;
            output.write_all(&actual_count.to_le_bytes())?;
            output.write_all(&actual_root)?;
        }
        Err(error) => {
            output.write_all(&[1])?;
            write!(output, "{error:?}")?;
        }
    }
    Ok(())
}
