# Can callers keep their API when execution moves?

On 27 December 2026 four callers exercised one ordered sum in three
languages. This supports separating the API from execution in
[ADR 0003](../docs/adr/0003-separate-public-apis-from-execution.md).
This is a research example. No packages were released.

| Caller | Public operation tested | Overflow outcome |
| --- | --- | --- |
| [Java](report-apis/Caller.java) and [Scala](report-apis/ScalaCaller.scala) | [Payout.sum](report-apis/Payout.java) over signed long cents | ArithmeticException |
| [Rust crate](report-apis/caller.rs) | [ledger::sum](scala-rust/sum.rs) over a borrowed slice | None |
| [Blood package](report-apis/caller/caller_tests.blood) | [ledger.sum](report-apis/ledger/ledger.blood) over a slice | std.Overflow |

The report owner requires rejection on the first overflowing addition.
Each external caller checked 1200 plus -200, an overflowing prefix followed
by -1, and another good call. Java also covered zero, empty and null
arrays, negative overflow, another pair with the same sum and 65,536
values. The earlier [split example](scala-rust.md) explains why these
results constrain batching. An equal sum cannot establish [payout membership](blood-payout.md).

## Run

On macOS arm64 with JDK 21, Scala CLI 1.20.0, Scala 3.10.1, rustc 1.98.1,
Blood 0.0.25 and Apple command line tools:

```sh
sh research/report-apis/run.sh
```

The [runner](report-apis/run.sh) builds in a temporary directory, tests
both native callers, then launches fresh Java and Scala processes for
each path with JNI checks enabled. The harness selects the implementation
at startup using a trusted local library path. No application edits,
automatic routing, downloads of native libraries or dynamic failover are
involved. The [JNI bridge](scala-rust/bridge.c) makes one input copy per
nonempty call. The [Blood adapter](report-apis/blood.c) checks the trap
record before leaving the calling thread. JVM callers must keep the array
stable during the call.

## What the boundary cost

Three consecutive runs produced these median microseconds per JVM call.
Each path used a fresh process, 500 warmup calls and 101 timed calls over
65,536 signed longs. The first element varied and each result was checked.
The timings include the native transfer of 512 KiB, where applicable.
They exclude process launch and library loading.

| JVM caller using | Run 1 | Run 2 | Run 3 |
| --- | ---: | ---: | ---: |
| Java loop | 23.875 | 23.792 | 23.458 |
| Rust via JNI | 40.250 | 31.208 | 30.750 |
| Blood via JNI | 40.417 | 50.959 | 50.417 |

Stay on the JVM for this case. This small, fixed-order comparison does
not isolate copying from computation or measure direct Rust and Blood
throughput. No confidence interval, peak memory or production workload
was measured. The [file walkthrough](blood-payout.md) also includes
process and storage costs. Profile a representative report before moving
a stage. Compare the same input and destination with and without the
candidate, including startup, peak memory, tail latency and failure paths.
If I/O dominates, check whether native code can reduce the actual I/O.

## Evidence checked

Using gh, inspected [Comet issue 5553](https://github.com/apache/datafusion-comet/issues/5553)
and the [open change and tests](https://github.com/apache/datafusion-comet/pull/7715/files)
on overflow and read order. The lesson for this fixture was to include an
overflow that later values could hide. No Comet code ran here.
The [JNI discussion](https://github.com/jni-rs/jni-rs/issues/574) and
[JNI array specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jni/functions.html#getprimitivetypearrayregion-routines)
informed the stable-input assumption and accounting for copying.

A [JNI comparison](https://komanov.com/p/java-exploring-jni-performance-via-decoding-base64/),
[Java discussion](https://www.reddit.com/r/java/comments/yep32n/),
[Rust discussion](https://www.reddit.com/r/rust/comments/ekpzyw/)
and [Rust forum thread](https://users.rust-lang.org/t/seeking-information-regarding-calling-rust-from-java/120386/4)
prompted measuring the call from the JVM with conversion included.
Different algorithms and hosts prevent borrowing their performance numbers.
