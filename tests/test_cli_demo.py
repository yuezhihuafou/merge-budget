"""Exercise the real CLI and read its offline artifact as a browser would."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POOL = "examples/pool.json"


def cli(*args, **env):
    return subprocess.run(
        [sys.executable, "-B", "-m", "mergebudget", *args],
        cwd=ROOT, capture_output=True, timeout=20, env={**os.environ, **env},
    )


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.embedded = False
        self.data = ""
        self.resources = []
        self.buttons = []
        self.checkboxes = 0
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("id") == "mb-data":
            self.embedded = attrs.get("type") == "application/json"
        if tag in ("iframe", "object", "embed", "link") or "src" in attrs or "srcset" in attrs:
            self.resources.append((tag, attrs))
        if tag == "button":
            self.buttons.append(attrs)
        if tag == "input" and attrs.get("type") == "checkbox":
            self.checkboxes += 1

    def handle_endtag(self, tag):
        if tag == "script":
            self.embedded = False

    def handle_data(self, text):
        if self.embedded:
            self.data += text


class CommandTests(unittest.TestCase):
    def success(self, *args):
        result = cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def error(self, *args, field=None):
        result = cli(*args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr.strip())
        self.assertNotIn(b"Traceback", result.stderr)
        if field:
            self.assertIn(field, result.stderr.decode("utf-8"))

    def test_selection_and_output(self):
        full = json.loads(self.success("analyze", POOL))
        self.assertTrue(full["ok"])
        self.assertFalse(full["all_subsets_ok"])
        self.assertEqual(full["usage"][0]["used"], 12)
        empty = json.loads(self.success("analyze", POOL, "--select"))
        self.assertEqual(empty["selected"], [])
        self.assertEqual(empty["usage"][0]["used"], 6)
        abc = self.success("analyze", POOL, "--select", "C", "B", "A")
        self.assertEqual(abc, self.success("analyze", POOL, "--select", "A", "B", "C"))
        violation = {"id": "connections", "used": 15, "limit": 12, "over": 3}
        best = {"remove": ["B"], "cost": 2, "ties": 2}
        self.assertEqual(json.loads(abc.decode("utf-8")), {
            "selected": list("ABC"), "ok": False, "all_subsets_ok": False,
            "usage": [violation],
            "minimal_conflicts": [{"ids": list("ABC"), "violations": [violation]}],
            "rollback": {"current": best, "all_subsets": best},
        })

    def test_utf8_output_does_not_depend_on_environment(self):
        default = self.success("analyze", POOL)
        result = cli("analyze", POOL, PYTHONIOENCODING="utf-16", PYTHONHASHSEED="137")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, default)

    def test_bad_arguments(self):
        for args in [
            (), ("unknown",), ("demo", POOL), ("analyze",),
            ("analyze", "examples/missing.json"), ("analyze", "examples"),
            ("analyze", POOL, "--select", "Z"), ("analyze", POOL, "--select", "A", "A"),
            ("analyze", POOL, "--select", "A", "--select", "A"),
            ("analyze", POOL, "--unknown"),
        ]:
            with self.subTest(args=args):
                self.error(*args)

    def test_invalid_files(self):
        pool = (ROOT / POOL).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp, "case.json")
            for raw, field in [
                (b'\xff', "UTF-8"), (b'{', "JSON"),
                (b'[' * 4000 + b']' * 4000, "JSON"),
                (pool.ljust(2**20 + 1), None),
                (pool.replace(b'"cost": 5', b'"cost": 1, "cost": 5'), "cost"),
                (pool.replace(b'"cost": 5', b'"cost": false'), "changes[0].cost"),
                (pool.replace(b'"limit": 12', b'"limit": 4'), "BASE_OVER_LIMIT"),
                (pool.replace(b'"cost": 5', b'"cost": ' + b'9' * 10000), "cost"),
                (pool.replace(b'"A"', b'"\\ud800"'), "changes[0].id"),
            ]:
                with self.subTest(field=field, size=len(raw)):
                    source.write_bytes(raw)
                    self.error("analyze", source, field=field)
            source.write_bytes(pool.ljust(2**20))
            self.assertEqual(self.success("analyze", source), self.success("analyze", POOL))

    def test_never_overwrite_input_or_write_on_parse_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp, "input.json")
            original = (ROOT / POOL).read_bytes()
            source.write_bytes(original)
            link, alias = Path(tmp, "link.html"), Path(tmp, "alias.html")
            link.symlink_to(source)
            alias.hardlink_to(source)
            for path in [source, link, alias, Path(tmp), Path(tmp, "missing", "out.html")]:
                with self.subTest(path=path.name):
                    self.error("demo", source, "--out", path)
                    self.assertEqual(source.read_bytes(), original)
            source.write_bytes(b'{}')
            out = Path(tmp, "page.html")
            self.error("demo", source, "--out", out)
            self.assertFalse(out.exists())

    def test_pool_demo_matches_every_cli_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "page.html")
            self.success("demo", POOL, "--out", out)
            first = out.read_bytes()
            self.success("demo", POOL, "--out", out)
            self.assertEqual(first, out.read_bytes())
            self.assertEqual(first, (ROOT / "merge-demo.html").read_bytes())
            self.assertEqual(first, (ROOT / "demo.html").read_bytes())
            html = first.decode("utf-8")
            self.assertNotIn(tmp, html)
            self.assertNotIn(str(ROOT), html)
            self.assertNotIn(POOL, html)
        page = Page(html)
        self.assertFalse(page.resources)
        self.assertNotRegex(html.lower(), r"@import|https?://|fetch\s*\(|xmlhttprequest|innerhtml")
        self.assertNotIn("<", page.data)
        self.assertGreaterEqual(len(page.buttons), 6)
        self.assertTrue(page.checkboxes or "checkbox" in html)
        for label in ("这次一起合入", "任意顺序分批合入", "只选前三项", "全部", "清空",
                      "只看这组", "预览撤回", "恢复全选"):
            self.assertIn(label, html)
        data = json.loads(page.data)
        self.assertEqual(data["contributions"], [[3], [3], [3], [-3]])
        self.assertEqual(data["agent_order"], list("ABCD"))
        self.assertEqual(data["minimal_masks"], [7])
        self.assertEqual(len(data["cases"]), 16)
        self.assertEqual(data["scenario"], json.loads((ROOT / POOL).read_bytes()))
        for mask, case in enumerate(data["cases"]):
            with self.subTest(mask=mask):
                ids = [key for i, key in enumerate(data["agent_order"]) if mask & (1 << i)]
                result = json.loads(self.success("analyze", POOL, "--select", *ids))
                for key in ("ok", "all_subsets_ok", "usage", "rollback"):
                    self.assertEqual(case[key], result[key])
                conflicts = []
                for m in data["minimal_masks"]:
                    if m & mask == m:
                        conflicts.append({
                            "ids": [key for i, key in enumerate(data["agent_order"]) if m & (1 << i)],
                            "violations": [row for row in data["cases"][m]["usage"] if row["over"]],
                        })
                self.assertEqual(conflicts, result["minimal_conflicts"])

    def test_demo_other_scenarios(self):
        scenario = json.loads((ROOT / "examples/overlap.json").read_bytes())
        scenario["changes"].reverse()
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp, "source.json"), Path(tmp, "out.html")
            for order, masks in [("ABCD", [3, 14]), ("", [])]:
                source.write_text(json.dumps(scenario), encoding="utf-8")
                self.success("demo", source, "--out", out)
                data = json.loads(Page(out.read_text(encoding="utf-8")).data)
                self.assertEqual(data["agent_order"], list(order))
                self.assertEqual(data["minimal_masks"], masks)
                self.assertEqual(len(data["cases"]), 2 ** len(order))
                scenario["changes"] = []

    def test_maximum_demo_table(self):
        ids = "ABCDEFGHIJKL"
        scenario = {
            "base": dict.fromkeys(ids, 0),
            "budgets": [
                {"id": "b" + str(i), "limit": 5, "weights": dict.fromkeys(ids, 1)}
                for i in range(8)
            ],
            "changes": [{"id": i, "cost": 1, "delta": {i: 1}} for i in ids],
        }
        with tempfile.TemporaryDirectory() as tmp:
            source, out = Path(tmp, "data.json"), Path(tmp, "out.html")
            source.write_bytes(json.dumps(scenario).encode())
            self.success("demo", source, "--out", out)
            data = json.loads(Page(out.read_text(encoding="utf-8")).data)
        self.assertEqual(len(data["cases"]), 4096)
        self.assertEqual(len(data["minimal_masks"]), 924)
        self.assertTrue(all(mask.bit_count() == 6 for mask in data["minimal_masks"]))
        self.assertEqual(len(data["cases"][-1]["usage"]), 8)
        for plan in data["cases"][-1]["rollback"].values():
            self.assertEqual(plan, {"remove": list("ABCDEFG"), "cost": 7, "ties": 792})
