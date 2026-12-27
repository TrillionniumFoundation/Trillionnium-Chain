# Secondary reserve check

This supplement follows the first count-only and zero-overhead replay. It leaves all first results intact. It asks two conditional engineering questions and does not change the selector, native obligations or original grades.

1. Find the largest common nonnegative integer lag under which all immediate grades can still be guaranteed if the reporting path may consume the whole lag after dispatch. Check both the bound and one nanosecond above it. Separately evaluate a fixed one millisecond reserve without tuning that reserve to observed slack.
2. Evaluate a one-second ceiling on extra time from record availability to external receipt under the same one millisecond reserve. This is a voluntary application cap. It has no role in the consensus or the original deadlines.

An independent FIFO reporting process must already hold the full immutable records by each generation close signal. It may finish delivery afterwards. No serialized queue, scheduler, transport time or availability of this extra process is established. Report any loss against zero-lag immediate service even when it would be unavoidable with immediate dispatch.
