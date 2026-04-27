-- name: ab_metrics
SELECT
    e.group_name,
    COUNT(*) AS query_count,
    SUM(CASE WHEN f.solved_flag THEN 1 ELSE 0 END) AS solved_count,
    AVG(CASE WHEN f.solved_flag THEN 1.0 ELSE 0.0 END) AS solved_rate,
    SUM(CASE WHEN f.thumbs_up THEN 1 ELSE 0 END) * 1.0 / NULLIF(COUNT(f.thumbs_up), 0) AS satisfaction_rate,
    AVG(CASE WHEN f.reask_within_10m THEN 1.0 ELSE 0.0 END) AS reask_rate,
    AVG(CASE WHEN f.manual_badcase_tag IS NOT NULL AND f.manual_badcase_tag <> '' THEN 1.0 ELSE 0.0 END) AS bad_case_rate,
    quantile_cont(a.total_latency_ms, 0.9) AS p90_latency_ms
FROM fact_query q
JOIN fact_answer a USING (query_id)
JOIN fact_feedback f USING (query_id)
JOIN fact_experiment_assignment e ON q.user_id = e.user_id
WHERE e.exp_name = 'rag_strategy_v1'
GROUP BY e.group_name
ORDER BY e.group_name;
