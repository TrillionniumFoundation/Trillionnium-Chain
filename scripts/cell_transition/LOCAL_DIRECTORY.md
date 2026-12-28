# Isolated peer directory exercise

Build the unchanged Rust example as described in [LOCAL_SWARM.md](LOCAL_SWARM.md).
Run the original control first. In the same Linux checkout run

```sh
python3 -ISB scripts/cell_transition/replay_local_swarm.py \
  --directory "$CARGO_TARGET_DIR/debug/examples/cell_local_swarm"
```

Use only the synthetic built-in pair of releases. This option adds a closed
UDP directory fixture inside the driver's network namespace. It opens
two local entry sockets and three local data sockets in one process.
All endpoints, roles and addresses are fixed by this exercise. The native
example supplies the actual TCP listener inventory to the test publishers.

For each provider roster, announce every listener separately. Follow one
compact contact from the entry socket to the closest data socket in the
fixed XOR table. Bind a returned opaque token to the next announcement.
Resolve each distinct lookup key from both entry sockets. Reconcile the
two responses and map the returned ports to the original roles before
passing them to the native reader. This final mapping requires the fixture
inventory. The test exercises the IPv4 compact encodings and normal
get_peers / announce_peer exchanges in [BEP 5](https://www.bittorrent.org/beps/bep_0005.html).
It uses the first 20 bytes of the [v2](https://www.bittorrent.org/beps/bep_0052.html)
info hash for lookup only. The original native verifier checks the release
contents. The directory grants no authority.

Compare the output to the original control after removing the directory
field. All eleven reads, byte counts, cache reuse and three revisions must
match. Each directory row records application bytes sent and received by
the UDP clients including the publications. For L listener announcements
and K distinct keys there are 3L + 4K calls, L + 2K referrals and
2L + 4K get_peers calls. K is five for these fixtures. The expected
listener counts are 16, 10, 12 and 10. UDP and IP headers are excluded.

The two routes share the same table. This single-process test does not
exercise independent operators, entry bootstrap, churn, TTL refresh,
general DHT interoperability or network service quality. The optional
fixture has no address argument, external node discovery or real model
input. Keep it inside the supplied driver.

## Content-key selection

Replace --directory with --content to exercise the same native roles
with fewer registrations. The publishers retain a single announcement
per (provider, exact content) in the fixed release pair after checking
the full info hash and manifest identity. The Rust example still creates
the same number of local TCP listeners.

ContentSelector receives a directory view keyed only by the lookup bytes.
It rotates through sorted returned ports without provider, release or
member coordinates. The harness compares the returned set to the local
announcements before use. Only after selection does the observer look
up which version and index owned each selected listener. At shutdown
it matches the expected transfers to each native provider's actual
multiset of served version/member coordinates. A socket's address is
local and ephemeral. Provider labels in individual rows can vary across
runs. A request need not use all suppliers.

The rosters now advertise 10, 7, 7 and 6 endpoints. The same 11 reads
require 37 noncached connections. Three two-provider rosters each
cold-read release B using three shared A members, with one at a changed
index. The newer version has its own independently fixed plan and pin.
The offline A rollback still needs no active providers. Compare all
non-routing read fields to the control. The native DHT counter is separate
and remains zero. Only the closed Python fixture emits directory datagrams.

The same isolated Linux requirements and limitations apply. These
ports and release pins are all synthetic. No public network, production
resolver, cross-operator custody or authority is introduced. For the
offline encoding and selector cases run

```sh
python3 -IB scripts/cell_transition/test_fixture_directory.py
```
