        "offer" | "one" => {
            assert_eq!(height(&mut node,&s.tasks[0])?,99);
            let mut prior=Platform::open(7,s.dl)?;
            let mut current=Platform::open(8,s.dl)?;
            let file=&current.file;
            let old=prior.file.plan();
            let next=file.plan();
            assert_eq!(old.chunks().len(),13);
            assert_eq!(old.chunks().len(),next.chunks().len());
            assert_ne!(old.retained_commitment(),next.retained_commitment());
            let mut rows=vec![];
            for (j,(x,y)) in old.chunks().iter().zip(next.chunks()).enumerate(){
                for i in 0..6{
                    let c=&x.slots()[i];
                    let d=&y.slots()[i];
                    assert_eq!(c.manifest(),d.manifest());
                    assert_ne!(c.operation(),d.operation());
                    rows.push(json!([j,i,hex::encode(c.operation()),hex::encode(d.operation()),
                        hex::encode(d.manifest().id()),d.manifest().size()]));
                }
            }
            if a=="offer" {
                fs::copy("plan-8.crp1","notice.crp1")?;
                out["plans"]=json!([hex::encode(prior.file.commitment()),hex::encode(file.commitment()),
                    hex::encode(old.retained_commitment()),hex::encode(next.retained_commitment()),rows]);
            } else {
                let x=&old.chunks()[0];
                let y=&next.chunks()[0];
                let c=&x.slots()[0];
                let d=&y.slots()[0];
                let first=prior.providers[0].read(x.binding(),c.operation(),s.dl,&mut||Ok(()))?;
                let actual=current.providers[0].read(y.binding(),d.operation(),s.dl,&mut||Ok(()))?;
                assert_ne!(actual.provider_store(),first.provider_store());
                assert_eq!(actual.shard().id(),first.shard().id());
                assert_eq!(actual.shard().encode(),first.shard().encode());
                assert_eq!(actual.operation(),d.operation());
                let response=json!([8,99,hex::encode(file.commitment()),0,0,
                    hex::encode(d.operation()),hex::encode(actual.shard().id()),
                    hex::encode(actual.shard().encode())]);
                out["one"]=response;
            }
        }
