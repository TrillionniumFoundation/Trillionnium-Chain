// Eight byte-exact ordinary Worker declarations precede this transport harness.
use std::io::{Read, Write};
fn read_word(input: &[u8], cursor: &mut usize) -> u64 {
    let end = cursor.checked_add(8).expect("reference extent overflow");
    let value = u64::from_le_bytes(input[*cursor..end].try_into().expect("word extent"));
    *cursor = end;
    value
}
fn main() {
    let mut input = Vec::new();
    std::io::stdin().read_to_end(&mut input).expect("read fixtures");
    assert_eq!(input.get(..8), Some(b"WNCREF02".as_slice()));
    let mut cursor = 8;
    let count = read_word(&input, &mut cursor);
    let mut output = Vec::new();
    output.extend_from_slice(b"WNCOUT02");
    output.extend_from_slice(&count.to_le_bytes());
    for _ in 0..count {
        let width = input[cursor];
        let cli_present = input[cursor + 1];
        let env_present = input[cursor + 2];
        assert_eq!(input[cursor + 3], 0);
        cursor += 4;
        // The oracle transport differs from the native metadata layout.
        let default = read_word(&input, &mut cursor);
        let minimum = read_word(&input, &mut cursor);
        let cli_value = read_word(&input, &mut cursor);
        let length = usize::try_from(read_word(&input, &mut cursor)).expect("fixture extent");
        let end = cursor.checked_add(length).expect("fixture extent overflow");
        let text = std::str::from_utf8(&input[cursor..end]).expect("valid Rust string fixture");
        cursor = end;
        assert!(cli_present <= 1 && env_present <= 1);
        assert!(cli_present != 0 || cli_value == 0);
        assert!(env_present != 0 || text.is_empty());
        let environment = (env_present == 1).then_some(text);
        let value = match width {
            32 => {
                let cli = (cli_present == 1).then(|| u32::try_from(cli_value).unwrap());
                u64::from(resolve_u32(cli, environment, default.try_into().unwrap(), minimum.try_into().unwrap()))
            }
            64 => {
                let cli = (cli_present == 1).then_some(cli_value);
                resolve_u64(cli, environment, default, minimum)
            }
            _ => panic!("unknown reference width"),
        };
        output.extend_from_slice(&value.to_le_bytes());
    }
    assert_eq!(cursor, input.len(), "unconsumed reference bytes");
    std::io::stdout().write_all(&output).expect("write original observations");
}
