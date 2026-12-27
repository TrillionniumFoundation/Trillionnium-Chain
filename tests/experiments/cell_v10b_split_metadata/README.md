# Two sites can supply both the control files and the stripes

The earlier [striped copy](../cell_v10b_striped_copy/README.md) supplied the
owner record, plan, parent and packed manifests independently of the payload.
This experiment removes that extra input from a fresh receiver. Its remaining
bootstrap inputs are a pinned 32-byte identifier, locators for the sites, a
specific decoder and the existing V10b consumer. All objects are public test
data. The development qualifier remains HOLD_NO_GO.

## Protocol and evidence

1. Run `bundle.materialize` on the sibling public passive replica fixture.
   The 22,890-byte canonical JSON record binds the original owner bytes and
   the three compressed, base64-encoded control objects. Its domain-prefixed
   digest is the lookup key. Prefix the length, align to two bytes, take even
   and odd lanes and form a third lane by bytewise XOR.
2. On each of three devices run `bundle.store(i, offers[i])` once. Each gets
   one control lane and a disjoint pair of two data streams (01, 23 or 45).
   In separate jobs request `bundle.get(root,i,key,False)` for the index and
   then use True for the complete response, returning the bytes of
   `bundle.encode` each time. The three 229-byte indices and the bodies were
   relayed by the job controller to a fourth device. Store them as
   `i.index` and `i.bundle` in the inbox. No listening socket was opened.
3. Build the matching native consumer following the striped-copy instructions.
   From this directory use
   `python3 -B receiver.py --inbox IN --build BUILD --key KEY --tmp TEMP --out NEW`.
   A full capture contains all three replies (95,010 body bytes). For each
   ordered pair the driver copies only that pair into a new input directory.
   The decoder defers on the first site. On receipt of the second, it reassembles
   the four metadata objects, verifies the content identifier, owner inventory
   and streams, then stages the two data-stream pairs in the stated order.
   After each ingest it deletes the input stream files and starts a fresh
   consumer to read back the persistent cache. The first restore is partial,
   the second recovers model and environment lineage.
4. Run `python3 -B test_meta.py` for offline replay. It derives every
   advertisement and original file, verifies the previous 30 native routes
   and compares 24 dispatch receipts against their exact prior counterparts,
   excluding elapsed time. The six successful final restore subprocesses took
   32.49–38.34 ms, median 36.50 ms, excluding relay, reconstruction and ingest.
   The three possible pair body sums are 60,924, 63,924 and 65,172 bytes.
   These are application bytes, not measured link traffic. All six orders
   reuse one capture. No device was physically disconnected.

## Bound and limits

Any two control lanes determine both original lanes because XOR cancels a
known lane. Each pair of sites also supplies four distinct data streams,
which the original native reader accepted for each such choice. With fixed
length offers that alone must encode any L-bit control object, each pair
of lanes must have total capacity at least L bits by counting possible
outputs. Adding the three inequalities gives total capacity at least 3L/2.
Here L counts the framed object, excluding all side information. The scheme
uses exactly 34,341 lane bytes on this input. This bound does not apply to
compression of this specific fixture or an external information source.
It makes no secrecy claim.

If the site-up events were independent with the same probability p and the
receiver, relay, lookup and decoding were reliable, the two-out-of-three
event would have probability 3p²−2p³. For a common outage of probability c
and conditional independence otherwise, multiply by (1−c). No probabilities
were estimated. All hosts here share administration and the relay. The
decoder operates on fixed public fixtures. The key alone establishes no
author, sequence freshness, independent retention, network discovery,
operator diversity, public WAN service or authority to adopt a release.
