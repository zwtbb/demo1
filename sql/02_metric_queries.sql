-- name: overall_metrics
WITH base AS (
    SELECT
        q.query_id,
        r.hit_flag,
        a.refusal_flag,
        a.answer_length,
        a.total_latency_ms,
        f.thumbs_up,
        f.solved_flag,
        f.reask_within_10m,
        f.manual_badcase_tag
    FROM fact_query q
    JOIN fact_retrieval r USING (query_id)
    JOIN fact_answer a USING (query_id)
    JOIN fact_feedback f USING (query_id)
)
SELECT
    COUNT(*) AS query_count,
    AVG(CASE WHEN solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    COUNT(thumbs_up) * 1.0 / NULLIF(COUNT(*), 0) AS feedback_rate,
    SUM(CASE WHEN thumbs_up THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(thumbs_up), 0) AS satisfaction_rate,
    AVG(CASE WHEN reask_within_10m THEN 1.0 ELSE 0.0 END) AS reask_rate,
    AVG(CASE WHEN hit_flag THEN 1.0 ELSE 0.0 END) AS retrieval_hit_rate,
    AVG(CASE WHEN NOT refusal_flag AND answer_length > 0 THEN 1.0 ELSE 0.0 END) AS answer_success_rate,
    AVG(CASE WHEN refusal_flag THEN 1.0 ELSE 0.0 END) AS refusal_rate,
    AVG(CASE WHEN manual_badcase_tag IS NOT NULL AND manual_badcase_tag <> '' THEN 1.0 ELSE 0.0 END) AS bad_case_rate,
    quantile_cont(total_latency_ms, 0.5) AS p50_latency_ms,
    quantile_cont(total_latency_ms, 0.9) AS p90_latency_ms
FROM base;

-- name: intent_metrics
SELECT
    q.intent,
    COUNT(*) AS query_count,
    AVG(CASE WHEN f.solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    COUNT(f.thumbs_up) * 1.0 / NULLIF(COUNT(*), 0) AS feedback_rate,
    SUM(CASE WHEN f.thumbs_up THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(f.thumbs_up), 0) AS satisfaction_rate,
    AVG(CASE WHEN f.reask_within_10m THEN 1.0 ELSE 0.0 END) AS reask_rate,
    AVG(CASE WHEN r.hit_flag THEN 1.0 ELSE 0.0 END) AS retrieval_hit_rate,
    AVG(CASE WHEN f.manual_badcase_tag IS NOT NULL AND f.manual_badcase_tag <> '' THEN 1.0 ELSE 0.0 END) AS bad_case_rate,
    quantile_cont(a.total_latency_ms, 0.9) AS p90_latency_ms
FROM fact_query q
JOIN fact_retrieval r USING (query_id)
JOIN fact_answer a USING (query_id)
JOIN fact_feedback f USING (query_id)
GROUP BY q.intent
ORDER BY solved_rate ASC, query_count DESC;

-- name: channel_metrics
SELECT
    q.channel,
    COUNT(*) AS query_count,
    AVG(CASE WHEN f.solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    COUNT(f.thumbs_up) * 1.0 / NULLIF(COUNT(*), 0) AS feedback_rate,
    SUM(CASE WHEN f.thumbs_up THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(f.thumbs_up), 0) AS satisfaction_rate,
    AVG(CASE WHEN f.reask_within_10m THEN 1.0 ELSE 0.0 END) AS reask_rate,
    AVG(CASE WHEN r.hit_flag THEN 1.0 ELSE 0.0 END) AS retrieval_hit_rate,
    quantile_cont(a.total_latency_ms, 0.9) AS p90_latency_ms
FROM fact_query q
JOIN fact_retrieval r USING (query_id)
JOIN fact_answer a USING (query_id)
JOIN fact_feedback f USING (query_id)
GROUP BY q.channel
ORDER BY query_count DESC;

-- name: experiment_metrics
SELECT
    e.group_name,
    COUNT(*) AS query_count,
    AVG(CASE WHEN f.solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    COUNT(f.thumbs_up) * 1.0 / NULLIF(COUNT(*), 0) AS feedback_rate,
    SUM(CASE WHEN f.thumbs_up THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(f.thumbs_up), 0) AS satisfaction_rate,
    AVG(CASE WHEN f.reask_within_10m THEN 1.0 ELSE 0.0 END) AS reask_rate,
    AVG(CASE WHEN r.hit_flag THEN 1.0 ELSE 0.0 END) AS retrieval_hit_rate,
    AVG(CASE WHEN f.manual_badcase_tag IS NOT NULL AND f.manual_badcase_tag <> '' THEN 1.0 ELSE 0.0 END) AS bad_case_rate,
    quantile_cont(a.total_latency_ms, 0.5) AS p50_latency_ms,
    quantile_cont(a.total_latency_ms, 0.9) AS p90_latency_ms
FROM fact_query q
JOIN fact_retrieval r USING (query_id)
JOIN fact_answer a USING (query_id)
JOIN fact_feedback f USING (query_id)
JOIN fact_experiment_assignment e ON q.user_id = e.user_id
WHERE e.exp_name = 'rag_strategy_v1'
GROUP BY e.group_name
ORDER BY e.group_name;

-- name: badcase_distribution
SELECT
    COALESCE(NULLIF(f.manual_badcase_tag, ''), 'not_badcase') AS badcase_tag,
    COUNT(*) AS query_count,
    COUNT(*) * 1.0 / SUM(COUNT(*)) OVER () AS query_share,
    AVG(CASE WHEN f.solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    quantile_cont(a.total_latency_ms, 0.9) AS p90_latency_ms
FROM fact_query q
JOIN fact_answer a USING (query_id)
JOIN fact_feedback f USING (query_id)
GROUP BY badcase_tag
ORDER BY query_count DESC;
