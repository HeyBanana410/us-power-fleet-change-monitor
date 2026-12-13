"""Classify and filter changes between released inventory snapshots."""
import hashlib
import math
import re

from .eia_client import Release

CHANGE_TYPES = ("new_planned", "new_operating", "modified", "retired")
COMPARED_FIELDS = (
    "plant_name", "entity_name", "entity_id", "state", "technology", "fuel_type",
    "nameplate_capacity_mw", "net_summer_capacity_mw", "status",
    "planned_operation_date", "retirement_date", "inventory_category",
)


def _retired(record):
    status = record["status"].casefold()
    return record["inventory_category"] == "retired" or bool(
        re.match(r"^(?:\(?re\)?(?:\s|$|:)|retired\b|decommissioned\b)", status)
    )


def compare_snapshots(previous, current, previous_release: Release, current_release: Release):
    for uid in sorted(previous.keys() | current.keys()):
        old, new = previous.get(uid), current.get(uid)
        retirement_reason = None
        changed_fields = {}
        if new is None:
            if _retired(old):
                continue
            change_type = "retired"
            retirement_reason = "removed_from_inventory"
        elif _retired(new):
            if old is None or _retired(old):
                continue
            change_type = "retired"
            retirement_reason = "reported_retired"
        elif old is None:
            change_type = f"new_{new['inventory_category']}"
        else:
            change_type = "modified"
        if old is not None and new is not None:
            changed_fields = {
                field: {"old": old[field], "new": new[field]}
                for field in COMPARED_FIELDS if old[field] != new[field]
            }
        if change_type == "modified" and not changed_fields:
            continue
        digest = hashlib.sha256(f"{current_release.month}|{change_type}|{uid}".encode()).hexdigest()
        net_capacity_change = _net_capacity_change(old, new, change_type)
        yield {
            **(new or old),
            "record_id": digest,
            "change_type": change_type,
            "verification_status": "inferred" if retirement_reason == "removed_from_inventory" else "reported",
            "changed_fields": changed_fields,
            "retirement_reason": retirement_reason,
            "source_month": current_release.month,
            "source_url": current_release.source,
            "previous_source_month": previous_release.month,
            "previous_source_url": previous_release.source,
            "net_capacity_change_mw": net_capacity_change,
            "capacity_change_pct": _capacity_change_pct(old, net_capacity_change),
            "is_utility_scale": _utility_scale(new or old, net_capacity_change),
        }


def _net_capacity_change(old, new, change_type):
    try:
        if change_type == "retired":
            capacity = (new or old).get("nameplate_capacity_mw")
            return -float(capacity) if capacity is not None else None
        if old is None:
            capacity = new.get("nameplate_capacity_mw")
            return float(capacity) if capacity is not None else None
        if new is None:
            return None
        before, after = old.get("nameplate_capacity_mw"), new.get("nameplate_capacity_mw")
        return float(after) - float(before) if before is not None and after is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def _capacity_change_pct(previous, net_capacity_change):
    """Return the capacity delta as a percent of positive previous capacity."""
    if previous is None or net_capacity_change is None:
        return None
    try:
        prev_capacity = float(previous.get("nameplate_capacity_mw"))
        delta = float(net_capacity_change)
        if not math.isfinite(prev_capacity) or prev_capacity <= 0 or not math.isfinite(delta):
            return None
        return round((delta / prev_capacity) * 100, 2)
    except (TypeError, ValueError, OverflowError):
        return None


def _utility_scale(record, net_change):
    try:
        return abs(float(record.get("nameplate_capacity_mw") or 0)) >= 1.0 or (
            net_change is not None and abs(float(net_change)) >= 1.0
        )
    except (TypeError, ValueError, OverflowError):
        return net_change is not None and abs(net_change) >= 1.0


def _keywords(values):
    return {value.strip().casefold() for value in values if value.strip()}


def filter_changes(changes, options):
    states = _keywords(options.get("states", []))
    technologies = _keywords(options.get("technologies", []))
    types = _keywords(options.get("change_types", []))
    operator = options.get("operator_filter", "").strip().casefold()
    minimum = float(options.get("min_capacity_mw", 1.0))
    for item in changes:
        if states and (item["state"] or "").casefold() not in states:
            continue
        technology = (item["technology"] or "").casefold().replace("batteries", "battery")
        if technologies and not any(keyword.replace("batteries", "battery") in technology for keyword in technologies):
            continue
        if types and item["change_type"] not in types:
            continue
        if operator and operator not in (item["entity_name"] or "").casefold():
            continue
        capacity = item["nameplate_capacity_mw"]
        if capacity is None or capacity < minimum:
            continue
        yield item
