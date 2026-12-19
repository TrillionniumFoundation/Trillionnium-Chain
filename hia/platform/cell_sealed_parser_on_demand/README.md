# On-demand native reads for the original sealed tensor parser

The original parser's actual Read requests receive native bytes from the
same original held sealed descriptor. The test Read adapter never preloads
a file or gives the parser a full-file clone. It retains one request result
of at most 4096 bytes and records only offset, requested, sent and returned
counts. Original Seek controls its separate logical cursor.

Both stock backends emit the same fixed 480-byte Linux x86-64 static ELF.
The native child receives the original held descriptor as fd 0 and a
one-time anonymous control pipe as fd 2. It opens nothing. The pipe has
precisely one 16-byte little-endian u64 offset and u64 count tuple, requiring
EOF. The child checks regular 0400, all five original seals, 1–65,536-byte
extent and an in-extent count of 1–4096, or a one-byte EOF read at exact
extent. It issues one fixed pread64, requires the expected actual count,
and returns its bytes to fd 1. The anonymous pipe writer is closed before
the process starts; no socket, external path/selector, retry, fallback,
general descriptor API or production bridge exists.

Complete accepted parser outputs and exact original metadata refusal
are compared to the original borrowed Rust inputs. Accepted requests cover
the actual 81 and 32,847-byte original members and genuine kernel EOF.
Refused requests never read weights. Short/trailing frame, over-budget,
zero, out-of-file and invalid EOF requests on those same sealed
descriptors refuse without output. No shared physical offset, seals,
file identity, mode or extent changes. One original locked compilation
covers all prior mandatory checks. Rust still owns the file, deadlines,
parser policy and all production routes.
