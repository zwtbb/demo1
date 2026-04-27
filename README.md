# AI Q&A 产品数据分析与实验评估系统

本项目围绕一个 AI 问答/RAG 产品，构建从日志生成、数据建模、指标计算、A/B 实验分析到 bad case 诊断与可视化展示的完整分析闭环。

本项目为 synthetic data 驱动的分析系统 demo，用于展示 AI 产品数据分析与实验评估方法，而非真实业务结论。

## Key Findings

基于默认配置 `random_seed=42`、30,000 条 query 的可复现 synthetic run：

1. `售后` 是当前 solved_rate 最低的 intent，solved_rate 约为 46.7%，优先排查检索覆盖和回答完整性。
2. B 组 query-level solved_rate 从 A 组 54.9% 提升到 61.5%，absolute diff 为 +6.54pp，relative uplift 约 11.9%，p-value < 0.001；user-level sensitivity 方向一致。
3. 最大的 bad case 主类是 `retrieval_miss`，共有 4,826 条，占全部 query 约 16.1%，说明检索链路是第一优先诊断对象。
4. B 组 p90 latency 相比 A 组提升约 11.25%，触发 `guardrail_warn`，说明效果提升需要和长尾延迟一起权衡。

## Demo Assets

![Intent solved rate](docs/assets/intent_solved_rate.png)

![AB solved rate](docs/assets/ab_solved_rate.png)

![Bad case distribution](docs/assets/badcase_distribution.png)

## 技术栈

- Python
- Pandas
- DuckDB
- SQL
- Scipy
- Streamlit
- Plotly
- Faker
- PyYAML
- Pytest

## 目录结构

```text
ai-qna-analytics/
├─ config.yaml
├─ data/
│  ├─ raw/
│  ├─ processed/
│  └─ mart/
├─ docs/
│  ├─ PRD.md
│  ├─ metrics_spec.md
│  ├─ interview_defense.md
│  ├─ project_pitch_5min.md
│  └─ assets/
├─ sql/
│  ├─ 01_create_tables.sql
│  ├─ 02_metric_queries.sql
│  └─ 03_ab_queries.sql
├─ scripts/
│  ├─ generate_data.py
│  ├─ load_to_duckdb.py
│  ├─ build_metrics.py
│  ├─ run_ab_test.py
│  ├─ tag_badcases.py
│  ├─ validate_outputs.py
│  └─ export_assets.py
├─ dashboard/
│  └─ app.py
├─ tests/
├─ run_all.py
├─ requirements.txt
└─ README.md
```

## 数据模型

第一版保留 6 张核心表：

- `dim_user`：用户维表
- `fact_query`：用户问题日志
- `fact_retrieval`：检索结果与检索耗时
- `fact_answer`：回答生成与总耗时
- `fact_feedback`：反馈、解决、复问与 bad case 标签
- `fact_experiment_assignment`：A/B 实验分组

## Methodology

- Randomization unit：`user_id`
- Primary analysis unit：`query_id`
- Sensitivity analysis unit：`user_id`
- Primary metric：`solved_rate`
- 新增反馈覆盖率：`feedback_rate = 有反馈的 query 数 / 全部 query 数`

query-level 分析用于产品诊断和主效果展示，适合定位 intent、channel、bad case 类型上的差异。但同一用户可能贡献多条 query，因此 query-level 显著性可能高估精度。本项目同时输出 user-level sensitivity analysis，用用户聚合后的指标检查实验方向是否一致。

## 运行方式

Windows PowerShell：

```powershell
.\.venv\Scripts\activate
python run_all.py
streamlit run dashboard\app.py
```

分步运行仍然可用：

```powershell
python scripts\generate_data.py
python scripts\load_to_duckdb.py
python scripts\tag_badcases.py
python scripts\build_metrics.py
python scripts\run_ab_test.py
python scripts\validate_outputs.py
```

如果需要重新安装依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## 核心结果

运行后会生成：

- `data/raw/*.csv`：模拟原始日志
- `data/processed/fact_feedback_tagged.csv`：规则打标后的 feedback
- `data/mart/ai_qna.duckdb`：离线分析库
- `data/mart/overall_metrics.csv`：总体指标
- `data/mart/intent_metrics.csv`：分意图指标
- `data/mart/channel_metrics.csv`：分渠道指标
- `data/mart/experiment_metrics.csv`：实验组指标
- `data/mart/badcase_distribution.csv`：bad case 分布
- `data/mart/ab_query_metrics.csv`：query-level A/B 结果
- `data/mart/ab_user_metrics.csv`：user-level sensitivity 结果
- `data/mart/ab_guardrail_metrics.csv`：护栏指标结果
- `data/mart/ab_summary.json`：A/B 摘要
- `data/mart/badcase_examples.csv`：bad case 示例

## Reproducibility

- 全局配置集中在 `config.yaml`。
- 默认随机种子为 `42`。
- `run_all.py` 会串联数据生成、入库、打标、指标构建、A/B 分析、校验和素材导出。
- `scripts/validate_outputs.py` 会检查关键主键、join 覆盖率、mart 文件存在性和比例指标范围。
- 测试命令：

```powershell
python -m py_compile run_all.py scripts\*.py dashboard\app.py
pytest -q
```

## Assumptions

- 数据全部为模拟数据，不接真实业务日志。
- B 组代表检索/prompt 策略优化，因此命中率略高但延迟也略高。
- `账号登录` 在 demo 中作为高风险意图，用于 improper refusal 规则边界。
- bad case 第一版采用规则法，每条 query 只保留一个主标签。

## Limitations

- synthetic data 只能展示方法和工程闭环，不能代表真实线上业务表现。
- 规则化 bad case 不等于人工标注，阈值选择存在主观性。
- query-level 检验适合诊断，但不是随机化单元级唯一结论。
- dashboard 是离线分析看板，不是线上监控系统。

## Interview Relevance

这个项目对应以下 AI+数据岗位能力：

- AI 产品数据分析：指标体系、用户反馈、bad case 诊断。
- 策略/实验分析：A/B 设计、query-level 主分析、user-level sensitivity、guardrail 判断。
- RAG/LLM 应用评估：检索命中、回答成功、拒答和延迟分析。
- 数据开发偏分析：DuckDB 离线数仓、SQL 指标、可复现流水线、数据质量校验。
- 作品集展示：PRD、指标口径、README、看板、面试答辩材料完整闭环。

## 看板页面

Streamlit 看板包含 4 个页面：

1. 总体概览
2. 分意图分析
3. A/B 对比
4. bad case 分析
