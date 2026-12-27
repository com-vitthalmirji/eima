from datetime import datetime, timezone
import dagster as dg

now = datetime(2026, 2, 4, tzinfo=timezone.utc)
hours = dg.HourlyPartitionsDefinition(start_date="2026-01-01-00:00")
days = dg.DailyPartitionsDefinition(start_date="2026-01-01")
changed = hours.subset_with_partition_keys(["2026-01-31-23:00"])

def dependencies(outputs, mapping):
    affected = mapping.get_downstream_partitions_for_partitions(
        changed, hours, outputs, current_time=now)
    result = {}
    for key in affected.get_partition_keys():
        inputs = mapping.get_upstream_mapped_partitions_result_for_partitions(
            outputs.subset_with_partition_keys([key]), outputs, hours, current_time=now)
        assert not inputs.required_but_nonexistent_subset.get_partition_keys()
        result[key] = set(inputs.partitions_subset.get_partition_keys())
    return result

daily = dependencies(days, dg.TimeWindowPartitionMapping())
rolling = dependencies(hours, dg.TimeWindowPartitionMapping(start_offset=-23))
required = set.union(*rolling.values())
print(dg.__version__, sorted(daily), len(rolling), len(required))
print(min(rolling),max(rolling),min(required),max(required))

jan = [f"2026-01-31-{h:02}:00" for h in range(24)]
feb = [f"2026-02-01-{h:02}:00" for h in range(24)]
assert daily == {"2026-01-31": set(jan)}
assert set(rolling) == set(jan[-1:] + feb[:23])
assert required == set(jan + feb[:23])
assert all(rolling[key] == set((jan + feb)[i:i+24])
           for i, key in enumerate(jan[-1:] + feb[:23]))
assert len(dependencies(hours, dg.TimeWindowPartitionMapping())) == 1

# Dagster issue 14856 motivates a later start for the rolling report.
later = dg.HourlyPartitionsDefinition(start_date="2026-01-31-23:00")
assert dependencies(later, dg.TimeWindowPartitionMapping(start_offset=-23)) == rolling

# Fixture evidence from an independent inventory, not from Dagster.
needs = daily | rolling
expected = {k: "corrected" if k == jan[23] else "original" for k in required}

def blocked(observed):
    if observed is None:
        return set(needs)
    return {out for out, keys in needs.items()
            if any(observed.get(k) != expected[k] for k in keys)}

missing = {k: v for k, v in expected.items() if k != jan[0]}
stale = dict(expected)
stale[jan[23]] = "original"
assert not blocked(expected)
assert blocked(missing) == {"2026-01-31", jan[23]}
assert blocked(stale) == blocked(None) == set(needs)

for case, inventory in [("complete", expected), ("missing", missing),
                        ("stale", stale), ("unknown", None)]:
    failures = blocked(inventory)
    independent = len(needs) - len(failures)
    together = 0 if failures else len(needs)
    print(case, "eligible separately", independent, "eligible together", together)

# Compare explicit release groups with the two direct policy calculations.
def eligible(groups, observed):
    failures = blocked(observed)
    return {out for group in groups if group.isdisjoint(failures) for out in group}

separate = [{key} for key in needs]
joint = [set(needs)]
for inventory in (expected, missing, stale, None):
    assert eligible(separate, inventory) == set(needs) - blocked(inventory)
    assert eligible(joint, inventory) == (set() if blocked(inventory) else set(needs))

# A local reporting day need not have the same duration as a rolling 24 hours.
zone = "Europe/Berlin"
local_hours = dg.HourlyPartitionsDefinition("2026-01-01-00:00", timezone=zone)
local_days = dg.DailyPartitionsDefinition("2026-01-01", timezone=zone)
for day, size in [("2026-03-29", 23), ("2026-10-25", 25)]:
    result = dg.TimeWindowPartitionMapping().get_upstream_mapped_partitions_result_for_partitions(
        local_days.subset_with_partition_keys([day]), local_days, local_hours,
        current_time=datetime(2026, 11, 1, tzinfo=timezone.utc))
    keys = set(result.partitions_subset.get_partition_keys())
    assert len(keys) == size and all(k.startswith(day) for k in keys)
    assert sum(k.startswith(day + "-02:00") for k in keys) == size - 23
    print(zone, day, len(keys), "distinct hourly inputs")
