"""Decode the bounded JSON format and project configuration onto each budget."""

import json
import re
from dataclasses import dataclass

MAX_BYTES = 1 << 20
MAX_VALUE = 1_000_000
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")


@dataclass(frozen=True, slots=True)
class Budget:
    id: str
    limit: int
    weights: dict[str, int]


@dataclass(frozen=True, slots=True)
class Change:
    id: str
    cost: int
    delta: dict[str, int]


@dataclass(frozen=True, slots=True)
class Scenario:
    base: dict[str, int]
    budgets: tuple[Budget, ...]
    changes: tuple[Change, ...]
    initial: tuple[int, ...]
    # Rows are changes, columns are budgets. Both axes follow ascending ID.
    contributions: tuple[tuple[int, ...], ...]


class _Pairs(list):
    """Keep JSON objects distinct from arrays until we know the field path."""


def _object(value, path, fields=()):
    if not isinstance(value, _Pairs):
        raise ValueError(f"{path}: expected a JSON object")
    result = {}
    for key, item in value:
        field = f"{path}.{key}" if _NAME.fullmatch(key) else f"{path}[{ascii(key)}]"
        if key in result:
            raise ValueError(f"{field}: duplicate JSON key")
        if fields and key not in fields:
            raise ValueError(f"{field}: unknown field")
        result[key] = item
    for field in fields:
        if field not in result:
            raise ValueError(f"{path}.{field}: required field missing")
    return result


def _identifier(value, path):
    if not isinstance(value, str) or not _NAME.fullmatch(value):
        raise ValueError(f"{path}: expected an ID matching {_NAME.pattern}")
    return value


def _integer(value, path, lower=0):
    if type(value) is not int or not lower <= value <= MAX_VALUE:
        raise ValueError(f"{path}: expected an integer in [{lower}, {MAX_VALUE}]")
    return value


def _mapping(value, path, *, base=None, delta=False):
    items = _object(value, path)
    if not 1 <= len(items) <= 64:
        raise ValueError(f"{path}: expected 1 to 64 configuration keys")
    for key, amount in items.items():
        _identifier(key, f"{path}[{ascii(key)}]")
        field = f"{path}.{key}"
        if base is not None and key not in base:
            raise ValueError(f"{field}: unknown configuration key")
        _integer(amount, field, -MAX_VALUE if delta else 0)
        if delta and not amount:
            raise ValueError(f"{field}: delta must be nonzero")
        if delta and base[key] + amount < 0:
            raise ValueError(f"{field}: resulting configuration would be negative")
    return dict(sorted(items.items()))


def _records(values, section, fields, minimum, maximum):
    if type(values) is not list or not minimum <= len(values) <= maximum:
        raise ValueError(f"{section}: expected an array of {minimum} to {maximum} items")
    seen = set()
    for index, item in enumerate(values):
        path = f"{section}[{index}]"
        row = _object(item, path, fields)
        name = _identifier(row["id"], f"{path}.id")
        if name in seen:
            raise ValueError(f"{path}.id: duplicate ID {name}")
        seen.add(name)
        yield path, row


def _project(values, budgets):
    return tuple(
        sum(budget.weights.get(k, 0) * v for k, v in values.items())
        for budget in budgets
    )


def _parse_int(token):
    # Even -1000000 fits in eight characters. Avoid converting unbounded integers.
    return int(token) if len(token) <= 8 else None


def parse_scenario(raw: bytes) -> Scenario:
    """Parse a UTF-8 scenario. Invalid input raises ValueError with a field path."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("input: expected at most 1 MiB of UTF-8 bytes")
    try:
        # Neither null nor a non-integer token is valid in any field. Defer
        # rejection to the schema so even an oversized number gets a path.
        data = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_Pairs, parse_int=_parse_int,
            parse_float=lambda _: None, parse_constant=lambda _: None,
        )
    except UnicodeDecodeError as exc:
        raise ValueError(f"input: invalid UTF-8 at byte {exc.start}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(f"input: invalid JSON at {exc.lineno}:{exc.colno}: {exc.msg}") from None
    except RecursionError:
        raise ValueError("input: JSON nesting too deep") from None

    root = _object(data, "$", ("base", "budgets", "changes"))
    base = _mapping(root["base"], "base")
    budgets = []
    for path, row in _records(root["budgets"], "budgets", ("id", "limit", "weights"), 1, 8):
        limit = _integer(row["limit"], f"{path}.limit")
        weights = _mapping(row["weights"], f"{path}.weights", base=base)
        if not any(weights.values()):
            raise ValueError(f"{path}.weights: expected a positive weight")
        budgets.append(Budget(row["id"], limit, weights))

    changes = []
    written = set()
    for path, row in _records(root["changes"], "changes", ("id", "cost", "delta"), 0, 12):
        cost = _integer(row["cost"], f"{path}.cost", 1)
        delta = _mapping(row["delta"], f"{path}.delta", base=base, delta=True)
        for key in delta:
            if key in written:
                raise ValueError(f"{path}.delta.{key}: already written by another change")
            written.add(key)
        changes.append(Change(row["id"], cost, delta))

    budgets.sort(key=lambda b: b.id)
    changes.sort(key=lambda c: c.id)
    initial = _project(base, budgets)
    for budget, used in zip(budgets, initial):
        if used > budget.limit:
            raise ValueError(f"base: BASE_OVER_LIMIT {budget.id} ({used} > {budget.limit})")
    contributions = tuple(_project(c.delta, budgets) for c in changes)
    return Scenario(base, tuple(budgets), tuple(changes), initial, contributions)
