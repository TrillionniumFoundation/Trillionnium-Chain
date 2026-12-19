# Continuous History receiver-pair agreement

`history_receiver_pair.hepta` ports the exact in-memory pair predicate in
`Node::receive_owned_continuous_history_packet`. The original Node reaches it only
after selecting the receiver's active parent/generation and resolving the
validation and activation claims with its signed view and packet digest.

The native unit checks that the validation claim has the active parent and
generation and that both claims agree on parent, generation, native task,
instance class and task binding. Parent comparison uses the exact lowercase
64-byte hexadecimal text of the active 32-byte hash. The three other fields
are compared without coercion, Unicode normalization, or a NUL terminator.
The caller must project already decoded, valid UTF-8 Rust-style strings.
Equality does not validate their schemas or authorize them.

The private input uses:

| Bytes | Meaning |
| --- | --- |
| 0–7 | `HIAHRP01` |
| 8–39 | Active parent, binary |
| 40–63 | Three LE64 generations: active, validation, activation |
| 64–127 | Eight LE64 string byte lengths |
| 128 onward | Those strings, consecutive, with no trailing data |

String order is validation and activation parents, then validation and
activation native tasks, then instance classes, then task bindings. The
complete private frame is at most 4,096 bytes. Return 0 means the exact
predicate agrees; 1 preserves `OWNER_CONTINUOUS_RECEIVER_PAIR`; 100 means
the private frame is malformed. The read-only input, output, and scratch
buffers are all unchanged.

Run the exact-source Rust and both stock native-machine checks:

```sh
python3 -B -m unittest -v hia.tests.test_node_history_receiver_pair
```

No external packet, keys, live Node, or production data is used. In the
original receiver, journal lookup, operation reservation, exact packet
binding, nonce window, W1/M06, State, ingress deadlines, transactional
admission and activation all remain separate checks. This unit neither
opens nor updates that journal or database. It cannot admit packets, attest
claims, or take the live continuous-owner path by itself.
