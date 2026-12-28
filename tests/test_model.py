"""Boundary checks on the public bytes-to-scenario interface."""

import json
import unittest

from mergebudget import analyze, parse_scenario


MAX = 1_000_000


def valid():
    return {
        "base": {"x": 1, "y": 2},
        "budgets": [{"id": "slots", "limit": 1, "weights": {"x": 1}}],
        "changes": [{"id": "A", "cost": 1, "delta": {"x": 1}}],
    }


def encode(data):
    return json.dumps(data).encode("utf-8")


class ModelTests(unittest.TestCase):
    def reject(self, data, *details):
        raw = data if isinstance(data, bytes) else encode(data)
        with self.assertRaises(ValueError) as error:
            parse_scenario(raw)
        message = str(error.exception)
        self.assertTrue(message.strip())
        for detail in details:
            self.assertIn(detail, message)

    def test_size_limit_includes_whitespace(self):
        raw = encode(valid()).ljust(1 << 20)
        parse_scenario(raw)
        self.reject(raw + b" ")

    def test_encoding_json_syntax_and_nonstandard_numbers(self):
        raw = encode(valid())
        for invalid in (
            b"", b"{", raw + b"{}", raw + b"\xff", raw.decode().encode("utf-16"),
            b"[" * 2000 + b"]" * 2000,
        ):
            with self.subTest(length=len(invalid)):
                self.reject(invalid)
        for literal in (b"NaN", b"Infinity", b"-Infinity", b"1e0", b"1e999", b"9" * 5000):
            with self.subTest(literal=literal[:16]):
                self.reject(raw.replace(b'"cost": 1', b'"cost": ' + literal))

    def test_duplicate_json_keys_including_escapes(self):
        raw = encode(valid())
        for field, duplicate in (
            (b'"base":', b'"base": {}, "base":'),
            (b'"x": 1', br'"\u0078": 0, "x": 1'),
            (b'"id":', b'"id": "other", "id":'),
            (b'"weights": {', b'"weights": {"x": 0,'),
            (b'"cost":', b'"cost": 2, "cost":'),
            (b'"delta": {', b'"delta": {"x": 2,'),
        ):
            with self.subTest(field=field):
                self.reject(raw.replace(field, duplicate, 1))

    def test_required_and_unknown_fields(self):
        for section in (None, "budgets", "changes"):
            fields = valid() if section is None else valid()[section][0]
            for key in (*fields, "extra"):
                with self.subTest(section=section, field=key):
                    data = valid()
                    record = data if section is None else data[section][0]
                    if key == "extra":
                        record[key] = 0
                    else:
                        del record[key]
                    self.reject(data, key)

    def test_container_types_and_cardinalities(self):
        for root in (None, False, 1, "text", []):
            with self.subTest(root=root):
                self.reject(root)
        thirteen = [
            {"id": f"A{i}", "cost": 1, "delta": {f"x{i}": 1}}
            for i in range(13)
        ]
        nine = [
            {"id": f"B{i}", "limit": 1, "weights": {"x": 1}} for i in range(9)
        ]
        too_many_keys = valid()["base"] | {f"k{i}": 0 for i in range(63)}
        for field, values in (
            ("base", [None, [], {}, too_many_keys]),
            ("budgets", [None, {}, [None], [], nine]),
            ("changes", [None, {}, [None], thirteen]),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    data = valid()
                    data["base"].update({f"x{i}": 0 for i in range(13)})
                    data[field] = value
                    self.reject(data, field)
        for section, field in (("budgets", "weights"), ("changes", "delta")):
            for value in (None, [], {}):
                with self.subTest(section=section, field=field, value=value):
                    data = valid()
                    data[section][0][field] = value
                    self.reject(data, f"{section}[0].{field}")

    def test_ascii_names_and_unique_ids_per_kind(self):
        bad_names = ("", "0x", "-x", "_x", "x.y", "x ", "x\n", "é", "x" * 33)
        for name in bad_names:
            with self.subTest(key=name):
                data = valid()
                data["base"][name] = 0
                self.reject(data, "base")
        for section in ("changes", "budgets"):
            for name in (*bad_names, None, True, 1, []):
                with self.subTest(section=section, name=name):
                    data = valid()
                    data[section][0]["id"] = name
                    self.reject(data, f"{section}[0].id")
            with self.subTest(duplicate=section):
                data = valid()
                second = data[section][0].copy()
                if section == "changes":
                    second["delta"] = {"y": 1}
                data[section].append(second)
                self.reject(data, section, "id")

    def test_integer_domains(self):
        for path, invalid in (
            ("base.y", [-1, MAX + 1]),
            ("budgets[0].limit", [-1, MAX + 1]),
            ("budgets[0].weights.x", [-1, MAX + 1]),
            ("changes[0].cost", [-1, 0, MAX + 1]),
            ("changes[0].delta.x", [0, MAX + 1, -MAX - 1]),
        ):
            for value in (*invalid, True, False, 1.0, "1", None, []):
                with self.subTest(path=path, value=value):
                    data = valid()
                    record = data
                    *parents, field = path.replace("[0]", ".0").split(".")
                    for key in parents:
                        record = record[0 if key == "0" else key]
                    record[field] = value
                    self.reject(data, path)

    def test_references_and_single_writer(self):
        for section, field, value in (
            ("budgets", "weights", {"x": 0, "y": 0}),
            ("budgets", "weights", {"x": 1, "missing": 0}),
            ("changes", "delta", {"missing": 1}),
            ("changes", "delta", {"x": -2}),
        ):
            with self.subTest(field=field, value=value):
                data = valid()
                data[section][0][field] = value
                self.reject(data, f"{section}[0].{field}")
        data = valid()
        data["changes"].append({"id": "B", "cost": 2, "delta": {"y": 1, "x": -1}})
        self.reject(data, "changes", "x")

    def test_over_limit_baseline_even_if_repaired_by_change(self):
        data = valid()
        data["budgets"].append({"id": "memory", "limit": 0, "weights": {"x": 1}})
        data["changes"][0]["delta"] = {"x": -1}
        self.reject(data, "BASE_OVER_LIMIT", "memory")

    def test_inclusive_limits_and_exact_products(self):
        name = "A0_-" * 8
        base = {f"k{i}": 0 for i in range(63)}
        base[name] = MAX
        weights = {key: MAX for key in base}
        weights[name] = 0
        delta = weights.copy()
        delta[name] = -MAX
        data = {
            "base": base,
            "budgets": [
                {"id": name, "limit": MAX, "weights": weights},
                *[{"id": f"Z{i}", "limit": 0, "weights": weights} for i in range(7)],
            ],
            "changes": [{"id": name, "cost": MAX, "delta": delta}],
        }
        result = analyze(parse_scenario(encode(data)))
        self.assertEqual(result["usage"][0], {
            "id": name, "used": 63 * MAX**2, "limit": MAX, "over": 63 * MAX**2 - MAX,
        })

    def test_invalid_selection(self):
        scenario = parse_scenario(encode(valid()))
        for selection in (["A", "A"], ["A", "Z"], ["a"], [""]):
            with self.subTest(selection=selection):
                with self.assertRaisesRegex(ValueError, "select"):
                    analyze(scenario, selection)
