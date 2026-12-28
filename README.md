# MergeBudget

[GitHub](https://github.com/yuezhihuafou/merge-budget) · Wangyu Sun &lt;sunwangyu25@mails.ucas.ac.cn&gt;

[English](#english) · Python 3.11+ · MIT

多名 Agent 分别调整不同配置时，哪些改动一起上线会超预算？MergeBudget 离线枚举所有组合，列出所有极小反例，分别计算单批合入和任意分批合入的最低撤回成本。只用 Python 标准库，在项目根目录直接运行。

```sh
python3 -m mergebudget analyze examples/pool.json
```

**为什么 12/12 仍有风险？** 基线占用 6 个连接。A、B、C 各增加 3 个，任意两项刚好用满 12 个，三项一起需要 15 个。D 回收 3 个预留连接，全选时正好达标。但只要 D 推迟，ABC 就会超出 3 个。

| 选中项 | 用量 / 上限 | 极小超限组合 | 这次一起合入 | 任意顺序分批合入 |
| --- | --- | --- | --- | --- |
| 无 | 6 / 12 | 无 | 无需撤回 | 无需撤回 |
| A、B、C 中任意一项 | 9 / 12 | 无 | 无需撤回 | 无需撤回 |
| A、B、C 中任意两项 | 12 / 12 | 无 | 无需撤回 | 无需撤回 |
| ABC | 15 / 12 | ABC | 撤 B，成本 2 | 撤 B，成本 2 |
| ABCD | 12 / 12 | ABC | 无需撤回 | 撤 B，成本 2 |

双击 [merge-demo.html](merge-demo.html)，取消 D，观察用量从 12 变为 15。重新选中 D，在分批方案中预览撤回 B。剩下的 ACD 只用 9 个连接，即使 D 延迟，AC 也只用 12 个。撤 C 同样可行，结果显示字典序靠前的 B 和并列数 `ties=2`。

### 命令行和 Python API

```sh
python3 -m mergebudget analyze examples/pool.json --select A B C
python3 -m mergebudget analyze examples/pool.json --select
python3 -m mergebudget analyze examples/overlap.json
python3 -m mergebudget demo examples/overlap.json --out overlap.html
python3 -m unittest discover -s tests -v
```

省略 `--select` 即全选，单写 `--select` 只看基线。选择顺序无关，重复或未知 ID 视为错误。`analyze` 成功时标准输出只有 UTF-8 JSON，**发现超限也退出 0**。接入自动检查时按所需保证读取 `ok` 或 `all_subsets_ok`。输入、文件或命令行错误退出 2，诊断写到标准错误。

```python
from pathlib import Path
from mergebudget import analyze, parse_scenario

scenario = parse_scenario(Path("examples/pool.json").read_bytes())
report = analyze(scenario, selected=["C", "B", "A"])
print(report["rollback"]["current"])
```

`selected=None` 表示全选，`[]` 表示空集。生成演示时请指定与输入不同的输出文件。随附的 [demo.html](demo.html) 与主演示内容相同。每份 HTML 都内嵌场景与 Python 求解表，浏览器按选择查表，无需服务或联网。分享文件也会分享其中的输入数据。

### 输入与单位

参照 [pool.json](examples/pool.json) 编写 UTF-8 JSON，最大 1 MiB。示例中的固定字段全部必填，不接受额外字段、重复键、浮点数或非标准数字。数值一律为整数，布尔值无效。配置键和 ID 匹配 `[A-Za-z][A-Za-z0-9_-]{0,31}`，同类 ID 唯一。

| 字段 | 含义和边界 |
| --- | --- |
| `base` | 1–64 个配置键，初值为 0–1,000,000。 |
| `budgets` | 1–8 条预算，每条含 `id`、`limit`、`weights`。上限和权重为 0–1,000,000，每条至少有一个正权重。 |
| `changes` | 0–12 项不可拆分的改动，每项含 `id`、`cost`、`delta`。成本为 1–1,000,000。`delta` 非空，增量非零且绝对值不超过 1,000,000。 |

权重和增量只能引用基线已声明的键，省略的项按零计算。每个键最多由一项改动写入，一项改动可写多个键，改后值必须非负。若基线已超限，解析会报告 `BASE_OVER_LIMIT` 和预算 ID。

每条预算独立规定资源单位。将各配置的「基线值 + 已选增量之和」乘以对应权重再求和，得到 `used`。权重表示每单位配置消耗多少该资源，`limit` 使用同一资源单位。等于上限通过，`over = max(0, used - limit)`。所有改动的 `cost` 需使用统一的可相加单位，例如预计返工分钟数。

### 如何选择撤回目标

- `minimal_conflicts` 列出所有极小超限组合（MUS）。每组至少违反一条预算，且每个真子集均满足全部预算。每组附上所有违规预算和超额。结果先按项数，再按 ID 列表排序，预算和 ID 均升序。
- `rollback.current` 只要求剩余改动一起合入时通过。减少资源的改动可能抵消超额。
- `rollback.all_subsets` 要求剩余改动的每个子集都通过。每个失败集合都包含一个极小失败集合，因此只需且必须从每组极小反例中撤掉至少一项。

两种目标都只撤回已选改动，依次最小化总成本、撤回项数和升序 ID 列表。`ties` 只按前两项计数，无需撤回时为 1。[overlap.json](examples/overlap.json) 中，AB 违反第一条预算，BCD 违反第二条。撤 B 一次即可消除两组冲突，成本 3，低于先撤 A 再撤 C 的成本 4。

### 计算规模与边界

对 n 项改动，至多有 2ⁿ 个选择。求解器分别记录当前是否超限和是否包含超限子集，避免因负贡献漏掉反例。对含 k 项的选择枚举 2ᵏ 个保留集。生成整张表时，每项有未选、保留、撤回三种状态，共 3ⁿ 对选择与保留集。n = 12 时对应 4,096 个选择、531,441 对候选。测试使用固定种子 2027，以独立的逐键穷举核对小规模结果，并将演示数据与 CLI 逐项对照。

本工具只分析声明的静态加法预算。它无法推断部署瞬间的资源峰值、延迟、锁、顺序依赖、非线性争用或线上可靠性。预览只改变页面中的选择，工具不访问仓库，也不执行合并、撤回、审批或拦截。

## English

MergeBudget finds every group of agent changes that exceeds a shared resource budget while all its proper subsets fit. It calculates the cheapest rollback for a single batch and for arbitrary batches. Run from the project root with Python 3.11+ and its standard library.

```sh
python3 -m mergebudget analyze examples/pool.json
```

**Why is 12/12 still risky?** The baseline uses six connections. A, B and C add three each. Any pair fits, but all three use 15. D releases three reserved connections. The whole batch fits at 12, yet a delay to D leaves ABC three over budget.

| Selection | Used / limit | Minimal conflict | Single batch | Any subset |
| --- | --- | --- | --- | --- |
| ABC | 15 / 12 | ABC | Remove B for 2 | Remove B for 2 |
| ABCD | 12 / 12 | ABC | Keep all | Remove B for 2 |

Open [merge-demo.html](merge-demo.html) locally. Uncheck D to reproduce the overrun, then restore D and preview removing B for arbitrary batches. ACD uses nine connections and AC fits even if D arrives late. Removing C costs the same. The report shows B first in lexical order and counts both options in `ties`.

### Quick start

```sh
python3 -m mergebudget analyze examples/pool.json --select C B A
python3 -m mergebudget analyze examples/pool.json --select
python3 -m mergebudget analyze examples/overlap.json
python3 -m mergebudget demo examples/overlap.json --out overlap.html
python3 -m unittest discover -s tests -v
```

Omit `--select` for all changes or pass it alone for the baseline. Order does not matter. Duplicate or unknown IDs are errors. Successful analysis writes only UTF-8 JSON to stdout and **exits 0 even for overruns**. Check `ok` for the current selection or `all_subsets_ok` for arbitrary batches. File, input and command errors exit 2 with diagnostics on stderr and empty stdout.

```python
from pathlib import Path
from mergebudget import analyze, parse_scenario

scenario = parse_scenario(Path("examples/pool.json").read_bytes())
print(analyze(scenario)["rollback"]["all_subsets"])
```

Pass `selected=None` for all changes or `selected=[]` for none. Use a separate output path for `demo`. The bundled [demo.html](demo.html) is identical to the main demo. Each standalone page contains the input scenario and precomputed Python results. It works offline without a server. Sharing the HTML also shares the input data.

### Input and units

Follow [pool.json](examples/pool.json). Use UTF-8 JSON up to 1 MiB. All fixed fields are required. Extra fields, duplicate keys, floats, nonstandard numbers and booleans in numeric fields are invalid. All numbers must be integers. Keys and IDs match `[A-Za-z][A-Za-z0-9_-]{0,31}`. IDs must be unique within each list.

| Field | Contract |
| --- | --- |
| `base` | 1–64 keys, each with a value of 0–1,000,000. |
| `budgets` | 1–8 entries with `id`, `limit` and `weights`. Limits and weights range from 0 to 1,000,000. Each budget needs a positive weight. |
| `changes` | 0–12 indivisible entries with `id`, `cost` and `delta`. Costs range from 1 to 1,000,000. Each delta map must be nonempty with nonzero values of magnitude at most 1,000,000. |

Weights and deltas may reference only baseline keys. Missing entries contribute zero. A change can update several keys, but each key has at most one writer and must remain nonnegative. An over-budget baseline produces `BASE_OVER_LIMIT` with the budget ID.

For each budget, add the selected deltas to each baseline value, multiply by its weight and sum across keys. Each weight gives resource units per configuration unit. The resulting `used` and `limit` share the same resource unit. Equality passes and `over = max(0, used - limit)`. Express all rollback costs in one additive unit, such as minutes of rework.

### Interpreting the result

- `minimal_conflicts` lists every inclusion-minimal overrun (MUS). The combination violates at least one budget and every proper subset satisfies all budgets. Each entry gives every violation and its excess. Results sort by size, then by ID list. Budgets and IDs use ascending order.
- `rollback.current` requires the retained changes to fit together. A resource reduction may offset an overrun.
- `rollback.all_subsets` requires every subset of retained changes to fit. Every failing set contains a minimal failure, so this is equivalent to removing at least one member of every minimal conflict.

Both objectives consider only selected changes. They minimize total cost, then removal count, then the sorted list of removed IDs. The `ties` count uses the first two criteria only and equals one for an empty rollback. In [overlap.json](examples/overlap.json), AB and BCD break different budgets. Removing B resolves both for 3, cheaper than removing A and C for 4.

### Scale and limits

For n changes the solver tracks both whether each of the 2ⁿ selections fails and whether it contains a failing subset. That distinction preserves counterexamples even when some changes reduce usage. A selection of k changes has 2ᵏ possible retained sets. Across all selections each change is unselected, retained or removed, giving 3ⁿ candidate pairs. At n = 12 there are 4,096 selections and 531,441 pairs. Tests use an independent exhaustive calculation from raw key values on small scenarios seeded with 2027 and cross-check the embedded demo results against the CLI.

The guarantees cover static subsets under declared additive budgets. They cannot establish transient deployment peaks, latency, locking, ordering dependencies, nonlinear contention or production reliability. Previews only change the page selection. MergeBudget never accesses a repository, merges, rolls back, approves or blocks a change.

[MIT License](LICENSE) · MergeBudget contributors
