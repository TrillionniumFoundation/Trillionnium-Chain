# Scoped member stripe experiment

This is a fixed-shape local research helper. It depends on the adjacent P80 `pair_stripe.py`. It never grants access. Callers must first obtain an approved version, exact member set and layout. A full grant can use any layout. For a partial grant, only independently stored complete units are eligible. The fixed scope model groups all seven configuration/tokenizer members together. Use the member layout when those files have separate grants.

`parts(mode, rows)` accepts approved rows of (member index, length, SHA-256 hex). Each result contains the ordered unit identity, member set, and byte length. Use `encode` independently on each complete unit. Supply only the two selected domain handles for each needed unit. `recover(n, missing, load)` expects a function returning exactly the requested bytes for (domain, offset, count). The receiver must independently verify the reconstructed member identities and version binding. Local headers describe costs for this specific harness. They are not network, signature, access control, or public release formats.

Run the synthetic tests with both helper files on the Python import path. No real model is needed for those tests.

```sh
python3 -SB -m unittest -v test_member_stripe
```
