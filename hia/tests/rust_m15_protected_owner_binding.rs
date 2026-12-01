// Public deterministic fixture. Original functions are attached at build time.
use std::io::{self, Write};
struct PublicRole {key_id:Digest32}
struct PublicMetadata {
    namespace:Digest32,
    initial_root_digest:Digest32,
    clock:PublicRole,
    frontier:PublicRole,
    writer_key_id:Digest32,
    clock_contract:Contract,
}

fn main() -> io::Result<()> {
    let mut sink=io::BufWriter::new(io::stdout().lock());
    for index in 0u32..272 {
        let mut ids=[[0u8;32];5];
        for (role, id) in ids.iter_mut().enumerate() {
            for (slot, byte) in id.iter_mut().enumerate() {
                *byte=match index {
                    0=>0,1=>9,2=>10,3=>99,4=>100,5=>255,
                    6..=10 if role==index as usize-6=>255,
                    6..=10=>0,
                    _=> (index.wrapping_mul(37) as usize+role*83+slot*13) as u8,
                };
            }
        }
        if index==12 {ids.swap(2,3);}
        if index==13 {ids.swap(3,4);}
        let rate=match index {0=>1_000_000,1=>2_000_000,2=>1_000_001,3=>1_999_999,
                             11..=13=>1_234_567,270=>999_999,271=>2_000_001,
                             _=>1_000_000+index*3_173};
        if (12..=13).contains(&index) {
            for (role,id) in ids.iter_mut().enumerate() {
                for (slot,byte) in id.iter_mut().enumerate() {*byte=(11*37+role*83+slot*13) as u8;}
            }
            if index==12 {ids.swap(2,3);} else {ids.swap(3,4);}
        }
        let config=PublicMetadata {
            namespace:ids[0],initial_root_digest:ids[1],
            clock:PublicRole{key_id:ids[2]},frontier:PublicRole{key_id:ids[3]},writer_key_id:ids[4],
            clock_contract:Contract{profile:"trnm-m15-boottime-bounded-clock-v1".into(),
                integer_seconds_are_floor:true,forward_steps_forbidden:true,
                monotonic_nondecreasing:true,maximum_rate_ppm:rate},
        };
        sink.write_all(b"MOB1")?;
        for id in &ids {sink.write_all(id)?;}
        sink.write_all(&rate.to_le_bytes())?;
        if config.clock_contract.validate().is_err() {
            sink.write_all(&u32::MAX.to_le_bytes())?;
        } else {
            let (binding,body)=observed_original_binding(config)?;
            sink.write_all(&(body.len() as u32).to_le_bytes())?;
            sink.write_all(&binding)?;
            sink.write_all(&body)?;
        }
    }
    sink.flush()
}
