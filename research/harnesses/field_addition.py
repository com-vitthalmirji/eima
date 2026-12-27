"""Replay Mozilla PR 9513 on local events. No production reads or writes."""
import duckdb
import sqlglot
import yaml

from negative_counts import check_line, negative
from partner_split import fetch

TABLE = ("sql/moz-fx-data-shared-prod/firefox_desktop_derived/"
         "urlbar_events_daily_engagement_by_product_result_type_v1")
BASE = "e21fe320947918d4b839a439267009a1123f3d59"
DRAFT = "0c0159476a20d0ee2247851bf346fa9a6f47ebd8"
MERGED = "80d6aaefd37703c391fca26b12f64eafb2bf63c5"
SOURCE = "`moz-fx-data-shared-prod.firefox_desktop.urlbar_events`"
DAY = "2026-06-04"
# Reviewed roles for this change. Existing counts stay in the original query.
COUNTS = ("urlbar_bounces", "urlbar_disables", "urlbar_abandonments")
SAMPLE = "sample_id"


def local_query(ref):
    sql = fetch(ref, f"{TABLE}/query.sql")
    assert sql.count(SOURCE) == 1
    return sqlglot.parse_one(sql.replace(SOURCE, "events"), read="bigquery").sql("duckdb")


def schema(ref):
    fields = yaml.safe_load(fetch(ref, f"{TABLE}/schema.yaml"))["fields"]
    return {f["name"]: f["type"] for f in fields}


def events(db):
    # A bounce appears twice for one product and once for another.
    db.execute("""
        CREATE TABLE events AS SELECT
          DATE '2026-06-04' AS submission_date, 'c' AS legacy_telemetry_client_id,
          'g' AS profile_group_id, NULL AS experiments, event_id, 'engaged' AS event_action,
          'release' AS normalized_channel, 'US' AS normalized_country_code,
          true AS pref_fx_suggestions, true AS pref_sponsored_suggestions,
          true AS is_terminal, 'a' AS product_selected_result, 36 AS sample_id,
          exit_type, list_transform(products, p -> {'product_result_type': p}) AS results
        FROM (VALUES (1, 'bounce', ['a','a','b']), (2, 'disable', ['a']),
                     (3, 'abandonment', ['a'])) t(event_id, exit_type, products)
    """)


def run(db, sql):
    result = db.execute(sql, {"submission_date": DAY})
    names = [col[0] for col in result.description]
    rows = [dict(zip(names, row)) for row in result.fetchall()]
    assert len(rows) == 2 and len(names) == len(set(names))
    return {r["product_result_type"]: r for r in rows}


def main():
    before, draft, merged = map(schema, (BASE, DRAFT, MERGED))
    with duckdb.connect(config={"enable_external_access": False}) as db:
        events(db)
        old, first, final = [run(db, local_query(ref)) for ref in (BASE, DRAFT, MERGED)]
    assert before == draft and first == final
    assert (len(before), len(merged)) == (12, 16)
    added = set(final["a"]) - set(old["a"])
    assert set(old["a"]) == set(before) and set(final["a"]) == set(merged)
    assert added == set(first["a"]) - set(draft) == {*COUNTS, SAMPLE}
    # The previous schema-only approach sees no change in the draft.
    assert not (set(draft) - set(before))
    assert added == set(merged) - set(before)
    assert all(merged[name] == "INTEGER" for name in added)
    assert {k: {n: r[n] for n in before} for k, r in final.items()} == old
    print("Missing top-level names at base, draft, merge: 0, 4, 0")

    assert tuple(final["a"][n] for n in COUNTS) == (1, 1, 1)
    assert tuple(final["b"][n] for n in COUNTS) == (1, 0, 0)
    assert sum(r["urlbar_bounces"] for r in final.values()) == 2
    print("One bounce, two product groups. Summing groups double-counts the event.")

    # Compare an unchanged check, a shared list and the owner's sampling range.
    previous = [name for name, kind in before.items() if kind == "INTEGER"]
    updated = [*previous, *COUNTS]
    assert set(previous) == {"urlbar_clicks", "urlbar_impressions", "urlbar_annoyances"}
    assert SAMPLE not in check_line(updated)
    # A reviewed classification can check the projected names before YAML changes.
    assert set(first["a"]) - set(before) - {*COUNTS[:-1], SAMPLE} == {COUNTS[-1]}
    # Independent inline list as a control for the shared roles.
    inline = [*previous, "urlbar_bounces", "urlbar_disables", "urlbar_abandonments"]
    assert check_line(inline) == check_line(updated)
    for name in COUNTS:
        bad = {**final["a"], name: -1}
        assert negative(bad, previous) == []
        assert negative(bad, inline) == negative(bad, updated) == [name]
    bad = {**final["a"], SAMPLE: 100}
    assert not negative(bad, [*updated, SAMPLE])

    def valid_sample(value):
        return value is None or 0 <= value <= 99

    assert all(valid_sample(n) for n in (None, 0, 36, 99))
    assert not valid_sample(-1) and not valid_sample(bad[SAMPLE])
    print("Old list missed 3 negatives. Updated list caught 3. Lower bound missed sample 100.")
    print(check_line(updated))


if __name__ == "__main__":
    main()
