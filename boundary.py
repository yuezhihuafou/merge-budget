"""Independent limits, metamorphic properties and CLI checks for MergeBudget."""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory

from mergebudget import analyze, parse_scenario
from mergebudget.demo import render


def scenario(n=3):
    keys = [f"k{i:02d}" for i in range(n)]
    return {"base": dict.fromkeys(keys, 0),
            "budgets": [dict(id="sum", limit=n-1, weights=dict.fromkeys(keys, 1))],
            "changes": [dict(id=k, cost=1, delta={k: 1}) for k in keys]}


def parse(obj):
    return parse_scenario(json.dumps(obj).encode())


def reject(raw):
    try:
        parse_scenario(raw)
    except ValueError:
        return
    raise AssertionError("expected input rejection")


def cli(*args, stdout=subprocess.PIPE):
    return subprocess.run([sys.executable, "-B", "-m", "mergebudget", *args],
                          stdout=stdout, stderr=subprocess.PIPE, timeout=15)


def error(p):
    assert p.returncode == 2, f"expected exit 2, got {p.returncode}, stderr={p.stderr[:200]!r}"
    assert not p.stdout and p.stderr.strip() and b"Traceback" not in p.stderr


def test_empty():
    """空输入和空基线拒绝，空改动及空选择均按基线求解。"""
    for raw in (b"", b"{}", json.dumps(dict(scenario(), base={})).encode()):
        reject(raw)
    empty = analyze(parse(dict(scenario(), changes=[])))
    assert empty == analyze(parse(scenario()), selected=[])
    assert empty["all_subsets_ok"] and empty["usage"][0]["used"] == 0


def test_bytes_limit():
    """恰好 1 MiB 的合法 JSON 可用，再多一个空格即拒绝。"""
    raw = json.dumps(scenario()).encode()
    boundary = raw.ljust(2**20)
    assert parse_scenario(boundary) == parse_scenario(raw)
    reject(boundary + b" ")


def test_change_limit():
    """十二项全选只有一个极小冲突，十三项拒绝。"""
    obj = scenario(12)
    result = analyze(parse(obj))
    assert [row["ids"] for row in result["minimal_conflicts"]] == [sorted(obj["base"])]
    for plan in result["rollback"].values():
        assert plan == {"remove": ["k00"], "cost": 1, "ties": 12}
    reject(json.dumps(scenario(13)).encode())


def test_extreme_projection():
    """满六十四键、最大权重与增量的整型点积及超额精确。"""
    keys = [f"x{i}" for i in range(64)]
    maxes = dict.fromkeys(keys, 10**6)
    obj = dict(base=dict.fromkeys(keys, 0),
               budgets=[dict(id="total", limit=10**6, weights=maxes)],
               changes=[dict(id="batch", cost=10**6, delta=maxes)])
    row = analyze(parse(obj))["usage"][0]
    assert row["used"] == 64 * 10**12 and row["over"] == 64 * 10**12 - 10**6
    obj["base"]["extra"] = 0
    reject(json.dumps(obj).encode())


def test_invalid_numeric():
    """布尔、浮点、负数、超界、超长整数及非有限成本被拒绝。"""
    obj = scenario()
    for bad in (True, 1.0, -1, 0, 10**6 + 1, 10**1200, float("inf"), float("nan")):
        obj["changes"][0]["cost"] = bad
        reject(json.dumps(obj).encode())


def test_subset_property():
    """随机含回收项的场景中，任意分批的最大用量等于只选正贡献。"""
    rng = random.Random(5202)
    for _ in range(40):
        n = rng.randint(2, 8)
        obj = scenario(n)
        obj["base"] = dict.fromkeys(obj["base"], 100)
        budget = obj["budgets"][0]
        budget["limit"] = n * 100 + rng.randint(0, n * 40)
        amounts = {}
        for c in obj["changes"]:
            d = rng.choice([-100, -17, 1, 50, 100])
            amounts[c["id"]] = c["delta"][c["id"]] = d
            c["cost"] = rng.randint(1, 10**6)
        result = analyze(parse(obj))
        assert result["ok"] == (100*n + sum(amounts.values()) <= budget["limit"])
        assert result["all_subsets_ok"] == (100*n + sum(max(0, x) for x in amounts.values()) <= budget["limit"])
        for goal, plan in result["rollback"].items():
            keep = [d for k, d in amounts.items() if k not in plan["remove"]]
            if goal == "all_subsets":
                keep = [d for d in keep if d > 0]
            assert 100*n + sum(keep) <= budget["limit"]
        rng.shuffle(obj["changes"])
        assert analyze(parse(obj)) == result


def test_html_entities():
    """实体、标签、引号、中文与孤立代理项在进入 HTML 前被白名单拒绝。"""
    obj = scenario()
    for name in ("C&amp;", "C&#60;", 'C"', "C</script>", "C中", "C\ud800"):
        obj["changes"][0]["id"] = name
        reject(json.dumps(obj).encode())


def test_html_payload():
    """最长合法 ID 在离线页面可还原，每个掩码的撤回计划与 API 一致。"""
    obj = scenario(4)
    obj["changes"][0]["id"] = "B" + "_" * 31
    parsed = parse(obj)
    html = render(parsed)
    encoded = html.split('<script id="mb-data" type="application/json">')[1].split("</script>")[0]
    data = json.loads(encoded)
    assert "<" not in encoded and data["scenario"] == obj
    assert len(data["cases"]) == 16
    for mask, case in enumerate(data["cases"]):
        selected = [k for i, k in enumerate(data["agent_order"]) if mask & (1 << i)]
        assert case["rollback"] == analyze(parsed, selected)["rollback"]


def test_unicode_path():
    """特殊字符及中文长路径下仍可生成逐字节一致的 UTF-8 页面。"""
    with TemporaryDirectory() as tmp:
        parent = Path(tmp) / ("组合 预算 &<>" * 10)
        parent.mkdir()
        src, dst = parent / "数据.json", parent / "沙箱.html"
        src.write_bytes(json.dumps(scenario()).encode())
        p = cli("demo", src, "--out", dst)
        assert p.returncode == 0 and not p.stdout and not p.stderr
        assert dst.read_bytes() == render(parse(scenario())).encode("utf-8")


def test_cli_invalid():
    """非法编码、深嵌套、空输入及重复选择退出 2，标准输出为空。"""
    with TemporaryDirectory() as tmp:
        src = Path(tmp) / "input.json"
        for raw in (b"", b"\xc0\x80", b"[" * 3000 + b"]" * 3000):
            src.write_bytes(raw)
            error(cli("analyze", src))
        src.write_bytes(json.dumps(scenario()).encode())
        error(cli("analyze", src, "--select", "k01", "k01"))


def test_cli_overrun():
    """检测到超限仍成功退出，逐字节核对排序与换行。"""
    p = cli("analyze", "examples/pool.json", "--select", "B", "A", "C")
    data = json.loads(p.stdout)
    assert p.returncode == 0 and not p.stderr and not data["ok"]
    assert data["usage"][0]["over"] == 3
    assert p.stdout == (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def test_cli_preserve_input():
    """同文件硬链接作为输出时退出 2，保留原始输入。"""
    with TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "source.json", Path(tmp) / "alias.html"
        raw = json.dumps(scenario()).encode()
        src.write_bytes(raw)
        dst.hardlink_to(src)
        error(cli("demo", src, "--out", dst))
        assert src.read_bytes() == raw


def test_cli_output_failure():
    """输出管道读端提前关闭，CLI 仍按文件错误约定退出 2。"""
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as pipe:
        error(cli("analyze", "examples/pool.json", stdout=pipe))

if __name__ == "__main__":
    import random
    cases = [fn for key, fn in sorted(globals().items()) if key.startswith("test_")]
    for case in cases:
        random.seed(5202)
        case()
    print(f"Passed {len(cases)} boundary probes")
