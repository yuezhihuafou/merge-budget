"""Hand-calculated examples and an exhaustive oracle independent of the solver."""

import json
import random
import unittest
from itertools import combinations
from math import comb
from pathlib import Path

from mergebudget import analyze, parse_scenario


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def parse(data):
    return parse_scenario(json.dumps(data).encode())


def subsets(ids):
    for size in range(len(ids) + 1):
        yield from combinations(ids, size)


def measure(data, selected):
    """Rebuild the configuration from scratch, then apply the budget weights."""
    values = data["base"].copy()
    for change in data["changes"]:
        if change["id"] in selected:
            for key, delta in change["delta"].items():
                values[key] += delta
    rows = []
    for budget in sorted(data["budgets"], key=lambda b: b["id"]):
        used = sum(values[k] * w for k, w in budget["weights"].items())
        limit = budget["limit"]
        rows.append({"id": budget["id"], "used": used, "limit": limit,
                     "over": max(0, used - limit)})
    return rows


def best(options):
    cost, count, ids = min(options)
    ties = sum((c, n) == (cost, count) for c, n, _ in options)
    return {"remove": list(ids), "cost": cost, "ties": ties}


def exhaustive(data, selected):
    """Use sorted ID tuples, direct proper-subset checks, and all removal sets."""
    costs = {c["id"]: c["cost"] for c in data["changes"]}
    usage = {group: measure(data, group) for group in subsets(selected)}
    bad = {group for group, rows in usage.items() if any(r["over"] for r in rows)}
    conflicts = []
    for group in subsets(selected):
        if group in bad and not any(t in bad for t in subsets(group) if t != group):
            violations = [row for row in usage[group] if row["over"]]
            conflicts.append({"ids": list(group), "violations": violations})

    current, robust = [], []
    for remove in subsets(selected):
        kept = tuple(i for i in selected if i not in remove)
        option = (sum(costs[i] for i in remove), len(remove), remove)
        if kept not in bad:
            current.append(option)
        if all(t not in bad for t in subsets(kept)):
            robust.append(option)
    return {
        "selected": list(selected),
        "ok": selected not in bad,
        "all_subsets_ok": not bad,
        "usage": usage[selected],
        "minimal_conflicts": conflicts,
        "rollback": {"current": best(current), "all_subsets": best(robust)},
    }


def random_input(rng, size):
    base = {k: rng.randint(0, 4) for k in "abcdef"[:size]}
    changes = []
    for key, value in base.items():
        delta = rng.choice([i for i in range(-value, 5) if i])
        changes.append({"id": key.upper(), "delta": {key: delta}, "cost": rng.randint(1, 3)})
    budgets = []
    for index in range(rng.randint(1, 3)):
        weights = {k: rng.randint(0, 3) for k in base}
        if not any(weights.values()):
            weights["a"] = 1
        limit = sum(base[k] * w for k, w in weights.items()) + rng.randint(0, 6)
        budgets.append({"id": f"b{index}", "weights": weights, "limit": limit})
    rng.shuffle(changes)
    rng.shuffle(budgets)
    return {"base": base, "changes": changes, "budgets": budgets}


class SolverTests(unittest.TestCase):
    def test_pool_all_sixteen_selections(self):
        pool = parse_scenario((EXAMPLES / "pool.json").read_bytes())
        used_by_selection = {
            "": 6, "A": 9, "B": 9, "C": 9, "D": 3,
            "AB": 12, "AC": 12, "BC": 12, "AD": 6, "BD": 6, "CD": 6,
            "ABC": 15, "ABD": 9, "ACD": 9, "BCD": 9, "ABCD": 12,
        }
        clear = {"remove": [], "cost": 0, "ties": 1}
        remove_b = {"remove": ["B"], "cost": 2, "ties": 2}
        conflict = {
            "ids": ["A", "B", "C"],
            "violations": [{"id": "connections", "used": 15, "limit": 12, "over": 3}],
        }
        for ids, used in used_by_selection.items():
            with self.subTest(selected=ids):
                delayed = ids == "ABC"
                risk = ids in ("ABC", "ABCD")
                expected = {
                    "selected": list(ids),
                    "ok": not delayed,
                    "all_subsets_ok": not risk,
                    "usage": [{"id": "connections", "used": used, "limit": 12,
                               "over": 3 if delayed else 0}],
                    "minimal_conflicts": [conflict] if risk else [],
                    "rollback": {
                        "current": remove_b if delayed else clear,
                        "all_subsets": remove_b if risk else clear,
                    },
                }
                self.assertEqual(analyze(pool, list(reversed(ids))), expected)
        self.assertEqual(analyze(pool), analyze(pool, list("ABCD")))

    def test_no_changes(self):
        data = json.loads((EXAMPLES / "pool.json").read_bytes())
        data["changes"] = []
        self.assertEqual(analyze(parse(data)), exhaustive(data, ()))

    def test_overlapping_conflicts_and_duplicate_constraints(self):
        data = json.loads((EXAMPLES / "overlap.json").read_bytes())
        full = analyze(parse(data))
        self.assertEqual([c["ids"] for c in full["minimal_conflicts"]],
                         [["A", "B"], ["B", "C", "D"]])
        for plan in full["rollback"].values():
            self.assertEqual(plan, {"remove": ["B"], "cost": 3, "ties": 1})
        data["budgets"].insert(0, dict(data["budgets"][0], id="zzDuplicate"))
        full = analyze(parse(data))
        self.assertEqual(full, exhaustive(data, tuple("ABCD")))
        self.assertEqual(len(full["minimal_conflicts"][0]["violations"]), 2)

    def test_fewer_removals_break_equal_cost_before_counting_ties(self):
        data = json.loads((EXAMPLES / "overlap.json").read_bytes())
        next(c for c in data["changes"] if c["id"] == "B")["cost"] = 4
        # Removing AC or AD also costs four, but both require two withdrawals.
        for plan in analyze(parse(data))["rollback"].values():
            self.assertEqual(plan, {"remove": ["B"], "cost": 4, "ties": 1})

    def test_all_pairs_pass_but_a_and_abc_fail_different_budgets(self):
        # Testing only immediate children would incorrectly classify ABC as minimal.
        data = {
            "base": {"a": 0, "b": 1, "c": 1, "d": 0, "e": 0},
            "budgets": [
                {"id": "x", "limit": 2, "weights": {"a": 1, "b": 1, "c": 1}},
                {"id": "y", "limit": 2, "weights": {"a": 1, "d": 1, "e": 1}},
            ],
            "changes": [
                {"id": "A", "cost": 5, "delta": {"a": 1}},
                {"id": "B", "cost": 1, "delta": {"b": -1, "d": 1}},
                {"id": "C", "cost": 1, "delta": {"c": -1, "e": 1}},
            ],
        }
        full = analyze(parse(data))
        self.assertEqual([c["ids"] for c in full["minimal_conflicts"]], [["A"]])
        self.assertEqual(full["rollback"], {
            "current": {"remove": ["B"], "cost": 1, "ties": 2},
            "all_subsets": {"remove": ["A"], "cost": 5, "ties": 1},
        })

    def test_lexical_order_is_not_integer_mask_order(self):
        # AD (mask 9) comes before BC (mask 6) in the two feasible minimum covers.
        data = {
            "base": dict.fromkeys("ABCD", 0),
            "budgets": [
                {"id": pair, "limit": 1, "weights": dict.fromkeys(pair, 1)}
                for pair in ("AB", "AC", "BD", "CD")
            ],
            "changes": [{"id": i, "cost": 1, "delta": {i: 1}} for i in "DCBA"],
        }
        for plan in analyze(parse(data))["rollback"].values():
            self.assertEqual(plan, {"remove": ["A", "D"], "cost": 2, "ties": 2})

    def test_twelve_changes_all_size_six_conflicts_and_ties(self):
        ids = "ABCDEFGHIJKL"
        data = {
            "base": dict.fromkeys(ids, 0),
            "budgets": [{"id": "total", "limit": 5, "weights": dict.fromkeys(ids, 1)}],
            "changes": [{"id": i, "cost": 1, "delta": {i: 1}} for i in reversed(ids)],
        }
        full = analyze(parse(data))
        self.assertEqual([c["ids"] for c in full["minimal_conflicts"]],
                         [list(t) for t in combinations(ids, 6)])
        for plan in full["rollback"].values():
            self.assertEqual(plan, {"remove": list(ids[:7]), "cost": 7, "ties": comb(12, 7)})

    def test_seed_2027_all_selections_against_exhaustive_reference(self):
        rng = random.Random(2027)
        for sample in range(60):
            data = random_input(rng, sample % 6 + 1)
            scenario = parse(data)
            ids = sorted(c["id"] for c in data["changes"])
            for selected in subsets(ids):
                with self.subTest(sample=sample, selected=selected, data=data):
                    expected = exhaustive(data, selected)
                    self.assertEqual(analyze(scenario, list(reversed(selected))), expected)
