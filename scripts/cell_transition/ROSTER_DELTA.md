# Roster deltas for two approved releases

This standard-library experiment reconciles the file endpoints of three
ordered store roles. It opens no sockets and changes no release policy.
Directory revisions must increase within a fixed layout. The caller
supplies two approved (wire, pin) pairs, a revision, permitted store
identities and the result of a separate live directory lookup.

Run the synthetic tests from this folder with
`python3 -m unittest -v test_roster_delta`. Use Python 3.11 or newer.
The release adapter also needs the sibling `chunk_placement.py`,
`cell_transition.py` and their normal dependencies.

```python
from roster_delta import Layout, Peer, Roster, request, reply, restore, routes

layout = Layout.for_pair(first, second)
# The store order is the one used by chunk_placement.release_pair.
# Each input row contains a 32-byte name, a 4-byte IPv4 address,
# and a mapping from a 32-byte locator to a numeric port.
peers = tuple(Peer(name, ip, tuple(ports.get(loc, 0) for loc in layout.locators))
              for name, ip, ports in registered_rows)
current = Roster(layout, revision, peers)
query = request(layout, revision, previous)  # None on the first lookup
wire = reply(current, query, retained)       # {revision: Roster}
view = restore(layout, revision, wire, previous)
# Check the permitted roles, addresses, endpoint sets and lease separately.
table = routes(first, second, view)
```

Both sides use the same release order, allocator source bytes, selection
mode and sorted union of member locators. Columns follow that union. Zero
denotes an absent port. For tiny fixtures only, pass `exact=True` to both
`Layout.for_pair` and `routes`. Each table entry maps a locator and chunk
index to two tuples of role, peer and port.

Each revision binds the layout and canonical row bytes. An older matching
view can skip intervening revisions. Retention misses, name or address
changes, and patches at least as large as the full body use a complete
answer in the same exchange. When a base is known to be gone, omit it in
the request. Rebuild the layout and use a first lookup on a new release
pair, algorithm, mode or locator set.

For L columns and k changed ports, a full request uses 36 bytes and a
conditional one uses 72 bytes. Replies have 40 fixed bytes. Full replies
add 3 × (36 + 2L) bytes. An unchanged view adds nothing. A port patch adds
ceil(3L/8) bitmap bytes and 2k value bytes. Bit zero in each byte is the
first position, in role-major order. Port values are big-endian uint16.
Include request overhead when comparing a conditional lookup with an
unconditional one.

A stamp checks reconstruction consistency. It supplies no proof of
authorization, freshness or reachability. Keep registration, expiry,
discovery, eligibility checks and content verification independent.
