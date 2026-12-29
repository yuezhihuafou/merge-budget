# merge-budget v0.1.0

Identify minimal sets of changes that exceed a shared capacity limit and compare rollback options across possible merge orders.

## Install from a release

Python 3.11 or later. The wheel has no third-party runtime dependencies.

Download `mergebudget-0.1.0-py3-none-any.whl` and `SHA256SUMS` from the [release page](https://github.com/yuezhihuafou/merge-budget/releases/tag/v0.1.0). In the download directory, verify the file with `sha256sum --check --ignore-missing SHA256SUMS` on Linux. Install it in a dedicated environment.

```sh
python3 -m pip install --no-deps ./mergebudget-0.1.0-py3-none-any.whl
```

## Reproduce the example

The tagged source includes the example inputs and tests. Run these commands from a new directory.

```sh
git clone --depth 1 --branch v0.1.0 https://github.com/yuezhihuafou/merge-budget.git
cd merge-budget
python3 -m mergebudget analyze examples/pool.json
python3 -m unittest discover -s tests
```

See the [README](https://github.com/yuezhihuafou/merge-budget/blob/v0.1.0/README.md) for assumptions and limitations. Released under the [MIT license](https://github.com/yuezhihuafou/merge-budget/blob/v0.1.0/LICENSE).
