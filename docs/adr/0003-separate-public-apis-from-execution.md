# 0003. Separate public APIs from execution

## Status

Proposed

## Context

The project needs public APIs for JVM, Rust and Blood developers. All
callers should benefit when Rust or Blood removes a performance bottleneck.
[The checked sum](../../research/report-apis.md) runs behind one JVM
method with either native library. Copying inputs and calling native code
cost more in total than running this calculation locally in the observed
runs. [Independent partial sums](../../research/scala-rust.md) can also
lose an overflow. The caller's language alone cannot choose the best
implementation.

The [payout stage experiment](../../research/stages.md) found a different
result when workers read files directly. The Comet Parquet join retained
native execution through aggregation. An assertion broke up that plan.
The CSV transaction scan stayed in Spark. Whole-stage measurements and
the actual plan are needed to judge a proposed switch.

One option is to publish three independent engines and let applications
select and coordinate them. Each team could tune its own stack but would
need to maintain matching failure rules and handle recovery during a
switch. A second option is to expose language-specific APIs over shared
behaviour and choose an implementation per operation behind them. This
keeps selection and data conversion out of application code. It costs a
compatibility suite, versioned packages and native builds per target.

## Decision

Provide public APIs for all three audiences. Keep [business meaning and
identity](0001-keep-business-rules-and-event-identity-explicit.md) explicit.
Specify observable outcomes once with independent examples. Use each
language's usual types and errors. Keep native pointers, library loading
and batch conversion private. The [first Scala report](0002-start-with-one-scala-report.md)
remains the initial delivery scope.

For a measured bottleneck, evaluate the contiguous stage that owns the
input and can return a compact result. Give Rust or Blood responsibility
when the stage improves the workload within resource limits and passes
the same checks. Apply this to JVM calls as well. Keep one operation
local if moving its data costs more than the work saved. Preserve the
required validation point even if it breaks a native plan.
Profile the whole path, including any copies, startup, memory and I/O.
Pick the eligible implementation before execution and expose the selection
and reason for inspection. Keep the existing path if neither qualifies.
A required unavailable capability must fail explicitly.

## Consequences

The caller need not rewrite a report to get native execution. Selection
must preserve ordering, nulls, units, overflow, identity and failure
behaviour. A native error must never trigger a silent retry of an external
action. One publisher retains authority for conditional writes, readback
and acknowledgement. Resolve unknown outcomes through destination evidence.

Before releasing an operation, test external callers, competing execution
paths, supported platforms, resource cleanup and failure recovery. Revisit
selection when workload, compiler, host or data layout changes. The
research code sets no stable signatures, binary protocol or routing
threshold. Production packaging and automatic selection remain open.
