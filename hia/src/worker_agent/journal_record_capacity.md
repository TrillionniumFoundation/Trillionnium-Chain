# Worker journal nonblank-record capacity candidate

The ordinary Worker keeps file and inode ownership, lock/deadline, byte capacity,
final LF, UTF-8 decoding and serde record validation unchanged. After successful
UTF-8 validation, the borrowed valid string is classified by this pure HIA entry.
It returns min(nonblank lines, 100001), where LF splits Rust str::lines and
Unicode White_Space controls trim emptiness (CRLF is equivalent because CR is
whitespace). No OS calls, writes, pointers retained or authority transfer.
The only selected consequence is the original 100000-record capacity predicate.
Default Rust remains exact. Earlier WJF framing has different limits/ABI and
is retained; this entry is separately archived and explicitly selected.
