
        "emit" => {
            let mut p = Platform::open(7, s.dl)?;
            checks.push(s.replay(&mut node,&mut j,&mut p,false)?);
            reads.push(s.serve(&mut node,&mut p,20,false)?);
            for name in ["parent", "packed", "plan-7.crp1"] {
                fs::copy(name,Path::new("exports").join(name))?;
            }
            for slot in 0..6 {
                let mut stripe = Vec::new();
                for (job, chunk) in p.file.plan().chunks().iter().enumerate() {
                    let op = chunk.slots()[slot].operation();
                    let read = p.providers[slot].read(chunk.binding(),op,s.dl,&mut || Ok(()))?;
                    assert_eq!(read.shard().id(),decode(&s.f.owner["codes"][job][1][slot])?);
                    stripe.extend(read.shard().encode());
                }
                fs::write(format!("exports/s{slot}"),stripe)?;
            }
        },