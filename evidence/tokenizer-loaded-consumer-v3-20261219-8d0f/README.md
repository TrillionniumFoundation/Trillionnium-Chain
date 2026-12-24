# Explicit tokenizer v3 and a real full-model loaded-state consumer

This research increment executes the captured-backend tokenizer through a real, complete SmolLM loading and decoding path. It keeps the original Transformers 5.17 result of 41 passing tests and one tokenizer-state failure, the separate tokenizer-v2 fourteen-test result, and all ordinary-consumer and production qualification flags unchanged.

The new profile addresses an observed material-schema difference. The fixed SmolLM `special_tokens_map.json` omits the `special` attribute in its AddedToken dictionaries. V3 requires `content`; every supplied attribute must exactly agree with the complete captured backend and the complete declared metadata. Missing attributes come only from those matching, already captured representations. It never fills them from a Transformers default, a mutable file, or AutoTokenizer. Unknown fields, incorrect types or IDs, incomplete declarations and conflicts are rejected.

## What actually ran

The original existing CPU environment was used without downloading or installing packages. First, eight new tokenizer controls completed with eight tests run and zero failures, errors or skips. Only after their exact result was independently read back did a separate, newly registered full-consumer event execute. Its two fixed prompts produced exactly sixteen forward calls and sixteen generated tokens. Both requests used eight steps without an EOS break; this is the historical pilot's fixed-step research policy, not ordinary chat stopping semantics.

The consumer verifies all 272 source tensors after BF16-to-FP32 conversion against actual loaded parameter bytes: 134,515,008 unique parameter elements and 538,060,032 FP32 parameter bytes. The extra `lm_head.weight` name must refer to the same actual Parameter object and identical storage view as the embedding. The parameter root covers only parameters. The loaded-state record separately includes actual configuration, generation configuration, 397 recorded modules, both registered RoPE buffers, tokenizer v3, aliases, dtype/device and the declared runtime closure. Forty selected installed files and 47 installed distributions are recorded; this is not whole-system attestation.

The same immutable captured material supplies model loading and tokenizer construction. Parameters and selected runtime files are fully hashed at request boundaries and the final boundary. Every forward retains its before/after light checks. Those checks remain appropriate only for the stated trusted, single-owner process; no arbitrary Python, concurrent malicious writer or operating-system isolation claim is made.

## Actual costs and their denominators

| Recorded boundary | Actual wall seconds |
|---|---:|
| Entire runner process, including final collection and process exit | 78.146852816 |
| Runner's internal interval | 77.142606421 |
| Consumer's internal interval | 71.512277028 |
| Full material capture and verification | 0.956475517 |
| Tokenizer construction, including repeated full-roster hashes | 4.488995448 |
| Architecture validation, model construction and weight loading | 2.437641153 |
| Initial actual loaded-state readback and comparisons | 9.995138209 |
| Raw-prefix request, including all request checks | 19.338177922 |
| Chat-template request, including all request checks | 20.230334949 |
| Final complete loaded-state readback | 3.643594010 |
| Sixteen forward API intervals, summed across both requests | 2.739642994 |
| Thirty-two light state-check intervals, summed across both requests | 20.182474987 |

These intervals are nested; the table rows must not be added together.

The process used 72.268712 user CPU seconds plus 2.568548 system CPU seconds, and Linux reported peak RSS of 1,678,921,728 bytes. These are whole-process measurements, including imports, capture, loading, hashing and decoding. They cannot be apportioned to individual phases. Administrative Git/preflight child accounting is recorded separately; a forked child's peak RSS is not an additional allocation to add to the parent peak.

The two audited requests total 39.568512871 seconds. Their 32 light checks account for 51.0064% of that interval. This combines tokenizer serialization, module/config/buffer and alias checks, distribution identity and selected file metadata. The run does not isolate each component. The forward API boundary includes mask allocation and framework dispatch. Neither the end-to-end interval nor this API interval is network TPS, a bare kernel benchmark, or a general model-throughput result. No timing check was removed to obtain these numbers.

The eight-control event stayed within CPU 60 seconds / wall 120 seconds; the whole runner process took 18.892898396 seconds. The full event stayed within its independently preregistered CPU 120 seconds / wall 180 seconds; AS was 8 GiB, single-file size 4 MiB, descriptors 256 and core size zero. Effective ambient restrictions were never raised. No original fourteen-test, forty-two-test, eighty-two-test or full-pilot experiment was rerun.

## Evidence and executable scope

The tokenizer and loaded-consumer modules are the exact source bytes used in this event. The published test module removes only one trailing newline byte to satisfy the unchanged Git whitespace gate; its complete Python AST, including source locations, equals the executed test. The original 12,267-byte test remains byte-exact in the frozen-input archive. The formatting revision was not separately executed and is not represented as original native bytes; VALIDATION.json binds both identities. The frozen implementation's leading comment describes its pre-execution status; the result records here establish the later actual event. Historical inputs and failure records remain historical. Explicit v3 namespaces prevent v2 evidence from being silently reclassified.

The bounded research entry point is real and was called by the recorded runner. It requires explicit opt-in, captured model materials and a pinned runtime-closure document. It is not wired into the current Hepta app-server default route. A provider model string is not a loaded Cell root, and the local loaded-state record is not a selection, currentness proof, FinalUse grant or issuer.

The public representation manifest identifies every included original member by byte count and SHA-256 and records every presentation-only transformation. Paths in an execution envelope may be replaced with the declared `/audit/` layout; transformed commands, manifests and locks are not asserted to have run under that new layout. Original source pins continue to identify the original bytes. Reproduction in another installation needs a freshly bound input layout and an explicitly registered event. No owner configuration, private Hepta source, private scheduling envelope, model weight file or package wheel is included.

The complete original evidence is retained privately. The original eight-test stderr, full observations, phase journal and native stdout/stderr are retained unchanged in the public representation when they contain no private path. The main result and launch envelopes preserve their substantive fields, with only the declared directory-prefix presentation transformation where needed. Independent record verification checks hashes, structure and arithmetic; it does not reload the model or claim a second native sample.

The public archive has **83 members**: **82 mapped original members** and its representation manifest. Seventy-one mapped members are byte-identical; eleven have only the declared path or generated-cache-label presentation changes. It includes every regular file from both native output directories and both launch output directories, both launch programs, the empty temporary-directory roster, and all sixteen frozen-input members. Private runtime scheduling/tool envelopes and archive-collector programs stay in the complete private record. The public archive is 162,332 bytes, SHA-256 `254e4ecab5de0018f2b5fb27b51a84f398001358f48b7f39e841270c42593ab5`.

- [Full public records](public-records-v1.tar.gz), [exact original/public member mapping](PUBLIC_REPRESENTATION_MANIFEST.json), and [validation and unchanged qualification](VALIDATION.json).
- [Pinned selected runtime closure](runtime-closure.json).
- [Tokenizer v3](../../scripts/llm_tokenizer_contract_v3.py), [the eight new controls](../../scripts/test_llm_tokenizer_contract_v3.py), and [the actual loaded-state consumer](../../scripts/llm_loaded_decoder_research_v3.py).
- [Chinese implementation and result contract](../../docs/development/specs/pon/LLM_CAPTURED_BACKEND_LOADED_CONSUMER_V3.md).

## Remaining obligations

This closes a specific captured-material-to-actual-loaded-state-to-bounded-decode research path for one fixed full model and one fixed environment. It leaves ordinary Hepta ownership, current Cell selection, independently authorized FinalUse, cross-process concurrency, persistence, WAN distribution, adversarial consensus and quality improvement unresolved. All of their production/ordinary-consumer/FinalUse/quality flags remain false.

A subsequent checked-snapshot optimization may remove redundant serialization within one existing guard. Such a version must keep every original guard point, full parameter and runtime hashes, both fixed inputs, all sixteen steps and the original resource budgets. It needs separate source review and a new event comparing all sixteen logit hashes, generated IDs and actual loaded-state identities against this retained v3 result. No v4 execution or improvement is claimed by this publication.
