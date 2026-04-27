# 5 分钟项目讲稿：AI Q&A 产品数据分析与实验评估系统

## 0:00-0:40 项目背景

这个项目模拟的是一个已经上线的 AI 问答/RAG 助手。用户会咨询退款、发票、订单查询、改地址、优惠券、账号登录、售后、物流等问题。

上线之后，团队真正需要回答的不是“模型能不能回答”，而是几个更业务化的问题：用户问题有没有被解决，检索、生成、反馈哪个环节影响最大，策略优化后是否显著提升，以及 bad case 应该优先修哪一类。

## 0:40-1:30 系统目标

我做的是一个离线可复现的数据分析与实验评估系统。第一版不接真实在线服务，也不做完整 RAG 工程栈，而是先把分析闭环跑通。

系统链路是：模拟日志生成、DuckDB 建模、核心指标 SQL、A/B 实验分析、bad case 规则诊断，最后用 Streamlit 看板展示。

## 1:30-2:20 数据建模

数据模型控制在 6 张表：

- `dim_user` 存用户层级、来源和首个渠道。
- `fact_query` 存每一次用户问题。
- `fact_retrieval` 存检索命中、top1 分数、top3 平均分和检索耗时。
- `fact_answer` 存模型版本、prompt 版本、回答长度、拒答和总耗时。
- `fact_feedback` 存点赞、是否解决、10 分钟内复问和 bad case 标签。
- `fact_experiment_assignment` 存用户的 A/B 实验分组。

这个设计的好处是足够轻量，但可以支撑漏斗、分群、实验和 bad case 分析。

## 2:20-3:10 指标体系

北极星指标是 `solved_rate`，定义为 `solved_flag = true` 的 query 数除以全部 query 数。

主指标包括满意率、复问率、检索命中率和回答成功率。护栏指标包括 p90 latency、bad_case_rate 和 refusal_rate。

我把每个指标的分子、分母和过滤条件都写在 `docs/metrics_spec.md`，避免面试时只讲概念、口径不清。

## 3:10-4:00 A/B 实验

实验设计是 A 组基线策略，B 组优化策略。模拟里 B 组检索命中率略高，但延迟也略高。

脚本会输出 A/B 的 solved_rate、satisfaction_rate、reask_rate、p90 latency 和 bad_case_rate。主指标用双样本比例 z 检验，输出 uplift、95% 置信区间和 p-value。

同时我设置了护栏规则：如果 B 组 p90 latency 增加超过 10%，或者 bad_case_rate 增加超过 2 个百分点，就标记为 guardrail_warn。

## 4:00-4:40 Bad Case 诊断

第一版 bad case 不做复杂模型分类，而是用可解释规则打标签。

例如 top1_score 低于 0.35 认为是 retrieval_miss；hit_flag 为 false 且 top3_avg_score 低认为是 low_relevance；用户点踩并复问认为 incomplete_answer；总耗时超过 2500ms 认为 high_latency；非高风险问题被拒答认为 improper_refusal。

这样可以直接回答“先修检索、生成还是策略拒答”的问题。

## 4:40-5:00 总结

这个项目展示的重点不是模型炫技，而是 AI 产品上线后如何建立数据分析和实验评估闭环。

它覆盖了数据建模、SQL 指标、A/B 检验、bad case 诊断和可视化交付，适合用于数据分析、AI 产品分析、策略分析和 AI 应用评估相关岗位的面试展示。
