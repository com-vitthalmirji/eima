"""Read Mozilla's pinned expected rows and test what each comparison can see."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from subprocess import check_output

import yaml

BASE = "eaf2596874cef22a35f0bffe81ab41f9f7482699"
DONE = "23d5656907bf3b8140ac160cddd0da903e6332fe"
TABLE = "sql/moz-fx-data-shared-prod/search_derived/search_revenue_levers_daily_glean_v1"
KEY = "submission_date partner device normalized_os source country".split()
COUNTS = """sap tagged_sap tagged_follow_on search_with_ads ad_click organic
            ad_click_organic search_with_ads_organic monetizable_sap
            search_with_ads_serp ad_click_serp""".split()


def fetch(ref, path):
    url = f"repos/mozilla/bigquery-etl/contents/{path}?ref={ref}"
    return check_output(["gh", "api", url, "-H", "Accept: application/vnd.github.raw+json"], text=True)


def read(ref, path):
    return yaml.safe_load(fetch(ref, f"{TABLE}/{path}"))


def totals(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    # Omitted fields represent NULL. Preserve all-NULL sums, including mobile SERP.
    def summed(group, name):
        values = [r[name] for r in group if r.get(name) is not None]
        return sum(values) if values else None
    return {key: tuple(summed(group, m) for m in COUNTS) for key, group in groups.items()}


def checks(old, expected, actual):
    def records(rows):
        return Counter(tuple(sorted(r.items())) for r in rows)
    return (
        totals(old, []) == totals(actual, []),
        totals(old, KEY) == totals(actual, KEY),
        all((r["device"] == "desktop") == (r.get("partner_code") is not None) for r in actual),
        records(expected) == records(actual),
    )


def main():
    before, after = [read(ref, "tests/test_levers.yaml") for ref in (BASE, DONE)]
    assert before["sources"] == after["sources"] and before["parameters"] == after["parameters"]
    old, new = before["expect"], after["expect"]
    assert (len(old), len(new), len(totals(new, KEY))) == (13, 22, 13)
    entry = read(DONE, "backfill.yaml")[date(2026, 12, 9)]
    offset = read(DONE, "metadata.yaml")["scheduling"]["partition_offset"]
    assert offset == "-1d" and entry["ignore_partition_offset"] is False
    start, end = [entry[k] - timedelta(days=1) for k in ("start_date", "end_date")]
    assert (end - start).days + 1 == 586
    print(start, end, "586 expected dates, 13 -> 22 rows, 11 counters")

    def test(name, rows, expected):
        result = checks(old, new, rows)
        print(name, result)
        assert result == expected

    test("unchanged", new, (True, True, True, True))
    test("move one SAP between groups", new[:-2] + [
        dict(new[-2], sap=new[-2]["sap"] - 1), dict(new[-1], sap=new[-1]["sap"] + 1)
    ], (True, False, True, False))
    test("code on last mobile row", new[:-1] + [dict(new[-1], partner_code="unexpected")],
         (True, True, False, False))
    a, b = new[:2]
    test("swap two desktop codes", [
        dict(a, partner_code=b["partner_code"]), dict(b, partner_code=a["partner_code"]), *new[2:]
    ], (True, True, True, False))


if __name__ == "__main__":
    main()
