from __future__ import annotations

import json
import math
import os
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Any, Literal, overload

SCHEMA_VERSION = 1

VALID_WEIGHTS = (
    "lace",
    "fingering",
    "sport",
    "dk",
    "worsted",
    "aran",
    "bulky",
    "super-bulky",
)

WEIGHT_ALIASES = {
    "lace": "lace",
    "light fingering": "lace",
    "cobweb": "lace",
    "fingering": "fingering",
    "sock": "fingering",
    "4ply": "fingering",
    "4 ply": "fingering",
    "4-ply": "fingering",
    "sport": "sport",
    "5ply": "sport",
    "5 ply": "sport",
    "5-ply": "sport",
    "dk": "dk",
    "double knit": "dk",
    "double knitting": "dk",
    "8ply": "dk",
    "8 ply": "dk",
    "8-ply": "dk",
    "light worsted": "dk",
    "worsted": "worsted",
    "10ply": "worsted",
    "10 ply": "worsted",
    "10-ply": "worsted",
    "afghan": "worsted",
    "medium": "worsted",
    "aran": "aran",
    "heavy worsted": "aran",
    "12ply": "aran",
    "12 ply": "aran",
    "12-ply": "aran",
    "bulky": "bulky",
    "chunky": "bulky",
    "craft": "bulky",
    "12-14 ply": "bulky",
    "super bulky": "super-bulky",
    "super-bulky": "super-bulky",
    "superbulky": "super-bulky",
    "roving": "super-bulky",
    "jumbo": "super-bulky",
}

VALID_PROJECT_STATUSES = ("planned", "in_progress", "finished", "frogged")

PROJECT_STATUS_ALIASES = {
    "planned": "planned",
    "planning": "planned",
    "queued": "planned",
    "queue": "planned",
    "in progress": "in_progress",
    "in-progress": "in_progress",
    "in_progress": "in_progress",
    "wip": "in_progress",
    "active": "in_progress",
    "finished": "finished",
    "done": "finished",
    "complete": "finished",
    "completed": "finished",
    "frogged": "frogged",
    "ripped": "frogged",
}

VALID_NEEDLE_TYPES = (
    "circular",
    "straight",
    "double-pointed",
    "interchangeable",
    "crochet-hook",
    "other",
)

NEEDLE_TYPE_ALIASES = {
    "circular": "circular",
    "circulars": "circular",
    "circ": "circular",
    "straight": "straight",
    "straights": "straight",
    "single point": "straight",
    "single-point": "straight",
    "double pointed": "double-pointed",
    "double-pointed": "double-pointed",
    "dpn": "double-pointed",
    "dpns": "double-pointed",
    "interchangeable": "interchangeable",
    "interchangeables": "interchangeable",
    "crochet hook": "crochet-hook",
    "crochet-hook": "crochet-hook",
    "crochet": "crochet-hook",
    "hook": "crochet-hook",
    "other": "other",
}


class StashError(ValueError):
    pass


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def default_path() -> Path:
    configured = os.environ.get("YARN_STASH_FILE")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".yarn-stash" / "stash.json"


def _compact_number(value: float) -> int | float:
    rounded = round(float(value), 3)
    if rounded.is_integer():
        return int(rounded)
    return rounded


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _clean_text(
    value: Any, field: str, *, required: bool = False, default: str = ""
) -> str:
    if value is None:
        value = default
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise StashError(f"{field} must be text")
    text = str(value).strip()
    if required and not text:
        raise StashError(f"{field} is required")
    return text


@overload
def _clean_number(
    value: Any,
    field: str,
    *,
    minimum: float | None = None,
    allow_none: Literal[False] = False,
) -> int | float: ...


@overload
def _clean_number(
    value: Any,
    field: str,
    *,
    minimum: float | None = None,
    allow_none: Literal[True],
) -> int | float | None: ...


def _clean_number(
    value: Any,
    field: str,
    *,
    minimum: float | None = None,
    allow_none: bool = False,
) -> int | float | None:
    if allow_none and _is_blank(value):
        return None
    if value is None:
        raise StashError(f"{field} is required")
    if isinstance(value, bool):
        raise StashError(f"{field} must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise StashError(f"{field} must be a number") from exc
    if not math.isfinite(number):
        raise StashError(f"{field} must be a finite number")
    if minimum is not None and number < minimum:
        raise StashError(f"{field} must be at least {minimum}")
    return _compact_number(number)


def _clean_integer(value: Any, field: str, *, minimum: int = 1) -> int:
    if isinstance(value, bool):
        raise StashError(f"{field} must be a whole number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise StashError(f"{field} must be a whole number") from exc
    if not math.isfinite(number) or not number.is_integer():
        raise StashError(f"{field} must be a whole number")
    integer = int(number)
    if integer < minimum:
        raise StashError(f"{field} must be at least {minimum}")
    return integer


def _normalize_lookup(
    value: Any, field: str, aliases: dict[str, str], valid: tuple[str, ...]
) -> str:
    text = _clean_text(value, field, required=True).lower().replace("_", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if text.endswith(" weight"):
        text = text[: -len(" weight")].strip()
    if text in aliases:
        return aliases[text]
    if text in valid:
        return text
    raise StashError(f"Unsupported {field} '{value}'. Use one of: {', '.join(valid)}")


def normalize_weight(value: Any) -> str:
    return _normalize_lookup(value, "yarn weight", WEIGHT_ALIASES, VALID_WEIGHTS)


def normalize_status(value: Any) -> str:
    return _normalize_lookup(
        value, "project status", PROJECT_STATUS_ALIASES, VALID_PROJECT_STATUSES
    )


def normalize_needle_type(value: Any) -> str:
    return _normalize_lookup(
        value, "needle type", NEEDLE_TYPE_ALIASES, VALID_NEEDLE_TYPES
    )


def _empty_store() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "yarn": [], "projects": [], "needles": []}


_ID_PATTERNS = {
    "yarn": re.compile(r"^yarn_[0-9a-f]{10}$"),
    "project": re.compile(r"^project_[0-9a-f]{10}$"),
    "needle": re.compile(r"^needle_[0-9a-f]{10}$"),
}

_TIMESTAMP_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$",
    re.IGNORECASE,
)

_YARN_FIELDS = (
    "id",
    "name",
    "brand",
    "weight",
    "color",
    "dye_lot",
    "yardage_per_skein",
    "skeins",
    "grams_per_skein",
    "fiber",
    "location",
    "notes",
    "added_at",
    "updated_at",
)

_PROJECT_FIELDS = (
    "id",
    "name",
    "pattern",
    "status",
    "yarn_ids",
    "required_yardage",
    "needle_ids",
    "notes",
    "created_at",
    "updated_at",
)

_NEEDLE_FIELDS = (
    "id",
    "size_mm",
    "size_us",
    "type",
    "length_cm",
    "material",
    "quantity",
    "notes",
    "created_at",
)


def _invalid(path: str, message: str) -> StashError:
    return StashError(f"Stash data is invalid at {path}: {message}")


def _validate_keys(record: Any, path: str, fields: tuple[str, ...]) -> None:
    if not isinstance(record, dict):
        raise _invalid(path, "expected an object")
    missing = [field for field in fields if field not in record]
    if missing:
        raise _invalid(path, f"missing field(s): {', '.join(missing)}")
    extra = sorted(set(record) - set(fields))
    if extra:
        raise _invalid(path, f"unexpected field(s): {', '.join(extra)}")


def _validate_string(
    record: dict[str, Any], field: str, path: str, *, allow_empty: bool = False
) -> str:
    value = record[field]
    if not isinstance(value, str):
        raise _invalid(f"{path}.{field}", "must be text")
    if not allow_empty and not value.strip():
        raise _invalid(f"{path}.{field}", "must not be empty")
    return value


def _validate_enum(
    record: dict[str, Any], field: str, path: str, valid: tuple[str, ...]
) -> str:
    value = _validate_string(record, field, path)
    if value not in valid:
        raise _invalid(f"{path}.{field}", f"must be one of: {', '.join(valid)}")
    return value


def _validate_number(
    record: dict[str, Any],
    field: str,
    path: str,
    *,
    minimum: float | None = None,
    exclusive_minimum: float | None = None,
    allow_none: bool = False,
    integer: bool = False,
) -> None:
    value = record[field]
    if value is None:
        if allow_none:
            return
        raise _invalid(f"{path}.{field}", "must be a number")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _invalid(f"{path}.{field}", "must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise _invalid(f"{path}.{field}", "must be a finite number")
    if integer and not number.is_integer():
        raise _invalid(f"{path}.{field}", "must be a whole number")
    if minimum is not None and number < minimum:
        raise _invalid(f"{path}.{field}", f"must be at least {minimum}")
    if exclusive_minimum is not None and number <= exclusive_minimum:
        raise _invalid(f"{path}.{field}", f"must be greater than {exclusive_minimum}")


def _validate_timestamp(record: dict[str, Any], field: str, path: str) -> None:
    value = _validate_string(record, field, path)
    if not _TIMESTAMP_PATTERN.match(value):
        raise _invalid(f"{path}.{field}", "must be an ISO 8601 date-time")


def _validate_id(record: dict[str, Any], field: str, path: str, kind: str) -> str:
    value = _validate_string(record, field, path)
    if not _ID_PATTERNS[kind].match(value):
        raise _invalid(
            f"{path}.{field}",
            f"must match {kind}_ followed by 10 lowercase hex characters",
        )
    return value


def _validate_id_list(record: dict[str, Any], field: str, path: str, kind: str) -> None:
    value = record[field]
    if not isinstance(value, list):
        raise _invalid(f"{path}.{field}", "must be a list of ids")
    seen: set[str] = set()
    for index, item in enumerate(value):
        if not isinstance(item, str) or not _ID_PATTERNS[kind].match(item):
            raise _invalid(
                f"{path}.{field}[{index}]",
                f"must match {kind}_ followed by 10 lowercase hex characters",
            )
        if item in seen:
            raise _invalid(f"{path}.{field}[{index}]", f"duplicate id '{item}'")
        seen.add(item)


def _validate_yarn_record(record: Any, path: str) -> None:
    _validate_keys(record, path, _YARN_FIELDS)
    assert isinstance(record, dict)
    _validate_id(record, "id", path, "yarn")
    _validate_string(record, "name", path)
    _validate_string(record, "brand", path, allow_empty=True)
    _validate_enum(record, "weight", path, VALID_WEIGHTS)
    _validate_string(record, "color", path)
    _validate_string(record, "dye_lot", path)
    _validate_number(record, "yardage_per_skein", path, exclusive_minimum=0)
    _validate_number(record, "skeins", path, minimum=0)
    _validate_number(
        record, "grams_per_skein", path, exclusive_minimum=0, allow_none=True
    )
    _validate_string(record, "fiber", path, allow_empty=True)
    _validate_string(record, "location", path, allow_empty=True)
    _validate_string(record, "notes", path, allow_empty=True)
    _validate_timestamp(record, "added_at", path)
    _validate_timestamp(record, "updated_at", path)


def _validate_project_record(record: Any, path: str) -> None:
    _validate_keys(record, path, _PROJECT_FIELDS)
    assert isinstance(record, dict)
    _validate_id(record, "id", path, "project")
    _validate_string(record, "name", path)
    _validate_string(record, "pattern", path, allow_empty=True)
    _validate_enum(record, "status", path, VALID_PROJECT_STATUSES)
    _validate_id_list(record, "yarn_ids", path, "yarn")
    _validate_number(
        record, "required_yardage", path, exclusive_minimum=0, allow_none=True
    )
    _validate_id_list(record, "needle_ids", path, "needle")
    _validate_string(record, "notes", path, allow_empty=True)
    _validate_timestamp(record, "created_at", path)
    _validate_timestamp(record, "updated_at", path)


def _validate_needle_record(record: Any, path: str) -> None:
    _validate_keys(record, path, _NEEDLE_FIELDS)
    assert isinstance(record, dict)
    _validate_id(record, "id", path, "needle")
    _validate_number(record, "size_mm", path, exclusive_minimum=0)
    _validate_string(record, "size_us", path, allow_empty=True)
    _validate_enum(record, "type", path, VALID_NEEDLE_TYPES)
    _validate_number(record, "length_cm", path, exclusive_minimum=0, allow_none=True)
    _validate_string(record, "material", path, allow_empty=True)
    _validate_number(record, "quantity", path, minimum=1, integer=True)
    _validate_string(record, "notes", path, allow_empty=True)
    _validate_timestamp(record, "created_at", path)


def _validate_data(data: Any) -> None:
    _validate_keys(data, "root", ("schema_version", "yarn", "projects", "needles"))
    assert isinstance(data, dict)
    version = data["schema_version"]
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        raise _invalid(
            "root.schema_version", f"must be {SCHEMA_VERSION}, got {version!r}"
        )
    for key, validator in (
        ("yarn", _validate_yarn_record),
        ("projects", _validate_project_record),
        ("needles", _validate_needle_record),
    ):
        collection = data[key]
        if not isinstance(collection, list):
            raise _invalid(f"root.{key}", "must be a list")
        seen: set[str] = set()
        for index, record in enumerate(collection):
            path = f"{key}[{index}]"
            validator(record, path)
            assert isinstance(record, dict)
            identifier = record["id"]
            if identifier in seen:
                raise _invalid(f"{path}.id", f"duplicate id '{identifier}'")
            seen.add(identifier)


class StashStore:
    def __init__(self, path: str | os.PathLike[str] | None = None):
        self.path = Path(path).expanduser() if path is not None else default_path()
        self._lock = RLock()
        self._data = self._load()

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return _empty_store()
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StashError(f"Could not read stash file {self.path}: {exc}") from exc
        if not raw.strip():
            raise StashError(f"Stash file {self.path} is empty")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise StashError(
                f"Stash file {self.path} is not valid JSON (line {exc.lineno}, column {exc.colno})"
            ) from exc
        if not isinstance(data, dict):
            raise StashError(f"Stash file {self.path} must contain a JSON object")
        try:
            _validate_data(data)
        except StashError as exc:
            raise StashError(f"Stash file {self.path}: {exc}") from exc
        return data

    def _save(self) -> None:
        payload = (
            json.dumps(self._data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        )
        parent = self.path.parent
        parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            prefix=".stash-", suffix=".tmp", dir=str(parent)
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
        except Exception:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise

    def _new_id(self, prefix: str, collection: list[dict[str, Any]]) -> str:
        existing = {item["id"] for item in collection}
        while True:
            candidate = f"{prefix}_{uuid.uuid4().hex[:10]}"
            if candidate not in existing:
                return candidate

    def _find_yarn(self, yarn_id: str) -> dict[str, Any]:
        for record in self._data["yarn"]:
            if record["id"] == yarn_id:
                return record
        raise StashError(f"No yarn found with id '{yarn_id}'")

    def _find_needle(self, needle_id: str) -> dict[str, Any]:
        for record in self._data["needles"]:
            if record["id"] == needle_id:
                return record
        raise StashError(f"No needle found with id '{needle_id}'")

    def _find_project(self, project_id: str) -> dict[str, Any]:
        for record in self._data["projects"]:
            if record["id"] == project_id:
                return record
        raise StashError(f"No project found with id '{project_id}'")

    @staticmethod
    def _yarn_view(record: dict[str, Any]) -> dict[str, Any]:
        view = dict(record)
        view["total_yardage"] = _compact_number(
            record["yardage_per_skein"] * record["skeins"]
        )
        return view

    @staticmethod
    def _needle_view(record: dict[str, Any]) -> dict[str, Any]:
        return dict(record)

    def _project_view(self, record: dict[str, Any]) -> dict[str, Any]:
        view = dict(record)
        yarn_summaries = []
        linked_yardage = 0.0
        for yarn_id in record["yarn_ids"]:
            try:
                yarn = self._find_yarn(yarn_id)
            except StashError:
                yarn_summaries.append({"id": yarn_id, "missing": True})
                continue
            total = float(yarn["yardage_per_skein"]) * float(yarn["skeins"])
            linked_yardage += total
            yarn_summaries.append(
                {
                    "id": yarn["id"],
                    "name": yarn["name"],
                    "brand": yarn["brand"],
                    "color": yarn["color"],
                    "dye_lot": yarn["dye_lot"],
                    "weight": yarn["weight"],
                    "skeins": yarn["skeins"],
                    "total_yardage": _compact_number(total),
                }
            )
        needle_summaries = []
        for needle_id in record["needle_ids"]:
            try:
                needle = self._find_needle(needle_id)
            except StashError:
                needle_summaries.append({"id": needle_id, "missing": True})
                continue
            needle_summaries.append(
                {
                    "id": needle["id"],
                    "size_mm": needle["size_mm"],
                    "size_us": needle["size_us"],
                    "type": needle["type"],
                    "length_cm": needle["length_cm"],
                }
            )
        view["yarn"] = yarn_summaries
        view["needles"] = needle_summaries
        view["linked_yardage"] = _compact_number(linked_yardage)
        if record["required_yardage"] is None:
            view["yardage_shortfall"] = None
        else:
            view["yardage_shortfall"] = _compact_number(
                max(0.0, float(record["required_yardage"]) - linked_yardage)
            )
        return view

    def add_yarn(
        self,
        *,
        name: Any,
        weight: Any,
        color: Any,
        dye_lot: Any = "unknown",
        yardage_per_skein: Any,
        skeins: Any = 1,
        brand: Any = "",
        grams_per_skein: Any = None,
        fiber: Any = "",
        location: Any = "",
        notes: Any = "",
    ) -> dict[str, Any]:
        with self._lock:
            clean_name = _clean_text(name, "name", required=True)
            clean_weight = normalize_weight(weight)
            clean_color = _clean_text(color, "color", required=True)
            clean_lot = _clean_text(dye_lot, "dye_lot", default="unknown") or "unknown"
            clean_yardage = _clean_number(
                yardage_per_skein, "yardage_per_skein", minimum=0.01
            )
            clean_skeins = _clean_number(skeins, "skeins", minimum=0.01)
            clean_grams = _clean_number(
                grams_per_skein, "grams_per_skein", minimum=0.01, allow_none=True
            )
            timestamp = utc_now()
            record = {
                "id": self._new_id("yarn", self._data["yarn"]),
                "name": clean_name,
                "brand": _clean_text(brand, "brand"),
                "weight": clean_weight,
                "color": clean_color,
                "dye_lot": clean_lot,
                "yardage_per_skein": clean_yardage,
                "skeins": clean_skeins,
                "grams_per_skein": clean_grams,
                "fiber": _clean_text(fiber, "fiber"),
                "location": _clean_text(location, "location"),
                "notes": _clean_text(notes, "notes"),
                "added_at": timestamp,
                "updated_at": timestamp,
            }
            _validate_yarn_record(record, "yarn[new]")
            self._data["yarn"].append(record)
            self._save()
            return self._yarn_view(record)

    def list_yarn(
        self,
        *,
        weight: Any = None,
        color: Any = None,
        brand: Any = None,
        dye_lot: Any = None,
        min_yardage: Any = None,
        in_stock_only: bool = False,
    ) -> list[dict[str, Any]]:
        with self._lock:
            weight_filter = normalize_weight(weight) if not _is_blank(weight) else None
            color_filter = (
                _clean_text(color, "color").casefold() if not _is_blank(color) else None
            )
            brand_filter = (
                _clean_text(brand, "brand").casefold() if not _is_blank(brand) else None
            )
            lot_filter = (
                _clean_text(dye_lot, "dye_lot").casefold()
                if not _is_blank(dye_lot)
                else None
            )
            yardage_filter = (
                float(_clean_number(min_yardage, "min_yardage", minimum=0))
                if not _is_blank(min_yardage)
                else None
            )
            results = []
            for record in self._data["yarn"]:
                total = float(record["yardage_per_skein"]) * float(record["skeins"])
                if weight_filter is not None and record["weight"] != weight_filter:
                    continue
                if (
                    color_filter is not None
                    and color_filter not in record["color"].casefold()
                ):
                    continue
                if (
                    brand_filter is not None
                    and brand_filter not in record["brand"].casefold()
                ):
                    continue
                if (
                    lot_filter is not None
                    and lot_filter not in record["dye_lot"].casefold()
                ):
                    continue
                if yardage_filter is not None and total < yardage_filter:
                    continue
                if in_stock_only and float(record["skeins"]) <= 0:
                    continue
                results.append(self._yarn_view(record))
            results.sort(
                key=lambda item: (
                    item["brand"].casefold(),
                    item["name"].casefold(),
                    item["color"].casefold(),
                    item["dye_lot"].casefold(),
                )
            )
            return results

    def get_yarn(self, yarn_id: Any) -> dict[str, Any]:
        with self._lock:
            return self._yarn_view(
                self._find_yarn(_clean_text(yarn_id, "yarn_id", required=True))
            )

    def adjust_yarn(
        self,
        *,
        yarn_id: Any,
        delta_skeins: Any = None,
        set_skeins: Any = None,
        note: Any = None,
    ) -> dict[str, Any]:
        with self._lock:
            record = self._find_yarn(_clean_text(yarn_id, "yarn_id", required=True))
            if (delta_skeins is None) == (set_skeins is None):
                raise StashError("Provide exactly one of delta_skeins or set_skeins")
            if delta_skeins is not None:
                delta = float(_clean_number(delta_skeins, "delta_skeins"))
                new_skeins = float(record["skeins"]) + delta
            else:
                new_skeins = float(_clean_number(set_skeins, "set_skeins", minimum=0))
            if new_skeins < 0:
                raise StashError("skeins cannot go below zero")
            record["skeins"] = _compact_number(new_skeins)
            if note is not None:
                clean_note = _clean_text(note, "note")
                if clean_note:
                    stamp = utc_now()[:10]
                    existing = record["notes"]
                    record["notes"] = f"{existing}\n[{stamp}] {clean_note}".strip()
            record["updated_at"] = utc_now()
            self._save()
            return self._yarn_view(record)

    def add_project(
        self,
        *,
        name: Any,
        pattern: Any = "",
        status: Any = "planned",
        yarn_ids: Any = None,
        required_yardage: Any = None,
        needle_ids: Any = None,
        notes: Any = "",
    ) -> dict[str, Any]:
        with self._lock:
            clean_name = _clean_text(name, "name", required=True)
            clean_status = normalize_status(status)
            clean_yarn_ids = self._clean_id_list(yarn_ids, "yarn_ids", self._find_yarn)
            clean_needle_ids = self._clean_id_list(
                needle_ids, "needle_ids", self._find_needle
            )
            clean_required = _clean_number(
                required_yardage, "required_yardage", minimum=0.01, allow_none=True
            )
            timestamp = utc_now()
            record = {
                "id": self._new_id("project", self._data["projects"]),
                "name": clean_name,
                "pattern": _clean_text(pattern, "pattern"),
                "status": clean_status,
                "yarn_ids": clean_yarn_ids,
                "required_yardage": clean_required,
                "needle_ids": clean_needle_ids,
                "notes": _clean_text(notes, "notes"),
                "created_at": timestamp,
                "updated_at": timestamp,
            }
            _validate_project_record(record, "projects[new]")
            self._data["projects"].append(record)
            self._save()
            return self._project_view(record)

    def _clean_id_list(self, values: Any, field: str, finder: Any) -> list[str]:
        if values is None:
            return []
        if isinstance(values, str):
            values = [values]
        if not isinstance(values, (list, tuple)):
            raise StashError(f"{field} must be a list of ids")
        cleaned: list[str] = []
        for value in values:
            identifier = _clean_text(value, field, required=True)
            finder(identifier)
            if identifier not in cleaned:
                cleaned.append(identifier)
        return cleaned

    def set_project_status(self, *, project_id: Any, status: Any) -> dict[str, Any]:
        with self._lock:
            record = self._find_project(
                _clean_text(project_id, "project_id", required=True)
            )
            record["status"] = normalize_status(status)
            record["updated_at"] = utc_now()
            self._save()
            return self._project_view(record)

    def list_projects(self, *, status: Any = None) -> list[dict[str, Any]]:
        with self._lock:
            status_filter = normalize_status(status) if not _is_blank(status) else None
            results = []
            for record in self._data["projects"]:
                if status_filter is not None and record["status"] != status_filter:
                    continue
                results.append(self._project_view(record))
            results.sort(key=lambda item: (item["status"], item["name"].casefold()))
            return results

    def add_needle(
        self,
        *,
        size_mm: Any,
        type: Any = "circular",
        size_us: Any = "",
        length_cm: Any = None,
        material: Any = "",
        quantity: Any = 1,
        notes: Any = "",
    ) -> dict[str, Any]:
        with self._lock:
            clean_size = _clean_number(size_mm, "size_mm", minimum=0.1)
            clean_type = normalize_needle_type(type)
            clean_length = _clean_number(
                length_cm, "length_cm", minimum=0.1, allow_none=True
            )
            clean_quantity = _clean_integer(quantity, "quantity", minimum=1)
            timestamp = utc_now()
            record = {
                "id": self._new_id("needle", self._data["needles"]),
                "size_mm": clean_size,
                "size_us": _clean_text(size_us, "size_us"),
                "type": clean_type,
                "length_cm": clean_length,
                "material": _clean_text(material, "material"),
                "quantity": clean_quantity,
                "notes": _clean_text(notes, "notes"),
                "created_at": timestamp,
            }
            _validate_needle_record(record, "needles[new]")
            self._data["needles"].append(record)
            self._save()
            return self._needle_view(record)

    def list_needles(
        self,
        *,
        type: Any = None,
        size_mm: Any = None,
        material: Any = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            type_filter = normalize_needle_type(type) if not _is_blank(type) else None
            size_filter = (
                float(_clean_number(size_mm, "size_mm", minimum=0.1))
                if not _is_blank(size_mm)
                else None
            )
            material_filter = (
                _clean_text(material, "material").casefold()
                if not _is_blank(material)
                else None
            )
            results = []
            for record in self._data["needles"]:
                if type_filter is not None and record["type"] != type_filter:
                    continue
                if size_filter is not None and float(record["size_mm"]) != size_filter:
                    continue
                if (
                    material_filter is not None
                    and material_filter not in record["material"].casefold()
                ):
                    continue
                results.append(self._needle_view(record))
            results.sort(
                key=lambda item: (
                    float(item["size_mm"]),
                    item["type"],
                    item["size_us"],
                    item["material"].casefold(),
                )
            )
            return results

    def summary(self) -> dict[str, Any]:
        with self._lock:
            by_weight: dict[str, dict[str, Any]] = {}
            total_skeins = 0.0
            total_yardage = 0.0
            running_low = []
            out_of_stock = []
            for record in self._data["yarn"]:
                skeins = float(record["skeins"])
                yardage = float(record["yardage_per_skein"]) * skeins
                total_skeins += skeins
                total_yardage += yardage
                bucket = by_weight.setdefault(
                    record["weight"], {"yarns": 0, "skeins": 0, "yardage": 0}
                )
                bucket["yarns"] += 1
                bucket["skeins"] = _compact_number(bucket["skeins"] + skeins)
                bucket["yardage"] = _compact_number(bucket["yardage"] + yardage)
                if skeins <= 0:
                    out_of_stock.append(self._yarn_view(record))
                elif skeins <= 1:
                    running_low.append(self._yarn_view(record))
            projects_by_status: dict[str, int] = {}
            for project in self._data["projects"]:
                projects_by_status[project["status"]] = (
                    projects_by_status.get(project["status"], 0) + 1
                )
            needle_quantity = sum(
                int(record["quantity"]) for record in self._data["needles"]
            )
            return {
                "schema_version": self._data["schema_version"],
                "data_file": str(self.path),
                "yarn_count": len(self._data["yarn"]),
                "total_skeins": _compact_number(total_skeins),
                "total_yardage": _compact_number(total_yardage),
                "by_weight": by_weight,
                "running_low": running_low,
                "out_of_stock": out_of_stock,
                "project_count": len(self._data["projects"]),
                "projects_by_status": projects_by_status,
                "needle_count": len(self._data["needles"]),
                "needle_quantity": needle_quantity,
            }
