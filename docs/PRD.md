# AI Q&A 产品数据分析与实验评估系统 PRD

## 1. 项目背景

假设公司上线了一个 AI 问答/RAG 助手，支持用户咨询订单、退款、优惠券、发票、账号登录、售后等问题。

当前存在的问题是：虽然产品已经上线，但缺少成体系的数据分析与评估机制，无法准确回答以下问题：

1. 用户到底有没有被真正解决问题？
2. 检索、生成、反馈三个环节哪个最影响效果？
3. Prompt/策略优化后是否带来了显著提升？
4. 当前 bad case 的主要类型是什么，优先级如何排序？

## 2. 项目目标

构建一套离线可复现的数据分析与实验评估系统，实现：

1. 日志数据的结构化建模与存储
2. 核心指标体系定义与自动计算
3. A/B 实验结果分析
4. bad case 自动归类与诊断
5. Streamlit 看板展示关键分析结果

## 3. 目标用户

- 数据分析师
- AI 产品经理
- 算法/应用团队
- 面试官（作为作品集评估对象）

## 4. 核心分析问题

1. 哪些用户意图的解决率最低？
2. 不同渠道/用户层级的效果差异如何？
3. 实验组 B 相较实验组 A 是否显著提升了解决率？
4. query-level 结论在 user-level 聚合后方向是否一致？
5. bad case 主要来自检索失败、回答不完整、延迟过高还是不当拒答？

## 5. 指标体系

### 北极星指标

- 问题解决率 `solved_rate`

### 主指标

- 反馈覆盖率 `feedback_rate`
- 满意率 `satisfaction_rate`
- 复问率 `reask_rate`
- 检索命中率 `retrieval_hit_rate`
- 回答成功率 `answer_success_rate`

### 护栏指标

- `p90_latency_ms`
- `bad_case_rate`
- `refusal_rate`

## 6. 实验设计

- 实验名称：`rag_strategy_v1`
- A 组：基线策略
- B 组：优化策略（如 top_k 更大 / prompt 改写）
- Randomization unit：`user_id`
- Primary analysis unit：`query_id`
- Sensitivity analysis unit：`user_id`

query-level 分析用于产品诊断和主效果展示，可以直接解释每类问题、渠道和 bad case 的表现差异。但由于同一个用户可能产生多条 query，query-level 显著性可能高估统计精度。因此本项目同时输出 user-level sensitivity analysis，用于检查在随机化单元聚合后实验方向是否保持一致。

## 7. 数据范围

数据由模拟脚本生成，覆盖 8 个常见意图、多个渠道、多个用户层级，并包含实验组 A/B。

意图包括：退款、发票、订单查询、改地址、优惠券、账号登录、售后、物流。

渠道包括：app、web、miniapp。

用户层级包括：new、normal、vip。

## 8. 交付物

- 可运行数据管道
- 核心 SQL
- query-level 与 user-level A/B 分析脚本
- bad case 配置化诊断脚本
- 可视化看板
- README 与项目讲解材料
- 面试答辩材料
