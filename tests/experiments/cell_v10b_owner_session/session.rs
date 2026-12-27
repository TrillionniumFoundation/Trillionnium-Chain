// Keep only the native Node and M12 handles between stages.
// Authorization checks and all owner pin opens stay in the prior code.
fn entry() -> R<()> {
    let live = Path::new("approved.json").try_exists()?;
    let copy = Path::new("isolated-preview").try_exists()?;
    let request = std::env::args().nth(1).ok_or("stage")?;
    if copy {
        assert!(!live);
        assert_eq!(request, "batch");
        return batch();
    }
    match request.as_str() {
        "fund" | "store" | "old" | "handoff" | "resume" | "both" | "gap" | "recover"
        | "advance-closed"
            if !live =>
        {
            fixture_main()
        }
        "approve" if !live => approve(),
        "verify" if live => {
            assert_eq!(cursor()?.1, 9);
            fixture_main()
        }
        "session" if live => {
            let cap = std::env::args()
                .nth(2)
                .ok_or("stage count")?
                .parse::<usize>()?;
            assert!((1..=36).contains(&cap));
            assert_eq!(std::env::args().count(), 3);
            let mut n = chain("six")?;
            let j = open_budget(&n)?;
            let initial = snapshot(&n)?;
            let ledger = j.report()?;
            assert_eq!(initial[0], 110);
            assert_eq!(ledger["sequence"], 837);
            for _ in 0..cap {
                advance_one(&mut n, &j)?;
                let (items, index, progress) = cursor()?;
                let pin = hex::encode(fs::read("catalog-8.pin")?);
                let row = if index < 9 { &items[index] } else { &items[8] };
                let expected = if index == 9 || progress == 2 {
                    &row["after"][0]
                } else {
                    &row["before"][0]
                };
                assert_eq!(*expected, pin);
                assert_eq!(snapshot(&n)?, initial);
                assert_eq!(j.report()?, ledger);
                let bytes = items
                    .iter()
                    .enumerate()
                    .map(|(i, x)| {
                        let copies = if i < index {
                            3
                        } else if i == index {
                            progress
                        } else {
                            0
                        };
                        copies * serde_json::to_vec(x).unwrap().len()
                    })
                    .sum::<usize>();
                println!(
                    "{}",
                    json!([
                        index,
                        progress,
                        pin,
                        bytes,
                        ledger["sequence"],
                        ledger["journal_root"]
                    ])
                );
            }
            Ok(())
        }
        _ => Err("development workflow".into()),
    }
}
