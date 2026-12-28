"""Exact subset enumeration. Each bit follows the scenario's sorted change IDs."""

from collections.abc import Iterable

from .model import Scenario


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _subsets(mask):
    kept = mask
    while True:
        yield kept
        if not kept:
            return
        kept = (kept - 1) & mask


class _Minimum:
    """Count ties before choosing the lexicographically first representative."""

    def __init__(self):
        self.score = None
        self.remove = ()
        self.ties = 0

    def consider(self, cost, ids):
        score = (cost, len(ids))
        if self.score is None or score < self.score:
            self.score, self.remove, self.ties = score, ids, 1
        elif score == self.score:
            self.remove = min(self.remove, ids)
            self.ties += 1

    def result(self):
        # Removing every change always leaves a validated, feasible baseline.
        return {"remove": list(self.remove), "cost": self.score[0], "ties": self.ties}


class Table:
    """Shared facts for all masks. Only price the selections requested by the caller."""

    def __init__(self, scenario: Scenario):
        self.scenario = scenario
        self.ids = [()]
        self.costs = [0]
        self.totals = [scenario.initial]
        self.bad = [False]
        self.has_bad = [False]
        self.minimal_masks = []

        for mask in range(1, 1 << len(scenario.changes)):
            bit = mask & -mask
            rest = mask ^ bit
            index = bit.bit_length() - 1
            change = scenario.changes[index]
            self.ids.append((change.id,) + self.ids[rest])
            self.costs.append(change.cost + self.costs[rest])
            totals = tuple(a + b for a, b in zip(self.totals[rest], scenario.contributions[index]))
            self.totals.append(totals)
            bad = any(used > b.limit for used, b in zip(totals, scenario.budgets))
            self.bad.append(bad)

            # Each proper subset belongs to at least one immediate child's
            # subtree. A passing child may itself contain failing subsets.
            below = any(self.has_bad[mask ^ b] for b in _bits(mask))
            self.has_bad.append(bad or below)
            if bad and not below:
                self.minimal_masks.append(mask)
        self.minimal_masks.sort(key=lambda m: (m.bit_count(), self.ids[m]))

    def usage(self, mask):
        return [
            {"id": b.id, "used": used, "limit": b.limit, "over": max(0, used - b.limit)}
            for b, used in zip(self.scenario.budgets, self.totals[mask])
        ]

    def conflicts(self, mask):
        return [
            {"ids": list(self.ids[m]), "violations": [r for r in self.usage(m) if r["over"]]}
            for m in self.minimal_masks if m & mask == m
        ]

    def case(self, mask):
        current, robust = _Minimum(), _Minimum()
        for kept in _subsets(mask):
            removed = mask ^ kept
            if not self.bad[kept]:
                current.consider(self.costs[removed], self.ids[removed])
            if not self.has_bad[kept]:
                robust.consider(self.costs[removed], self.ids[removed])
        return {
            "ok": not self.bad[mask],
            "all_subsets_ok": not self.has_bad[mask],
            "usage": self.usage(mask),
            "rollback": {"current": current.result(), "all_subsets": robust.result()},
        }


def _selection(scenario, selected):
    if selected is None:
        return (1 << len(scenario.changes)) - 1
    bits = {change.id: 1 << i for i, change in enumerate(scenario.changes)}
    mask = 0
    for index, name in enumerate(selected):
        if not isinstance(name, str) or name not in bits:
            raise ValueError(f"select[{index}]: unknown change ID {ascii(name)}")
        if mask & bits[name]:
            raise ValueError(f"select[{index}]: duplicate change ID {name}")
        mask |= bits[name]
    return mask


def analyze(scenario: Scenario, selected: Iterable[str] | None = None) -> dict:
    """Report usage, minimal failures and both optimal rollback plans for a selection."""
    mask = _selection(scenario, selected)
    table = Table(scenario)
    return {
        "selected": list(table.ids[mask]),
        **table.case(mask),
        "minimal_conflicts": table.conflicts(mask),
    }
