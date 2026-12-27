# What still holds after checking the alternatives?

27 December 2026 · Second review of all eleven research questions

**Keep the product question open.** Existing libraries already decode records,
map fields, plan partitions and compare results. The strongest reason to keep
investigating eima is the work an engineer repeats between those steps.
We have reproduced several failures. We have no measurement yet of how much
time a shared declaration saves a team.

Start with the task that brought you here.

| Task | What changed in this review |
|---|---|
| [Describe](#1-derivation), [rename](#2-renames), [assign roles](#3-field-roles) or [transform](#4-transformation) a record | Include existing libraries alongside handwritten code. |
| [Recover a write](#5-delivery) or [publish a product](#6-product-experience) | Delivery, stopping downstream work and protecting an existing report require different evidence. |
| [Correct history](#7-historical-corrections) or [find affected hours](#8-partition-preview) | A calendar day and an elapsed window can have different input sets. |
| [Check a view](#9-consumer-readback), [check a dashboard](#10-dashboard) or [reuse examples](#11-acceptance) | Verify the final result, including its scope and duplicate counts. |

### How to read the evidence

We used the GitHub CLI (`gh search`, `gh api` and GraphQL) to follow upstream
issues, review discussions and merged changes, then inspect source and tests.
File links pin the inspected commits. They show how an upstream project handles
a case. The installed releases in [the rerun](#reproduction) are separate
evidence. We did not run upstream test suites. Reddit and forum reports
identify problems to test. They cannot establish prevalence. Articles and
engineering blogs describe approaches whose assumptions may differ from ours.

## 1. Derivation

[Original question](declaration.md#observations) · What can an engineer omit?

Scala's [Mirror definition](https://github.com/scala/scala3/blob/771e21638a1e17c5669946b80fd3b9717991ee19/library/src/scala/deriving/Mirror.scala#L5-L16) exposes labels. Circe's
[decoder](https://github.com/circe/circe/blob/7fa7a3711a2a7d611424cdf863e6357408d5f320/modules/core/shared/src/main/scala-3/io/circe/derivation/ConfiguredDecoder.scala#L101-L116) also looks up fields by member name and uses
a decoder for each type. Its [nested examples](https://github.com/circe/circe/blob/7fa7a3711a2a7d611424cdf863e6357408d5f320/modules/tests/shared/src/test/scala-3/io/circe/SemiautoDerivationSuite.scala#L26-L55) and
[derivation change](https://github.com/circe/circe/pull/2258) show how
the library composes those instances.

The [r/scala question about derives](https://www.reddit.com/r/scala/comments/1chk8qy) and the [Scala Users label example](https://users.scala-lang.org/t/how-to-extract-a-list-of-field-names-from-a-product-using-mirrors/7724)
ask different questions. Retrieving names is a small part of decoding.
[Lunatech's walkthrough](https://blog.lunatech.com/posts/2025-03-07-typeclass-derivation/) shows how per-field instances supply behaviour.

**Revised baseline.** The first fixture derived labels only. In our new
[comparison](comparisons/Mapping.scala), Circe decoded reordered JSON fields.
It also accepted an empty ID and zero. The finance owner still needs to
supply those constraints. Count the work remaining after using a decoder.

## 2. Renames

Related proposal · [ADR-0001](../docs/adr/0001-keep-business-rules-and-event-identity-explicit.md)

[Original question](declaration.md#field-rename) · Does changing a name break history?

Iceberg's [rename operation](https://github.com/apache/iceberg/blob/810f7d3acf6937e98ef406ea2845193fc19ca0c6/core/src/main/java/org/apache/iceberg/SchemaUpdate.java#L239-L260) keeps the field ID, and
[tests](https://github.com/apache/iceberg/blob/810f7d3acf6937e98ef406ea2845193fc19ca0c6/core/src/test/java/org/apache/iceberg/TestSchemaUpdate.java#L463-L475) cover renaming nested fields. [Avro's Rust
compatibility change](https://github.com/apache/avro/pull/2633/files)
addresses aliases in a different reader. The [r/dataengineering discussion](https://www.reddit.com/r/dataengineering/comments/1j5j59f),
[Databricks community example](https://community.databricks.com/t5/data-engineering/how-can-i-rename-a-column-in-a-delta-table/m-p/167252) and [table evolution article](https://answers.databricks.com/schema-evolution-delta-iceberg)
all make it worth asking which layer owns the field identity.

**Narrowed.** Our name-based JSON reader rejected the old name alone.
It accepted both names together and used the current amount of -200 even
when the old key held 500. The earlier explicit transition rejects that
combination. A storage rename, a wire alias and the policy for contradictory
values are three separate decisions. We did not run Iceberg or Avro.

## 3. Field roles

[Original question](declaration.md#typed-field-roles) · Can types prevent an ID swap?

The Scala compiler's [negative test](https://github.com/scala/scala3/blob/771e21638a1e17c5669946b80fd3b9717991ee19/tests/neg/opaque-id.scala#L1-L12) and [scope explanation](https://github.com/scala/scala3/blob/771e21638a1e17c5669946b80fd3b9717991ee19/docs/_docs/reference/other-new-features/opaques.md#L35-L39)
show where an opaque alias becomes distinct. A [Scala Users question](https://users.scala-lang.org/t/is-this-a-bug-in-opaque-types/10728)
also appears as [GitHub discussion 23050](https://github.com/scala/scala3/discussions/23050).
It concerns inferred key types. Count the two posts as one report, with no
accepted resolution assumed. [r/scala practitioners](https://www.reddit.com/r/scala/comments/153uzqu) discuss construction
and [this article](https://medium.com/%40markgrechanik/scala-in-the-boudoir-lifting-the-veil-on-opaque-types-and-exporting-our-secrets-fb290de31d6a) explores how representation can become visible.

**New check.** The earlier wrapper classes caught a swapped argument. With
opaque IDs the compiler rejected an account passed as an event from outside
the defining object. Inside it, a method returning an account as an event
compiled. Test at the place where the roles are assigned. Do not extend
the result for wrappers to every representation.

## 4. Transformation

Related proposal · [ADR-0001](../docs/adr/0001-keep-business-rules-and-event-identity-explicit.md)

[Original question](declaration.md#from-input-to-posting) · Which mappings need handwriting?

Chimney checks [field matches and conflicting overrides](https://github.com/scalalandio/chimney/blob/dd326bf3488423e3de33d8989514feb833b8d558/chimney/src/main/scala/io/scalaland/chimney/internal/compiletime/derivation/transformer/rules/TransformProductToProductRuleModule.scala#L214-L240).
Its [negative tests](https://github.com/scalalandio/chimney/blob/dd326bf3488423e3de33d8989514feb833b8d558/chimney/src/test/scala/io/scalaland/chimney/TotalTransformerProductSpec.scala#L447-L473) reject a missing mapping, and
[PR 914](https://github.com/scalalandio/chimney/pull/914) covers a nested
rename regression. The [r/scala release discussion](https://www.reddit.com/r/scala/comments/1fz7ceo) is a library
announcement. The [Scala Users question](https://users.scala-lang.org/t/case-class-bean-mapping/8518) and [SoftwareMill example](https://softwaremill.com/5-scala-libraries-that-will-make-your-life-easier/)
show the repetitive copying it addresses.

**New baseline.** With Chimney 2.1.3 the two string IDs mapped correctly
despite opposite field order. One explicit rename mapped amountCents to
cents. Omitting it failed compilation. This covers a flat transformation
and does not implement identity, replay or amount policy. Compare future
proposals with this one-line mapping as well as handwritten keys.

## 5. Delivery

[Original question](delivery.md) · What proves a retry is safe?

Kafka's [consumer example](https://github.com/apache/kafka/blob/ff2f1a815d1c127ff15e1f87d3201519b267faf3/clients/src/main/java/org/apache/kafka/clients/consumer/KafkaConsumer.java#L245-L266) describes the crash interval
after a database write. [PR 17414](https://github.com/apache/kafka/pull/17414)
and the [per-partition tests](https://github.com/apache/kafka/blob/ff2f1a815d1c127ff15e1f87d3201519b267faf3/clients/src/test/java/org/apache/kafka/clients/consumer/ConsumerRecordsTest.java#L88-L103) expose progress separately
from business identity. The [r/apachekafka crash test](https://www.reddit.com/r/apachekafka/comments/1yaqxid/testing_a_kafka_consumer_crash_between_the_db/) raises a useful
objection. A missing committed offset cannot establish whether application
code already acknowledged a record. [Confluent practitioners](https://forum.confluent.io/t/kafka-connect-worker-guarantees/4138) discuss
connector-specific behaviour. [Richardson's example](https://microservices.io/post/microservices/patterns/2020/10/16/idempotent-consumer.html) stores processed
identity together with the business effect.

**Retained with limits.** Our worker emitted no ACK on interruption and the
database preserved one immutable posting. The ACK is process output. A real
source comparison must observe the acknowledgement call, committed position
per partition and destination independently. Include a skipped earlier event
and a changed payload under the same key. A unique key alone misses the latter.

## 6. Product experience

[Original question](product-experience.md) · Can finance keep using the last approved report?

Dagster provides a [check result with metadata and severity](https://github.com/dagster-io/dagster/blob/23a6e44cd7c661708ba69044b86fc8af59edff3a/python_modules/dagster/dagster/_core/definitions/asset_checks/asset_check_result.py#L29-L57)
and [tests for invalid input](https://github.com/dagster-io/dagster/blob/23a6e44cd7c661708ba69044b86fc8af59edff3a/examples/data-quality-patterns/tests/test_asset_checks.py#L43-L79). [PR 32194](https://github.com/dagster-io/dagster/pull/32194)
addresses a specific combination of a blocking check and an optional upstream
output. It does not establish that every integration blocks publication.

[Data engineers on Reddit](https://www.reddit.com/r/dataengineering/comments/zqd0lp/building_a_data_quality_solution_for_devs_and/) describe how business users participate.
A [dbt forum question](https://discourse.getdbt.com/t/best-practices-for-data-quality-checks-in-dbt-for-data-processing-pipeline/13945) asks how to continue with valid records.
[Dremio's branch example](https://www.dremio.com/blog/streamlining-data-quality-in-apache-iceberg-with-write-audit-publish-branching/) instead shows a way to check staged data
before exposing it. These suit different requirements.

**Decision for the comparison.** Keep the report owner's all-or-nothing day
as one case. Add an owner who explicitly permits partial results with a
visible rejected count. Ask which publication units the existing platform
already supports. Neither a passed check nor an isolated staging branch
proves what a separate dashboard displays. This remains a design exercise.

## 7. Historical corrections

[Original question](field-evidence.md) · What needs rebuilding when a rule changes?

Airflow's [dry run](https://github.com/apache/airflow/blob/cd17ebda489c18a07a1eea3f5da12b1d079d21d9/airflow-core/src/airflow/models/backfill.py#L369-L398) checks a schedule and parameters.
[Reprocessing tests](https://github.com/apache/airflow/blob/cd17ebda489c18a07a1eea3f5da12b1d079d21d9/airflow-core/tests/unit/models/test_backfill.py#L595-L621) and [PR 79225](https://github.com/apache/airflow/pull/79225)
distinguish eligible runs and invalid requests. Eligibility does not determine
which business definition applies to old data.

A [practitioner describing analyst adjustments](https://www.reddit.com/r/dataengineering/comments/1lg6kub) raises the possibility
that historical corrections feed back into the pipeline. The [dbt forum](https://discourse.getdbt.com/t/understanding-idempotent-data-transformations/518)
explains replaying transformations. [Contentsquare's engineering account](https://engineering.contentsquare.com/2023/engineering-a-reliable-data-backfill-solution/)
describes validating historical work in a separate environment.

**Refinement.** For the two Wikimedia cases, separate deploying a new rule
from deciding its retrospective scope. Ask for the rule version, authorised
dates and which corrections must survive recomputation. Compare the rebuilt
outputs with preserved examples before replacing them. Neither the external
cases nor the scheduler code give an estimate of labour saved.

## 8. Partition preview

[Original question](correction-preview.md) · Which hours must be read?

Dagster's [daily and hourly tests](https://github.com/dagster-io/dagster/blob/23a6e44cd7c661708ba69044b86fc8af59edff3a/python_modules/dagster/dagster_tests/asset_defs_tests/partition_mapping_tests/test_time_window_partition_mapping.py#L96-L120) and [clock change
tests](https://github.com/dagster-io/dagster/blob/23a6e44cd7c661708ba69044b86fc8af59edff3a/python_modules/dagster/dagster_tests/asset_defs_tests/partition_mapping_tests/test_time_window_partition_mapping.py#L888-L940) suggested a boundary beyond the earlier
[start-date issue](https://github.com/dagster-io/dagster/issues/14856).
A [Reddit backfill comparison](https://www.reddit.com/r/dataengineering/comments/1y25hkm/overhead_of_partitioned_backfills_dagster_vs/) focuses on scheduling overhead,
a [Stack Overflow question](https://stackoverflow.com/questions/78723398/dagster-having-a-daily-partitioned-asset-depend-on-the-previous-partition/78727644) on previous periods, and [Dagster's
article](https://dagster.io/blog/partitioned-data-pipelines) on how partition dependencies work. We did not adopt the
reported performance figures.

**New check.** The UTC correction still needed 47 distinct hours for 24
rolling outputs. For Europe/Berlin, Dagster 1.13.35 returned 23 hourly keys
on 29 March 2026 and 25 on 25 October. The local 02:00 hour occurred zero
and two times respectively. Ask the owner for the calendar and zone. Reuse
the scheduler's mapping when it matches them. The test did not change the
UTC finance contract or run a backfill.

## 9. Consumer readback

[Original question](consumer-readback.md) · Which copy did the consumer query?

PostgreSQL's [refresh implementation](https://github.com/postgres/postgres/blob/6eaeecdaa7fe484f2a85b7f2eaf240b3e4b19cd1/src/backend/commands/matview.c#L323-L357) and [nested
view regression test](https://github.com/postgres/postgres/blob/6eaeecdaa7fe484f2a85b7f2eaf240b3e4b19cd1/src/test/regress/sql/matview.sql#L59-L84) distinguish refreshing a view from
refreshing a dependent copy. [DBA Stack Exchange](https://dba.stackexchange.com/questions/139741/postgres-how-to-log-materialized-view-refresh) discusses recording
a refresh. The [Crunchy Data article](https://www.crunchydata.com/blog/indexing-materialized-views-in-postgres) describes indexing and refresh
options. An [r/PostgreSQL thread](https://www.reddit.com/r/PostgreSQL/comments/1pbbv80/how_do_you_automate_refreshing_of_materialized/)
discusses scheduling, triggers and application-managed refresh. These options
address when to refresh. We tested which result actually changed.

**New check.** In PostgreSQL 18.7 we created a second materialized view
over the saved report. After two permitted parent refreshes, the parent
showed s18 and 1000 cents. The finance login still read s16 and 900 cents
from the downstream copy. The harness left that copy unchanged. Permission
to refresh a parent does not authorise a cascade.

## 10. Dashboard

[Original question](dashboard.md) · What identifies the result a person sees?

Streamlit's [SQL query source](https://github.com/streamlit/streamlit/blob/8726ddc00515e26bd35f4aff904596747ac3f4be/lib/streamlit/connections/sql_connection.py#L317-L359) and [connection test](https://github.com/streamlit/streamlit/blob/8726ddc00515e26bd35f4aff904596747ac3f4be/lib/tests/streamlit/connections/sql_connection_test.py#L358-L393)
show connection-specific caching. Superset's [filter isolation test](https://github.com/apache/superset/blob/af373afee2993ac4fb8e82eb40a6b4168fdd9afa/tests/unit_tests/common/test_query_context_processor.py#L269-L321)
and [PR 47102](https://github.com/apache/superset/pull/47102) distinguish
equivalent filter orders from differences in access scope.

The [Power BI question](https://www.reddit.com/r/PowerBI/comments/pcmq35) concerns a dashboard staying current.
A [Streamlit user](https://discuss.streamlit.io/t/database-updates/49371) describes frequent database changes and [Preset's
blog](https://preset.io/blog/the-data-engineers-guide-to-lightning-fast-apache-superset-dashboards/) discusses why teams cache expensive queries.

**Narrowed.** Our rerun reproduced stale Sale A after refreshing Net.
Version and filter worked for immutable snapshots within a single fixture
directory. Before reusing this result, identify the connection, permitted
audience, filter and visible snapshot. We did not test multiple principals,
a real BI server or a browser. We have no evidence for a global cache purge.

## 11. Acceptance

[Original question](acceptance.md) · How do we know two results agree?

dbt-utils uses [two directional differences](https://github.com/dbt-labs/dbt-utils/blob/f8d1f7c4198562477573c7017bc7818923dd1dd9/macros/generic_tests/equality.sql#L128-L166)
and offers [grouped counts](https://github.com/dbt-labs/dbt-utils/blob/f8d1f7c4198562477573c7017bc7818923dd1dd9/macros/generic_tests/cardinality_equality.sql#L9-L40) with
[integration examples](https://github.com/dbt-labs/dbt-utils/blob/f8d1f7c4198562477573c7017bc7818923dd1dd9/integration_tests/models/generic_tests/schema.yml#L104-L114). [PR 35](https://github.com/dbt-labs/dbt-utils/pull/35)
introduced the separate cardinality check. [Data engineers on Reddit](https://www.reddit.com/r/dataengineering/comments/18jkmrf/dataops_how_do_you_do_your_continious_testing/)
describe a mix of tests. A [fixed-input dbt discussion](https://discourse.getdbt.com/t/testing-with-fixed-data-set/564) suggests
comparing expected outputs and the [audit helper article](https://docs.getdbt.com/blog/audit-helper-for-migration) discusses
comparisons during migration.

**New check.** We duplicated a whole report row in a PostgreSQL query.
Plain EXCEPT in both directions found zero differences. EXCEPT ALL found
one extra row. We ran the SQL operators directly, not the dbt macros.
If duplicates matter, require multiplicity or a uniqueness check alongside
value comparison. The two readers still consume the same three approved
examples. A shared expectation can itself be wrong.

## Reproduction

Run from the root with JDK 21, Scala CLI, PostgreSQL 18 tools, Bash and uv.
The first run downloads dependencies. The [library experiment](comparisons/Mapping.scala)
is separate from the existing dependency-free Scala fixtures. It uses
Scala 3.10.1, Circe 0.14.17 and Chimney 2.1.3.

```sh
scala-cli run research/comparisons/Mapping.scala --server=false --workspace target/research/mapping
bash research/harnesses/check.sh --postgres
uv run --no-project --python 3.13 --with dagster==1.13.35 python research/harnesses/preview.py
uv run --no-project --python 3.13 --with streamlit==1.69.0 python research/harnesses/dashboard.py
```

All four commands passed. Some assertions deliberately reproduce undesired
behaviour. The [worked example](field-evidence.md#worked-example-for-the-sales-report)
is an independent calendar calculation. No public incident was replayed on a
production system.

To repeat source inspection, take the repository, commit and path from a
file link. For example, compare the code, discussion and tests for a rename.

```sh
gh search prs rename --repo scalalandio/chimney --match title --merged
gh pr view 914 --repo scalalandio/chimney --comments
gh api repos/scalalandio/chimney/pulls/914/files --jq '.[].filename'
```

**Next product decision.** Give an engineer a correction with an unchanged
total, one stale downstream result and an explicit release policy. Observe
how they answer which result is safe, how many systems they inspect and who
authorises a correction. Compare existing tooling and a small contract
extension before committing to a framework. No architecture decision follows
from this review alone.
