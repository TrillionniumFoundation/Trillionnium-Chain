# M15 numerical clock interval comparison

The private HIA v8 `m15_clock_interval.hepta` evaluates the original
`Sample::checked_upper` and `Sample::check_at` numerical predicates. It
does not acquire Linux boot identity, namespace or BOOTTIME, authenticate
a reply, provision a contract, update the persistent floor, or authorize
M15, deployment or FinalUse. In particular a successful kernel verdict
on caller-supplied fields is not a trusted time sample.

The 161-byte test frame is ASCII `MTI1`, mode (0 freshness only, 1 exact
validity), a little-endian u32 rate (1,000,000 through 2,000,000 ppm),
three little-endian u64 values (floor, not-before and expiry), two
little-endian u128 values (start and current nanoseconds), two raw
32-byte boot identities, then two pairs of little-endian u64 device and
inode numbers. No buffer is written. The private result values are 0
accepted, 1 floor outside the window, 2 identity changed, 3 BOOTTIME
moved backwards, 4 scaling overflow, 5 elapsed exceeds two seconds,
6 conservative upper bound after expiry, and 100 malformed input.
Freshness-only mode ignores the window.

For timeouts, the four 32-bit limbs reproduce the original
`elapsed * rate + 999999` overflow check before returning the timeout.
The intermediate product plus carry in each limb fits u64 at every
provided rate. The original divided scale is at most `u128::MAX / 1e6`;
adding the (u64 floor + 1) times 1e9 cannot overflow u128. On the
at-most-two-second path the rounded scale is at most 4,000,000,000 ns;
after checking `floor < expiry`, the expiry test can therefore compare
against `(expiry - floor - 1) * 1e9` for spans below four seconds. This
avoids a narrowing conversion of the original absolute timestamp.
Only the verdict is compared; no upper timestamp becomes a new sample.

The qualification compiles the frozen original pure methods and two
original numerical tests with checked overflow. It runs 1,500 Rust
observations on each stock x86-64 backend: error ordering, exact seconds
and nanos, u64 upper endpoint and double-limb age, both independent
identity components, and paired scaling cutoffs. Six additional ABI
controls verify rejection without buffer effects.
