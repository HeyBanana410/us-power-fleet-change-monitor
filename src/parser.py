"""Read and normalize EIA-860M inventory sheets."""
import math
import re
from datetime import date, datetime
from io import BytesIO

import xlrd
from openpyxl import load_workbook

from .eia_client import Release

SOURCE_NOTE = (
    "Source: U.S. Energy Information Administration, Form EIA-860M. "
    "Monthly inventory and capacity estimates are preliminary and subject to revision."
)
SHEETS = ("Operating", "Planned", "Retired", "Operating_PR", "Planned_PR", "Retired_PR")


def _text(value):
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = " ".join(str(value).split())
    return text or None


def _header(value):
    return re.sub(r"[^a-z0-9]+", " ", (_text(value) or "").lower()).strip()


def _number(value):
    try:
        number = float((_text(value) or "").replace(",", ""))
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _date(get, *prefixes):
    for prefix in prefixes:
        value = get(f"{prefix} date")
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        if match := re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", _text(value) or ""):
            year, month, day = match.groups()
            try:
                iso = date(int(year), int(month), int(day or 1)).isoformat()
            except ValueError:
                continue
            return iso if day else iso[:7]
        year, month = _number(get(f"{prefix} year")), _number(get(f"{prefix} month"))
        if year and year.is_integer() and 1 <= year <= 9999:
            if month and month.is_integer() and 1 <= month <= 12:
                return f"{int(year):04d}-{int(month):02d}"
            if month is None or month == 0:
                return f"{int(year):04d}"
    return None


def _read_sheet(rows, sheet, release):
    for row in rows:
        columns = {_header(value): index for index, value in enumerate(row) if _text(value)}
        if {"plant id", "generator id"} <= columns.keys():
            break
    else:
        raise ValueError(f"No Plant ID / Generator ID header in {sheet} ({release.month}).")

    category = sheet.split("_")[0].lower()
    for row in rows:
        def get(*names):
            for name in names:
                index = columns.get(name)
                if index is not None and index < len(row) and _text(row[index]) is not None:
                    return row[index]
            return None

        plant = _text(get("plant id"))
        generator = _text(get("generator id"))
        if not plant or not re.fullmatch(r"[0-9]+", plant) or not generator:
            continue
        state = _text(get("plant state", "state"))
        yield {
            "generator_uid": f"{int(plant)}:{generator}",
            "plant_name": _text(get("plant name")),
            "entity_name": _text(get("entity name", "operator name", "utility name")),
            "entity_id": _text(get("entity id", "operator id", "utility id")),
            "state": state.upper() if state else None,
            "technology": _text(get("technology")),
            "fuel_type": _text(get("energy source code", "energy source 1", "fuel type", "energy source")),
            "nameplate_capacity_mw": _number(get("nameplate capacity mw", "nameplate capacity")),
            "net_summer_capacity_mw": _number(get("net summer capacity mw", "net summer capacity")),
            "status": _text(get("status", "generator status")) or category,
            "planned_operation_date": _date(get, "planned operation", "planned operating"),
            "retirement_date": _date(get, "retirement", "planned retirement"),
            "source_month": release.month,
            "is_preliminary": True,
            "source_note": SOURCE_NOTE,
            "source_url": release.source,
            "inventory_category": category,
        }


def _records(names, rows_for, release):
    sheet_names = {name.strip().casefold(): name for name in names}
    missing = {"operating", "planned"} - sheet_names.keys()
    if missing:
        raise ValueError(f"Missing inventory sheets for {release.month}: {', '.join(sorted(missing))}")
    records = {}
    for sheet in SHEETS:
        if name := sheet_names.get(sheet.casefold()):
            for record in _read_sheet(iter(rows_for(name)), sheet, release):
                uid = record["generator_uid"]
                prior = records.get(uid)
                if prior is None or (
                    prior["inventory_category"] == "retired" and record["inventory_category"] != "retired"
                ):
                    records[uid] = record
    return records


def parse_workbook(content: bytes, release: Release) -> dict[str, dict]:
    if content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
        book = xlrd.open_workbook(file_contents=content, on_demand=True)

        def rows_for(name):
            sheet = book.sheet_by_name(name)
            for row in sheet.get_rows():
                yield [
                    xlrd.xldate_as_datetime(cell.value, book.datemode)
                    if cell.ctype == xlrd.XL_CELL_DATE else cell.value
                    for cell in row
                ]

        try:
            return _records(book.sheet_names(), rows_for, release)
        finally:
            book.release_resources()

    book = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        return _records(book.sheetnames, lambda name: book[name].values, release)
    finally:
        book.close()
