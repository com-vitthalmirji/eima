"""Replay one counter fixture and compare a generated check with the merged SQL."""
import json

import yaml

from partner_split import COUNTS, TABLE, fetch, read

FIX = "45d29a8bbd3434be7a9a16d64a8746dfc9ab6b7b"
CLIENTS = TABLE.rsplit("/", 1)[0] + "/search_clients_daily_glean_v1"


def keep(value):
    return value is None or value >= 0


def check_case_four(fixture):
    ping, = fixture["sources"]["moz-fx-data-shared-prod.firefox_desktop_stable.metrics_v1"]
    counters = ping["metrics"]["labeled_counter"]
    entries = [(family, entry["key"], entry["value"])
               for family in ("content", "withads", "adclicks")
               for entry in counters[f"browser_search_{family}_contextmenu"]]
    kept = {(family, key): n for family, key, n in entries if keep(n)}
    assert len(entries) == 8 and len(kept) == 4
    expected, = [r for r in fixture["expect"] if r["source"] == "contextmenu"]
    codes = {key.split(":")[-1] for family, key in kept if family == "content"}
    assert codes == {expected["partner_code"]} == {"codeD"}
    # Only one surviving code in this case. No ranking or ad allocation simulated.
    for family, label, column in (
        ("content", "tagged", "searches_tagged_non_follow_on"),
        ("content", "tagged-follow-on", "searches_tagged_follow_on"),
        ("content", "organic", "searches_organic"),
        ("withads", "tagged", "searches_with_ads_tagged"),
        ("withads", "organic", "searches_with_ads_organic"),
        ("adclicks", "tagged", "ad_clicks_tagged"),
        ("adclicks", "organic", "ad_clicks_organic"),
    ):
        key = "engine4:" + label + (":codeD" if family == "content" else "")
        assert kept.get((family, key), 0) == expected[f"legacy_{column}_sum"]
    print("8 entries, 4 rejected, codeD alone, 7 expected values matched")


def check_line(names):
    return '{{ in_range(' + json.dumps(names) + ', 0, none, "submission_date = @submission_date") }}'


def unreviewed(integers, signed=()):
    return set(integers) ^ (set(COUNTS) | set(signed))


def negative(row, names=COUNTS):
    return [name for name in names if row[name] is not None and row[name] < 0]


def main():
    check_case_four(yaml.safe_load(fetch(FIX, f"{CLIENTS}/tests/test_legacy_labels.yaml")))
    assert keep(None) and keep(0) and not keep(-1)
    sql = fetch(FIX, f"{TABLE}/checks.sql")
    assert check_line(COUNTS) in sql.splitlines()
    fields = read(FIX, "schema.yaml")["fields"]
    integers = [f["name"] for f in fields if f["type"] == "INTEGER"]
    assert not unreviewed(integers)
    print("Merged range call reproduced from the 11 reconciliation fields")

    row = dict.fromkeys(COUNTS, 0)
    for name in COUNTS:
        assert negative({**row, name: -1}) == [name]
    assert not negative({**row, "ad_click_serp": None})
    assert not negative({**row, "sap": sum([8, -1])})
    assert sum(filter(keep, [8, -1])) == 8
    # A model edit alone cannot determine what a new integer represents.
    for extra in ("signed_adjustment", "new_count"):
        changed = integers + [extra]
        probe = {**row, extra: -1}
        assert negative(probe, changed) == [extra]
        assert not negative(probe)
        assert unreviewed(changed) == {extra}
    assert not unreviewed(integers + ["signed_adjustment"], signed=["signed_adjustment"])
    assert unreviewed(integers[:-1]) == {integers[-1]}
    print("11 negative probes caught. Masked input and undeclared count escaped.")
    print("Schema comparison flagged both additions and a missing counter for review.")


if __name__ == "__main__":
    main()
