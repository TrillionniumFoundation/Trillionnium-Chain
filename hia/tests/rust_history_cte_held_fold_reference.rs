// Appended to the unchanged extracted history method and support types.
fn main() {
    let mut out=io::BufWriter::new(io::stdout().lock());
    for after in [0,63,66] {
        let db=fixture(66,None,&[]);
        let tx=db.db.unchecked_transaction().unwrap();
        let before=db.db.total_changes();
        let mut window=VecDeque::new();
        let answer=db.history_page_ancestors(id(66),id(after),&mut window,16,&inline_record);
        let c=db.history_page_read_counters.get();
        assert_eq!(c.ancestor_selects,1);
        assert_eq!(tx.transaction_state(Some("main")).unwrap(),rusqlite::TransactionState::Read);
        let mut payload=Vec::new();
        let code=match answer {
            Ok((next,count))=>{
                put(&mut payload,count);
                payload.extend(next);
                for word in [window.len() as u64,c.ancestor_selects,c.ancestor_links,c.retained_ids_high_water] {
                    put(&mut payload,word);
                }
                for retained in &window { payload.extend(retained); }
                tx.commit().unwrap();
                0
            },
            Err(error)=>{
                tx.rollback().unwrap();
                status(&error)
            },
        };
        assert_eq!(db.db.total_changes(),before);
        db.db.close().unwrap();
        for word in [code,payload.len() as u64] { out.write_all(&word.to_le_bytes()).unwrap(); }
        out.write_all(&payload).unwrap();
    }
    out.flush().unwrap();
}
