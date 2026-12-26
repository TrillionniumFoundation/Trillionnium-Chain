fn transfers(settings: &Settings, start: u64, count: u64) -> Vec<Vec<u8>> {
    (start..start + count)
        .map(|index| {
            let account = index % 4;
            let mut payload = development_public((account + 1) % 4).unwrap().to_vec();
            payload.extend(1u64.to_le_bytes());
            let mut tx = Envelope {
                network: settings.network(),
                sender: development_public(account).unwrap(),
                nonce: 1 + index / 4,
                expiry: 1000,
                fee_limit: 1_000_000,
                tag: 1,
                payload,
                signature: [0; 64],
            };
            // Public devnet fixture keys, as in history_state_cost.rs.
            let fixture = hash(b"DEV-ONLY-KEY", &[&account.to_le_bytes()]);
            let key = signing_key_from_hex(&hex::encode(fixture)).unwrap();
            let signature = sign_hex(&key, &tx.signing_digest().unwrap());
            tx.signature = hex::decode(signature).unwrap().try_into().unwrap();
            tx.encode().unwrap()
        })
        .collect()
}

