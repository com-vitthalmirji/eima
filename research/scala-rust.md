# Can Scala delegate a report calculation to Rust?

On 27 December 2026 a Scala 3 caller ran checked addition in Rust over JNI.
The two implementations agreed on nine cases. **Changing where we split
the input changed whether the calculation failed.** That matters more for
this report than whether the JVM can load a library.

The question is whether a native calculation could replace an expensive
part of a report without changing its meaning. No expensive step has been
identified in the [daily report comparison](comparison.md). Keep ordinary
Scala for now. This experiment adds no dependency to the report.

## A case that rules out a shortcut

For this fixture the owner requires signed 64-bit cents and rejection at
the first overflowing addition in input order. Starting at zero, add the
largest signed long, then 1, then -1.

| Evaluation | Observed outcome |
| --- | --- |
| Scala ordered fold and Rust over one batch | Both rejected the second addition |
| Rust over two batches split after the first value | The first returned the largest long and the second returned zero |
| Scala checked addition of those two partial totals | Returned the largest long without an error |

A correct bridge can still yield the wrong report. If the owner needs this
rule, carry the running total through ordered batches and test every split
before permitting that optimization. An exact wide sum checked only at the
end would be a different rule. This example makes no claim about Spark SQL
semantics or a defect in Comet.

## Reproduce

From the repository root on Apple Silicon with macOS 27.3, JDK 21.0.13,
Scala CLI 1.20.0, Scala 3.10.1, rustc 1.98.1 and Apple command line tools:

```sh
sh research/scala-rust/run.sh
```

The [runner](scala-rust/run.sh) builds a Rust static library and links it
into a temporary JNI library. It runs with JVM JNI checks enabled.
[Scala](scala-rust/Check.scala) compares both paths against fixed expected
values or exception classes. [Rust](scala-rust/sum.rs) uses checked
addition. The [C bridge](scala-rust/bridge.c) copies a nonempty array once,
lends it to Rust synchronously and frees it before raising an overflow.
The caller must keep the input stable during the copy. No address survives
the call. An empty array returns zero in the bridge and null fails there.

All nine checks passed. The two signed pairs (1200, -200) and (1300, -300)
both returned 1000. Empty and cancelling inputs returned zero. Positive
intermediate overflow and negative underflow raised arithmetic exceptions.
Null raised a null pointer exception. The next valid sum returned 3.
65,536 values of -2 returned -131072 and required a 512 KiB input copy.
The separate split check reproduced the discrepancy above.

A local Blood 0.0.25 smoke test on the same host used a C shim calling
an [exported function](https://github.com/anomalyco/blood/blob/v0.0.25/docs/guide/ffi.md)
with two signed integers. The two pairs and valid zero matched, overflow
raised an exception after checking the thread's trap code, and the next
call succeeded. That separate temporary probe had no array input. Only
the Rust comparison is reproducible here. Neither run measured speed.

## What Comet actually does

Inspected Apache DataFusion Comet at 7ed9faeb on 27 December 2026.
The local source was read only. We did not run Spark or Comet.

- [Scala native signatures](https://github.com/apache/datafusion-comet/blob/7ed9faeb34824b20c5d15cca34c8561fcfa49e6b/spark/src/main/scala/org/apache/comet/Native.scala#L34-L100)
  pass plan bytes, settings and inputs to create a plan.
  [The iterator](https://github.com/apache/datafusion-comet/blob/7ed9faeb34824b20c5d15cca34c8561fcfa49e6b/spark/src/main/scala/org/apache/comet/CometExecIterator.scala#L238-L282)
  asks for batches using Arrow array and schema addresses.
  [Rust](https://github.com/apache/datafusion-comet/blob/7ed9faeb34824b20c5d15cca34c8561fcfa49e6b/native/core/src/execution/jni_api.rs#L1458-L1485)
  handles JNI directly. Our C shim avoids retaining plans or sharing Arrow buffers.
- [Lifecycle tests](https://github.com/apache/datafusion-comet/blob/7ed9faeb34824b20c5d15cca34c8561fcfa49e6b/spark/src/test/scala/org/apache/spark/CometExecIteratorLifecycleSuite.scala#L917-L956)
  count closes when Rust takes an input, leaves it untouched or cannot create
  a plan. The [Arrow release contract](https://arrow.apache.org/docs/format/CDataInterface.html)
  makes ownership a requirement for any future shared buffer trial.
- Using gh, checked [panic attribution](https://github.com/apache/datafusion-comet/issues/7041),
  [merged fix](https://github.com/apache/datafusion-comet/pull/7042) and
  [tests](https://github.com/apache/datafusion-comet/blob/7ed9faeb34824b20c5d15cca34c8561fcfa49e6b/native/jni-bridge/src/errors.rs#L1718-L1778).
  A process-wide backtrace could describe the wrong thread. Our arithmetic
  failure is a per-call status. We did not inject a Rust panic or native crash.
  [Cancellation reports](https://github.com/apache/datafusion-comet/issues/6295)
  describe blocking native work surviving a task interrupt. Require a timed
  cancellation test before using a long-lived plan.
- The [Comet engineering article](https://datafusion.apache.org/blog/2026/12/14/comet-spark-comparison/)
  and discussions in [data engineering](https://www.reddit.com/r/dataengineering/comments/1quxzvb)
  and [Rust](https://www.reddit.com/r/rust/comments/ekpzyw) prompted the batch
  test. The [Rust forum](https://users.rust-lang.org/t/rust-jni-android-async-callback/41016/14)
  raised callback lifetime concerns. The [JNI array discussion](https://github.com/jni-rs/jni-rs/issues/574)
  distinguishes Java races from native undefined behaviour. We restricted the
  trial to a synchronous call over stable data. These reports cannot predict
  this workload's performance.

## What would justify another step?

Profile a real report first. If calculation dominates, compare Scala and
a native batch on identical input including conversion, startup, peak
memory and end-to-end time. Check nulls, ordering, every split on small
fixtures, concurrent failures, cancellation and release on each exit.
An in-process library shares the JVM's crash risk. A separate worker
isolates that failure at the cost of transport and supervision. A Comet-style
plan adds planning and resource ownership that one sum cannot justify.

Keep publication, approval and acknowledgement outside either calculation.
This probe exercised no database, retry or consumer. A failed native call
does not authorize replay of a write. Revisit the architecture only if the
measured benefit survives these checks and deployment on the target hosts.
