CREATE TABLE IF NOT EXISTS dim_user (
    user_id VARCHAR PRIMARY KEY,
    register_date DATE,
    user_tier VARCHAR,
    user_source VARCHAR,
    channel_first VARCHAR,
    is_new_user BOOLEAN
);

CREATE TABLE IF NOT EXISTS fact_query (
    query_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    session_id VARCHAR,
    query_time TIMESTAMP,
    intent VARCHAR,
    query_text VARCHAR,
    channel VARCHAR
);

CREATE TABLE IF NOT EXISTS fact_retrieval (
    query_id VARCHAR PRIMARY KEY,
    retrieved_doc_count INTEGER,
    top1_score DOUBLE,
    top3_avg_score DOUBLE,
    hit_flag BOOLEAN,
    retrieval_latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS fact_answer (
    query_id VARCHAR PRIMARY KEY,
    model_version VARCHAR,
    prompt_version VARCHAR,
    answer_length INTEGER,
    answer_latency_ms INTEGER,
    refusal_flag BOOLEAN,
    total_latency_ms INTEGER
);

CREATE TABLE IF NOT EXISTS fact_feedback (
    query_id VARCHAR PRIMARY KEY,
    thumbs_up BOOLEAN,
    solved_flag BOOLEAN,
    reask_within_10m BOOLEAN,
    manual_badcase_tag VARCHAR
);

CREATE TABLE IF NOT EXISTS fact_experiment_assignment (
    user_id VARCHAR,
    exp_name VARCHAR,
    group_name VARCHAR,
    assign_time TIMESTAMP
);
