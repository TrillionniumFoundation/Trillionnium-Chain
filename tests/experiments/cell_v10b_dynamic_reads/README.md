# Switching between two Cell versions under a raw-cache limit

A byte below one complete version, the LRU cache in this test missed **all 42 references**. Protecting the six shared groups instead gave 30 hits. At exactly one version of space, retaining the parent gave 32 hits and kept the complete parent available at all six request boundaries. Which policy reads the fewest bytes depends on what the next request touches.

This is a local Python experiment using public synthetic CRS1 files and TCV2 content from V10b `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`. It extends the [retained-piece I/O experiment](../cell_v10b_recovery_io/) and the [original warm-successor observation](../cell_v10b_warm_successor/). The new runs measure application file reads and temporary memory in the test reader. The capacity optima come from a separate finite model. No new native release, whole-model inference, network transfer or storage authorization was exercised.

## What was loaded

[run.py](run.py) reads the [public replica](../cell_v10b_passive_replica/) and checks both version records, the 13 physical bindings and equality of raw bytes within each of the eight groups. The consumer gets the retained bindings in order 9, 10, 11, 12, 3, 2, 0, 4. There are six slots per group. The new reader uses slots 0, 2, 4, 5 for every decode, including two parity fragments. It verifies all six reconstructed pieces and checks the requested version's TCV2 chunk tag on both hits and misses. Raw bytes can be shared after this check. Physical fragment identities stay separate. The verifier assembles reference outputs independently from four original systematic streams, using the requested version's original binding each time.

Three fixed sequences start with an empty decoded cache. A request can contain several references. Each reference uses one group once in its request.

- **Switch** requests complete payloads P, C, C, P, C, P. P is the parent and C the child. Each request visits four Base chunks, rules, tokenizer and runtime in that order. Six requests deliver 393,936 bytes in 42 references.
- **Slices** follows the same version order but requests only the four changed F32 values each time. Six 16-byte requests deliver 96 bytes. These slices are an isolated file access test.
- **Mixed** starts and ends with a complete P. The six middle requests read C's changed values, a C boundary plus tokenizer, C's changed values, P's changed values, another C boundary plus runtime, and C's changed values. It delivers 131,469 bytes across 24 references.

The cap counts distinct decoded payloads retained after each reference. It excludes descriptors, the in-flight decoded group, read buffers and program memory. The caller can consume a miss without admitting it. A cache of zero therefore still supports streaming. Each request rechecks its full selected groups, including for slices. Parent coverage means all seven parent raw groups are resident at the request boundary. Availability of the source files does not count toward that metric.

## Full-version measurements

These are actual packed-range reads. A miss reads four pieces. Reading one group costs 4 × (81 + ceil(raw length / 4)) bytes. A reread counts any source extent previously read in the same replay. The source column already includes the rereads. Every replay also reads one 5,159-byte local control file.

| Cap B | Policy | Hits / misses | Peak resident B | Parent boundaries | Source B | Reread B | Total file B |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | LRU | 0 / 42 | 0 | 0 / 6 | 407,568 | 322,932 | 412,727 |
| 49,272 | Protect common | 30 / 12 | 49,272 | 0 / 6 | 151,468 | 66,832 | 156,627 |
| 65,655 | LRU | 0 / 42 | 65,629 | 0 / 6 | 407,568 | 322,932 | 412,727 |
| 65,655 | Protect common | 30 / 12 | 65,622 | 0 / 6 | 151,468 | 66,832 | 156,627 |
| 65,655 | Offline | 28 / 14 | 65,629 | 0 / 6 | 119,460 | 34,824 | 124,619 |
| 65,656 | LRU | 31 / 11 | 65,656 | 3 / 6 | 134,760 | 50,124 | 139,919 |
| 65,656 | Protect parent | 32 / 10 | 65,656 | 6 / 6 | 118,052 | 33,416 | 123,211 |
| 65,656 | Offline | 32 / 10 | 65,656 | 1 / 6 | 118,052 | 33,416 | 123,211 |
| 82,040 | LRU | 34 / 8 | 82,040 | 6 / 6 | 84,636 | 0 | 89,795 |

The full scan order creates a capacity cliff for LRU. At 65,655 B, the last item in a pass pushes the first required part out, and the next scan keeps displacing later parts. At 65,656 B the seven groups fit. The common policy protects shared groups as they enter and otherwise uses LRU. The parent policy protects all parent groups as they enter. Both bypass an incoming group when the protected set leaves too little room. The first complete P fills the parent under its protection policy. The policies make no promise to fill a parent that has only had slices requested.

Maximizing hits can select the wrong policy. At 65,655 B the offline range plan gave **two fewer hits** than common protection and saved 32,008 B by favoring expensive groups. At 65,656 B the parent policy reached the offline range optimum while preserving fallback. The unconstrained optimizer chose a different equal-cost path retaining P at only one boundary. The objective alone gives no fallback guarantee.

The **mixed** sequence changes that tradeoff at 65,656 B. LRU hit 6/24 and read 186,340 B. Common and parent protection each hit 13/24 and read 134,760 B, with full P at four and eight boundaries respectively. The unconstrained offline plan hit 14/24 and read 118,052 B. The exact minimum with P continuously resident after the first request was 134,760 B. The extra 16,708 B pays for one more four-piece read of a large group.

## File access and transient memory

For the full switch at a 65,656 B parent-protected cap, all four demand readers replayed the same admission decisions. Each drops its encoded buffers at the end of the request. Adjacent ranges are formed from the current request's misses only. The whole reader fetches all four streams on any miss and decodes only requested missing groups. Prefetch is measured separately below.

| Demand access | Source B | Reread B | Source calls / opens | Encoded batch peak B | Python traced peak B |
| --- | ---: | ---: | ---: | ---: | ---: |
| Separate extent files | 118,052 | 33,416 | 40 / 40 | 16,708 | 183,333 |
| Individual packed ranges | 118,052 | 33,416 | 40 / 16 | 16,708 | 183,333 |
| Adjacent packed ranges | 118,052 | 33,416 | 16 / 16 | 67,928 | 235,169 |
| Whole streams | 338,544 | 253,908 | 16 / 16 | 84,636 | 268,757 |

Packing reduced file opens. Merging consecutive ranges also reduced read calls and needed larger buffers. Each layout stores 126,954 logical B across all six labels. The separate files occupied 319,488 B in Linux file blocks, compared with 147,456 B packed. These are alternative layouts staged together for comparison. Block counts use `st_blocks × 512`. Encoded peak counts the input buffers held together, excluding slice copies and decoder scratch. Traced peak covers Python allocations inside the reader. The measures overlap and should not be summed.

For **slices** with 32,768 B resident, LRU hits 4/6 and retains just the two different first chunks. Range access reads 33,416 B with zero rereads, or 348.1 source bytes per useful byte. Including controls gives 38,575 B. Group checking still covers 98,304 raw bytes. Whole-stream demand reads 169,272 B, including 84,636 B reread. This amplification is specific to these tiny requests and the four-piece decoder.

## How much can prefetch recover?

[eager.py](eager.py) makes actual whole-stream reads under an additional assumption. Both sets of controls are available and the reader knows the remaining requests in advance. At a miss it reads four streams and retains the union of groups needed for the longest following sequence that fits, plus any required parent. This can decode an unrequested group early. It may also evict groups before serving the current request, so hit counts can differ from those of the demand plan.

| Trace and cap | Parent required | Best demand bundle B, model | Prefetch B, measured and optimal | Best range B, model and measured |
| --- | --- | ---: | ---: | ---: |
| Switch 65,656 | No | 338,544 | 253,908 | 118,052 |
| Switch 65,656 | Yes | 338,544 | 338,544 | 118,052 |
| Switch 82,040 | No | 169,272 | 84,636 | 84,636 |
| Mixed 65,656 | No | 338,544 | 253,908 | 118,052 |
| Mixed 65,656 | Yes | 423,180 | 423,180 | 134,760 |
| Slices 32,768 | No | 169,272 | 84,636 | 33,416 |

These columns count only encoded source bytes. At a cap of 82,040 B, prefetch in the switch sequence can fill the entire two-version union on the first read and match range input. In the slice workload it still has to read every group. A demand bundle plan can only admit requested items even if it fetched the full stream.

## Finite optima and validation

For a demand reference to group g with pre-state S, the next cache T may be any capacity-feasible subset of S ∪ {g}. A range miss costs four widths. A demand bundle miss costs 84,636 B if it is the first miss of that request. Every selected group in a request is distinct. The bundle charge therefore needs only a flag reset at request boundaries. No encoded data persists between requests. [schedule.py](schedule.py) minimizes total range bytes by using minimum prior costs over supersets of T minus g. It breaks ties by maximizing summed occupied bytes and then using route order. [verify.py](verify.py) independently enumerates every allowed subset at every reference, keeping separate minimum prices for range and bundle. Requiring P excludes states missing a parent group from the first completed P onward.

The prefetch model can reset to any feasible cache on each paid whole read. On a free request, remaining at the same state dominates dropping an item because later reads can always evict it. The verifier takes the minimum of a free stay when covered and a paid reset from the cheapest prior state. This finite recurrence matches all 25 measured look-ahead schedules. It does not assume the future is knowable by an online service.

The replay ledger covers 60 schedules, four demand layouts, forward and reverse timing passes, and a separate memory pass. Each pass runs in a fresh consumer process. Each case starts with empty file handles, raw cache and decoder tables. A further process covers the 25 prefetch runs. The caller compares ordered output digests from each case. Timings are local CPU and wall samples only. They exclude staging, plan computation and process startup. Files were recently written. The OS page cache remained active. All byte totals use application reads, without an estimate of hardware traffic. The 5,159-byte control is an experiment-specific table of piece checksums and version tags derived from preprovisioned public records. The experiment excludes original descriptor provisioning, dispatch plans over stdin and any network framing.

From this directory on Linux with Python 3.11 or later, use the following commands. The frozen runs used Python 3.12.16. Keep the sibling recovery I/O and passive replica directories available.

```sh
python3 -B verify.py --all
nice -n 10 python3 -B run.py --out new-run
nice -n 10 python3 -B eager.py --out new-run
python3 -B verify.py --records new-run
```

All three programs accept `--experiments PATH` for a different public experiment root. The two runners accept `--temp PATH` for local scratch. Traced peaks and allocated bytes are environment-specific.

In the [records](records/) a demand row lists trace, cap, policy, layout, hit bits, evictions, bypasses, peak resident bytes, final group bits, parent boundary bits, source bytes, reread bytes, source calls, opens, encoded peak, useful bytes, full raw check bytes, decoded bytes, CPU ns, wall ns and traced peak. Each plan stores one byte of resident group bits after each reference in hexadecimal. The prefetch rows list trace, cap, required parent, paid request bits, hit bits, evictions, ahead decodes, resident peak, parent boundary bits, source bytes, rereads, calls, encoded peak, decoded bytes, output digest and traced peak. All bit positions start at zero.
