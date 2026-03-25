# 指标定义说明

## 四件套输出

每次实验必须自动生成：

- `config.yaml`：本次实验实际输入配置
- `metrics.csv`：结构化逐阶段指标
- `summary.json`：实验摘要与统计结果
- `run.log`：完整执行日志

## metrics.csv 字段

- `timestamp`: ISO8601 时间戳
- `experiment_id`: 实验编号
- `scenario`: 场景名
- `run_index`: 第几次重复
- `phase`: 阶段名
- `metric_name`: 指标名
- `metric_value`: 数值
- `unit`: 单位
- `status`: success / failure / timeout / skipped
- `tags`: 额外标签（JSON 字符串）

## 当前统一口径

### 时延指标
- `catalog_latency_ms`
- `negotiation_request_latency_ms`
- `agreement_polling_latency_ms`
- `transfer_initiation_latency_ms`
- `end_to_end_latency_ms`

### 成功性指标
- `success_rate`
- `timeout_rate`
- `failure_rate`

### 吞吐指标
- `requests_per_second`

## 说明

当前版本先完成 control-plane baseline；CPU、memory、network 资源指标留给下一阶段采集模块扩展。
