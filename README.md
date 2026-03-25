# EDC Benchmark

一个最小可运行的 EDC benchmark 骨架，面向本科生批量执行实验。

## 当前已实现

- 统一仓库骨架
- `scripts/run_experiment.py` 单实验入口
- 1 个 control-plane baseline 场景：`negotiation_baseline`
- 统一输出四件套：
  - `config.yaml`
  - `metrics.csv`
  - `summary.json`
  - `run.log`

## 依赖

python -m scripts.run_experiment --config configs/negotiation_baseline.yaml

 python -m scripts.run_experiment --config configs/policy_overhead_simple.yaml
```

## 运行

```bash
python scripts/run_experiment.py --config configs/templates/baseline.yaml
```

## 目录

```text
edc-benchmark/
  docker/
  configs/
  scenarios/
  scripts/
  metrics/
  results/
  docs/
  report_template/
```
