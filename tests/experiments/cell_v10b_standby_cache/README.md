# When a cache hit needs a source read to preserve the next version

**With two standby pieces, serving the current version again can require two extra source reads to keep a fallback guarantee.** In a four-request test over every allowed site and version sequence, an online policy with no refresh completed at most 178 of 256 histories. Keeping one more 4,177 B piece made it possible to complete all 256 without any reads on hits, and reduced each switch to one piece.

This is an offline local file experiment and a separate finite scheduling result. The [contact budget study](../cell_v10b_contact_budget/) handled a single update with a deadline. Here an already loaded reader switches **back and forth**, using the departing version to prepare its next reserve. The [previous dynamic read study](../cell_v10b_dynamic_reads/) counted raw group residency. This exercise also permits holding a strictly smaller set of intact original standby pieces.

## Workload and cache

The [public V10b material](../cell_v10b_passive_replica/) contains a parent P and child C. A complete version contains 65,656 raw bytes. Six groups representing 49,272 B are common after verification. A different 16,384 B Base chunk distinguishes the two. Each codeword has six 4,177 B labeled pieces, any four sufficient under that binding.

A slot is a labeled extent. Sites A, B, C supply slots 0 and 1, 2 and 3, and 4 and 5 respectively. The code selects byte ranges in six files on one machine. After initialization, one site is available for each request. The site changes at every step. A known starting schedule label A precedes the first request. Each request either repeats the active version or switches to the other. This gives two next sites times two possible requests, hence 4⁴ = 256 four-step histories. Site and version are revealed together at the beginning of the step. Completion requires delivering the requested version in that step. The reader stops a history at its first unavailable request.

Before each history all six source files are available. The reader uses slots 0, 2, 4, 5 to load and check both versions, paying 84,636 B of payload input per history. It then retains P in full and either two or three original pieces of the alternate first chunk, or both raw versions as a control. The two incoming control lanes cost 22,894 B once per worker. Every history starts after this initialization, without inheriting an earlier history's cache. A one-site cold bootstrap is outside the model.

| Resident after a request | Payload B | Difference from keeping both raw |
| --- | ---: | ---: |
| Active plus two pieces | 74,010 | 8,030 B less |
| Active plus three pieces | 78,187 | 3,853 B less |
| Both raw versions | 82,040 | 0 |

The cap is checked at request boundaries. Full bootstrap, immutable controls, transient input and decoder buffers, file mapping and Python memory are outside the retained payload count. A switch allows local regeneration of standby pieces from the previous complete version before it leaves the cache. The old raw chunk is then dropped. A hit leaves only the retained standby pieces as input for preparing the other version. There is no hidden alternate raw payload, delta, compressed model or prediction oracle in the online model. These assumptions matter for the lower bounds.

## File replays

[play.py](play.py) uses the original public control ID, CRP1 codewords and TCV2 tags through the [previous consumer](../cell_v10b_pipe_handoff/consumer.py). Every external piece is read with `pread` and checked against its original slot. Local regeneration verifies all six original piece identities. Reassembly of the alternate Base group uses four distinct verified pieces, including the already retained ones. Every served request checks all seven chunk tags and all four member tags and records the digest of the complete model and environment. The independent checker derives the expected content directly from the original systematic inputs and compares the complete ordered transcript, including both initial versions.

| Policy | Complete histories | Requests served | Switches served | Source B after startup | Of which hit refresh B | Median service wall ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Two, never refresh (`idle2`) | 178 | 858 | 390 | 3,258,060 | 0 | 1.717 |
| Two, guarantee every continuation (`keep2`) | 256 | 1,024 | 512 | 7,485,184 | 3,207,936 | 2.151 |
| Two, known next switch site (`next2`) | 256 | 1,024 | 512 | 4,277,248 | 0 | 1.948 |
| Three, one from each site (`spread3`) | 256 | 1,024 | 512 | 2,138,624 | 0 | 2.045 |
| Both raw (`raw`) | 256 | 1,024 | 512 | 0 | 0 | 1.336 |

These are totals across 256 histories per policy. The first row includes shortened histories and cannot be read as a cost for the same successful work. The wall interval spans the scheduled requests in each history, including checks, local coding and output digest updates. The separate median initial load took 2.305–2.461 ms depending on policy. The filesystem was local tmpfs with recently prepared data. This is no measurement of remote peers, native Rust performance, independent fault domains or authorization. No application weights were activated or trained.

For a concrete example start with two standby A pieces. The first contact is B and requests P again. If the next contact is A and requests C, the unchanged A pair supplies no new labels. **Refreshing at B during the hit** preserves both B labels for the later request. The A pair then completes C. The three-piece policy instead starts with one piece per site. It leaves them untouched during the hit and takes only the other A label at the switch.

## Why the policies differ

Consider a boundary with current site s. The next contact can be either of the two other sites. The cache holds q labeled pieces of the alternate first chunk. A switch must have four distinct labels available. Keeping all possible next requests serviceable requires at least four labels in the union of the retained set and **each** possible next site's pair.

**Two pieces.** The two retained labels must both be outside both possible next pairs. They therefore have to be exactly the current site's pair. At a switch this is feasible by local regeneration from the departing active raw chunk. At a hit, the preceding pair is disjoint from the present site. Both current labels must now be read to maintain that invariant. One input could neither supply both labels nor allow recovery from the two old labels. At the final step there is no subsequent reserve requirement. Thus a guaranteed online policy needs exactly two reads at every nonfinal step, and two more if the last step switches. Over all histories of length h this costs (2h − 1)4ʰ pieces. This statement depends on zero adjacent site repeats.

**With future information.** For two standby pieces every actual switch still requires at least two new inputs. At bootstrap or upon leaving an active version, an offline reader knows the site of the next switch. It can keep a pair from any other site and ignore intervening hits. This attains the bound of two reads per switch. Only the `next2` comparison receives the remaining request suffix.

**Three pieces.** Retain one label at each of the three sites. Every possible next site then has one new label to offer. One new piece is also necessary, since three alone cannot reconstruct a group. This policy continues to work even if consecutive site repetitions become possible. In that expanded model two pieces cannot guarantee even the very next switch, since there is no pair outside all three sites. This variant is checked mathematically only.

## How short successes extrapolate

For two pieces with no hit refresh, let Gₕ count the maximum number of successful h-step histories starting with both standby labels from the current site. Let Dₕ be the corresponding count with a pair from one different site. A mixed pair can succeed only when the next switch comes from the third site. Replacing it with both labels of either represented site weakly enlarges the possible successful switch sites through any number of intervening hits. A reserve smaller than two cannot support the next switch. These two concentrated cases suffice.

Start with G₀ = D₀ = 1. From G, both possible switches succeed, and both hits lead to D. From D, only one switch succeeds. One hit returns to G, and the other remains in D. A successful switch can always start G again, and G is at least as good as D by induction. Hence

```text
Gₕ₊₁ = 2Gₕ + 2Dₕ
Dₕ₊₁ = 2Gₕ + Dₕ
Gₕ₊₂ = 3Gₕ₊₁ + 2Gₕ
```

The count starts 1, 4, 14, 50, 178. Its largest growth factor is (3 + √17) / 2, below 4. The covered fraction of the entire allowed history tree therefore tends to zero. At h = 10 the mathematical fraction is 363,314 / 1,048,576. At h = 20 it is approximately 10.85%. These are cardinalities of a finite workload family. No probability distribution or uptime claim follows.

## Independent audit and reproduction

[verify.py](verify.py) solves the causal problem independently over exact six-bit masks. At each state it enumerates every reachable input subset of the current pair and every feasible retained set. After a hit, it may keep only labels available to it, unless four have become available and the group can be reconstructed in full. Each action's read cost is multiplied by the number of possible remaining suffixes. The recursion maximizes completed histories first, then minimizes total input among those choices. It checks the four-step replayed optima and uses separate backward minimization for the known-future rows. It also checks that identical prefixes choose identical transfers and cache states in the causal runs.

The independent recursion matches the no-refresh counts through h = 10 and again at h = 20 and 50. It checks both guaranteed online cost formulas through h = 10. When limited to just one new standby piece per hit, the two-piece reader still covers at most 178 histories at h = 4. Allowing the current site to repeat changes the four-step total to 1,296 histories, of which two pieces can cover at most 625. The three-piece policy covers all 1,296. Only the original 256 histories were read from files.

From this directory run with Python 3.11 or later. Keep the public replica, split metadata, archived owner observations, pipe handoff and recovery I/O directories available. The script creates temporary files in `/dev/shm` by default and runs no network operations.

```sh
python3 -B verify.py
nice -n 10 python3 -B run.py --out new-run
python3 -B verify.py --records new-run
```

The scripts accept `--experiments PATH` to point to the public inputs. The local pipe handoff and recovery I/O modules must remain in sibling directories. The runner also accepts `--temp PATH`. Each [record](records/) orders histories by four base-four digits. The upper bit chooses the lower or higher available site label. The lower bit selects a switch. A row contains a hexadecimal ledger, completed step count, post-start source bytes, peak retained bytes, initialization ns, service wall ns and service CPU ns. The ledger starts with the initial reserve mask then gives a read mask and resulting standby mask per attempted step. The digest concatenates the two bootstrap payload digests and every served payload digest in case order before hashing the sequence.
