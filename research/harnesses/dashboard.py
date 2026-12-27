"""Read the displayed metrics after an approved correction, without a browser."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from streamlit.testing.v1 import AppTest


def dashboard(directory):
    import json
    from pathlib import Path

    import streamlit as st

    def approved():
        return (Path(directory) / "approved").read_text()

    def read(version, selection):
        payments = json.loads((Path(directory) / version).read_text())
        amount = sum(payments.values()) if selection == "Net" else payments["A"]
        return version, amount

    @st.cache_data(show_spinner=False)
    def by_filter(directory, selection):
        return read(approved(), selection)

    @st.cache_data(show_spinner=False)
    def by_version(directory, version, selection):
        return read(version, selection)

    selection = st.selectbox("Report", ["Net", "Sale A"])
    version = approved()
    st.caption(f"Approved {version}")
    if st.button("Clear selected result"):
        by_filter.clear(directory, selection)
    for label, (snapshot, cents) in [
        ("Filter only", by_filter(directory, selection)),
        ("Uncached", read(version, selection)),
        ("Version and filter", by_version(directory, version, selection)),
    ]:
        st.metric(f"{label} / {snapshot}", f"{cents} cents")


# Expected values stay independent of the app's input files and calculation.
with Path(__file__).with_name("finance.csv").open() as source:
    examples = list(csv.DictReader(source))
assert [row["snapshot"] for row in examples] == ["s16", "s17", "s18"]
assert all(row["day"] == "2026-12-25" for row in examples)
expected = {row["snapshot"]: {"Net": int(row["net_cents"]),
                             "Sale A": int(row["sale_a_cents"])} for row in examples}

with TemporaryDirectory() as temp:
    root = Path(temp)
    for snapshot, payments in [
        ("s16", {"A": 1200, "B": -300}),
        ("s17", {"A": 1200, "B": -200}),
        ("s18", {"A": 1300, "B": -300}),
    ]:
        (root / snapshot).write_text(json.dumps(payments))

    pointer = root / "approved"
    pointer.write_text("s16")
    app = AppTest.from_function(dashboard, args=(temp,)).run()

    def check(selection, approved, cached_version, clear=False, overwritten=False):
        cached = cached_version, expected[cached_version][selection]
        versioned = expected[approved][selection]
        current = 1400 if overwritten else versioned
        app.selectbox[0].select(selection)
        if clear:
            app.button[0].click()
        app.run()
        assert not app.exception, app.exception
        assert app.caption[0].value == f"Approved {approved}"
        observed = [(m.label, m.value) for m in app.metric]
        assert observed == [
            (f"Filter only / {cached[0]}", f"{cached[1]} cents"),
            (f"Uncached / {approved}", f"{current} cents"),
            (f"Version and filter / {approved}", f"{versioned} cents"),
        ], observed
        print(approved, selection, "clear" if clear else "read", cached, current, versioned)

    check("Net", "s16", "s16")
    pointer.write_text("s17")
    check("Net", "s17", "s16")
    check("Net", "s17", "s17", clear=True)
    check("Sale A", "s17", "s17")
    pointer.write_text("s18")
    check("Net", "s18", "s17")
    check("Net", "s18", "s18", clear=True)
    check("Sale A", "s18", "s17")
    check("Sale A", "s18", "s18", clear=True)

    # Deliberately break immutability. Both caches still claim s18.
    (root / "s18").write_text(json.dumps({"A": 1400, "B": -400}))
    check("Sale A", "s18", "s18", overwritten=True)
