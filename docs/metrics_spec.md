# AI Q&A 产品指标口径文档

## 1. 分析单元

- Randomization unit：`user_id`
- Primary analysis unit：`query_id`
- Sensitivity analysis unit：`user_id`

实验按 `user_id` 随机化，因为同一个用户可能产生多次 query。如果只按 query 做显著性检验，会把同一用户的多次行为当成完全独立样本，可能高估统计精度。

本项目保留 query-level 分析，是因为它更适合产品诊断：可以直接定位哪些 intent、channel、检索分数区间或 bad case 类型更差。user-level sensitivity analysis 用于检查主结论在随机化单元聚合后方向是否一致。

## 2. 核心表关系

- `dim_user.user_id = fact_query.user_id`
- `fact_query.query_id = fact_retrieval.query_id`
- `fact_query.query_id = fact_answer.query_id`
- `fact_query.query_id = fact_feedback.query_id`
- `dim_user.user_id = fact_experiment_assignment.user_id`

## 3. 北极星指标

### solved_rate

- 含义：问题解决率，衡量一次问答是否真正解决用户问题。
- 分子：`solved_flag = true` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when solved_flag then 1 else 0 end) / count(*)`
- 解释：该指标是作品集中的主效果指标，用于总体表现、分意图分析和 A/B 实验主检验。

## 4. 主指标

### feedback_rate

- 含义：反馈覆盖率，衡量用户是否给出了明确反馈。
- 分子：`thumbs_up is not null` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`count(thumbs_up) / count(*)`
- 解释：满意率只在有反馈样本中计算，所以必须单列 feedback_rate，避免误把满意率当成全量用户态度。

### satisfaction_rate

- 含义：用户满意率。
- 分子：`thumbs_up = true` 的 query 数。
- 分母：`thumbs_up is not null` 的有反馈 query 数。
- SQL 口径：`sum(case when thumbs_up then 1 else 0 end) / count(thumbs_up)`
- 解释：只在用户明确反馈的样本上计算，避免把未反馈误当作不满意。

### reask_rate

- 含义：复问率，衡量用户是否在短时间内继续追问同类问题。
- 分子：`reask_within_10m = true` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when reask_within_10m then 1 else 0 end) / count(*)`
- 解释：复问率越高，通常说明一次回答未解决问题或表达不够完整。

### retrieval_hit_rate

- 含义：检索命中率。
- 分子：`hit_flag = true` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when hit_flag then 1 else 0 end) / count(*)`
- 解释：用于判断 RAG 链路中检索环节是否是主要瓶颈。

### answer_success_rate

- 含义：回答成功率。
- 分子：`refusal_flag = false` 且 `answer_length > 0` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when not refusal_flag and answer_length > 0 then 1 else 0 end) / count(*)`
- 解释：用于区分检索成功但生成失败、拒答或输出为空的情况。

## 5. 护栏指标

### refusal_rate

- 含义：拒答率。
- 分子：`refusal_flag = true` 的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when refusal_flag then 1 else 0 end) / count(*)`
- 解释：拒答率异常升高可能代表策略过严或 prompt 约束不合理。

### bad_case_rate

- 含义：bad case 占比。
- 分子：`manual_badcase_tag is not null` 且不为空字符串的 query 数。
- 分母：全部 query 数。
- SQL 口径：`sum(case when manual_badcase_tag is not null and manual_badcase_tag <> '' then 1 else 0 end) / count(*)`
- 解释：本项目第一版由规则脚本自动打标，标签用于定位主要问题类型。

### p50_latency_ms / p90_latency_ms

- 含义：总响应耗时的分位数。
- 统计字段：`fact_answer.total_latency_ms`
- 过滤条件：`total_latency_ms is not null`
- SQL 口径：`quantile_cont(total_latency_ms, 0.5)` 和 `quantile_cont(total_latency_ms, 0.9)`
- 解释：p50 代表典型体验，p90 代表长尾体验。A/B 实验中 p90 是护栏指标。

## 6. A/B 实验口径

- 实验名称：`rag_strategy_v1`
- A 组：基线策略
- B 组：优化策略
- Randomization unit：`user_id`
- Primary metric：`solved_rate`
- Primary analysis：query-level two-proportion z test
- Sensitivity analysis：user-level rate aggregation + Welch t-test
- Guardrails：p90 latency、bad_case_rate、refusal_rate

产物包括：

- `data/mart/ab_query_metrics.csv`
- `data/mart/ab_user_metrics.csv`
- `data/mart/ab_guardrail_metrics.csv`
- `data/mart/ab_summary.json`

## 7. Bad Case Taxonomy

bad case 规则从 `config.yaml` 读取。每条 query 只保留一个最终主标签，按 `badcase_priority_order` 固定优先级匹配。

### retrieval_miss

- 定义：`top1_score < retrieval_miss_top1_threshold`
- 含义：检索第一候选文档质量过低，可能没有找到可用证据。

### low_relevance

- 定义：`hit_flag = false and top3_avg_score < low_relevance_top3_threshold`
- 含义：候选文档整体相关性偏低，即使有返回结果也难以支撑回答。

### incomplete_answer

- 定义：`thumbs_up = false and reask_within_10m = true`
- 含义：用户明确不满意且短时间内继续追问，代表回答可能不完整。

### high_latency

- 定义：`total_latency_ms > high_latency_threshold_ms`
- 含义：响应延迟超过体验阈值。

### improper_refusal

- 定义：`refusal_flag = true and intent not in high_risk_intents`
- 含义：非高风险意图下发生拒答，可能是策略过严。

### hallucination_risk

- 定义：低满意且未解决，但未命中以上明确规则。
- 含义：用于承接疑似事实错误、表达不可靠或其他未细分类异常。

## 8. Bad Case 规则局限性

- 规则法不等于真实业务标注，只能作为第一版可解释诊断。
- synthetic data 的 bad case 分布仅用于 demo，不代表真实线上业务比例。
- 阈值选择有主观性，真实项目中应结合人工标注、业务成本和线上回归校准。
- 单标签互斥便于看板展示，但会隐藏一条 query 同时存在多个问题的情况。
